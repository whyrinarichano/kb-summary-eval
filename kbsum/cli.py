"""`kbsum` 진입점.

  kbsum crawl   --config module1_dataset_build/configs/run_crawl.yaml    (모듈1)
  kbsum split   --config module1_dataset_build/configs/run_split_dev10.yaml (모듈1)
  kbsum profile --config module1_dataset_build/configs/run_profile_all.yaml (모듈1)
  kbsum review  --config module1_dataset_build/configs/run_review.yaml     (모듈1, 검수 서버)
  kbsum figures --config module1_dataset_build/configs/run_figures.yaml    (모듈1, 그림 해석)
  kbsum eval    --config module2_evaluation/configs/run_eval_all.yaml   (모듈2)
  kbsum report  --config ...                        (모듈3, 예정)

입력 오류는 종료코드 2, 실행 중 목표 미달은 1, 성공은 0.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Optional, Sequence

from kbsum.core.config_file import ConfigError
from kbsum.core.logging import DEFAULT_LEVEL, LEVELS, setup_logging


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="kbsum", description="임직원용 보고서 요약 AI 성능 평가")
    p.add_argument("--log-level", choices=LEVELS, default=DEFAULT_LEVEL)
    sub = p.add_subparsers(dest="command")

    crawl = sub.add_parser("crawl", help="연구보고서 수집 (모듈1)")
    crawl.add_argument("--config", type=Path, required=True, metavar="경로")

    sp = sub.add_parser("split", help="요약/본문 분리·정제 (모듈1)")
    sp.add_argument("--config", type=Path, required=True, metavar="경로")

    se = sub.add_parser("split-eval", help="분리 규칙 정확도: 사람 검수 정답 대비 쪽·텍스트 일치도 (모듈1)")
    se.add_argument("--config", type=Path, required=True, metavar="경로")

    ss = sub.add_parser("split-semantic", help="의미 클러스터 기반 요약/본문 구분 실험: 검수 경계 대비 정답률 (모듈1)")
    ss.add_argument("--config", type=Path, required=True, metavar="경로")

    pf = sub.add_parser("profile", help="요약 특징·유형 프로파일 (모듈1)")
    pf.add_argument("--config", type=Path, required=True, metavar="경로")

    rv = sub.add_parser("review", help="사람 검수 서버: 요약 경계, 표·그래프·이미지 상자 (모듈1)")
    rv.add_argument("--config", type=Path, required=True, metavar="경로")

    fg = sub.add_parser("figures", help="표시한 표·그래프·이미지를 LLM으로 해석 (모듈1)")
    fg.add_argument("--config", type=Path, required=True, metavar="경로")

    dl = sub.add_parser("dla", help="도표 영역 탐지: vector(GPU 없음) / yolo(DocLayout-YOLO) (모듈1)")
    dl.add_argument("--config", type=Path, required=True, metavar="경로")

    vl = sub.add_parser("figures-vlm", help="탐지 영역을 VLM으로 해석: openai(vLLM 서버) / claude (모듈1)")
    vl.add_argument("--config", type=Path, required=True, metavar="경로")

    fe = sub.add_parser("fig-eval", help="도표 정제 품질: 탐지 P/R(사람 상자 대비), 수치 정확도(PDF 글자층 대비) (모듈1)")
    fe.add_argument("--config", type=Path, required=True, metavar="경로")
    fr = sub.add_parser("fig-refine", help="DLA 결과 보정(낮은 신뢰도 표 제거)과 사람 검수 대기열 (모듈1)")
    fr.add_argument("--config", type=Path, required=True)

    ev = sub.add_parser("eval", help="요약 평가: 사실 정합성, 핵심 커버리지, 간결성, 정보 쏠림 (모듈2)")
    ev.add_argument("--config", type=Path, required=True, metavar="경로")

    tp = sub.add_parser("topic-compare", help="요약 포함량 방법 비교: nugget·트리플·주제 클러스터(kNN/SNN/KG-Neighbor)")
    tp.add_argument("--config", type=Path, required=True)
    ins = sub.add_parser("insights", help="평가 결과에서 인사이트 수치 뽑기 (모듈3)")
    ins.add_argument("--config", type=Path, required=True, metavar="경로")

    rp = sub.add_parser("report", help="결과 리포트 (모듈3, 예정)")
    rp.add_argument("--config", type=Path, required=True, metavar="경로")
    return p


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    if not args.command:
        build_parser().print_help()
        return 2
    setup_logging(args.log_level)
    try:
        if args.command == "crawl":
            return _crawl(args.config)
        if args.command == "review":
            from kbsum.modules.m1_dataset.review.server import review_from_config
            return review_from_config(args.config)
        if args.command == "figures":
            from kbsum.modules.m1_dataset.figures.describe import figures_from_config
            return figures_from_config(args.config)
        if args.command == "eval":
            from kbsum.modules.m2_eval.run import eval_from_config
            return eval_from_config(args.config)
        if args.command == "profile":
            from kbsum.modules.m1_dataset.profile.run import profile_from_config
            return profile_from_config(args.config)
        if args.command == "dla":
            from kbsum.modules.m1_dataset.figures.dla import dla_from_config
            return dla_from_config(args.config)
        if args.command == "figures-vlm":
            from kbsum.modules.m1_dataset.figures.vlm import vlm_from_config
            return vlm_from_config(args.config)
        if args.command == "fig-refine":
            from kbsum.modules.m1_dataset.figures.refine import refine_from_config
            return refine_from_config(args.config)
        if args.command == "fig-eval":
            from kbsum.modules.m1_dataset.figures.fig_eval import fig_eval_from_config
            return fig_eval_from_config(args.config)
        if args.command == "split-semantic":
            from kbsum.modules.m1_dataset.split.semantic import semantic_from_config
            return semantic_from_config(args.config)
        if args.command == "topic-compare":
            from kbsum.modules.m2_eval.topic.compare import topic_from_config
            return topic_from_config(args.config)
        if args.command == "insights":
            from kbsum.modules.m3_report.insights import insights_from_config
            return insights_from_config(args.config)
        if args.command == "split-eval":
            from kbsum.modules.m1_dataset.split.evaluate import split_eval_from_config
            return split_eval_from_config(args.config)
        if args.command == "split":
            from kbsum.modules.m1_dataset.split.run import split_from_config
            return split_from_config(args.config)
        print(f"`{args.command}` 는 아직 구현되지 않았습니다.", file=sys.stderr)
        return 2
    except ConfigError as e:
        print(f"설정 오류: {e}", file=sys.stderr)
        return 2


def _crawl(config: Path) -> int:
    try:
        from kbsum.modules.m1_dataset.crawl.run import crawl_from_config
    except ImportError:
        print("모듈1 crawl 이 아직 없습니다.", file=sys.stderr)
        return 2
    return crawl_from_config(config)
