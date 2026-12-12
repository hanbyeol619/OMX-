#!/usr/bin/env python3
"""컵 옮기기 OMX가 동작을 마치면 던지기 OMX에 투척 신호를 보낸다.

컵 OMX의 /joint_states를 보고 "컵 잡기 → 놓기 → 홈 자세 복귀"가 끝났는지 판단한다.
끝나면 던지기 OMX 쪽 rosbridge(기본 9090 포트)로 /omx_throw/cup_done을 호출한다.
던지기 OMX가 자동 모드라면 공을 잡은 채 이 신호를 기다렸다가 던진다 (OMX_THROW_WAIT_CUP=1).
던지기 쪽이 아직 받을 준비가 안 됐으면 --retry-timeout 동안 다시 보낸다.

  # 1) 홈 자세 기록: 컵 OMX를 홈 자세에 두고 그리퍼를 연 상태에서 실행
  python3 cup_done_trigger.py --calibrate

  # 2) 신호 확인만 (던지지 않음)
  python3 cup_done_trigger.py --throw-host 192.168.0.20 --dry-run

  # 3) 실제 연동
  python3 cup_done_trigger.py --throw-host 192.168.0.20
"""
import argparse
import base64
from collections import deque
import json
import os
from pathlib import Path
import socket
import struct
import sys
import time

ARM_JOINTS = ('joint1', 'joint2', 'joint3', 'joint4', 'joint5')
GRIPPER_JOINT = 'gripper_joint_1'
DEFAULT_CONFIG = Path(__file__).with_name('cup_done_config.json')


class CupDoneDetector:
    """관절값 흐름에서 컵 옮기기 한 번이 끝났는지 판단한다.

    WAIT_GRASP: 그리퍼가 열림값에서 grip_delta 이상 벗어나 grasp_hold초 유지되면 잡은 것으로 본다.
    WAIT_RELEASE: 그리퍼가 다시 열림값 근처로 돌아오면 놓은 것으로 본다.
    WAIT_HOME: 팔 관절이 모두 홈 자세에서 home_tol 이내로 hold초 동안 머물면 완료다.
    """

    def __init__(self, home, gripper_open, grip_delta=0.15, grasp_hold=0.3,
                 home_tol=0.12, hold=2.0):
        self.home = list(home)
        self.gripper_open = gripper_open
        self.grip_delta = grip_delta
        self.grasp_hold = grasp_hold
        self.home_tol = home_tol
        self.hold = hold
        self.reset()

    def reset(self):
        self.state = 'WAIT_GRASP'
        self.since = None

    def update(self, now, arm, gripper):
        """새 관절값을 넣고, 상태가 바뀌면 새 상태 이름을 돌려준다."""
        offset = abs(gripper - self.gripper_open)
        if self.state == 'WAIT_GRASP':
            if offset > self.grip_delta:
                self.since = now if self.since is None else self.since
                if now - self.since >= self.grasp_hold:
                    return self._go('WAIT_RELEASE')
            else:
                self.since = None
        elif self.state == 'WAIT_RELEASE':
            if offset < self.grip_delta * 0.6:
                return self._go('WAIT_HOME')
        elif self.state == 'WAIT_HOME':
            if offset > self.grip_delta:
                return self._go('WAIT_RELEASE')
            near = all(abs(a - h) <= self.home_tol for a, h in zip(arm, self.home))
            if near:
                self.since = now if self.since is None else self.since
                if now - self.since >= self.hold:
                    return self._go('DONE')
            else:
                self.since = None
        return None

    def _go(self, state):
        self.state = state
        self.since = None
        return state


