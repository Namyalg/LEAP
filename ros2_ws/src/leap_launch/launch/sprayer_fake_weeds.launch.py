"""Bench test of the spray dispatcher with fake weeds and fake motion. Start SPRAYER first.

fake_odom pretends the sprayer drives forward at 0.25 m/s; fake_weeds puts weeds on the
ground ahead; tf_dispatcher opens the nozzle each weed passes under, through /spraycommand
(SPRAY: SIMULATED shows spheres, SPRAY: ARDUINO sprays water).

The dispatcher turns the pump on at the first weed and never off, and weeds keep coming:
stop this launch, then send P0 and NX (or STOP ALL) to end a run.
"""
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def generate_launch_description():
    height = LaunchConfiguration('sprayer_base_height')
    return LaunchDescription([
        # 0.276 puts the nozzles at 11 in (0.28 m), measured 2026-12-01
        DeclareLaunchArgument('sprayer_base_height', default_value='0.276'),
        Node(package='sprayer_control', executable='fake_odom', name='fake_odom', output='screen',
             parameters=[{'sprayer_base_height': height}]),
        Node(package='sprayer_control', executable='fake_weeds', name='fake_weeds', output='screen'),
        Node(package='sprayer_control', executable='tf_dispatcher', name='tf_dispatcher',
             output='screen'),
    ])
