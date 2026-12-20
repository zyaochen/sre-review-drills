#!/usr/bin/env python3
"""Export all 50 production review drills and A1-A10 anti-patterns for the playground.

Parses book/01..11.md and runs calc/01..10.py --json deterministically so every
drill brief, quantitative benchmark, three-tier rubric (Pass/Strong/Staff), and
anti-pattern cross-reference in playground/data/drills_50.json stays byte-aligned
with the verified book text and calculation scripts.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

TOOLS_DIR = Path(__file__).resolve().parent
REPO_ROOT = TOOLS_DIR.parent
BOOK_DIR = REPO_ROOT / "book"
CALC_DIR = REPO_ROOT / "calc"
DEFAULT_OUT = REPO_ROOT / "playground" / "data" / "drills_50.json"

STAGE_BY_CHAPTER = {
    "01": 1,
    "02": 1,
    "03": 2,
    "04": 2,
    "05": 3,
    "06": 3,
    "07": 4,
    "08": 4,
    "09": 5,
    "10": 5,
}

_INLINE_LINK_RE = re.compile(r"\[\[(\d+)\]\]\([^)]+\)|\[([^\]]+)\]\([^)]+\)")
_MATH_RE = re.compile(r"\$`([^`]+)`\$")
_BOLD_RE = re.compile(r"\*\*([^*]+)\*\*")


def _clean(text: str) -> str:
    text = _INLINE_LINK_RE.sub(lambda m: m.group(2) or "", text)
    text = _MATH_RE.sub(lambda m: m.group(1), text)
    text = _BOLD_RE.sub(r"\1", text)
    text = re.sub(r"\\text\{([^}]*)\}", r"\1", text)
    for src, dst in (
        (r"\%", "%"),
        (r"\rho", "ρ"),
        (r"\lambda", "λ"),
        (r"\mu", "μ"),
        (r"\sigma", "σ"),
        (r"\Delta", "Δ"),
        (r"\le", "≤"),
        (r"\ge", "≥"),
        (r"\times", "×"),
        (r"\approx", "≈"),
        (r"\cdot", "·"),
        ("{,}", ","),
        (r"\,", " "),
        (r"\;", " "),
    ):
        text = text.replace(src, dst)
    text = re.sub(r"_\{([^}]+)\}", r"_\1", text)
    text = text.replace("`", "")
    text = re.sub(r"\s+", " ", text).strip()
    return text


def _parse_anti_patterns() -> tuple[list[dict[str, Any]], dict[str, list[str]]]:
    idx_md = (BOOK_DIR / "11-rubric-calibration-index.md").read_text(encoding="utf-8")
    aps: list[dict[str, Any]] = []
    q_to_aps: dict[str, list[str]] = {}
    pat = re.compile(
        r"^\|\s*(A\d+)\s*\|\s*([^|]+)\|\s*([^|]+)\|\s*([^|]+)\|\s*([^|]+)\|",
        re.MULTILINE,
    )
    for m in pat.finditer(idx_md):
        aid, name, blurb, refs, probe = [_clean(x) for x in m.groups()]
        qids: list[str] = []
        for ch, ds in re.findall(r"(\d{2})-(D\d+(?:/D?\d+)*)", refs):
            for d in re.findall(r"\d+", ds):
                qid = f"{ch}-{d}"
                if qid not in qids:
                    qids.append(qid)
                label = f"{aid}（{name}）"
                if label not in q_to_aps.setdefault(qid, []):
                    q_to_aps[qid].append(label)
        aps.append(
            {
                "id": aid,
                "name": name,
                "blurb": blurb,
                "probe": probe,
                "qids": qids,
                "count": f"{len(qids)} 题",
                "example": ", ".join(qids[:4]),
            }
        )
    return aps, q_to_aps


def _load_calc_json(ch: str) -> dict[str, Any]:
    out = subprocess.check_output(
        [sys.executable, str(CALC_DIR / f"{ch}.py"), "--json"], text=True
    )
    return json.loads(out)


def _format_calc_summary(raw: Any) -> tuple[str, str]:
    if not isinstance(raw, dict):
        return "calc 复算口径", str(raw)[:80]
    pairs: list[str] = []
    for k, v in raw.items():
        if isinstance(v, (int, float, str, bool)):
            pairs.append(f"{k}={v}")
        elif isinstance(v, dict):
            for sk, sv in list(v.items())[:2]:
                if isinstance(sv, (int, float, str, bool)):
                    pairs.append(f"{sk}={sv}")
        if len(pairs) >= 4:
            break
    summary = " · ".join(pairs[:4])
    primary = pairs[0].split("=", 1)[1] if pairs else "见 calc 脚本"
    return primary, summary


def _extract_section(block: str, heading: str) -> str:
    m = re.search(rf"### {re.escape(heading)}\n(.*?)(?=\n### |\Z)", block, re.DOTALL)
    return m.group(1).strip() if m else ""


def _parse_chapter_drills(
    md_path: Path, q_to_aps: dict[str, list[str]]
) -> list[dict[str, Any]]:
    ch = md_path.stem.split("-", 1)[0]
    slug = md_path.stem
    stage = STAGE_BY_CHAPTER[ch]
    text = md_path.read_text(encoding="utf-8")
    calc_data = _load_calc_json(ch)
    parts = re.split(r"(?m)^## 演练 (\d+) · (.+)$", text)
    drills: list[dict[str, Any]] = []
    for i in range(1, len(parts), 3):
        num = parts[i].strip()
        title = _clean(parts[i + 1].strip())
        body = parts[i + 2]
        qid = f"{ch}-{num}"

        brief_sec = _extract_section(body, "场景与约束简报")
        bullets = [
            _clean(ln.lstrip("- ").strip())
            for ln in brief_sec.splitlines()
            if ln.strip().startswith("- ")
        ]
        brief = " ".join(bullets[:2])[:260]

        r1_match = re.search(r"主持人追问[：:]*「([^」]+)」", body)
        prompt_q = _clean(r1_match.group(1)) if r1_match else brief

        est_sec = _extract_section(body, "快速量级估算")
        est_lines = [
            _clean(ln)
            for ln in est_sec.splitlines()
            if ln.strip() and not ln.strip().startswith("$$")
        ]
        calc_key = f"drill_{num}"
        primary_val, calc_summary = _format_calc_summary(calc_data.get(calc_key))
        r2_hint = est_lines[1][:110] if len(est_lines) > 1 else calc_summary[:110]

        rubric_sec = _extract_section(body, "三档评估标尺")
        pass_list, strong_list, staff_list = [], [], []
        for ln in rubric_sec.splitlines():
            if (
                ln.startswith("|")
                and not ln.startswith("|---")
                and "评估维度" not in ln
            ):
                cols = [_clean(c) for c in ln.strip().strip("|").split("|")]
                if len(cols) >= 4:
                    pass_list.append(cols[1])
                    strong_list.append(cols[2])
                    staff_list.append(cols[3])

        ap_sec = _extract_section(body, "致命反模式")
        ap_bullets = [
            _clean(ln.lstrip("- ").strip())
            for ln in ap_sec.splitlines()
            if ln.strip().startswith("- ")
        ]
        ap_label = (
            q_to_aps[qid][0]
            if qid in q_to_aps
            else (
                ap_bullets[0].split("。", 1)[0][:24]
                if ap_bullets
                else "A1（均值与绿灯幻觉）"
            )
        )

        drills.append(
            {
                "id": qid,
                "stage": stage,
                "chapter": f"DRILL-{ch}",
                "title": title,
                "brief": brief,
                "prompt": prompt_q,
                "r2": {
                    "label": f"calc/{ch}.py {calc_key}",
                    "formula": calc_summary[:96],
                    "value": str(primary_val)[:28],
                    "correct": r2_hint,
                },
                "rubric": {
                    "pass": "；".join(pass_list[:2])[:180],
                    "strong": "；".join(strong_list[:2])[:180],
                    "staff": "；".join(staff_list[:2])[:180],
                },
                "antiPattern": ap_label,
                "antiPatterns": q_to_aps.get(qid, [ap_label]),
                "calc": f"calc/{ch}.py {calc_key}",
                "chapterHref": f"../{slug}/",
                "chapterTitle": f"DRILL-{ch} 演练 {num}",
            }
        )
    return drills


def build_bundle() -> dict[str, Any]:
    aps, q_to_aps = _parse_anti_patterns()
    questions: list[dict[str, Any]] = []
    for ch in sorted(STAGE_BY_CHAPTER):
        matches = sorted(BOOK_DIR.glob(f"{ch}-*.md"))
        if not matches:
            raise FileNotFoundError(f"Missing chapter markdown for DRILL-{ch}")
        questions.extend(_parse_chapter_drills(matches[0], q_to_aps))
    return {
        "schema_version": "1.0",
        "questions": questions,
        "anti_patterns": aps,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Export all 50 drills and A1-A10 anti-patterns for playground."
    )
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args(argv)

    bundle = build_bundle()
    expected = json.dumps(bundle, indent=2, sort_keys=True, ensure_ascii=False) + "\n"
    if args.check:
        if not args.out.is_file() or args.out.read_text(encoding="utf-8") != expected:
            print(f"STALE: {args.out} differs from book/calc export", file=sys.stderr)
            return 1
        print(
            f"OK: {args.out} matches book/calc ({len(bundle['questions'])} drills, "
            f"{len(bundle['anti_patterns'])} anti-patterns)"
        )
        return 0
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(expected, encoding="utf-8")
    print(
        f"wrote {args.out} ({len(bundle['questions'])} drills, "
        f"{len(bundle['anti_patterns'])} anti-patterns)"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
