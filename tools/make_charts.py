#!/usr/bin/env python3
"""Draw a small SVG bar chart from tactics.py / match.py JSON results.

    python tools/make_charts.py --out docs/wac_by_depth.svg \
        docs/wac_d6.json docs/wac_d7.json docs/wac_d8.json
"""

import argparse
import json
from pathlib import Path


def bar_chart(rows, title, xlabel, ylabel):
    width, height = 720, 400
    left, right, top, bottom = 80, 40, 60, 70
    plot_w = width - left - right
    plot_h = height - top - bottom
    max_y = 100.0

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" '
        f'height="{height}" viewBox="0 0 {width} {height}">',
        '<rect width="100%" height="100%" fill="#ffffff"/>',
        f'<text x="{width / 2}" y="32" text-anchor="middle" '
        f'font-family="Segoe UI, Arial" font-size="20" font-weight="600" '
        f'fill="#1b1b1b">{title}</text>',
    ]

    for tick in range(0, 101, 20):
        y = top + plot_h - plot_h * tick / max_y
        parts.append(f'<line x1="{left}" y1="{y:.1f}" x2="{left + plot_w}" '
                     f'y2="{y:.1f}" stroke="#e5e5e5"/>')
        parts.append(f'<text x="{left - 12}" y="{y + 4:.1f}" '
                     f'text-anchor="end" font-family="Segoe UI, Arial" '
                     f'font-size="12" fill="#666">{tick}%</text>')

    n = max(1, len(rows))
    slot = plot_w / n
    bar_w = slot * 0.55
    for i, (label, value, sub) in enumerate(rows):
        x = left + slot * i + (slot - bar_w) / 2
        h = plot_h * value / max_y
        y = top + plot_h - h
        parts.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{bar_w:.1f}" '
                     f'height="{h:.1f}" rx="6" fill="#2f6db5"/>')
        parts.append(f'<text x="{x + bar_w / 2:.1f}" y="{y - 8:.1f}" '
                     f'text-anchor="middle" font-family="Segoe UI, Arial" '
                     f'font-size="13" fill="#1b1b1b">{value:.1f}%</text>')
        parts.append(f'<text x="{x + bar_w / 2:.1f}" '
                     f'y="{top + plot_h + 24}" text-anchor="middle" '
                     f'font-family="Segoe UI, Arial" font-size="13" '
                     f'fill="#333">{label}</text>')
        if sub:
            parts.append(f'<text x="{x + bar_w / 2:.1f}" '
                         f'y="{top + plot_h + 42}" text-anchor="middle" '
                         f'font-family="Segoe UI, Arial" font-size="11" '
                         f'fill="#777">{sub}</text>')

    parts.append(f'<text x="{left + plot_w / 2}" y="{height - 12}" '
                 f'text-anchor="middle" font-family="Segoe UI, Arial" '
                 f'font-size="12" fill="#666">{xlabel}</text>')
    parts.append(f'<text x="18" y="{top + plot_h / 2}" text-anchor="middle" '
                 f'font-family="Segoe UI, Arial" font-size="12" fill="#666" '
                 f'transform="rotate(-90 18 {top + plot_h / 2})">'
                 f'{ylabel}</text>')
    parts.append("</svg>")
    return "\n".join(parts)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("inputs", nargs="+")
    parser.add_argument("--out", default="docs/chart.svg")
    parser.add_argument("--title", default="WAC solved by search depth")
    parser.add_argument("--xlabel", default="Search depth")
    parser.add_argument("--ylabel", default="Positions solved")
    args = parser.parse_args()

    rows = []
    for path in args.inputs:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        depth = data.get("depth")
        label = f"depth {depth}" if depth else Path(path).stem
        rows.append((label, data["percent"], f"{data['solved']}/{data['positions']}"))

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(bar_chart(rows, args.title, args.xlabel, args.ylabel),
                   encoding="utf-8")
    print("wrote", out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
