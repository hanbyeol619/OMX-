# OMX 프로젝트 안내 (Claude용)

OMX-F 로봇팔이 ACT 모델로 탁구공을 집고 ROS 2 직접 제어로 던지는 프로젝트다. ROS 2 Jazzy, Fast DDS, ROS 도메인 3, NVIDIA Docker를 쓴다. 전체 파일 지도는 [README.md](README.md), 실행 방법은 [docs/OMX-Run-Guide.pdf](docs/OMX-Run-Guide.pdf)에 있다.

## PC의 실제 실행 위치

이 저장소는 보관용이다. 실제로 실행되는 코드는 PC의 아래 세 곳에 있다.

- `~/physical_ai_tools`: ROBOTIS Physical AI Tools (기준 커밋 `83f8261`)에 `omx_ball_catch/omx-github-handoff/physical-ai-fastdds.patch`를 적용한 것. 투척 제어 핵심 `physical_ai_server/physical_ai_server/throw_controller.py`, 패널 `physical_ai_manager/omx-throw/`가 여기 있다. 서버 컨테이너가 이 폴더를 마운트해 소스를 바로 실행한다.
- `~/open_manipulator`: ROBOTIS OpenMANIPULATOR (기준 커밋 `1938884`)에 `omx-launch.patch`를 적용한 것.
- `~/omx_ball_catch`: 이 저장소의 `omx_ball_catch/` 폴더. 실행 스크립트가 이 경로를 그대로 쓰므로 내부 구조를 옮기지 않는다.

`patched-files/`는 패치를 적용한 결과를 읽기 쉽게 모은 사본이다. 직접 고치지 말고, 패치를 고친 뒤 `./patched-files/update.sh`로 다시 만든다.

## 실행 명령

```bash
# 실물 투척
OMX_THROW_ENABLE_HARDWARE=1 OMX_THROW_ENABLE_RELEASE=1 OMX_RAISED_TEST_HOME=1 ~/physical_ai_tools/docker/start_omx_manager.sh --with-throw
# 공 없이 저속 확인 (변경 후 먼저)
~/physical_ai_tools/docker/start_omx_manager.sh --hardware-test
```

## 현재 상태 (브랜치 `claude/optimize-throw-controller`)

- 투척 계획과 스윙 시뮬레이션을 numpy 배열 연산으로 바꿨다(36 ms → 1.9 ms, 39 ms → 2.9 ms). 동작과 메시지는 그대로다. 원본과 같은지 시뮬레이션 시험으로 확인했지만, **실제 ROS·로봇에서는 아직 돌려 보지 않았다.**
- 바뀐 PC 파일은 `~/physical_ai_tools/physical_ai_server/physical_ai_server/`의 `throw_controller.py`, `grasp_detection.py`, `inference/omx_waypoint_trajectory.py` 3개다.
- **PC에는 아직 적용되지 않았다.** 적용 여부 확인: `grep -c SETTLED_ARM_SPEED ~/physical_ai_tools/physical_ai_server/physical_ai_server/throw_controller.py` (0이면 미적용).

## 다음 할 일

1. `git -C ~/physical_ai_tools apply --check ~/omx_ball_catch/omx-github-handoff/omx-optimize.patch`로 확인한다. 실패하면 적용하지 말고 사용자에게 알린다.
2. 통과하면 `git -C ~/physical_ai_tools apply ~/omx_ball_catch/omx-github-handoff/omx-optimize.patch`.
3. 로봇 없이 확인: `source ~/open_manipulator/install/setup.bash` 후 `/usr/bin/python3 ~/omx_ball_catch/verify_throw_dry_run.py`.
4. 사용자가 현장에서 `--hardware-test`로 Dry Run, 시뮬레이션, 저속 동작을 확인한다.

## 지킬 것

- 팔을 움직이는 명령(`start_omx_manager.sh`, `start_omx.sh`, `ros2 launch`, ACT 추론 시작)은 직접 실행하지 말고 사용자에게 맡긴다. 작업 반경과 공 상태를 사람이 확인해야 한다.
- 안전 기준값(관절값 0.35 s, 카메라 0.5 s, 인계 대기 0.55 s, 팔 속도 0.12 rad/s, 그리퍼 여유 0.06 rad, 링크 간 2.5 cm)을 바꾸려면 먼저 사용자와 상의한다.
- 알려진 문제: 실물 궤적을 취소한 뒤 컨트롤러가 결과를 보내지 않으면 STOPPING에 머문다(`tick`에서 취소 후 감시가 꺼짐). 아직 고치지 않았다.
