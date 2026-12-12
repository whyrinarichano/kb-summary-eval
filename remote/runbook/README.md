# 원격 실행 안내 (runbook)

맥에서 하던 작업을 원격 장비(리눅스, 가능하면 GPU)에서 이어서 돌리기 위한 명령 모음이다.
원격의 Claude Code 에게 "remote/runbook/README.md 를 읽고 순서대로 실행해 줘"라고 하면 된다.

## 원칙 (원격 Claude 가 지킬 것)

- **코드를 고치지 않는다.** 명령을 실행하고 결과만 만든다. 오류가 나면 고치지 말고 오류 내용을 보고한다(코드 수정은 맥 쪽 세션에서 한다. 두 곳에서 동시에 고치면 충돌한다).
- **커밋·push 하지 않는다.** 결과물은 모두 git 밖(.gitignore)에 있다. 90_pack_results.sh 로 묶어서 돌려준다.
- KB PDF 와 원문은 저작권 자료다. 공유 폴더·공개 저장소·외부 서비스에 올리지 않는다. 작업이 끝나면 99_cleanup.sh 로 지운다.
- 각 단계는 이어하기가 된다(끝난 보고서·판정은 건너뜀). 중간에 끊기면 같은 명령을 다시 실행한다.

## 준비물

1. 코드: GitHub 저장소(비공개) `feat/m2_eval_v2` 브랜치
2. 데이터 묶음: 맥에서 `python remote/pack_remote_data.py <출력.zip>` 으로 만든 zip. 원격의 저장소 루트에 올려 둔다
3. Claude Code CLI 로그인 (`claude` 명령). 30~40번 단계(평가, 도표 해석)에만 필요

## 순서

| 단계 | 스크립트 | 내용 | 장비 | 걸리는 시간(추정) |
|---|---|---|---|---|
| 01 | `01_setup.sh` | 가상환경, 패키지 설치 | 아무거나 | 5분 |
| 02 | `02_unpack_data.sh <zip>` | 데이터 묶음 풀기, 개수 확인 | | 2분 |
| 10 | `10_dla_layout_allpages.sh` | 전 쪽 레이아웃 탐지 418건 약 7,500쪽 (표지·목차 포함) | GPU 권장 | GPU 10분 / CPU 1시간 |
| 11 | `11_dla_heron.sh` | (선택) 두 번째 DLA 모델 비교 | GPU 권장 | GPU 10분 |
| 20 | `20_split_variants.sh` | 정제 3종: 규칙 기반 / DLA 기반 / DLA+도표 메타데이터 | CPU | 5분 |
| 30 | `30_eval.sh` | 요약 평가 3종 (A 규칙, A′ DLA, B 도표 포함). Claude 호출 | 네트워크 | 30~60분 |
| 40 | `40_figures_claude.sh` | 표본 30건 도표 836개 Claude 해석 | 네트워크 | 40~60분 |
| 90 | `90_pack_results.sh` | 결과만 묶기 (PDF 제외) → `results_remote.zip` | | 1분 |
| 99 | `99_cleanup.sh` | 원격의 KB 자료 삭제 | | |

**맥이 뜨거워진 원인은 10번(CPU 로 YOLO 추론)이다.** 원격에서 10번만 돌려도 된다. 30·40번은 네트워크 호출이라 맥에서도 부하가 없고, 맥에서 이미 진행 중일 수 있다(캐시가 묶음에 들어 있으면 끝난 판정은 건너뛴다).

## 결과를 맥으로 가져오기

`results_remote.zip` 을 맥의 저장소 루트(`kb_summary_eval/`)에서 푼다: `unzip -o results_remote.zip`
