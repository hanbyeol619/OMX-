# omx_place_cup_act_v1

OMX-F 팔로워가 컵을 집어 ArUco 마커 옆으로 옮겨 놓는 동작을 학습한 ACT 모델입니다.

| 항목 | 값 |
|---|---|
| 정책 | ACT (ResNet18 백본, chunk_size 100) |
| 데이터셋 | `byeol/omx_f_place_cup_on_marker2` |
| 학습 스텝 | 15,000 (batch 8, lr 1e-5) |
| 입력 | camera1 (640×480), camera2 (320×240), 관절 상태 6개 |
| 출력 | 관절 목표값 6개 |

## 모델 파일 받기
`model.safetensors`(207MB)는 GitHub 파일 크기 한도(100MB)를 넘어서 이 폴더 대신 **Release**에 올려 두었습니다.

- Release: [omx_place_cup_act_v1](https://github.com/hanbyeol619/OMX-/releases/tag/omx_place_cup_act_v1)
- SHA-256: `87dbecf8c6aad96b2638648ead4c2b47f2b66d5914a0c7b6ee3ec8a15b44a5a2`

```bash
gh release download omx_place_cup_act_v1 -R hanbyeol619/OMX- -p model.safetensors -D 컵이동/omx_place_cup_act_v1
```

## 추론에 쓰기
이 폴더의 `config.json`, `train_config.json`, `model.safetensors` 세 파일을 한 폴더에 두면 LeRobot `pretrained_model` 폴더가 됩니다. 예를 들면 `physical_ai_tools/lerobot/outputs/train/omx_place_cup_act_v1/checkpoints/015000/pretrained_model/`에 두고, Physical AI Manager 추론 화면에서 이 경로를 고르면 됩니다.
