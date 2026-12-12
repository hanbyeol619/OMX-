# 장비 설정과 실행 자료

현재 절차는 [프로젝트 README](../README.md)와 [실물 투척 절차](../docs/REAL_THROW.md)에 있다. PDF는 초기 설정 기록이다.

- [빠른 시작 PDF](OMX-Quick-Start.pdf) — 한 터미널에서 OMX, 카메라, Physical AI Manager 실행.
- `omx-launch.patch` — OpenMANIPULATOR의 통합 Launch, 자동 dialout 접근 및 USB 시리얼 경로, 카메라 재연결, 높은 시작 자세.
- `physical-ai-fastdds.patch` — Physical AI Tools 서버의 Fast DDS / 도메인 3 / UDPv4 설정과 브라우저 시작 스크립트 및 두 카메라 녹화 설정과 투척 패널·서버.
- `omx-optimize.patch` — `physical-ai-fastdds.patch`를 이미 적용한 저장소에 덧붙이는 최적화 변경분. 투척 궤적 계산과 스윙 시뮬레이션을 배열 연산으로 바꾸고 판정 기준값에 이름을 붙였다. 동작과 메시지는 그대로다. `physical-ai-fastdds.patch`에는 이미 반영돼 있으므로 새로 설치할 때는 적용하지 않는다.
- `omx_read_joint1.py` — OMX 구동을 종료한 뒤 DYNAMIXEL 오류, 전압, 토크, 위치를 읽는 스크립트.

### 기존 설치에 최적화 변경분 적용

```bash
git -C ~/physical_ai_tools apply --check ~/omx_ball_catch/omx-github-handoff/omx-optimize.patch
git -C ~/physical_ai_tools apply ~/omx_ball_catch/omx-github-handoff/omx-optimize.patch
```

`--check`가 실패하면 로컬 파일이 패치 기준과 다르다는 뜻이므로 적용하지 않는다. 서버 컨테이너는 호스트의 `~/physical_ai_tools`를 마운트해 그 소스를 바로 실행하므로, 적용 후 이미지 재빌드 없이 기존 매니저를 종료하고 `start_omx_manager.sh`를 다시 실행하면 된다.

## 원본 저장소에 적용

OpenMANIPULATOR 소스 기준은 `1938884`, Physical AI Tools는 `83f8261`이다. 저장소를 각각 `~/open_manipulator`, `~/physical_ai_tools`에 둔다. 다른 장비에서 실행할 때는 두 팔의 `/dev/serial/by-id/` 경로를 확인하고 `follower_port:=`와 `leader_port:=`를 지정한다. 구동 계정은 `dialout` 그룹, Docker 실행 계정은 Docker 소켓에 접근할 수 있어야 한다.

```bash
git -C ~/open_manipulator apply ~/omx_ball_catch/omx-github-handoff/omx-launch.patch
git -C ~/physical_ai_tools apply ~/omx_ball_catch/omx-github-handoff/physical-ai-fastdds.patch
source /opt/ros/jazzy/setup.bash
cd ~/open_manipulator
rosdep install --from-paths . --ignore-src --rosdistro jazzy
colcon build --symlink-install --packages-up-to \
  open_manipulator_bringup om_joint_trajectory_command_broadcaster
```

호스트에 `ros-jazzy-usb-cam`과 압축 이미지 전송 플러그인이 필요하다. 호스트 셸에 `RMW_IMPLEMENTATION=rmw_fastrtps_cpp`와 `ROS_DOMAIN_ID=3`을 내보내도록 설정한다. Docker의 `nvidia` 런타임은 NVIDIA Container Toolkit으로 설치 및 등록한다.

## ACT 시작 프로필

`Pingpong_ArUco_ACT_v01_030000_smooth` 체크포인트가 준비된 경우 프로젝트의 시작 프로필을 복사한다. 기존 프로필이 있으면 먼저 별도 파일로 보관한다.

```bash
cp ~/omx_ball_catch/config/waypoint_interpolation.json \
  ~/physical_ai_tools/lerobot/outputs/train/Pingpong_ArUco_ACT_v01_030000_smooth/pretrained_model/
```

이 프로필은 학습 가중치를 그대로 사용하며, 시작 시 그리퍼 열림과 팔의 작은 반복 보정을 제어한다.
