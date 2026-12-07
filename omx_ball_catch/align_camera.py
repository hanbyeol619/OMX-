#!/usr/bin/env python3
"""Overlay a training frame on the fixed camera and compare ArUco reference corners."""

import argparse
import json
from pathlib import Path
import time

import cv2
import numpy as np
import rclpy
from rclpy.executors import ExternalShutdownException
from rclpy.qos import qos_profile_sensor_data
from sensor_msgs.msg import CompressedImage


PROJECT_DIR = Path(__file__).resolve().parent
DEFAULT_VIDEO = (
    Path.home() / 'physical_ai_tools/docker/huggingface/lerobot/jun/'
    'omx_f_pingpong_pickup_aruco_pilot_v03/videos/chunk-000/observation.images.camera1/episode_000000.mp4'
)


def read_reference(path, seconds):
    video = cv2.VideoCapture(str(path))
    try:
        video.set(cv2.CAP_PROP_POS_MSEC, seconds * 1000)
        ok, image = video.read()
        if not ok:
            raise ValueError(f'Cannot read reference video at {seconds:g}s: {path}')
        return image
    finally:
        video.release()


def marker_corners(image, marker_id):
    aruco = cv2.aruco
    dictionary = aruco.getPredefinedDictionary(aruco.DICT_5X5_50)
    if hasattr(aruco, 'ArucoDetector'):
        corners, ids, _ = aruco.ArucoDetector(dictionary).detectMarkers(image)
    else:
        corners, ids, _ = aruco.detectMarkers(image, dictionary)
    if ids is not None:
        for marker, detected_id in zip(corners, ids.ravel()):
            if detected_id == marker_id:
                return marker.reshape(4, 2)
    return None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--video', type=Path, default=DEFAULT_VIDEO)
    parser.add_argument('--seconds', type=float, default=0)
    parser.add_argument('--topic', default='/camera1/image_raw/compressed')
    parser.add_argument('--marker-id', type=int, default=1)
    parser.add_argument('--reference', type=Path, default=PROJECT_DIR / 'camera_reference.json')
    args = parser.parse_args()
    try:
        reference = read_reference(args.video, args.seconds)
        settings = {
            'video': str(args.video.resolve()),
            'seconds': args.seconds,
            'topic': args.topic,
            'marker_id': args.marker_id,
            'image_size': list(reference.shape[:2]),
        }
        stored = json.loads(args.reference.read_text()) if args.reference.is_file() else {}
        target = (
            np.asarray(stored['corners'], dtype=np.float32)
            if stored.get('settings') == settings else None
        )
    except (OSError, ValueError) as error:
        parser.exit(1, f'{error}\n')

    latest = None
    last_frame_at = 0.0

    def on_image(message):
        nonlocal latest, last_frame_at
        if message.data:
            image = cv2.imdecode(np.frombuffer(message.data, np.uint8), cv2.IMREAD_COLOR)
            if image is not None:
                latest = image
                last_frame_at = time.monotonic()

    rclpy.init()
    node = rclpy.create_node('omx_align_camera')
    subscription = node.create_subscription(
        CompressedImage, args.topic, on_image, qos_profile_sensor_data,
    )
    window = 'OMX camera alignment'
    print(f'Waiting for {args.topic}. S: save marker reference, V: toggle overlay, Q: quit.')
    overlay = True
    try:
        while rclpy.ok():
            rclpy.spin_once(node, timeout_sec=0.15)
            if latest is None:
                continue
            fresh_frame = time.monotonic() - last_frame_at < 1.5
            same_size = latest.shape == reference.shape
            current = marker_corners(latest, args.marker_id) if same_size and fresh_frame else None
            if not same_size:
                display = latest.copy()
                status = f'Use {reference.shape[1]}x{reference.shape[0]} capture resolution'
            else:
                display = cv2.addWeighted(latest, 0.55, reference, 0.45, 0) if overlay else latest.copy()
                if not fresh_frame:
                    status = 'Camera stream interrupted'
                elif current is None:
                    status = f'Marker {args.marker_id} not detected'
                elif target is None:
                    status = 'Align with the training image, then press S'
                else:
                    offset = current - target
                    rms = np.sqrt(np.mean(np.sum(offset ** 2, axis=1)))
                    status = f'Corner RMS: {rms:.1f} px'
                for corners, color in ((target, (0, 255, 255)), (current, (0, 255, 0))):
                    if corners is not None:
                        cv2.polylines(display, [np.rint(corners).astype(np.int32)], True, color, 2)
            cv2.rectangle(display, (0, 0), (display.shape[1], 30), (0, 0, 0), -1)
            cv2.putText(display, status, (8, 21), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (255, 255, 255), 1)
            cv2.imshow(window, display)
            key = cv2.waitKey(1) & 0xff
            if key in (ord('q'), 27) or cv2.getWindowProperty(window, cv2.WND_PROP_VISIBLE) < 1:
                break
            if key == ord('v'):
                overlay = not overlay
            if key == ord('s') and current is not None:
                args.reference.write_text(json.dumps({'settings': settings, 'corners': current.tolist()}, indent=2))
                target = current.copy()
                print(f'Saved camera reference to {args.reference}')
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    finally:
        cv2.destroyAllWindows()
        node.destroy_subscription(subscription)
        node.destroy_node()
        rclpy.try_shutdown()


if __name__ == '__main__':
    main()
