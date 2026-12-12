# OMX 컵 옮기기 (ACT)

OMX-F가 작업대 위의 컵을 집어 아루코 마커 위에 내려놓는다. OMX-L로 시연을 녹화하고, Physical AI Tools 웹 UI(Physical AI Manager)에서 ACT 정책을 학습했다.

리더·팔로워 설정과 실행 환경은 팀 저장소의 [omx-setup](../omx-setup/README.md)을 따른다.

## 작업 구성

- 로봇: OMX-L(리더), OMX-F(팔로워), Robot Type `omx_f`
- 카메라: camera1 고정 상단 카메라(`/camera1/image_raw`), camera2 그리퍼 카메라(`/camera2/image_raw`)
- 목표 위치: 팔로워에 가까운 아루코 마커. 투명 컵이라 놓은 뒤에도 컵 안으로 마커가 보이며, 컵 중심과 마커 중심이 맞으면 성공으로 본다.
- 컵 시작 위치: camera1 화면 안, 팔이 닿는 범위에서 5곳 안팎을 정해 그 주변에 골고루 배치했다.

## 시연 동작 순서

1. 홈 자세에서 대기
2. 그리퍼를 연 채로 컵 위로 이동
3. 내려가서 컵을 잡음
4. 컵을 들어 마커 위로 이동
5. 컵 중심을 마커 중심에 맞춰 내려놓고 그리퍼를 엶
6. 팔을 위로 빼서 홈 자세로 복귀

리셋 시간에 사람이 컵을 새 시작 위치로 옮기고 리더를 홈 자세로 되돌린다. 리셋 구간은 저장되지 않는다.

## 데이터 수집 (Record)

| 항목 | 값 |
|---|---|
| 데이터셋 | `byeol/omx_f_place_cup_on_marker2` |
| 에피소드 수 | 30 |
| FPS | 15 |
| Warmup / Episode / Reset Time | 5초 / 20초 / 10초 |
| Optimized Save | 사용 |
| Push to Hub | 사용 안 함 (로컬 저장) |

- 로컬 경로(컨테이너 내부): `/root/.cache/huggingface/lerobot/byeol/omx_f_place_cup_on_marker2`
- 30개 중 약 6개는 집기에 한 번 실패한 뒤 다시 잡아 성공한 회복 시연이다.

## 학습 (Training)

| 항목 | 값 |
|---|---|
| 정책 | ACT |
| 장치 | cuda |
| 출력 폴더 | `omx_place_cup_act_v1` |
| Steps | 15000 |
| Batch Size | 8 |
| Num Workers | 4 |
| Seed | 1000 |
| Save / Eval Frequency | 5000 |
| Log Frequency | 200 |

- 노트북 GPU 기준 학습 시간은 약 1시간 10분이었다.
- 12,561스텝에서 Training Loss는 0.1292였다.
- 5000, 10000, 15000스텝 체크포인트가 저장된다.

## 추론 (Inference)

- 학습이 끝난 뒤 15000스텝 체크포인트로 실행한다.
- 추론 FPS는 녹화와 같은 15로 맞춘다.
- 컵은 녹화 때 배치했던 범위 안에 둔다.

### 결과

| 체크포인트 | 시도 | 성공 | 비고 |
|---|---|---|---|
| 15000 | - | - | |

<!-- 시연 영상을 media/demo.gif로 올린 뒤 아래 줄의 주석을 푼다. -->
<!-- ![컵 옮기기 시연](media/demo.gif) -->

## 던지기 OMX 연동

컵 OMX가 컵을 옮기고 홈 자세로 돌아오면 던지기 OMX에 신호를 보낸다. 던지기 OMX는 자동 모드에서 공을 잡은 뒤 이 신호가 올 때까지 기다렸다가 던진다.

### 동작 방식

컵 OMX 쪽 [cup_done_trigger.py](cup_done_trigger.py)

1. 컵 OMX의 `/joint_states`를 읽는다.
2. 그리퍼 닫힘(컵 잡기) → 다시 열림(컵 놓기) → 팔이 홈 자세에서 2초 정지 순서가 모두 확인되면 완료로 본다. 시작할 때 홈 자세에 있는 것만으로는 신호를 보내지 않는다.
3. 던지기 OMX PC의 rosbridge(9090 포트)로 `/omx_throw/cup_done`을 호출한다.
4. 던지기 쪽이 아직 받을 준비가 안 됐으면(자동 제어 시작 전 등) 3초마다 다시 보낸다. 기본 최대 10분이며 `--retry-timeout 0`이면 무제한이다. 이미 투척 중이라 거절된 경우에는 다시 보내지 않는다.

