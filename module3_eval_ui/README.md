# module3: 평가 화면

평가 질문을 평가 플랫폼의 기준으로 등록하고, 요약 AI의 버전별로 실행하여 결과를 읽는 과정을 6단계로 보여 주는 화면입니다.

**이 화면은 시연용입니다.** Datumo Eval 문서의 화면 구성과 용어를 따라 만든 정적 웹 페이지이며 Datumo Eval 제품 자체가 아닙니다. 화면에 나오는 업체, 보고서, 점수는 설명을 위해 만든 값이고 실제 평가 결과가 아닙니다. 실제 평가 결과는 [모듈 2](../module2_evaluation/README.md)와 [모듈 4](../module4_loop_engineering/README.md)에 있습니다.

## 실행

```bash
open module3_eval_ui/app/index.html      # 설치 없이 브라우저에서 열림
```

| 파일 | 내용 |
|---|---|
| `app/index.html`, `app.js`, `style.css` | 화면 |
| `app/data.js` | 화면에 쓰는 설명용 데이터. 내용을 바꾸려면 이 파일만 고칩니다 |
| `images/` | 단계별 화면 |

## 단계별 화면

### 1. 요약 Agent 등록 (Application, Agent Connection)

평가할 요약 AI를 등록하고 버전 2개를 연결합니다.

![1단계](images/step01.png)

### 2. Benchmark Set 올리기 (Key Mapping)

평가에 쓸 보고서 묶음을 올리고 입력, 참조, 메타데이터 열을 지정합니다.

![2단계](images/step02.png)

### 3. Metric과 Release Gate, 평가 질문 세트

기본 지표 2개와 직접 만든 지표(유형별 평가 질문의 답변 가능성) 1개를 추가하고 합격 기준을 정합니다. 유형별 평가 질문을 이 화면에서 관리합니다.

![3단계](images/step03.png)

### 4. Run Evaluation

버전과 과제를 골라 실행합니다. 요약 AI에서 출력을 받아 온 뒤 지표별로 채점합니다.

![4단계](images/step04.png)

### 5. Eval History

행 단위의 점수와 사유를 읽습니다.

![5단계](images/step05.png)

### 6. Run Report

합격 여부, 유형별 실패율, 버전 비교, 실패 사유를 봅니다.

![6단계](images/step06.png)

## 사람 검수 화면

사람이 정제 결과와 판정을 검수하는 화면은 따로 있습니다. KB 원문이 화면에 나오므로 화면 그림은 싣지 않았습니다.

| 화면 | 명령 | 검수 대상 |
|---|---|---|
| 검수 화면 1 | `kbsum review --config module1_dataset_build/configs/run_review.yaml` | 요약·본문 경계, 도표 상자 |
| 검수 화면 2 | `python -m kbsum.modules.m2_eval.review2.server --config module2_evaluation/configs/run_review2.yaml` | 도표 해석, 판정 검증, 평가 질문 등 |

코드: `kbsum/modules/m1_dataset/review/`, `kbsum/modules/m2_eval/review2/`
