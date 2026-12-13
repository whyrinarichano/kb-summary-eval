# 사람 검수 화면

## 1. 기술명

**review / review2**: 정제와 평가의 각 단계를 사람이 확인하는 로컬 웹 화면 두 개

## 2. 목적

- 규칙과 모델의 결과에 사람 검증 수치를 붙입니다.
- 검수 결과는 정제에 반영되고(경계, 도표 상자), 모델 판정의 일치도 계산에 쓰입니다.

## 3. 원리

- 표준 라이브러리 HTTP 서버와 정적 HTML만 사용합니다. 별도 프런트엔드 빌드가 없습니다.
- PDF 쪽 이미지를 서버가 그려 주고, 검수자는 화면에서 선택하거나 상자를 그립니다.
- 답은 건별로 JSON 파일에 바로 저장되어 중간에 멈춰도 이어서 할 수 있습니다.
- 블라인드 과제는 어느 방법의 결과인지 화면에 보내지 않습니다(`hidden` 필드는 서버에만 둠).

## 4. 상세 설명

**화면 1. 정제 검수 (`kbsum review`, 8765번 포트)**

| 주소 | 검수 내용 | 저장 |
|---|---|---|
| `/boundary` | 요약의 시작·끝 쪽과 쪽 안 경계 | `annotations/boundary.json` |
| `/figures` | 표·그래프·이미지 상자 그리기, 탐지 상자 수정 | `annotations/figures.json` |
| `/forms` | 요약 유무와 보고서 형태 | `annotations/forms.csv` |
| `/types` | 요약 유형(정기 시황, 정리형, 제언형) | `annotations/types.csv` |
| `/qc` | 정제 결과의 쪽별 유지·제거 줄 확인, 요약 정정 | `annotations/qc.csv` |
| `/labels` | 모델 판정 표본을 사람이 독립 판정 | `annotations/labels.json` |

**화면 2. 평가 검수 (`review2`, 8766번 포트)**

| 과제 | 건수 | 검수 내용 |
|---|---|---|
| 질문 중요도 평정 | 31 | 유형별 핵심 질문이 요약에 꼭 필요한가 |
| 핵심 사실 중요도 표본 | 60 | 모델이 뽑은 핵심 사실의 중요도가 맞는가 |
| 그래프 해석 | 53 | 모델이 읽은 메시지, 명시 수치, 근사 수치가 맞는가 |
| 깨진 글자 교정 | 18 | 자동 교정 결과가 원본과 같은가 |
| 정제 결과 블라인드 | 30 | 두 정제 방식 중 어느 쪽이 본문을 제대로 남겼는가 |

실행

```bash
kbsum review --config module1_dataset_build/configs/run_review.yaml                                   # http://127.0.0.1:8765
python -m kbsum.modules.m2_eval.review2.build --config module2_evaluation/configs/run_review2.yaml  # 과제 만들기
python -m kbsum.modules.m2_eval.review2.server --config module2_evaluation/configs/run_review2.yaml # http://127.0.0.1:8766
```

| 파일 | 역할 |
|---|---|
| `review/server.py`, `store.py`, `types.py`, `static/*.html` | 화면 1 |
| `m2_eval/review2/build.py` | 과제별 표본 추출과 항목 구성 |
| `m2_eval/review2/server.py`, `page.html` | 화면 2 (과제 종류와 무관한 공통 화면) |

## 5. 결과

| 검수 | 규모 | 결과 |
|---|---|---|
| 요약·본문 경계 | 418건 | 규칙 정확도 96.9% |
| 도표 상자 | 548쪽 | 영역 구분 F1 0.984 |
| 그래프 해석 | 53개 중 13개 진행 | 명시 수치와 근사 수치 13개 모두 맞음, 메시지 일부 틀림 2개 |
| 판정 검증, 질문 중요도, 핵심 사실 중요도, 블라인드, 깨진 글자 | | 진행 중 |

## 6. 추가 설명

- 검수 결과 파일에는 KB 원문 문장이 들어 있어 저장소에 넣지 않습니다.
- 서버는 로컬(127.0.0.1)에서만 엽니다.
