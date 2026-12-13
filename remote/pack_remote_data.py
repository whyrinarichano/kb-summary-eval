"""원격 장비로 옮길 데이터 묶음을 만든다 (git 에 없는 것만: KB PDF, 정제 데이터, 검수 결과, 탐지 결과, 평가 캐시).

사용: .venv/bin/python remote/pack_remote_data.py <출력.zip>
- 코드는 GitHub 에서 받는다. 이 묶음은 저장소 루트(kb_summary_eval/)에서 풀면 data_kb_reports/ 와 module*/results/ 아래 제자리에 들어간다.
- KB PDF 와 원문이 들어 있다. 공유 드라이브·공개 저장소에 두지 말고, 작업이 끝나면 원격 장비에서 지운다.
- 도표를 잘라낸 이미지(crops*/ 의 png)는 뺀다. 다시 만들어진다. 해석·평가 캐시는 넣는다(재실행 비용 절약).
"""
import sys
import zipfile
from pathlib import Path

root = Path(__file__).resolve().parent.parent
out = Path(sys.argv[1])
ex = root / "data_kb_reports"
n = 0
with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED, compresslevel=3) as z:
    for top, base in (("kb_reports", ex / "kb_reports"), ("kb_dataset", ex / "kb_dataset"),
                      ("kb_eval", root / "module2_evaluation" / "results"), ("kb_eval", root / "module4_loop_engineering" / "results")):
        for p in base.rglob("*"):
            if not p.is_file() or p.name == ".DS_Store":
                continue
            rel = p.relative_to(root)
            if p.suffix == ".png" and any(part.startswith("crops") for part in rel.parts):
                continue
            if "reports" in rel.parts and top == "kb_dataset":       # 보고서별 개별 JSON(중복)
                continue
            z.write(p, rel)
            n += 1
print(f"{out}: 파일 {n}개, {out.stat().st_size / 1e6:.0f}MB")
