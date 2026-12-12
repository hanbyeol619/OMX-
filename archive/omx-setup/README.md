# OMX 리더·팔로워 설정

ROS 2 Jazzy 호스트에서 ROBOTIS OpenMANIPULATOR를 사용한다. 확인한 소스 기준은 OpenMANIPULATOR `1938884`, Physical AI Tools `83f8261`이다.

## 빌드와 실행

OpenMANIPULATOR 저장소 루트에서 `git apply /path/to/omx-launch.patch`로 패치를 적용한다. 패치에는 이 장비에서 확인한 USB 시리얼이 들어 있다. 다른 장비는 `/dev/serial/by-id/`에서 각 포트를 확인하고 Launch 인자로 지정한다. 실제 구동 계정에 시리얼 포트 읽기·쓰기 권한이 필요하다.

```bash
source /opt/ros/jazzy/setup.bash
rosdep install --from-paths . --ignore-src --rosdistro jazzy
colcon build --symlink-install --packages-up-to open_manipulator_bringup om_joint_trajectory_command_broadcaster
source install/setup.bash
export RMW_IMPLEMENTATION=rmw_fastrtps_cpp
ros2 launch open_manipulator_bringup omx_ai.launch.py
```

실제 구동 전에 팔의 작업 반경을 비우고 리더를 접힌 시작 자세에 둔다. 녹화 프로세스도 같은 ROS 도메인과 통신 설정을 써야 한다. 이전 ROS 2 데몬이 남아 있으면 호스트 터미널에서 `ros2 daemon stop`을 실행한다.

## 확인한 동작과 남은 작업

- 초기 자세, 팔 관절 상태, OMX-L에서 OMX-F로의 추종을 확인했다.
- 이전 장애에서 ID 11은 과부하 오류 `0x20`, ID 14–16은 입력 전압 오류 `0x01`이었다. 전원 재연결 후 오류가 해제됐고, 이후 단독 초기화에서는 전압 오류가 재현되지 않았다. 근본 원인은 확인되지 않았다.
- `omx_read_joint1.py`는 ROS 구동을 종료한 뒤 사용한다. `python3 omx_read_joint1.py 14 15 16`은 지정한 모터의 오류, 전압, 토크 및 위치 레지스터를 읽는다.
- Physical AI Tools 원본 저장소는 로컬에서 확인했다. 컨테이너, 카메라 토픽, 녹화 설정, 공 받기 데이터 수집 및 학습은 아직 검증하지 않았다.

## 최신 실행 방법

- `omx-launch.patch`에는 포트 설정과 함께 Physical AI 서버, camera1(/dev/video4), camera2(/dev/video2)를 시작하는 통합 Launch 변경이 포함된다.
- `physical-ai-fastdds.patch`는 Physical AI Tools 저장소 루트에서 적용한다. 호스트와 서버 컨테이너의 Fast DDS 및 ROS 도메인 3을 맞춘다.
- 호스트에 `ros-jazzy-usb-cam`이 필요하며, Physical AI Tools 컨테이너는 먼저 시작한다. 기존 수동 카메라·ROS 서버 프로세스는 통합 실행 전에 종료한다.
- 통합 Launch는 빌드와 인자 검증을 마쳤다. 두 카메라를 포함한 실제 통합 실행, 첫 시연 저장, 모델 학습은 검증 전이다.
- 세부 과정과 현황은 [OMX 진행 보고서](OMX-Progress-Report.pdf)에 정리했다.
