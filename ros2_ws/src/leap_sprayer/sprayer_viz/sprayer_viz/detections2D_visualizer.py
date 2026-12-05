"""
Debug visualizer for the /detections2D topic.
Republishes the bounding box detections as a foxglove ImageAnnotations message (green
outlines) on /detections2D_vis. Add it to the Image panel's annotations in Foxglove.

LEAP change: foxglove_msgs 3.x (Humble, also on the Jetson) has no ImageMarkerArray;
this uses ImageAnnotations / PointsAnnotation instead.
"""

from typing import cast

from foxglove_msgs.msg import Color, ImageAnnotations, Point2, PointsAnnotation
import numpy as np
import rclpy
from rclpy.node import Node
from vision_msgs.msg import BoundingBox2D, Detection2D, Detection2DArray


def bbox_to_corner_points(bbox: BoundingBox2D) -> list[Point2]:
    cx = bbox.center.position.x
    cy = bbox.center.position.y
    half_w = bbox.size_x / 2
    half_h = bbox.size_y / 2
    theta = bbox.center.theta if hasattr(bbox.center, 'theta') else 0

    corners_unrotated = [
        (cx - half_w, cy - half_h),
        (cx + half_w, cy - half_h),
        (cx + half_w, cy + half_h),
        (cx - half_w, cy + half_h),
    ]

    cos_t = np.cos(theta)
    sin_t = np.sin(theta)

    corners_rotated = [
        (cos_t * x - sin_t * y, sin_t * x + cos_t * y) for x, y in corners_unrotated
    ]

    return [Point2(x=float(x), y=float(y)) for x, y in corners_rotated]


class Detection2DVisualizerNode(Node):
    def __init__(self):
        super().__init__('detections2D_visualizer')

        self.detections2D_sub_ = self.create_subscription(
            Detection2DArray, '/detections2D', self.detections_callback, qos_profile=1
        )

        self.markers_pub_ = self.create_publisher(ImageAnnotations, '/detections2D_vis', 10)

    def detections_callback(self, msg: Detection2DArray) -> None:
        outlines: list[PointsAnnotation] = []

        for detection in msg.detections:
            detection = cast(Detection2D, detection)
            outline = PointsAnnotation()
            outline.timestamp = msg.header.stamp
            outline.type = PointsAnnotation.LINE_LOOP
            outline.points = bbox_to_corner_points(detection.bbox)
            outline.outline_color = Color(r=0.0, g=1.0, b=0.0, a=1.0)
            outline.thickness = 5.0
            outlines.append(outline)

        annotations = ImageAnnotations()
        annotations.points = outlines

        self.markers_pub_.publish(annotations)


def main():
    rclpy.init()

    node = Detection2DVisualizerNode()

    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()
