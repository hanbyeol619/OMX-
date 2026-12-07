# OMX 공 받기 프로젝트

OMX-L로 바구니 이동을 시연하고, OMX-F가 날아오는 가벼운 공을 받는 동작을 학습하는 ROS 2 Jazzy 프로젝트다. 기존 OpenMANIPULATOR 구동과 Physical AI Tools 녹화를 사용한다. 이 패키지는 카메라 단독 실행과 녹화 입력 확인을 제공한다.

## 실행

기존 OMX 구동과 카메라 노드를 종료한다. 두 OpenRB-150과 카메라를 연결하고 팔로워 전원을 켠다. 작업 반경을 비우고 OMX-L을 접힌 시작 자세에 둔 뒤 실행한다.

```bash
~/omx_ball_catch/start_omx.sh
```

시작 스크립트는 OpenRB-150에서 DYNAMIXEL Ping 응답만 읽어 OMX-F(ID 11~16)와 OMX-L(ID 1~6)을 구분한다. 고정 카메라(SNAP U2)와 그리퍼 카메라(Innomaker-U20CAM)는 모델 이름으로 찾아 그 시점의 캡처 장치 경로를 사용한다. 두 팔과 두 카메라를 확인한 뒤 OpenMANIPULATOR 구동 패키지와 프로젝트 패키지를 빌드하고, 두 카메라와 Physical AI Manager를 포함한 통합 Launch를 실행한다. Docker와 NVIDIA Container Toolkit, ROS 의존성은 사전에 설치해야 한다.

모터를 구동하기 전에 확인만 하려면 `~/omx_ball_catch/start_omx.sh --detect-only`를 사용한다. 카메라를 다른 모델로 교체했거나 같은 모델이 여러 대라면 `--camera1-device`와 `--camera2-device`에 확인한 `/dev/v4l/by-id/...` 또는 `/dev/videoN` 경로를 지정한다. 자동 판별이 모호하거나 포트가 사용 중이면 스크립트가 구동 전에 오류를 표시한다.

매니저에서 **OMX-F → Set Robot Type → Record**로 이동하고 미리보기로 영상을 확인한다. 로컬 녹화는 **Push to Hub**를 끄고 User ID를 직접 입력한다.

통합 실행은 카메라별로 프레임을 감시한다. 카메라가 분리되거나 스트림이 멈추면 해당 카메라 노드만 재시도한다. 같은 USB 카메라를 연결하면 고정 장치 링크를 다시 확인한다. 끊긴 구간이 있는 녹화는 영상 복구를 확인한 후 해당 에피소드를 다시 시작한다.

## ACT 추론 시작

기존 리더·팔로워 조작을 종료하고, 추론 전에 아래 명령을 실행한다. OMX-L은 분리해도 된다. 이전 조작 세션의 리더 발행기가 종료되어야 ACT와 리더의 관절 명령이 겹치지 않는다.

```bash
~/omx_ball_catch/start_omx.sh --inference --camera2-low-res
```

팔로워가 초기 자세에 도달하고 두 카메라 영상이 보이면 Physical AI Manager에서 **OMX-F → Inference**로 이동한다. `Pingpong_ArUco_ACT_v01`은 고정 `camera1` 640×480, 그리퍼 `camera2` 320×240, 15 FPS를 사용한다. 적용할 체크포인트의 `pretrained_model` 폴더를 선택한다.

추론에서도 두 카메라의 자동 재연결이 켜진다. 영상이 끊기면 추론을 중지하고, 영상 복구와 팔로워 자세를 확인한 뒤 다시 시작한다.

## 설치 및 진단

새 환경에 포트와 서버 설정을 설치하려면 [설정 자료](omx-github-handoff/README.md)를 참고한다. ROS 2 패키지는 이 디렉터리에서 빌드한다.

```bash
source ~/open_manipulator/install/setup.bash
cd ~/omx_ball_catch
colcon build --symlink-install --packages-select omx_ball_catch
source install/local_setup.bash
```

