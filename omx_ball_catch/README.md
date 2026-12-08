# OMX 탁구공 집기·투척

OMX-L로 자세를 교시하고, OMX-F가 ACT로 탁구공을 집은 뒤 ROS 2 직접 제어로 던진다. ROS 2 Jazzy, Fast DDS, ROS 도메인 3, NVIDIA Docker 환경을 사용한다.

[UI 실행 PDF](docs/OMX-Control-UI-Guide.pdf) · [실물 투척 절차](docs/REAL_THROW.md) · [설치 및 패치 적용](omx-github-handoff/README.md)

## 실행 명령

기존 OMX·매니저 실행을 종료하고 아래에서 목적에 맞는 명령 하나를 실행한다. [OMX 투척 제어 패널](http://localhost/omx-throw/)

```bash
# 패널 + Dry Run
~/physical_ai_tools/docker/start_omx_manager.sh --with-throw

# 공 없이 저속 실물 동작 확인
~/physical_ai_tools/docker/start_omx_manager.sh --hardware-test

# 실물 투척
OMX_THROW_ENABLE_HARDWARE=1 OMX_THROW_ENABLE_RELEASE=1 OMX_RAISED_TEST_HOME=1 \
  ~/physical_ai_tools/docker/start_omx_manager.sh --with-throw
```

고정 카메라와 그리퍼 카메라는 ACT 입력이다. 추가 USB 카메라는 미리보기로 자동 선택한다. 추가 장치가 여러 대라면 환경변수 `OMX_CAMERA3_DEVICE=/dev/v4l/by-id/실제-장치-video-index0`로 지정한다.

## 패널 순서

1. **리더 연동 OMX 실행 → 저장 잠금 해제**. 준비·스윙 끝·초기 자세와 그리퍼 열림값을 저장한다. 작업면 높이와 최소 여유를 설정한다.
2. **추론 전용 OMX 실행 → 제어권 가져오기 → Dry Run**. 공 없는 상태에서 계획과 저속 실물 동작을 확인한다. 스윙 시뮬레이션은 저장한 자세로 팔·개방 시각·예상 공 궤적을 표시한다.
3. **ACT에 제어권 반환 → ACT 집기 추론**. 집기 확인 기준은 고정 카메라 640×480, 그리퍼 카메라 320×240, 작업 지시 `pingpong_v01`, 15 FPS다.
4. **수동**은 공을 잡은 뒤 **공 집기 완료 · 제어권 전환 후 던지기**를 누른다. **자동**은 빈 그리퍼·파지 기준을 한 번 등록하고 **자동 제어 시작 → ACT 추론 시작**으로 진행한다. 파지가 확인되면 ACT를 멈추고 팔이 안정된 뒤 한 번 투척한다. 파지 미확인 상태에서 그리퍼가 닫혀 있고 자세가 30초간 정체되면 그리퍼를 열고 같은 ACT 모델로 한 번 재집기한다.
5. **정지 요청**으로 직접 제어 대기나 궤적을 취소한다. ACT 추론을 멈추려면 **ACT 추론 정지**를 사용한다.

`030000_smooth` 시작 프로필은 그리퍼를 `0.676 rad`로 열고 첫 1초 동안 열린 상태를 유지한다. 이후 닫는 시점은 ACT가 결정한다. [체크포인트 설정 적용](omx-github-handoff/README.md#act-시작-프로필)

## 진단

- 로봇과 카메라 탐색만 하려면 `~/omx_ball_catch/start_omx.sh --detect-only`를 실행한다.
- 호스트 Bringup 로그는 `~/omx_ball_catch/log/panel-bringup.log`에 있다. 패널에서 관절 제한, 작업면 여유, 자동 파지 판정 결과를 확인할 수 있다.
- 오프라인 시험은 `source ~/open_manipulator/install/setup.bash` 후 `/usr/bin/python3 ~/omx_ball_catch/verify_throw_dry_run.py`로 실행한다.

모델 가중치, 녹화 데이터, 카메라 기준 영상과 현장 자세 설정은 로컬에 보관한다. 예상 궤적의 실제 착지 위치는 현장에서 확인한다.
