"""Real nozzle and pump controller: forwards spraycommand requests to the Arduino.

From LEAP_sprayer spray_serialctrl/serialcontroller.py. Changes for LEAP:
- The serial port is checked before anything is sent: it must be a USB device
  with a known Arduino vendor ID. On the Jetson /dev/ttyACM0 is the Emlid GPS,
  which this refuses. Parameter 'port' picks the port (best a
  /dev/serial/by-id/... path); empty means "the one Arduino plugged in".
  Replaces the ARDUINO_PORT environment variable, which was used unchecked.
- validate_cmd comes from protocol.py (no typing.assert_never, Python 3.10).
- Clean shutdown (Ctrl-C, or SIGTERM from the panel) sends NX then P0.
- Every NX is preceded by NSC000..NSC300. Firmware bug (main_live_pwm.cpp): NX zeroes a
  nozzle's open time but leaves it marked active, so its PWM keeps pulsing the valve.
  A 0% command marks it inactive. Remove once the firmware is fixed and reflashed.
"""
import os
import sys
import time

import rclpy
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from rclpy.qos import DurabilityPolicy, QoSHistoryPolicy, QoSProfile, ReliabilityPolicy
import serial
from serial.tools import list_ports
from std_msgs.msg import Bool

from sprayer_interfaces.srv import SerialCommand

from .protocol import validate_cmd

BAUDRATE = 115200

ARDUINO_VIDS = {
    0x2341,  # Official Arduino
    0x1A86,  # CH340 clone
    0x10C4,  # CP210x clone
    0x0403,  # FTDI clone
    0x2A03,  # alternative Nano
    0x067B,  # Prolific (Nano clone)
}

# Sent before every NX: the firmware's NX does not stop a pulsing nozzle, a 0% command does.
NOZZLES_OFF = [f'NSC{n}00\n' for n in range(4)]


def find_arduino_port(requested: str, require_usb_arduino: bool = True) -> str:
    """Return the device path to open, or raise ConnectionError saying why not."""
    ports = list_ports.comports()
    described = '\n\t'.join(
        f'{p.device}: {p.description} (vid={p.vid:#06x})' if p.vid else f'{p.device}: {p.description}'
        for p in ports
    ) or '(none)'

    if requested:
        device = os.path.realpath(requested)
        if not os.path.exists(device):
            raise ConnectionError(f'Arduino port {requested} does not exist. Serial ports:\n\t{described}')
        if not require_usb_arduino:
            return device
        match = [p for p in ports if os.path.realpath(p.device) == device]
        if not match or match[0].vid not in ARDUINO_VIDS:
            raise ConnectionError(
                f'{requested} ({device}) is not an Arduino (unknown USB vendor), refusing to '
                f'send commands to it. Serial ports:\n\t{described}'
            )
        return device

    candidates = [p for p in ports if p.vid in ARDUINO_VIDS]
    if len(candidates) != 1:
        raise ConnectionError(
            f'Expected exactly one Arduino, found {len(candidates)}. '
            f"Set the 'port' parameter. Serial ports:\n\t{described}"
        )
    return candidates[0].device


class SpraySerialController(Node):
    def __init__(self):
        super().__init__('spray_serial_controller')

        requested = self.declare_parameter('port', '').value
        # Only for tests with a fake serial device; never set on the robot.
        require_usb = self.declare_parameter('require_usb_arduino', True).value

        device = find_arduino_port(requested, require_usb)
        self.ser = serial.Serial(device, BAUDRATE)
        self.ser.timeout = 3.0  # wait up to 3 seconds for a full line response
        time.sleep(2)  # opening the port resets the Arduino
        self.get_logger().info(f'Arduino connected on {device}.')

        self.service = self.create_service(
            SerialCommand,
            'spraycommand',
            self.listener_callback,
            qos_profile=QoSProfile(
                history=QoSHistoryPolicy.KEEP_LAST,
                depth=10,
            ),
        )

        self.tank_is_empty_pub = self.create_publisher(
            Bool,
            'tank_is_empty',
            # latches (publish one, keep it for anyone who arrives to immediately get)
            qos_profile=QoSProfile(
                depth=1,
                durability=DurabilityPolicy.TRANSIENT_LOCAL,
                reliability=ReliabilityPolicy.RELIABLE,
            ),
        )

    def send_serialcmd(self, cmd: str) -> str | None:
        self.ser.write(cmd.encode('utf-8'))
        while True:
            serial_response = self.ser.readline().decode('utf-8').strip()
            if serial_response:
                self.get_logger().info(f'Arduino: {serial_response}')
                # need to keep clearing out potentially multiple status messages
                if serial_response[:4] != 'STAT':
                    return serial_response
                else:
                    # check if the pump has run out
                    if 'level' in serial_response:
                        self.tank_is_empty_pub.publish(Bool(data=True))
            else:
                self.get_logger().error('Arduino: no reply within 3 s')
                return None

    def listener_callback(
        self, request: SerialCommand.Request, response: SerialCommand.Response
    ) -> SerialCommand.Response:
        is_valid = validate_cmd(request.command)

        did_succeed: bool

        if is_valid:
            if request.command.strip() == 'NX':
                for off in NOZZLES_OFF:
                    self.send_serialcmd(off)
            cmd_response = self.send_serialcmd(request.command)

            if cmd_response is None or len(cmd_response) < 4 or cmd_response[:4] == 'ERRO':
                did_succeed = False
                if cmd_response is not None:
                    self.get_logger().error(f'Arduino refused {request.command.strip()}: {cmd_response}')
            else:
                did_succeed = True
                self.tank_is_empty_pub.publish(Bool(data=False))
        else:
            self.get_logger().error(f'Invalid command: {request.command}')
            did_succeed = False

        response.success = did_succeed
        return response

    def destroy_node(self):
        if hasattr(self, 'ser') and self.ser.is_open:
            for off in NOZZLES_OFF:
                self.ser.write(off.encode('utf-8'))
            self.ser.write(b'NX\n')
            self.ser.write(b'P0\n')
            self.ser.flush()
            # print, not the ROS logger: rclpy may already be shut down here
            print('[serial_controller] sent NX (all nozzles off) and P0 (pump off)', flush=True)
            self.ser.close()

        super().destroy_node()


def main():
    rclpy.init(args=None)
    node: SpraySerialController | None = None
    try:
        node = SpraySerialController()
        rclpy.spin(node)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    except (ConnectionError, serial.SerialException) as e:
        rclpy.logging.get_logger('serial_controller').error(f'No Arduino: {e}')
        sys.exit(1)  # exit code 1: the launch file stops SPRAYER
    finally:
        if node is not None:  # could error on bootup
            node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == '__main__':
    main()
