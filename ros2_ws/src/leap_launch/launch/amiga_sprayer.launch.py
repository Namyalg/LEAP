import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, EmitEvent, LogInfo, RegisterEventHandler
from launch.conditions import IfCondition
from launch.event_handlers import OnProcessExit
from launch.events import Shutdown
from launch.substitutions import Command, FindExecutable, LaunchConfiguration
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue

def generate_launch_description():
    # Start-up order: the D435 driver and camera_ready start first. Only when
    # camera_ready has seen good frames (exit code 0) does the rest of the sprayer
    # start; otherwise SPRAYER logs an error and shuts down.
    #
    # Feature flags, one per optional sprayer part (panel toggles on the SPRAYER card).
    # sprayer_health, the sprayer frames and the camera always run with SPRAYER.
    declare_camera_check = DeclareLaunchArgument(
        'camera_check', default_value='false', description='Start the camera_check debug node'
    )

    sprayer_health_node = Node(
        package='sprayer_health',
        executable='sprayer_health',
        name='sprayer_health',
        output='screen'
    )

    # Sprayer frames (boom, nozzles, camera mount) relative to sprayer_base, from
    # its URDF. Own node name and description topic, so it doesn't clash with
    # LEAP's robot_state_publisher (started by SENSORS) or its /robot_description.
    sprayer_urdf = os.path.join(
        get_package_share_directory('sprayer_description'), 'urdf', 'sprayer.urdf.xacro'
    )
    sprayer_state_publisher = Node(
        package='robot_state_publisher',
        executable='robot_state_publisher',
        name='sprayer_state_publisher',
        output='screen',
        parameters=[{
            'robot_description': ParameterValue(
                Command([FindExecutable(name='xacro'), ' ', sprayer_urdf]),
                value_type=str
            )
        }],
        remappings=[('robot_description', '/sprayer/robot_description')]
    )

    # RealSense D435 (Intel's driver), settings from LEAP_sprayer bringup's
    # realsense_config.yaml. publish_tf off: the sprayer URDF already publishes the
    # D435_* frames. Remapped to the topic names the sprayer pipeline reads.
    realsense_camera = Node(
        package='realsense2_camera',
        executable='realsense2_camera_node',
        namespace='camera',
        name='D435',
        output='screen',
        parameters=[{
            'camera_name': 'D435',  # frame names D435_*, matching the sprayer URDF
            'enable_sync': True,
            'align_depth.enable': True,
            'enable_color': True,
            'enable_depth': True,
            'rgb_camera.enable_auto_white_balance': False,
            'rgb_camera.white_balance': 3500.0,
            'publish_tf': False,
        }],
        remappings=[
            ('/camera/D435/color/image_raw', '/camera/color/image'),
            ('/camera/D435/aligned_depth_to_color/image_raw', '/camera/depth/image'),
            ('/camera/D435/aligned_depth_to_color/camera_info', '/camera/cam_info'),
        ]
    )

    # Exits 0 once the camera delivers frames, 1 if not within 15 s
    camera_ready_node = Node(
        package='sprayer_camera',
        executable='camera_ready',
        name='camera_ready',
        output='screen'
    )

    # Prints camera rates, centre depth and lens numbers every 2 s (debug only)
    camera_check_node = Node(
        package='sprayer_camera',
        executable='camera_check',
        name='camera_check',
        output='screen',
        condition=IfCondition(LaunchConfiguration('camera_check'))
    )

    # Everything that waits for the camera check
    after_camera = [
        sprayer_health_node,
        sprayer_state_publisher,
        camera_check_node,
    ]

    def on_camera_ready_exit(event, context):
        if event.returncode == 0:
            return after_camera
        return [
            LogInfo(msg='[ERROR] SPRAYER stopped: camera check failed (see camera_ready above)'),
            EmitEvent(event=Shutdown(reason='camera check failed')),
        ]

    ld = LaunchDescription()
    ld.add_action(declare_camera_check)
    ld.add_action(realsense_camera)
    ld.add_action(camera_ready_node)
    ld.add_action(RegisterEventHandler(OnProcessExit(
        target_action=camera_ready_node, on_exit=on_camera_ready_exit
    )))

    return ld
