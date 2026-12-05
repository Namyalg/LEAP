"""Test helper for parked bench runs with fake_odom: lets one camera frame of detections through.

With the robot parked and fake_odom pretending it drives, the camera keeps seeing the weed the
same distance ahead, so every sighting is pinned further forward in odom and the weed never
reaches the nozzles. This node passes one frame with detections (after `min_frames` frames in a
row see something), then only empty frames for `rearm_s` seconds, then takes the next snapshot.
Empty frames keep their header so the tracker keeps publishing (it only publishes per message).
No snapshot in the first `start_delay_s` seconds: fake_odom's odom frame may not exist yet, and
the tracker would drop it.

  /detections3D_raw -> /detections3D_snapshot  (feed it to extrapolate_tracker)
Never run it when the robot really drives.
"""
import rclpy
import rclpy.duration
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from vision_msgs.msg import Detection3DArray


class SnapshotDetections(Node):
    def __init__(self):
        super().__init__('snapshot_detections')
        self.min_frames = int(self.declare_parameter('min_frames', 3).value)
        self.rearm_s = float(self.declare_parameter('rearm_s', 4.0).value)
        start_delay_s = float(self.declare_parameter('start_delay_s', 2.0).value)
        self.seen_in_a_row = 0
        # pretend the last snapshot was just under rearm_s ago, so the first comes after start_delay_s
        self.last_snapshot = self.get_clock().now() - rclpy.duration.Duration(
            seconds=self.rearm_s - start_delay_s
        )
        self.pub = self.create_publisher(Detection3DArray, 'detections3D_snapshot', 10)
        self.sub = self.create_subscription(Detection3DArray, 'detections3D_raw', self.on_raw, 10)
        self.get_logger().info(
            f'One snapshot after {self.min_frames} frames in a row with detections, '
            f'then {self.rearm_s} s of empty frames'
        )

    def on_raw(self, msg: Detection3DArray):
        now = self.get_clock().now()
        self.seen_in_a_row = self.seen_in_a_row + 1 if msg.detections else 0
        armed = (now - self.last_snapshot).nanoseconds / 1e9 >= self.rearm_s
        if armed and self.seen_in_a_row >= self.min_frames:
            self.last_snapshot = now
            where = ', '.join(
                f'({d.bbox.center.position.x:.2f}, {d.bbox.center.position.y:.2f}, '
                f'{d.bbox.center.position.z:.2f})'
                for d in msg.detections
            )
            self.get_logger().info(f'Snapshot: {len(msg.detections)} in {msg.header.frame_id} at {where}')
            self.pub.publish(msg)
        else:
            self.pub.publish(Detection3DArray(header=msg.header))


def main():
    rclpy.init()
    node = SnapshotDetections()
    try:
        rclpy.spin(node)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    finally:
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == '__main__':
    main()
