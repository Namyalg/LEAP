"""Bench test: real camera detections drive the dispatcher, with fake motion. Robot parked.

Start SPRAYER first with DETECT on (SPRAY: SIMULATED for a dry run).
fake_odom pretends the sprayer drives forward at 0.25 m/s. Because the robot does not really
move, snapshot_detections lets one camera frame of detections through every rearm_s seconds;
extrapolate_tracker pins each snapshot on the ground (odom) for 10 s, and tf_dispatcher opens
the nozzle(s) whose strip the fake sprayer carries over it. /detections3D_vis shows the pinned
boxes in Foxglove (display frame odom to see the sprayer move).

The dispatcher turns the pump on as soon as the fake motion starts, and never off: stop this launch, then send
P0 and NX (or STOP ALL) to end a run. Never use this launch while the robot drives.
"""
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def generate_launch_description():
    height = LaunchConfiguration('sprayer_base_height')
    rearm = LaunchConfiguration('rearm_s')
    return LaunchDescription([
        # 0.276 puts the nozzles at 11 in (0.28 m), measured 2026-12-01
        DeclareLaunchArgument('sprayer_base_height', default_value='0.276'),
        DeclareLaunchArgument('rearm_s', default_value='4.0',
                              description='Seconds between snapshots of the camera detections'),
        Node(package='sprayer_control', executable='fake_odom', name='fake_odom', output='screen',
             parameters=[{'sprayer_base_height': height}]),
        Node(package='sprayer_control', executable='snapshot_detections',
             name='snapshot_detections', output='screen', parameters=[{'rearm_s': rearm}]),
        Node(package='sprayer_tracking', executable='extrapolate_tracker',
             name='extrapolate_tracker', output='screen',
             remappings=[('detections3D_raw', 'detections3D_snapshot')]),
        Node(package='sprayer_control', executable='tf_dispatcher', name='tf_dispatcher',
             output='screen'),
        Node(package='sprayer_viz', executable='detections3D_visualizer',
             name='detections3D_visualizer', output='screen'),
    ])
