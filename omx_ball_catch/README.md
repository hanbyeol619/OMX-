# OMX 공 받기 프로젝트

OMX-L로 바구니 이동을 시연하고, OMX-F가 날아오는 가벼운 공을 받는 동작을 학습하는 ROS 2 Jazzy 프로젝트다. 기존 OpenMANIPULATOR 구동과 Physical AI Tools 녹화를 사용한다. 이 패키지는 카메라 단독 실행과 녹화 입력 확인을 제공한다.

## 실행

로봇을 구동하기 전에 작업 반경을 비우고 OMX-L을 접힌 시작 자세에 둔다. 이전에 수동으로 실행한 OMX, 카메라, Physical AI ROS 서버는 먼저 종료한다.

```bash
source ~/open_manipulator/install/setup.bash
ros2 launch open_manipulator_bringup omx_ai.launch.py
```

Launch는 리더·팔로워와 `camera1`을 시작하고, Physical AI Tools 컨테이너와 ROS 서버를 올린 뒤 기본 브라우저에서 매니저를 연다. 기본 카메라 장치는 `/dev/video2`다. 장치 번호가 바뀌면 `camera1_device:=`에 캡처 장치 경로를 지정한다. 로봇만 시작하려면 `start_recording_tools:=false`를 사용한다.

매니저에서 **OMX-F → Set Robot Type → Record**로 이동하고 미리보기로 영상을 확인한다. 로컬 녹화는 **Push to Hub**를 끄고 User ID를 직접 입력한다.

## 설치 및 진단

새 환경에 포트와 서버 설정을 설치하려면 [설정 자료](omx-github-handoff/README.md)를 참고한다. ROS 2 패키지는 이 디렉터리에서 빌드한다.

```bash
source ~/open_manipulator/install/setup.bash
cd ~/omx_ball_catch
colcon build --symlink-install --packages-select omx_ball_catch
source install/local_setup.bash
```

카메라와 로봇이 켜진 상태에서 `ros2 run omx_ball_catch check_recording`으로 원본·압축 영상, 팔로워 관절 상태, 리더 궤적을 확인한다. 카메라만 따로 시험할 때는 기존 카메라를 종료하고 `ros2 launch omx_ball_catch camera.launch.py`를 실행한다.

수동 구동과 웹 카메라 미리보기는 확인됐다. 한 명령으로 시작하는 통합 흐름, 첫 공 받기 에피소드 저장과 학습은 실물 검증을 남겨두고 있다. [빠른 시작 PDF](omx-github-handoff/OMX-Quick-Start.pdf)