던지기 OMX 쪽 (`omx-github-handoff/physical-ai-fastdds.patch`의 `throw_controller.py`)

| 상황 | 동작 |
|---|---|
| 공을 잡기 전에 컵 신호가 옴 | 신호를 기억해 두고, 공을 잡는 순간 바로 투척 |
| 공을 잡았는데 컵 신호가 아직 없음 | ACT를 멈추고 공을 쥔 채 신호를 시간 제한 없이 대기 |
| 대기 중 컵 신호가 옴 | 파지를 다시 확인한 뒤 투척 |
| 투척 중에 신호가 또 옴 | 거절 (두 번 던지지 않음) |
| 정지 요청 | 대기를 취소하고 그리퍼는 현재 위치 유지 |

- 신호 대기는 `OMX_THROW_WAIT_CUP=1`로 매니저를 시작하거나, 실행 중에 `/omx_throw/wait_cup_signal`(SetBool)로 켠다. 꺼져 있으면 기존 자동 모드와 똑같이 공을 잡자마자 던진다.
- 자동 제어를 새로 시작하면 이전에 받아 둔 컵 신호는 지운다.
- 투척 패널 상태 문구에 `컵 이동 완료 신호 대기` 등이 표시된다.

두 OMX가 같은 `/joint_states` 이름을 쓰므로 ROS 도메인을 합치지 않고, rosbridge 웹소켓으로 서비스만 호출한다. 컵 쪽 스크립트는 Python 표준 라이브러리와 `rclpy`만 쓴다.

### 실행 순서

던지기 OMX PC (패치를 다시 적용하고 서버 이미지를 다시 빌드한 뒤)

```bash
OMX_THROW_WAIT_CUP=1 OMX_THROW_ENABLE_HARDWARE=1 OMX_THROW_ENABLE_RELEASE=1 OMX_RAISED_TEST_HOME=1 \
  ~/physical_ai_tools/docker/start_omx_manager.sh --with-throw
```

투척 패널에서 **자동 제어 시작 → ACT 추론 시작**으로 공 집기를 시작한다.

컵 OMX PC (ROS 2가 잡힌 환경, 예: `physical_ai_server` 컨테이너 안)

```bash
# 1) 컵 OMX를 홈 자세, 그리퍼 열림 상태로 두고 기준값 저장
python3 cup_done_trigger.py --calibrate

# 2) 던지지 않고 감지만 확인
python3 cup_done_trigger.py --dry-run --verbose

# 3) 실제 연동 (던지기 OMX PC의 IP 지정)
python3 cup_done_trigger.py --throw-host 192.168.0.20
```

- 두 PC는 같은 네트워크에 있어야 하고, 컵 OMX PC에서 `nc -zv <던지기PC IP> 9090`이 성공해야 한다. nginx의 `/omx-rosbridge` 경로는 localhost만 허용하므로 9090 포트로 직접 접속한다.
- 기본은 한 번 보내고 끝난다. 계속 반복하려면 `--loop`를 붙인다. 한 번 던진 뒤에는 던지기 쪽에서 자동 제어를 다시 시작해야 다음 신호를 받는다.
- 수동 모드에서 컵 신호로 바로 던지려면 `--service /omx_throw/claim_and_throw`를 쓴다.
- 감지가 잘 안 되면 `--verbose`로 관절값을 보고 `--grip-delta`(그리퍼 변화 기준, 기본 0.15 rad), `--home-tol`(홈 허용 오차, 기본 0.12 rad), `--hold`(정지 시간, 기본 2초)를 조정한다.
- 기준값은 `cup_done_config.json`에 저장되며 PC마다 다르므로 저장소에 넣지 않는다.

## 진행하며 확인한 점

- 학습 도중 10000스텝 체크포인트로 추론을 돌리자 팔로워가 심하게 떨렸다. 학습과 추론이 GPU를 함께 쓰면서 동작 계산이 늦어진 것이 원인으로 보인다. 학습을 마친 뒤 추론해야 한다.
- 녹화를 마치면 자동으로 저장되므로, 이후 Finish를 누르면 `Not currently recording` 메시지가 뜬다. 데이터에는 영향이 없다.
- Hugging Face 토큰이 없으면 User ID를 불러올 수 없다. 업로드하지 않을 때는 Push to Hub를 끄고 User ID를 직접 입력한다.

## 모델·데이터셋

- 모델: [model](model/) 폴더 (`omx_place_cup_act_v1`, 15000스텝, Git LFS)
- 데이터셋: 용량 때문에 저장소에 넣지 않는다. Hugging Face 업로드 후 링크를 추가한다.
