"""Test helper: pretends the sprayer drives forward at a constant speed (odom -> sprayer_base).

From LEAP_sprayer tracking/constant_velocity_odom.py. Change for LEAP: the height comes from
the ROS parameter 'sprayer_base_height' (was env GROUND_Z_HEIGHT). The nozzles sit 3 mm above
sprayer_base (URDF), so 0.276 puts them at 11 in (0.28 m), measured on the robot 2026-12-01.
Bench test only: nothing moves. Remove when the real odometry drives the sprayer frames.
"""
from geometry_msgs.msg import TransformStamped
import numpy as np
import rclpy
from rclpy.node import Node
from tf2_ros import TransformBroadcaster

# speed (m/s) and direction that this moves in
CONSTANT_VELO = '0.25,+X'
# height of sprayer_base above the ground (odom frame), in m; parameter sprayer_base_height
GROUND_Z_HEIGHT = 0.276


class ConstantVelocityOdom(Node):
    def __init__(self, vector: str, ground_height: float):
        super().__init__('constant_velocity_odom')

        self.odom_frame_broadcast = TransformBroadcaster(self)

        invalid_error = ValueError(f'Invalid vector: {vector}. Format is <speed>,<+/-><X/Y/Z>')

        try:
            speed, direction_arg = vector.split(',')
            self.speed = float(speed)
        except ValueError as err:
            raise invalid_error from err

        match direction_arg.lower():
            case '+z':
                self.direction = np.array([0, 0, 1])
            case '-z':
                self.direction = np.array([0, 0, -1])
            case '+x':
                self.direction = np.array([1, 0, 0])
            case '-x':
                self.direction = np.array([-1, 0, 0])
            case '+y':
                self.direction = np.array([0, 1, 0])
            case '-y':
                self.direction = np.array([0, -1, 0])
            case _:
                raise invalid_error

        self.step = (self.direction / np.linalg.norm(self.direction)).astype(
            np.float64
        ) * self.speed

        self.ground_height = float(self.declare_parameter('sprayer_base_height', ground_height).value)
        self.get_logger().info(
            f'Fake motion: {self.speed} m/s {direction_arg}, sprayer_base {self.ground_height} m above ground'
        )

        self.timer = self.create_timer(1.0 / 30, self.timer_callback)

        self.pose = np.array([0, 0, 0], dtype=np.float64)
        self.last_time = self.get_clock().now()

    def timer_callback(self):
        current_time = self.get_clock().now()
        dt = (current_time - self.last_time).nanoseconds / 1e9
        self.last_time = current_time

        self.pose += self.step * dt

        t = TransformStamped()
        t.header.stamp = current_time.to_msg()
        t.header.frame_id = 'odom'
        # the sprayer-only URDF has no base_link
        t.child_frame_id = 'sprayer_base'
        t.transform.translation.x = self.pose[0]
        t.transform.translation.y = self.pose[1]
        t.transform.translation.z = self.pose[2] + self.ground_height
        self.odom_frame_broadcast.sendTransform(t)


def main(args=None):
    rclpy.init(args=args)
    node: ConstantVelocityOdom | None = None

    import os

    vector = os.environ.get('CONSTANT_VELO', CONSTANT_VELO)
    try:
        node = ConstantVelocityOdom(vector, GROUND_Z_HEIGHT)
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        if node is not None:
            node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()
