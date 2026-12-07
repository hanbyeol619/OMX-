# OMX 탁구공 집기와 투척

ROS 2 Jazzy에서 OMX-L/OMX-F 리더·팔로워로 시연을 기록하고, OMX-F가 ACT로 탁구공을 집은 뒤 ROS 2 관절 제어로 투척하는 프로젝트다. 초기 공 받기 구상에서 탁구공 집기와 투척으로 진행했다.

- [실물 투척 절차](docs/REAL_THROW.md)
- [장비 설정과 패치 적용](omx-github-handoff/README.md)
- [기존 빠른 시작 PDF](omx-github-handoff/OMX-Quick-Start.pdf)

## 진행 상황

| 단계 | 진행 내용 |
| --- | --- |
| OMX 및 카메라 | 안정적인 USB 시리얼 경로, DYNAMIXEL ID 기반 리더·팔로워 구분, 고정 및 그리퍼 카메라 자동 재연결 |
| ROS 2 및 Docker | Fast DDS, 도메인 3, UDPv4, NVIDIA Docker 런타임, 기본 매니저와 투척 패널 시작 분리 |
| 데이터와 ACT | ArUco 파일럿 영상 확인, 성공 시연 50개 기록, 최대 50,000스텝 학습 및 여러 체크포인트 비교. 현장 집기는 `030000` 체크포인트 기준 |
| 추론과 제어권 | 추론 전용 모드, 패널 체크포인트 선택, ACT 정지와 파지 유지, 직접 제어권 전환 |
| 직접 제어 | 교시 자세 저장, 관절 제한 및 작업면 높이 표시, 5차 궤적, 타이밍 조정, 개방 지연 측정, Dry Run 및 저속 실물 시험 활성화 |
| 확인 범위 | ACT 집기와 높은 실물 시작 자세를 사용자 환경에서 확인했다. 투척 전체 시퀀스는 오프라인 Dry Run을 통과했다. 실물 릴리스와 목표 지점 도달은 별도 현장 검증 대상이다. |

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

컨테이너에서 카메라 미리보기가 비면 Fast DDS와 ROS 도메인을 확인하고, `/camera1/image_raw/compressed`에서 실제 프레임이 수신되는지 확인한다. 허브 업로드를 사용하는 경우에만 Hugging Face 토큰을 등록한다.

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

현재 학습에 사용할 에피소드로 `--video`를 지정하고, 필요하면 `--seconds`로 기준 프레임을 고른다. ID 1 마커가 인식된 상태에서 **S**로 기준을 저장한다. 같은 설정으로 현재 영상과 기준 모서리의 RMS 오차를 비교한다. **V**는 겹쳐 보기 전환, **Q**는 종료다. ArUco는 카메라 배치를 복원하는 기준이며 모델 입력에 자동 좌표 보정을 적용하지 않는다.

## OMX 투척 직접 제어

ACT 모델은 탁구공을 잡는 데 사용한다. 공을 잡은 뒤에는 Physical AI Manager의 **OMX 투척 제어**에서 제어권을 가져온다. 이 전환은 ACT 타이머를 중지하고 장치에 그리퍼 열림 명령을 보내지 않는다. 직접 제어권이 있는 동안 서버는 새 ACT 실행을 거부한다. 리더 발행기가 꺼져 있어야 한다.

### 첫 검증과 매니저 패널

먼저 호스트 터미널에서 연결 없이 Dry Run을 확인한다.

```bash
source ~/open_manipulator/install/setup.bash
/usr/bin/python3 ~/omx_ball_catch/verify_throw_dry_run.py
```

이전 Physical AI ROS 서버를 먼저 종료한다. 로봇 Bringup이 이미 실행 중이라면 매니저만 시작한다.

```bash
~/physical_ai_tools/docker/start_omx_manager.sh --with-throw
```

