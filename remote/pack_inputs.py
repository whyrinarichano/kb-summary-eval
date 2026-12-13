"""추가 실험(12/14)에 필요한 입력 묶음을 만든다. 저장소에 없는 파일만 담는다 (검수 결과, 탐지 결과, 평가 질문 결과, 그룹 구성, 캐시).

  python remote/pack_inputs.py <출력.zip> [--root <저장소 루트>] [--with-pdf]

- 저장소가 예전 구성(examples/)이든 새 구성이든 읽고, 묶음 안의 경로는 새 구성으로 쓴다. 원격 저장소 루트에서 풀면 제자리에 들어간다.
- KB 본문에서 나온 글과 작성자 이름이 든 파일이 있다. 공개된 곳에 두지 말고, 작업이 끝나면 원격에서 지운다.
- PDF 는 기본으로 뺀다 (원격에 이미 있을 때). 없으면 --with-pdf.
"""
import argparse, zipfile
from pathlib import Path

ap = argparse.ArgumentParser()
ap.add_argument("out"); ap.add_argument("--root", default=str(Path(__file__).resolve().parent.parent)); ap.add_argument("--with-pdf", action="store_true")
a = ap.parse_args()
root = Path(a.root); old = (root / "examples").is_dir() and not (root / "data_kb_reports/kb_dataset/figures").exists()
D = (root / "examples") if old else (root / "data_kb_reports")
E = lambda sub: (root / "examples/kb_eval" / sub) if old else (root / ("module4_loop_engineering/results" if sub.split("/")[0] in M4 else "module2_evaluation/results") / sub)
M4 = ("salience_agent", "profile_agents", "profile_agents_large", "gepa_author")
items = [  # (원본, 묶음 안 경로)
    (D / "kb_dataset/all/dataset.json", "data_kb_reports/kb_dataset/all/dataset.json"),
    (D / "kb_dataset/all/profile.csv", "data_kb_reports/kb_dataset/all/profile.csv"),
    (D / "kb_dataset/annotations/boundary.json", "data_kb_reports/kb_dataset/annotations/boundary.json"),
    (D / "kb_dataset/annotations/figures.json", "data_kb_reports/kb_dataset/annotations/figures.json"),
    (D / "kb_dataset/figures", "data_kb_reports/kb_dataset/figures"),
    (D / "kb_dataset/fig", "data_kb_reports/kb_dataset/fig"),
    (E("salience"), "module2_evaluation/results/salience"),
    (E("type_analysis/subtypes.csv"), "module2_evaluation/results/type_analysis/subtypes.csv"),
    (E("skew_map"), "module2_evaluation/results/skew_map"),
    (E("layout"), "module2_evaluation/results/layout"),
    (E("fig"), "module2_evaluation/results/fig"),
    (E("reviewed/topic_official/per_report_topics_shared.json"), "module2_evaluation/results/reviewed/topic_official/per_report_topics_shared.json"),
    (E("profile_agents"), "module4_loop_engineering/results/profile_agents"),
    (E("salience_agent"), "module4_loop_engineering/results/salience_agent"),
    (E("gepa_author"), "module4_loop_engineering/results/gepa_author"),
]
if a.with_pdf:
    items.append((D / "kb_reports/pdf", "data_kb_reports/kb_reports/pdf"))
n = 0; miss = []
with zipfile.ZipFile(a.out, "w", zipfile.ZIP_DEFLATED, compresslevel=3) as z:
    for src, dst in items:
        if not src.exists():
            miss.append(str(src)); continue
        files = [src] if src.is_file() else [p for p in src.rglob("*") if p.is_file()]
        for p in files:
            rel = dst if src.is_file() else dst + "/" + str(p.relative_to(src))
            if p.name == ".DS_Store" or (p.suffix == ".png" and any(x.startswith("crops") for x in p.parts)):   # 잘라낸 도표 이미지는 다시 만들어진다
                continue
            z.write(p, rel); n += 1
print(f"{a.out}: 파일 {n}개, {Path(a.out).stat().st_size / 1e6:.0f}MB" + (f"\n없어서 뺀 것: {miss}" if miss else ""))
