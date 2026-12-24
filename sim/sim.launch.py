"""Nav2 driving a pretend Double. ros2 launch sim.launch.py maps:=<dir from makemap.py>"""
import os, yaml
from ament_index_python.packages import get_package_share_directory as share
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription, OpaqueFunction
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node

HERE = os.path.dirname(os.path.abspath(__file__))

def merge(a, b):            # a block that names a plugin replaces the stock one outright
    for k, v in b.items():
        a[k] = merge(a[k], v) if isinstance(v, dict) and isinstance(a.get(k), dict) and 'plugin' not in v else v
    return a

def setup(ctx):
    maps = os.path.abspath(LaunchConfiguration('maps').perform(ctx))
    stock = yaml.safe_load(open(os.path.join(share('nav2_bringup'), 'params', 'nav2_params.yaml')))
    f = open(os.path.join(maps, 'params.yaml'), 'w')
    yaml.safe_dump(merge(stock, yaml.safe_load(open(os.path.join(HERE, 'double.yaml')))), f); f.close()
    tf = lambda name, z, a, b: Node(package='tf2_ros', executable='static_transform_publisher', name=name,
                                    arguments=['--z', str(z), '--frame-id', a, '--child-frame-id', b])
    server = lambda name, topic: Node(package='nav2_map_server', executable='map_server', name=name,
                                      parameters=[{'yaml_filename': f'{maps}/{"map" if topic == "map" else "keepout"}.yaml', 'topic_name': topic}])
    return [
        tf('tf_base', 0.0, 'base_footprint', 'base_link'), tf('tf_scan', 0.2, 'base_link', 'base_scan'),
        server('map_server', 'map'), server('keepout_server', 'keepout_mask'),
        Node(package='nav2_map_server', executable='costmap_filter_info_server', name='keepout_info_server',
             parameters=[{'type': 0, 'filter_info_topic': '/keepout_info', 'mask_topic': '/keepout_mask', 'base': 0.0, 'multiplier': 1.0}]),
        Node(package='nav2_lifecycle_manager', executable='lifecycle_manager', name='lifecycle_manager_maps',
             parameters=[{'autostart': True, 'node_names': ['map_server', 'keepout_server', 'keepout_info_server']}]),
        Node(package='nav2_loopback_sim', executable='loopback_simulator', name='loopback_simulator', output='screen', parameters=[f.name]),
        IncludeLaunchDescription(PythonLaunchDescriptionSource(os.path.join(share('nav2_bringup'), 'launch', 'navigation_launch.py')),
                                 launch_arguments={'params_file': f.name, 'use_sim_time': 'false'}.items())]

def generate_launch_description():
    return LaunchDescription([DeclareLaunchArgument('maps'), OpaqueFunction(function=setup)])
