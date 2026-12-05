from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration, PathJoinSubstitution
from launch_ros.substitutions import FindPackageShare


def generate_launch_description():
    return LaunchDescription([
        DeclareLaunchArgument(
            'video_device',
            default_value='/dev/video2',
            description='V4L2 capture device or a stable /dev/v4l/by-id path.',
        ),
        IncludeLaunchDescription(
            PythonLaunchDescriptionSource(PathJoinSubstitution([
                FindPackageShare('open_manipulator_bringup'),
                'launch',
                'camera_usb_cam.launch.py',
            ])),
            launch_arguments={
                'name': 'camera1',
                'video_device': LaunchConfiguration('video_device'),
            }.items(),
        ),
    ])
