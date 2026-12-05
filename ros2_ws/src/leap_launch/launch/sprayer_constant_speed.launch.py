"""Drive test: real detections drive the nozzles while the robot drives straight at a steady speed.

No localization yet: fake_odom assumes the sprayer moves forward at `speed` (m/s), and the
driver holds that speed. Start SPRAYER first with DETECT on (SPRAY: SIMULATED for a dry run).
Every detection goes to deduplicate_tracker, which follows each weed on the ground (odom);
tf_dispatcher opens the nozzle(s) whose strip passes over it. /detections3D_vis shows the
tracked weeds in Foxglove.

Why it tolerates speed errors: the tracker leans on the newest sightings, and the weed leaves
the camera view only ~0.1-0.15 m before the nozzles, so only that last bit uses the assumed
speed (Docker, assumed 0.1 m/s: driving 0.08 or 0.12 m/s opened ~2 cm early / late).
Run only one of these test launches at a time: two fake_odoms fight over the sprayer frame.
While parked, nothing fires: each new sighting moves the tracked weed forward with the
assumed motion, so it never reaches the nozzles.

The dispatcher turns the pump on as soon as this starts, and never off: stop this launch,
then send P0 and NX (or STOP ALL) to end a run.
"""
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def generate_launch_description():
    height = LaunchConfiguration('sprayer_base_height')
    speed = LaunchConfiguration('speed')
    tracker = LaunchConfiguration('tracker')
    return LaunchDescription([
        # 0.276 puts the nozzles at 11 in (0.28 m), measured 2026-12-01
        DeclareLaunchArgument('sprayer_base_height', default_value='0.276'),
        DeclareLaunchArgument('speed', default_value='0.1',
                              description='Driving speed the driver holds, m/s, forward'),
        # extrapolate keeps every sighting (~100 per weed); the dispatcher can't keep up with that
        DeclareLaunchArgument('tracker', default_value='deduplicate',
                              choices=['deduplicate', 'extrapolate']),
        Node(package='sprayer_control', executable='fake_odom', name='fake_odom', output='screen',
             parameters=[{'sprayer_base_height': height}],
             additional_env={'CONSTANT_VELO': [speed, ',+X']}),
        Node(package='sprayer_tracking', executable=[tracker, '_tracker'],
             name='tracker', output='screen'),
        Node(package='sprayer_control', executable='tf_dispatcher', name='tf_dispatcher',
             output='screen'),
        Node(package='sprayer_viz', executable='detections3D_visualizer',
             name='detections3D_visualizer', output='screen'),
    ])