class RosbridgeClient:
    """rosbridge 서비스 호출만 하는 최소 웹소켓 클라이언트 (표준 라이브러리만 사용)."""

    def __init__(self, host, port, path='/', timeout=10.0):
        self.host, self.port, self.path, self.timeout = host, port, path, timeout
        self.sock = None
        self.buffer = b''

    def __enter__(self):
        self.sock = socket.create_connection((self.host, self.port), timeout=self.timeout)
        self.sock.settimeout(self.timeout)
        key = base64.b64encode(os.urandom(16)).decode()
        self.sock.sendall((
            f'GET {self.path} HTTP/1.1\r\nHost: {self.host}:{self.port}\r\n'
            'Upgrade: websocket\r\nConnection: Upgrade\r\n'
            f'Sec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\n\r\n').encode())
        while b'\r\n\r\n' not in self.buffer:
            self.buffer += self._recv()
        head, self.buffer = self.buffer.split(b'\r\n\r\n', 1)
        status = head.split(b'\r\n', 1)[0].decode(errors='replace')
        if ' 101 ' not in f'{status} ':
            raise ConnectionError(f'rosbridge 웹소켓 연결 실패: {status}')
        return self

    def __exit__(self, *exc):
        try:
            self._send_frame(0x8, b'')
        except OSError:
            pass
        self.sock.close()

    def call_service(self, service, args=None):
        request_id = f'cup-done-{int(time.time() * 1000)}'
        self._send_frame(0x1, json.dumps({
            'op': 'call_service', 'id': request_id, 'service': service, 'args': args or {},
        }).encode())
        deadline = time.monotonic() + self.timeout
        while time.monotonic() < deadline:
            message = json.loads(self._read_message())
            if message.get('op') == 'service_response' and message.get('id') == request_id:
                return message
        raise TimeoutError(f'{service} 응답이 {self.timeout:.0f}초 안에 오지 않았습니다.')

    def _recv(self):
        chunk = self.sock.recv(4096)
        if not chunk:
            raise ConnectionError('rosbridge 연결이 끊겼습니다.')
        return chunk

    def _take(self, size):
        while len(self.buffer) < size:
            self.buffer += self._recv()
        data, self.buffer = self.buffer[:size], self.buffer[size:]
        return data

    def _send_frame(self, opcode, payload):
        header = bytes([0x80 | opcode])
        size = len(payload)
        if size < 126:
            header += bytes([0x80 | size])
        elif size < 65536:
            header += bytes([0x80 | 126]) + struct.pack('!H', size)
        else:
            header += bytes([0x80 | 127]) + struct.pack('!Q', size)
        mask = os.urandom(4)
        self.sock.sendall(header + mask + bytes(b ^ mask[i % 4] for i, b in enumerate(payload)))

    def _read_message(self):
        parts = []
        while True:
            first, second = self._take(2)
            opcode, size = first & 0x0F, second & 0x7F
            if size == 126:
                size = struct.unpack('!H', self._take(2))[0]
            elif size == 127:
                size = struct.unpack('!Q', self._take(8))[0]
            mask = self._take(4) if second & 0x80 else None
            payload = self._take(size)
            if mask:
                payload = bytes(b ^ mask[i % 4] for i, b in enumerate(payload))
            if opcode == 0x9:
                self._send_frame(0xA, payload)
            elif opcode == 0x8:
                raise ConnectionError('rosbridge가 연결을 닫았습니다.')
            elif opcode in (0x0, 0x1, 0x2):
                parts.append(payload)
                if first & 0x80:
                    return b''.join(parts).decode()


def read_joints(message):
    names = list(message.name)
    if not all(name in names for name in (*ARM_JOINTS, GRIPPER_JOINT)):
        return None
    pick = lambda name: message.position[names.index(name)]
    return [pick(name) for name in ARM_JOINTS], pick(GRIPPER_JOINT)


def parse_args():
    parser = argparse.ArgumentParser(description='컵 이동 완료 시 던지기 OMX에 신호를 보낸다.')
    parser.add_argument('--calibrate', action='store_true',
                        help='현재 자세를 홈 자세·그리퍼 열림값으로 저장하고 끝낸다')
    parser.add_argument('--config', type=Path, default=DEFAULT_CONFIG)
    parser.add_argument('--joint-topic', default='/joint_states')
    parser.add_argument('--throw-host', help='던지기 OMX PC의 IP 주소')
    parser.add_argument('--throw-port', type=int, default=9090)
    parser.add_argument('--throw-path', default='/')
    parser.add_argument('--service', default='/omx_throw/cup_done',
                        help='수동 모드에서 바로 던지려면 /omx_throw/claim_and_throw')
    parser.add_argument('--retry-timeout', type=float, default=600.0,
                        help='던지기 쪽이 준비될 때까지 다시 보낼 최대 시간(초). 0이면 무제한')
    parser.add_argument('--retry-interval', type=float, default=3.0)
    parser.add_argument('--dry-run', action='store_true', help='신호를 보내지 않고 출력만 한다')
    parser.add_argument('--loop', action='store_true', help='한 번 보낸 뒤 다음 컵 옮기기를 다시 기다린다')
    parser.add_argument('--grip-delta', type=float, default=0.15)
    parser.add_argument('--home-tol', type=float, default=0.12)
    parser.add_argument('--hold', type=float, default=2.0)
    parser.add_argument('--verbose', action='store_true', help='관절값을 1초마다 출력한다')
    return parser.parse_args()


def main():
    args = parse_args()
    if not args.calibrate and not args.dry_run and not args.throw_host:
        sys.exit('--throw-host로 던지기 OMX PC의 IP를 지정하거나 --dry-run으로 실행하세요.')

    import rclpy
    from rclpy.qos import qos_profile_sensor_data
    from sensor_msgs.msg import JointState

    rclpy.init()
    node = rclpy.create_node('omx_cup_done_trigger')
    samples = deque()
    node.create_subscription(
        JointState, args.joint_topic,
        lambda msg: samples.append((time.monotonic(), read_joints(msg))),
        qos_profile_sensor_data)

    try:
        if args.calibrate:
            calibrate(node, rclpy, samples, args)
        else:
            watch(node, rclpy, samples, args)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.try_shutdown()


