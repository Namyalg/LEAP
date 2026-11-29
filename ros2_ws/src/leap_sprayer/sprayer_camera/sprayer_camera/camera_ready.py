"""Start-up check for the sprayer camera.

Waits for the D435 driver to deliver frames on /camera/cam_info (published
with every aligned colour/depth frame). amiga_sprayer.launch.py starts the
rest of the sprayer only when this exits with code 0.

    pass: FRAMES_NEEDED messages with the expected frame name -> exit 0
    fail: nothing within `timeout` seconds, or a wrong frame name -> exit 1
"""
import sys
import time

import rclpy
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data
from sensor_msgs.msg import CameraInfo

FRAMES_NEEDED = 30
EXPECTED_FRAME = 'D435_color_optical_frame'


class CameraReady(Node):
    def __init__(self):
        super().__init__('camera_ready')
        self.timeout = self.declare_parameter('timeout', 15.0).value
        self.count = 0
        self.first_time = None
        self.result = None  # None while waiting, then True (pass) or False (fail)

        self.create_subscription(CameraInfo, '/camera/cam_info', self.on_info, qos_profile_sensor_data)
        self.timer = self.create_timer(self.timeout, self.on_timeout)
        self.get_logger().info(f'waiting up to {self.timeout:.0f} s for camera frames on /camera/cam_info')

    def on_info(self, msg):
        if self.result is not None:
            return
        frame = msg.header.frame_id
        if frame != EXPECTED_FRAME:
            self.fail(f'camera frame is "{frame}", expected "{EXPECTED_FRAME}"')
            return
        now = time.monotonic()
        if self.first_time is None:
            self.first_time = now
        self.count += 1
        if self.count >= FRAMES_NEEDED:
            hz = (self.count - 1) / max(now - self.first_time, 1e-6)
            self.get_logger().info(f'camera OK: {hz:.0f} Hz, frame {frame}')
            self.result = True

    def on_timeout(self):
        if self.result is not None:
            return
        if self.count == 0:
            self.fail(f'camera: no images after {self.timeout:.0f} s - '
                      'check the D435 USB (UGREEN hub)')
        else:
            self.fail(f'camera: only {self.count} frames in {self.timeout:.0f} s - '
                      'check the D435 USB (UGREEN hub)')

    def fail(self, reason):
        self.get_logger().error(reason + '. SPRAYER will not start.')
        self.result = False


def main(args=None):
    rclpy.init(args=args)
    node = CameraReady()
    try:
        while rclpy.ok() and node.result is None:
            rclpy.spin_once(node, timeout_sec=0.1)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    ok = node.result is True
    node.destroy_node()
    rclpy.try_shutdown()
    sys.exit(0 if ok else 1)


if __name__ == '__main__':
    main()
