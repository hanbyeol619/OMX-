"""Identify OpenRB-connected OMX arms and USB cameras before bringup."""

import argparse
import os
from pathlib import Path
import re
import shlex
import shutil
import subprocess
import sys


MOTOR_IDS = {'follower': set(range(11, 17)), 'leader': set(range(1, 7))}
CAMERA_MODELS = ('SNAP U2', 'Innomaker-U20CAM')
CAMERA_MODEL_ALIASES = {
    'Innomaker-U20CAM': ('UVC Camera (0c45:6367): Innomak',),
}
VIDEO_SYSFS = Path('/sys/class/video4linux')


def discover_arms(follower_only=False):
    from dynamixel_sdk import COMM_SUCCESS, PacketHandler, PortHandler

    ports = sorted(Path('/dev/serial/by-id').glob('usb-ROBOTIS_OpenRB-150*'))
    if not ports or len(ports) > 2 or (not follower_only and len(ports) != 2):
        if follower_only:
            raise RuntimeError(f'Expected one OMX-F and at most one OMX-L; found {len(ports)} ports.')
        raise RuntimeError(f'Expected two OpenRB-150 USB ports; found {len(ports)}.')

    if not all(os.access(port, os.R_OK | os.W_OK) for port in ports):
        if os.environ.get('OMX_DIALOUT_PROBE') == '1':
            raise RuntimeError('Cannot access both OpenRB-150 ports through dialout.')
        if not shutil.which('sg') or 'dialout' not in subprocess.check_output(
            ['id', '-nG', str(os.getuid())], text=True,
        ).split():
            raise RuntimeError('The current user must belong to the dialout group.')
        probe_args = [
            'env', 'OMX_DIALOUT_PROBE=1', sys.executable, __file__, '--probe-arms',
        ]
        if follower_only:
            probe_args.append('--follower-only')
        result = subprocess.run(
            ['sg', 'dialout', '-c', shlex.join(probe_args)], stdin=subprocess.DEVNULL,
            capture_output=True, text=True, timeout=20,
        )
        if result.returncode:
            raise RuntimeError(result.stderr.strip() or 'The dialout probe failed.')
        return result.stdout.splitlines()

    packet = PacketHandler(2.0)
    roles = {}
    for path in ports:
        if subprocess.run(
            ['fuser', '-s', str(path)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        ).returncode == 0:
            raise RuntimeError(f'{path} is already in use. Stop the existing OMX launch.')
        port = PortHandler(str(path))
        if not port.setBaudRate(1_000_000):
            raise RuntimeError(f'Cannot open {path} at 1 Mbps.')
        try:
            responding = set()
            for motor_id in sorted(set.union(*MOTOR_IDS.values())):
                _, result, _ = packet.ping(port, motor_id)
                if result == COMM_SUCCESS:
                    responding.add(motor_id)
        finally:
            port.closePort()

        role = next((name for name, ids in MOTOR_IDS.items() if responding == ids), None)
        if role is None:
            raise RuntimeError(f'Cannot identify {path}. Responding motor IDs: {sorted(responding)}')
        if role in roles:
            raise RuntimeError(f'Two arms were identified as {role}. Connect one OMX-F and one OMX-L.')
        roles[role] = str(path)

    if 'follower' not in roles:
        raise RuntimeError('No OMX-F responded with motor IDs 11–16.')
    return [roles['follower'], roles.get('leader', '')]


def discover_camera(model, override):
    if override:
        device = Path(override).resolve(strict=True)
        if not re.fullmatch(r'/dev/video\d+', str(device)) or not device.is_char_device():
            raise RuntimeError(f'Invalid V4L2 camera device: {override}')
        return device

    names = (model, *CAMERA_MODEL_ALIASES.get(model, ()))
    candidates = []
    for entry in sorted(VIDEO_SYSFS.glob('video*')):
        try:
            name = (entry / 'name').read_text().strip()
            index = (entry / 'index').read_text().strip()
        except FileNotFoundError:
            continue
        device = Path('/dev') / entry.name
        if index == '0' and any(alias.casefold() in name.casefold() for alias in names):
            if not device.is_char_device():
                continue
            candidates.append(device)
    if len(candidates) != 1:
        raise RuntimeError(
            f'Expected one capture device for {model}; found {len(candidates)}. '
            'Select the camera explicitly with --camera1-device or --camera2-device.'
        )
    return candidates[0]


def discover_optional_camera(primary_devices, override=None):
    if override == 'off':
        return None
    if override:
        resolved = discover_camera('', override)
        if resolved in primary_devices:
            raise RuntimeError('Camera 3 must be a separate capture device.')
        return Path(override)

    candidates = []
    for entry in sorted(VIDEO_SYSFS.glob('video*')):
        device = Path('/dev') / entry.name
        if device in primary_devices or not device.is_char_device():
            continue
        usb_device = (entry / 'device').resolve().parent
        if not any(re.fullmatch(r'usb\d+', part) for part in usb_device.parts):
            continue
        removable = usb_device / 'removable'
        try:
            if removable.is_file() and removable.read_text().strip() == 'fixed':
                continue
            if (entry / 'index').read_text().strip() == '0':
                candidates.append(device)
        except FileNotFoundError:
            continue

    if len(candidates) > 1:
        print(f'Multiple extra USB cameras found: {", ".join(map(str, candidates))}. '
              'Set OMX_CAMERA3_DEVICE to choose one.', file=sys.stderr)
    return candidates[0] if len(candidates) == 1 else None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--camera1-device')
    parser.add_argument('--camera2-device')
    parser.add_argument('--follower-only', action='store_true', help='Allow an unplugged OMX-L.')
    parser.add_argument('--probe-arms', action='store_true', help=argparse.SUPPRESS)
    args = parser.parse_args()

    try:
        arms = discover_arms(args.follower_only)
        if args.probe_arms:
            print(*arms, sep='\n')
            return 0
        cameras = [
            discover_camera(model, override)
            for model, override in zip(CAMERA_MODELS, (args.camera1_device, args.camera2_device))
        ]
        if cameras[0] == cameras[1]:
            raise RuntimeError('The fixed camera and gripper camera use the same device.')
        camera3 = discover_optional_camera(cameras, os.environ.get('OMX_CAMERA3_DEVICE'))
    except (RuntimeError, OSError, subprocess.SubprocessError) as error:
        print(f'OMX hardware detection failed: {error}', file=sys.stderr)
        return 1

    print(*arms, *cameras, camera3 or '-', sep='\n')
    return 0


if __name__ == '__main__':
    sys.exit(main())
