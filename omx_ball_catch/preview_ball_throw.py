#!/usr/bin/env python3
"""Preview a 40 cm tabletop ping-pong throw from the live OMX-F joint state."""

import math
from pathlib import Path
import subprocess
import time
import xml.etree.ElementTree as ET

import numpy as np
import rclpy
from rclpy.qos import qos_profile_sensor_data
from scipy.optimize import lsq_linear
from scipy.spatial.transform import Rotation
from sensor_msgs.msg import JointState


ARM_JOINTS = tuple(f'joint{i}' for i in range(1, 6))
URDF = (
    Path.home() / 'open_manipulator/open_manipulator_description/urdf/omx_f/omx_f.urdf.xacro'
)


def read_chain():
    model = ET.fromstring(subprocess.check_output(['xacro', str(URDF)], text=True))
    parents = {joint.find('child').get('link'): joint for joint in model.findall('joint')}
    chain = []
    link = 'end_effector_link'
    while link != 'link0':
        joint = parents[link]
        origin = joint.find('origin')
        xyz = [float(x) for x in origin.get('xyz', '0 0 0').split()]
        rpy = [float(x) for x in origin.get('rpy', '0 0 0').split()]
        transform = np.eye(4)
        transform[:3, :3] = Rotation.from_euler('xyz', rpy).as_matrix()
        transform[:3, 3] = xyz
        chain.append((joint, transform))
        link = joint.find('parent').get('link')
    return list(reversed(chain))


def kinematics(chain, positions):
    transform = np.eye(4)
    axes = {}
    origins = {}
    limits = {}
    for joint, offset in chain:
        transform = transform @ offset
        name = joint.get('name')
        if name in ARM_JOINTS:
            axis = np.fromstring(joint.find('axis').get('xyz'), sep=' ')
            axis /= np.linalg.norm(axis)
            axes[name] = transform[:3, :3] @ axis
            origins[name] = transform[:3, 3].copy()
            limits[name] = float(joint.find('limit').get('velocity'))
            transform[:3, :3] = transform[:3, :3] @ Rotation.from_rotvec(
                axis * positions[name],
            ).as_matrix()
    point = transform[:3, 3]
    jacobian = np.column_stack([np.cross(axes[name], point - origins[name]) for name in ARM_JOINTS])
    return point, jacobian, np.array([limits[name] for name in ARM_JOINTS])


def read_live_state():
    rclpy.init(args=[])
    node = rclpy.create_node('omx_throw_preview')
    sample = None

    def on_state(message):
        nonlocal sample
        positions = dict(zip(message.name, message.position))
        if all(name in positions and math.isfinite(positions[name]) for name in ARM_JOINTS):
            sample = positions

    subscription = node.create_subscription(
        JointState, '/joint_states', on_state, qos_profile_sensor_data,
    )
    try:
        deadline = time.monotonic() + 5
        while rclpy.ok() and sample is None and time.monotonic() < deadline:
            rclpy.spin_once(node, timeout_sec=0.25)
        if sample is None:
            raise RuntimeError('No usable OMX-F /joint_states arrived within five seconds.')
        return sample
    finally:
        node.destroy_subscription(subscription)
        node.destroy_node()
        rclpy.try_shutdown()


def main():
    chain = read_chain()
    point, jacobian, limits = kinematics(chain, read_live_state())
    offset = np.array([0.40, 0.0, 0.0])
    gravity = np.array([0.0, 0.0, -9.81])
    flight_time = math.sqrt(2 * offset[0] / abs(gravity[2]))
    release_velocity = offset / flight_time - gravity * flight_time / 2
    solution = lsq_linear(jacobian, release_velocity, bounds=(-limits, limits))
    residual = np.linalg.norm(jacobian @ solution.x - release_velocity)
    print('TCP position (m):', point.round(4))
    print('Target in OMX base frame (m):', (point + offset).round(4))
    print('Required TCP release velocity (m/s):', release_velocity.round(3))
    print('Estimated arm velocity at release (rad/s):', solution.x.round(3))
    print(f'Release velocity residual: {residual:.3f} m/s')
    print('Read-only preview. Acceleration, braking and clearance require a separate trajectory.')


if __name__ == '__main__':
    try:
        main()
    except (OSError, RuntimeError, subprocess.SubprocessError) as error:
        raise SystemExit(str(error)) from error
