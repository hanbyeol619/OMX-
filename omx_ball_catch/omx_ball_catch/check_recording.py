import time
from functools import partial

import rclpy
from rclpy.qos import qos_profile_sensor_data
from sensor_msgs.msg import CompressedImage, Image, JointState
from trajectory_msgs.msg import JointTrajectory


def main():
    required = {
        '/camera1/image_raw/compressed': CompressedImage,
        '/camera2/image_raw/compressed': CompressedImage,
        '/joint_states': JointState,
        '/leader/joint_trajectory': JointTrajectory,
    }
    raw_topics = {'/camera1/image_raw': Image, '/camera2/image_raw': Image}
    received = set()

    def record(topic, message):
        if isinstance(message, (Image, CompressedImage)) and not message.data:
            return
        received.add(topic)

    rclpy.init()
    node = rclpy.create_node('omx_ball_catch_check_recording')
    try:
        for topic, message_type in {**required, **raw_topics}.items():
            node.create_subscription(
                message_type, topic, partial(record, topic), qos_profile_sensor_data,
            )
        deadline = time.monotonic() + 8.0
        while rclpy.ok() and not received.issuperset(required):
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                break
            rclpy.spin_once(node, timeout_sec=remaining)

        for topic in (*required, *raw_topics):
            status = 'received' if topic in received else 'no message'
            print(f'{topic}: {status}')
        return 0 if received.issuperset(required) else 1
    finally:
        node.destroy_node()
        rclpy.try_shutdown()
