from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue


def generate_launch_description():
    defaults = {"trial": "", "instrument": "PSM1", "jitter_mm": "0.8", "frame_id": "trajectory_source",
                "recorded_archive": "", "recorded_trial": "dynamic_physical", "metres_per_unit": "0.0"}
    arguments = [DeclareLaunchArgument(name, default_value=value) for name, value in defaults.items()]
    parameters = {
        name: ParameterValue(LaunchConfiguration(name), value_type=float if name in ("jitter_mm", "metres_per_unit") else str)
        for name in defaults
    }
    return LaunchDescription([*arguments, Node(
        package="motion_lab", executable="replay", output="screen", parameters=[parameters]
    )])
