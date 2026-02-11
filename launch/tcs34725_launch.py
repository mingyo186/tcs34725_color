# Copyright 2025 The tcs34725_color Authors
#
# Use of this source code is governed by an MIT-style
# license that can be found in the LICENSE file or at
# https://opensource.org/licenses/MIT.
"""Launch file for tcs34725_color package."""

import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def generate_launch_description():
    """Generate launch description for TCS34725 RGB color sensor node."""
    pkg_dir = get_package_share_directory('tcs34725_color')
    default_params = os.path.join(pkg_dir, 'config', 'tcs34725_params.yaml')

    return LaunchDescription([
        DeclareLaunchArgument(
            'params_file',
            default_value=default_params,
            description='Full path to the parameter YAML file',
        ),

        Node(
            package='tcs34725_color',
            executable='tcs34725_node.py',
            name='tcs34725_color_node',
            output='screen',
            parameters=[LaunchConfiguration('params_file')],
            remappings=[
                ('tcs34725/color', 'tcs34725/color'),
                ('tcs34725/illuminance', 'tcs34725/illuminance'),
            ],
        ),
    ])
