import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, EmitEvent, LogInfo, RegisterEventHandler
from launch.event_handlers import OnProcessExit
from launch.events import Shutdown
from launch.conditions import IfCondition, LaunchConfigurationEquals
from launch.substitutions import Command, FindExecutable, LaunchConfiguration
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue

def generate_launch_description():
    # Start-up order: the D435 driver and camera_ready start first. Only when
    # camera_ready has seen good frames (exit code 0) does the rest of the sprayer
    # start; otherwise SPRAYER logs an error and shuts down.
    #
    # Optional sprayer parts get a launch arg + a panel toggle on the SPRAYER card.
    # sprayer_health, the sprayer frames and the camera always run with SPRAYER.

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

    # Nozzle and pump controller. Both serve the 'spraycommand' service (Arduino
    # commands P1/P0, NSC<n><rate>, NX); the panel's SPRAY switch picks one.
    #  mock (SPRAY: SIMULATED): checks each command and shows spraying nozzles as spheres on
    #           serial_nozzle_markers (spot_nozzleN frames). No hardware.
    #  arduino (SPRAY: ARDUINO): sends the commands to the Arduino over USB. Only opens a port with
    #           a known Arduino USB vendor ID (/dev/ttyACM0 on the Jetson is the GPS).
    #           On a clean stop it sends NX + P0.
    nozzle_controller_arg = DeclareLaunchArgument(
        'nozzle_controller', default_value='mock', choices=['mock', 'arduino'],
        description='mock (no hardware) or arduino'
    )
    arduino_port_arg = DeclareLaunchArgument(
        'arduino_port', default_value='',
        description='Arduino serial port, e.g. /dev/serial/by-id/...; empty = the one Arduino plugged in'
    )
    mock_nozzle_controller = Node(
        package='sprayer_control',
        executable='debug_serial_controller',
        name='debug_serial_controller',
        output='screen',
        condition=LaunchConfigurationEquals('nozzle_controller', 'mock')
    )
    arduino_nozzle_controller = Node(
        package='sprayer_control',
        executable='serial_controller',
        name='serial_controller',
        output='screen',
        parameters=[{'port': LaunchConfiguration('arduino_port')}],
        condition=LaunchConfigurationEquals('nozzle_controller', 'arduino')
    )

    # Weed detection (panel toggle DETECT, off by default). Not connected to the nozzles yet:
    #  owl_segmenter: green pixels in /camera/color/image -> /detections2D (image boxes)
    #  basic_projection: + depth -> /detections3D_raw (3D boxes, D435_color_optical_frame)
    #  visualizers: Foxglove can't draw vision_msgs, so these redraw them as
    #  /detections2D_vis (image overlay) and /detections3D_raw_vis (3D boxes)
    detect_arg = DeclareLaunchArgument(
        'detect', default_value='false', choices=['true', 'false'],
        description='Run the green-weed detector and projection (no spraying)'
    )
    detect_on = IfCondition(LaunchConfiguration('detect'))
    detect_nodes = [
        Node(package='sprayer_detect', executable='owl_segmenter', name='owl_segmenter',
             output='screen', condition=detect_on),
        Node(package='sprayer_projection', executable='basic_projection',
             name='basic_projection', output='screen', condition=detect_on),
        Node(package='sprayer_viz', executable='detections2D_visualizer',
             name='detections2D_visualizer', output='screen', condition=detect_on),
        Node(package='sprayer_viz', executable='detections3D_visualizer',
             name='detections3D_raw_visualizer', output='screen', condition=detect_on,
             remappings=[('/detections3D', '/detections3D_raw'),
                         ('/detections3D_vis', '/detections3D_raw_vis')]),
    ]

    # serial_controller exits with code 1 when it finds no Arduino: stop SPRAYER
    def on_arduino_exit(event, context):
        if event.returncode == 1:
            return [
                LogInfo(msg='[ERROR] SPRAYER stopped: no Arduino (see serial_controller above)'),
                EmitEvent(event=Shutdown(reason='no Arduino')),
            ]
        return []

    # Say in the panel log which mode SPRAYER is in
    mode_simulated = LogInfo(
        msg='SPRAY: SIMULATED - no hardware; nozzle commands only show as spheres in Foxglove',
        condition=LaunchConfigurationEquals('nozzle_controller', 'mock')
    )
    mode_arduino = LogInfo(
        msg='SPRAY: ARDUINO - nozzle commands go to the real valves and pump',
        condition=LaunchConfigurationEquals('nozzle_controller', 'arduino')
    )

    # Everything that waits for the camera check
    after_camera = [
        mode_simulated,
        mode_arduino,
        sprayer_health_node,
        sprayer_state_publisher,
        mock_nozzle_controller,
        arduino_nozzle_controller,
        RegisterEventHandler(OnProcessExit(
            target_action=arduino_nozzle_controller, on_exit=on_arduino_exit
        )),
        *detect_nodes,
    ]

    def on_camera_ready_exit(event, context):
        if event.returncode == 0:
            return after_camera
        return [
            LogInfo(msg='[ERROR] SPRAYER stopped: camera check failed (see camera_ready above)'),
            EmitEvent(event=Shutdown(reason='camera check failed')),
        ]

    ld = LaunchDescription()
    ld.add_action(nozzle_controller_arg)
    ld.add_action(arduino_port_arg)
    ld.add_action(detect_arg)
    ld.add_action(realsense_camera)
    ld.add_action(camera_ready_node)
    ld.add_action(RegisterEventHandler(OnProcessExit(
        target_action=camera_ready_node, on_exit=on_camera_ready_exit
    )))

    return ld