def calibrate(node, rclpy, samples, args):
    print(f'{args.joint_topic}에서 1초 동안 관절값을 읽습니다. 팔을 움직이지 마세요.')
    readings, start = [], time.monotonic()
    while time.monotonic() - start < 15 and (not readings or time.monotonic() - readings[0][0] < 1.0):
        rclpy.spin_once(node, timeout_sec=0.1)
        while samples:
            stamp, joints = samples.popleft()
            if joints:
                readings.append((stamp, joints))
    if not readings:
        sys.exit(f'{args.joint_topic}에서 관절값을 받지 못했습니다. 컵 OMX가 실행 중인지 확인하세요.')
    count = len(readings)
    home = [sum(r[1][0][i] for r in readings) / count for i in range(len(ARM_JOINTS))]
    gripper_open = sum(r[1][1] for r in readings) / count
    args.config.write_text(json.dumps({'home': home, 'gripper_open': gripper_open}, indent=2))
    print(f'저장했습니다: {args.config}')
    print('  홈 자세 [rad]:', ', '.join(f'{v:+.3f}' for v in home))
    print(f'  그리퍼 열림값: {gripper_open:+.3f} rad')


def watch(node, rclpy, samples, args):
    if not args.config.is_file():
        sys.exit(f'{args.config}이 없습니다. 먼저 --calibrate로 홈 자세를 저장하세요.')
    config = json.loads(args.config.read_text())
    detector = CupDoneDetector(config['home'], config['gripper_open'], grip_delta=args.grip_delta,
                               home_tol=args.home_tol, hold=args.hold)
    labels = {'WAIT_RELEASE': '컵을 잡았습니다. 놓기를 기다립니다.',
              'WAIT_HOME': '컵을 놓았습니다. 홈 자세 복귀를 기다립니다.',
              'DONE': '컵 이동 완료!'}
    print('컵 잡기를 기다립니다. 컵 OMX 추론(Inference)을 시작하세요. 종료: Ctrl+C')
    last_print = 0.0
    while rclpy.ok():
        rclpy.spin_once(node, timeout_sec=0.1)
        while samples:
            stamp, joints = samples.popleft()
            if not joints:
                continue
            arm, gripper = joints
            if args.verbose and stamp - last_print >= 1.0:
                last_print = stamp
                print(f'  [{detector.state}] 팔', ' '.join(f'{v:+.2f}' for v in arm),
                      f'| 그리퍼 {gripper:+.3f}')
            changed = detector.update(stamp, arm, gripper)
            if changed:
                print(labels[changed])
            if changed == 'DONE':
                send_signal(args)
                if not args.loop:
                    return
                detector.reset()
                samples.clear()
                print('다음 컵 잡기를 기다립니다.')


# 던지기 쪽이 아직 받을 준비가 안 된 경우. 이 거절은 기다렸다가 다시 보낸다.
NOT_READY = ('자동 제어가 시작되지 않았습니다', '컵 신호 대기가 꺼져 있습니다',
             '공을 잡았을 때 실행하세요')


def send_signal(args):
    if args.dry_run:
        print(f'[dry-run] {args.service} 호출을 건너뜁니다.')
        return True
    target = f'{args.throw_host}:{args.throw_port}{args.throw_path}'
    print(f'던지기 신호 전송: {target} {args.service}')
    deadline = None if args.retry_timeout <= 0 else time.monotonic() + args.retry_timeout
    last_reason = None
    while True:
        try:
            with RosbridgeClient(args.throw_host, args.throw_port, args.throw_path) as client:
                response = client.call_service(args.service)
            values = response.get('values') or {}
            message = values.get('message') or ''
            if response.get('result') and values.get('success', True):
                print('던지기 OMX 응답:', message or '성공')
                return True
            if not any(text in message for text in NOT_READY):
                print('던지기 OMX가 거절했습니다 (다시 보내지 않음):', message or response)
                return False
            reason = f'던지기 쪽 준비 안 됨: {message}'
        except (OSError, ConnectionError, TimeoutError, ValueError) as error:
            reason = f'연결 실패: {error}'
        if deadline is not None and time.monotonic() >= deadline:
            print(f'{args.retry_timeout:.0f}초 동안 신호를 전달하지 못했습니다. 마지막 이유: {reason}')
            return False
        if reason != last_reason:
            limit = '무제한' if deadline is None else f'최대 {deadline - time.monotonic():.0f}초 더'
            print(f'{reason} · {args.retry_interval:g}초마다 다시 보냅니다 ({limit}). 중단: Ctrl+C')
            last_reason = reason
        time.sleep(args.retry_interval)


if __name__ == '__main__':
    main()