카메라와 로봇이 켜진 상태에서 `ros2 run omx_ball_catch check_recording`으로 두 카메라의 원본·압축 영상, 팔로워 관절 상태, 리더 궤적을 확인한다. 카메라만 따로 시험할 때는 기존 카메라를 종료하고 `ros2 launch omx_ball_catch camera.launch.py`를 실행한다.

수동 구동과 웹 카메라 미리보기는 확인됐다. 한 명령으로 시작하는 통합 흐름, 첫 공 받기 에피소드 저장과 학습은 실물 검증을 남겨두고 있다. [빠른 시작 PDF](omx-github-handoff/OMX-Quick-Start.pdf)

## 수동 Launch를 사용할 때의 포트 설정과 재빌드

1. OMX 구동을 종료하고 `ls -l /dev/serial/by-id/`를 실행한다. 팔로워 USB만 잠시 분리한 뒤 다시 실행한다. 사라진 경로가 OMX-F 팔로워이고, 남은 OpenRB-150 경로가 OMX-L 리더다. 확인 후 USB를 다시 연결한다.
2. 새 장비를 기본값으로 사용하려면 `~/open_manipulator/open_manipulator_bringup/launch/`에서 아래 Launch 인자의 `default_value`를 각각 확인한 전체 `/dev/serial/by-id/...` 경로로 바꾼다.

   | Launch 파일 | 바꿀 값 |
   | --- | --- |
   | `omx_ai.launch.py` | `follower_port`, `leader_port` |
   | `omx_f_follower_ai.launch.py` | `port_name`에 팔로워 경로 |
   | `omx_l_leader_ai.launch.py` | `port_name`에 리더 경로 |

3. 구동 패키지를 재빌드하고, 설치된 Launch에 새 경로가 반영됐는지 확인한다. 이 조회에서는 로봇이 움직이지 않는다.

   ```bash
   source /opt/ros/jazzy/setup.bash
   cd ~/open_manipulator
   colcon build --symlink-install --packages-select open_manipulator_bringup
   source install/setup.bash
   ros2 launch open_manipulator_bringup omx_ai.launch.py --show-args
   ```

4. 두 포트의 기본값이 맞으면 작업 반경을 비우고 `ros2 launch open_manipulator_bringup omx_ai.launch.py`로 구동한다.

새 장비를 한 번만 사용할 때는 파일 수정과 재빌드 없이 실행 시 포트를 넘길 수 있다. 아래 예시의 장치명을 확인한 시리얼 이름으로 바꾼다.

```bash
source ~/open_manipulator/install/setup.bash
ros2 launch open_manipulator_bringup omx_ai.launch.py \
  follower_port:=/dev/serial/by-id/OMX_F_DEVICE_NAME \
  leader_port:=/dev/serial/by-id/OMX_L_DEVICE_NAME
```

## 학습 영상 기준으로 고정 카메라 맞추기

OMX가 움직이지 않는 상태에서 고정 카메라 영상을 발행하고, 호스트의 데스크톱 터미널에서 실행한다.

```bash
source /opt/ros/jazzy/setup.bash
/usr/bin/python3 ~/omx_ball_catch/align_camera.py
```

기본 기준 영상은 `omx_f_pingpong_pickup_aruco_pilot_v03`의 고정 `camera1` 첫 프레임이다. 다른 학습 데이터는 `--video`, 기준 시간은 `--seconds`로 선택한다. 첫 에피소드에서 저장한 ID 1 기준을 사용해 카메라를 조정한다. 기준을 새로 정할 때만 ID 1 마커가 인식된 상태에서 **S**로 저장한다. 이후 같은 옵션으로 실행하면 노란색 기준 모서리와 초록색 현재 모서리 및 RMS 오차를 비교할 수 있다. **V**는 겹쳐 보기 전환, **Q**는 종료다. 기준 파일은 해당 장비에서만 쓴다.