기록·학습·추론용 기본 매니저는 옵션 없이 시작한다. 투척 패널을 켜는 첫 시작 시 Docker가 `control_msgs`가 포함된 서버 이미지를 빌드한다. 같은 PC에서 [OMX 투척 제어](http://localhost/omx-throw/)를 연다. 매니저 홈에도 패널 링크가 표시된다. **Dry Run**이 기본이고, 패널은 실물 포즈를 읽을 수 있다. Bringup을 새로 실행하면 로봇이 초기 자세로 실제 이동한다.

패널에서 OMX를 시작할 때는 별도 `start_omx.sh` 실행을 종료하고 위 매니저 명령만 시작한다. **리더 연동 OMX 실행**으로 자세를 교시하고, **추론 전용 OMX 실행**으로 전환한 뒤 ACT 모델을 시작한다. 모드가 바뀌면 기존 팔·카메라 프로세스를 종료하고 새 Bringup에서 초기 자세로 이동한다. 전환 전에 ACT나 기록을 정지하고 직접 제어권을 반환한다. 호스트 Bringup 로그는 `~/omx_ball_catch/log/panel-bringup.log`에서 확인한다.

1. 교시 전에 로봇을 멈추고 **현재 자세를 준비 자세로 저장**, **스윙 끝 자세로 저장**, **초기 자세로 저장**으로 각각 기록한다. 교시할 때만 기존 리더 조작을 사용하고, 저장한 뒤 리더 구동을 종료한다. 릴리스에 사용할 그리퍼 열림 목표를 확인한다. 닫힘값 교시는 수동 닫기 테스트를 조정할 때만 필요하다. 투척 시에는 ACT가 파지한 실제 그리퍼 각도를 릴리스 전까지 유지한다.
2. 팔로워와 학습에 사용한 카메라를 준비한다. 패널의 **ACT 집기 추론**에서 로컬 체크포인트, 작업 지시와 FPS를 설정하고 시작한다. 모델 목록에는 `lerobot/outputs/train` 아래의 ACT 체크포인트가 표시된다. 공을 잡으면 **ACT에서 제어권 가져오기**를 누른다. 투척 Dry Run 설정과 별개로 ACT 시작은 실물 팔을 움직인다.
3. **준비 자세 이동 → 팔 스윙 테스트 → 던지기 실행**을 Dry Run에서 확인한다. 투척 시퀀스는 READY → SWING → RELEASE → FOLLOW_THROUGH → RESET이다. 팔 스윙 테스트에서는 그리퍼 명령을 유지한다.
4. 동작 속도 배율, 스윙 내 릴리스 시점, 개방 지연 보정값, 작업면 높이와 여유 높이를 변경 후 저장한다. 재학습 없이 다음 계획에 적용된다. 교시값과 설정은 호스트의 `~/physical_ai_tools/docker/workspace/omx_throw_settings.json`에 저장된다.
5. 시작 전 기존 구동과의 제어권 겹침을 확인한다. **정지 요청**은 직접 제어 액션의 취소를 요청한다. 액션이 끝난 뒤 **ACT에 제어권 반환**을 누르면 다시 추론을 시작할 수 있다.

### 별도 승인 이후의 실물 시험

매니저를 실행한 터미널을 종료하고 `~/physical_ai_tools/docker/start_omx_manager.sh --hardware-test`로 다시 시작한다. 패널에서 **추론 전용 OMX 실행** → **ACT에서 제어권 가져오기** → **실물 테스트** 순으로 선택한다. **실물 테스트**를 켜는 버튼은 모드를 전환하며, 각 동작 버튼을 눌러야 팔이 움직인다. 이 옵션의 개별 테스트는 속도 배율을 25% 이하로 제한하고 실제 공 릴리스를 비활성화한다. 처음에는 공을 뺀 채 준비 자세와 스윙 경로를 확인한다. **그리퍼 개방 지연 측정**은 관절값에서 그리퍼가 움직이기 시작할 때까지의 지연을 추정한다. 실제로 공이 떨어지는 시간은 영상에서 별도로 확인한다.

실물 릴리스를 켜는 명령과 패널 순서는 [실물 투척 절차](docs/REAL_THROW.md)에 정리했다. 계획은 5차 보간으로 위치·속도·가속도 범위와 샘플링 기반 작업면·링크 여유를 검사한다. 컵 위치와 낙하지점은 현장에서 확인한다.

### 체크포인트와 동작 보정

`pretrained_model/` 안의 `config.json`과 가중치를 한 세트로 사용한다. 저장 간격이 10,000스텝이면 그 간격으로 생성된 체크포인트를 선택할 수 있다. 50,000스텝 체크포인트도 비교 대상이며, 현장 집기 성능을 기준으로 버전을 고른다.

Temporal Ensembling 및 Action Smoothing을 시험했다. 집기 성능이 떨어지면 원본 체크포인트로 돌아간다. 관절 웨이포인트 보간 설정은 ACT 명령이 실제 자세와 지나치게 멀어질 경우 실행을 중지할 수 있다. 원본 모델과 데이터셋은 로컬 보관한다.

### 주요 ROS 2 인터페이스

- `/joint_states`, `/robot_description`으로 현재 관절과 모델을 확인한다.
- 직접 제어는 `/arm_controller/follow_joint_trajectory`를 사용한다. 관절은 `joint1`~`joint5`와 `gripper_joint_1`이다.
- 리더와 ACT의 관절 명령은 `/leader/joint_trajectory`를 사용한다. 리더가 발행 중이면 직접 제어를 거부한다.
- 패널은 `/omx_throw/*` 서비스로 자세 저장, ACT 추론, 제어권 전환과 개별 동작을 요청한다.

변경한 소스의 작업 전 스냅샷과 ACT 설정은 `backups/`에 로컬 보관한다. 파일 권한 때문에 ACT 가중치 복사가 기록되지 않았다면, 호스트 관리자 권한으로 스냅샷 내 `WEIGHTS-NOT-COPIED.txt`에 적힌 가중치 파일을 해당 백업 폴더로 복사한다.
