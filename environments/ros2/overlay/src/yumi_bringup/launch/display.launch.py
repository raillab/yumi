"""Display YuMi in RViz 2.

Bridges the ROS-1-era OrebroUniversity/yumi_description package into a ROS 2
workflow: loads its URDF (or xacro), publishes /robot_description via
robot_state_publisher, exposes joint sliders, and opens RViz 2.

Override the URDF location at launch time:
    ros2 launch yumi_bringup display.launch.py \
        description_package:=yumi_description \
        urdf_file:=urdf/yumi.urdf.xacro
"""
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import (
    Command,
    FindExecutable,
    LaunchConfiguration,
    PathJoinSubstitution,
)
from launch_ros.actions import Node
from launch_ros.substitutions import FindPackageShare


def generate_launch_description() -> LaunchDescription:
    description_package = LaunchConfiguration("description_package")
    urdf_file = LaunchConfiguration("urdf_file")
    use_gui = LaunchConfiguration("use_gui")
    rviz_config = LaunchConfiguration("rviz_config")

    urdf_path = PathJoinSubstitution(
        [FindPackageShare(description_package), urdf_file]
    )

    # xacro is a no-op on plain URDFs, so the same pipeline handles both.
    robot_description = {
        "robot_description": Command(
            [FindExecutable(name="xacro"), " ", urdf_path]
        )
    }

    nodes = [
        Node(
            package="robot_state_publisher",
            executable="robot_state_publisher",
            output="screen",
            parameters=[robot_description],
        ),
        Node(
            package="joint_state_publisher_gui",
            executable="joint_state_publisher_gui",
            output="screen",
            condition=__if_true(use_gui),
        ),
        Node(
            package="joint_state_publisher",
            executable="joint_state_publisher",
            output="screen",
            condition=__if_false(use_gui),
        ),
        Node(
            package="rviz2",
            executable="rviz2",
            output="screen",
            arguments=["-d", rviz_config],
            condition=__if_nonempty(rviz_config),
        ),
        Node(
            package="rviz2",
            executable="rviz2",
            output="screen",
            condition=__if_empty(rviz_config),
        ),
    ]

    return LaunchDescription(
        [
            DeclareLaunchArgument(
                "description_package",
                default_value="yumi_description",
                description="Package that contains the YuMi URDF/xacro.",
            ),
            DeclareLaunchArgument(
                "urdf_file",
                default_value="urdf/yumi.urdf",
                description=(
                    "Path inside the description package's share/ dir. "
                    "Try urdf/yumi.urdf.xacro if the .urdf file is missing."
                ),
            ),
            DeclareLaunchArgument(
                "use_gui",
                default_value="true",
                description="Run joint_state_publisher_gui (true) or the headless publisher (false).",
            ),
            DeclareLaunchArgument(
                "rviz_config",
                default_value="",
                description="Optional path to an .rviz config file.",
            ),
            *nodes,
        ]
    )


# Helpers below kept inline to avoid a tiny launch-only Python module.
from launch.conditions import IfCondition, UnlessCondition  # noqa: E402
from launch.substitutions import PythonExpression  # noqa: E402


def __if_true(cfg):
    return IfCondition(cfg)


def __if_false(cfg):
    return UnlessCondition(cfg)


def __if_nonempty(cfg):
    return IfCondition(PythonExpression(["'", cfg, "' != ''"]))


def __if_empty(cfg):
    return IfCondition(PythonExpression(["'", cfg, "' == ''"]))
