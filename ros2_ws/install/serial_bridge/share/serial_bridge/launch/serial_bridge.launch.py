from launch import LaunchDescription
from launch_ros.actions import Node

def generate_launch_description():
    return LaunchDescription([
        Node(
            package='serial_bridge',
            executable='serial_bridge_node',
            name='serial_bridge_node',
            output='screen',
            parameters=[{
                'port':        '/dev/ttyACM0',
                'baud':        115200,
                'max_speed':   0.5,
                'max_turn':    1.0,
                'watchdog_ms': 500,
            }]
        )
    ])
