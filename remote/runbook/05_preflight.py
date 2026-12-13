"""05 실행 전 점검: 12/14 추가 실험에 필요한 입력이 있는지 본다.  .venv/bin/python remote/runbook/05_preflight.py"""
import json, shutil, subprocess, sys
from pathlib import Path

R = Path(__file__).resolve().parents[2]
D, M2, M4 = R / "data_kb_reports", R / "module2_evaluation/results", R / "module4_loop_engineering/results"
need = {
    "공통": [D / "kb_dataset/all/dataset.json", D / "kb_dataset/all/profile.csv"],
    "50 Opus 도표 해석": [D / "kb_dataset/figures/regions_sample30.json", D / "kb_dataset/figures/layout_all_yolo.json", D / "kb_dataset/annotations/boundary.json",
                      D / "kb_dataset/annotations/figures.json", D / "kb_dataset/fig/dataset.json"],
    "60 확대 평가": [M2 / "type_analysis/subtypes.csv", M2 / "skew_map/per_report.json", M2 / "layout/results.jsonl", M2 / "reviewed/topic_official/per_report_topics_shared.json"],
    "70 GEPA": [M2 / "salience/questions.json", M4 / "profile_agents/sets.json"],
}
bad = 0
for k, fs in need.items():
    for f in fs:
        ok = f.exists()
        bad += not ok
        print(("있음 " if ok else "없음 ") + f"[{k}] {f.relative_to(R)}")
pdf = list((D / "kb_reports/pdf").rglob("*.pdf")) if (D / "kb_reports/pdf").exists() else []
print(f"PDF {len(pdf)}개 (418개여야 함)")
bad += len(pdf) < 400
print("claude 명령:", shutil.which("claude") or "없음")
bad += shutil.which("claude") is None
for m in ("gepa", "scipy", "sentence_transformers", "pymupdf"):
    try:
        __import__(m); print("모듈", m, "있음")
    except Exception as e:
        print("모듈", m, "없음:", type(e).__name__); bad += 1
if shutil.which("claude"):
    try:
        r = subprocess.run(["claude", "-p", "숫자 1만 답하세요", "--model", "opus"], capture_output=True, text=True, timeout=120)
        print("claude 호출:", "정상" if r.returncode == 0 else "실패 " + r.stderr[:200]); bad += r.returncode != 0
    except Exception as e:
        print("claude 호출 실패:", e); bad += 1
print("점검 결과:", "모두 준비됨" if not bad else f"부족 {bad}건. 위 목록의 '없음'을 채운 뒤 다시 실행")
sys.exit(1 if bad else 0)
