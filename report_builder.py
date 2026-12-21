"""Pure-stdlib SVG figure, accessible HTML report, and PDF/PNG generator."""

from __future__ import annotations

import html
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

STATCAN_TABLE_URL = "https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=3510001401"
STATCAN_LICENCE_URL = "https://www.statcan.gc.ca/en/terms-conditions/open-licence"


def _fmt_int(val: float | int | None) -> str:
    if val is None:
        return ".."
    return f"{int(round(val)):,}"


def _fmt_signed_int(val: float | int | None) -> str:
    if val is None:
        return "—"
    iv = int(round(val))
    if iv > 0:
        return f"+{iv:,}"
    if iv < 0:
        return f"−{abs(iv):,}"
    return "0"


def _fmt_pct(val: float | None, decimals: int = 2) -> str:
    if val is None:
        return ".."
    return f"{val:.{decimals}f}%"


def _fmt_signed_pct(val: float | None, decimals: int = 2, suffix: str = "%") -> str:
    if val is None:
        return "—"
    if val > 0:
        return f"+{val:.{decimals}f}{suffix}"
    if val < 0:
        return f"−{abs(val):.{decimals}f}{suffix}"
    return f"0.{'0' * decimals}{suffix}"


def _esc(text: object) -> str:
    return html.escape(str(text), quote=True)


def build_paired_figure_svg(summary: dict) -> str:
    """Build Figure 1: Paired Ontario custodial counts (left) and remand share (right), 2019/2020-2023/2024."""
    rows = summary["ontario_primary"]
    ch = summary["ontario_change_2019_2023"]
    periods = [r["period"] for r in rows]

    w, h = 940, 358
    # Panel A geometry (counts)
    ax0, ax1, ay0, ay1 = 56, 368, 58, 286
    a_ymin, a_ymax = 0.0, 85000.0
    # Panel B geometry (shares)
    bx0, bx1, by0, by1 = 532, 818, 58, 286
    b_ymin, b_ymax = 45.0, 82.0

    def ax(i: int) -> float:
        return ax0 + (ax1 - ax0) * i / (len(periods) - 1)

    def ay(v: float) -> float:
        return ay1 - (ay1 - ay0) * (v - a_ymin) / (a_ymax - a_ymin)

    def bx(i: int) -> float:
        return bx0 + (bx1 - bx0) * i / (len(periods) - 1)

    def by(v: float) -> float:
        return by1 - (by1 - by0) * (v - b_ymin) / (b_ymax - b_ymin)

    def polyline_pts(x_fn, y_fn, vals) -> str:
        return " ".join(f"{x_fn(i):.1f},{y_fn(v):.1f}" for i, v in enumerate(vals))

    tot_vals = [r["custody"] for r in rows]
    rem_vals = [r["remand"] for r in rows]
    oth_vals = [r["other_custody"] for r in rows]
    sen_vals = [r["sentenced"] for r in rows]
    pub_pcts = [r["remand_pct"] for r in rows]
    alt_pcts = [r["remand_pct_excl_other"] for r in rows]

    parts: list[str] = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" role="img" aria-labelledby="fig1-title fig1-desc" style="width:100%;height:auto;display:block;background:#ffffff;">',
        '<title id="fig1-title">Ontario adult custodial admission counts and remand share, 2019/2020 to 2023/2024</title>',
        '<desc id="fig1-desc">Paired line charts comparing Ontario annual custodial admission counts (left) and remand share percentages (right) from 2019/2020 to 2023/2024. Remand counts fell by 584 (−1.37%) from 42,629 to 42,045 while total custodial admissions fell by 7,645 (−9.56%) from 79,944 to 72,299, lifting remand share by 4.83 percentage points from 53.32% to 58.15%.</desc>',
        '<rect x="0" y="0" width="940" height="358" fill="#ffffff"/>',
        # Panel headers
        '<text x="14" y="22" font-family="system-ui,-apple-system,Segoe UI,Arial,sans-serif" font-size="13" font-weight="700" fill="#1F2933">A. Annual custodial admission counts (events)</text>',
        '<text x="14" y="38" font-family="system-ui,-apple-system,Segoe UI,Arial,sans-serif" font-size="10.5" fill="#52606D">Unit: admission events per fiscal year (April 1–March 31)</text>',
        '<text x="490" y="22" font-family="system-ui,-apple-system,Segoe UI,Arial,sans-serif" font-size="13" font-weight="700" fill="#1F2933">B. Remand share of custodial admissions (%)</text>',
        '<text x="490" y="38" font-family="system-ui,-apple-system,Segoe UI,Arial,sans-serif" font-size="10.5" fill="#52606D">Vertical scale starts at 45% to show compositional shifts clearly</text>',
        # Subtle vertical divider
        '<line x1="478" y1="14" x2="478" y2="322" stroke="#E4E7EB" stroke-width="1"/>',
    ]

    # Panel A grid & y-axis
    for tick in (0, 20000, 40000, 60000, 80000):
        y = ay(tick)
        stroke = "#CBD2D9" if tick == 0 else "#ECEFF3"
        parts.append(f'<line x1="{ax0}" y1="{y:.1f}" x2="{ax1}" y2="{y:.1f}" stroke="{stroke}" stroke-width="1"/>')
        lbl = "0" if tick == 0 else f"{tick // 1000}k"
        parts.append(
            f'<text x="{ax0 - 8}" y="{y + 3.5:.1f}" text-anchor="end" font-family="system-ui,-apple-system,Segoe UI,Arial,sans-serif" font-size="10" fill="#52606D">{lbl}</text>'
        )

    # Panel A x-axis labels
    for i, period in enumerate(periods):
        x = ax(i)
        parts.append(f'<line x1="{x:.1f}" y1="{ay1}" x2="{x:.1f}" y2="{ay1 + 4}" stroke="#9AA5B1" stroke-width="1"/>')
        parts.append(
            f'<text x="{x:.1f}" y="{ay1 + 18}" text-anchor="middle" font-family="system-ui,-apple-system,Segoe UI,Arial,sans-serif" font-size="9.5" fill="#3E4C59">{period}</text>'
        )

    # Panel A series lines
    parts.append(
        f'<polyline fill="none" stroke="#64748B" stroke-width="2" stroke-dasharray="5,3" points="{polyline_pts(ax, ay, tot_vals)}"/>'
    )
    parts.append(
        f'<polyline fill="none" stroke="#1E3A5F" stroke-width="2.8" points="{polyline_pts(ax, ay, rem_vals)}"/>'
    )
    parts.append(
        f'<polyline fill="none" stroke="#B45309" stroke-width="2" points="{polyline_pts(ax, ay, oth_vals)}"/>'
    )
    parts.append(
        f'<polyline fill="none" stroke="#0F766E" stroke-width="2" points="{polyline_pts(ax, ay, sen_vals)}"/>'
    )

    # Panel A points
    for i in range(len(periods)):
        x = ax(i)
        parts.append(f'<circle cx="{x:.1f}" cy="{ay(tot_vals[i]):.1f}" r="3.2" fill="#ffffff" stroke="#64748B" stroke-width="1.8"/>')
        parts.append(f'<circle cx="{x:.1f}" cy="{ay(rem_vals[i]):.1f}" r="3.8" fill="#1E3A5F"/>')
        parts.append(f'<rect x="{x - 3:.1f}" y="{ay(oth_vals[i]) - 3:.1f}" width="6" height="6" fill="#B45309"/>')
        parts.append(f'<circle cx="{x:.1f}" cy="{ay(sen_vals[i]):.1f}" r="3.2" fill="#ffffff" stroke="#0F766E" stroke-width="1.8"/>')

    # Panel A key inline annotations (start, 2020/2021 trough, end)
    # 2019/2020 labels
    parts.append(f'<text x="{ax(0) + 4:.1f}" y="{ay(tot_vals[0]) - 8:.1f}" font-family="system-ui,-apple-system,Segoe UI,Arial,sans-serif" font-size="9.5" font-weight="600" fill="#475569">79,944</text>')
    parts.append(f'<text x="{ax(0) + 4:.1f}" y="{ay(rem_vals[0]) - 8:.1f}" font-family="system-ui,-apple-system,Segoe UI,Arial,sans-serif" font-size="9.5" font-weight="700" fill="#1E3A5F">42,629</text>')
    parts.append(f'<text x="{ax(0) + 4:.1f}" y="{ay(oth_vals[0]) - 8:.1f}" font-family="system-ui,-apple-system,Segoe UI,Arial,sans-serif" font-size="9" fill="#B45309">19,493</text>')
    parts.append(f'<text x="{ax(0) - 2:.1f}" y="{ay(sen_vals[0]) + 16:.1f}" font-family="system-ui,-apple-system,Segoe UI,Arial,sans-serif" font-size="9" fill="#0F766E">17,822</text>')

    # 2020/2021 pandemic trough labels
    parts.append(f'<text x="{ax(1):.1f}" y="{ay(tot_vals[1]) + 16:.1f}" text-anchor="middle" font-family="system-ui,-apple-system,Segoe UI,Arial,sans-serif" font-size="9" fill="#475569">54,087</text>')
    parts.append(f'<text x="{ax(1):.1f}" y="{ay(rem_vals[1]) - 9:.1f}" text-anchor="middle" font-family="system-ui,-apple-system,Segoe UI,Arial,sans-serif" font-size="9" font-weight="600" fill="#1E3A5F">30,331</text>')
    parts.append(f'<text x="{ax(1):.1f}" y="{ay(sen_vals[1]) + 15:.1f}" text-anchor="middle" font-family="system-ui,-apple-system,Segoe UI,Arial,sans-serif" font-size="9" fill="#0F766E">9,020</text>')

    # Panel A right-hand direct series labels (strictly non-overlapping)
    end_x = ax1 + 7
    label_specs_a = [
        (ay(tot_vals[-1]), "#475569", "Total custody", f"{_fmt_int(tot_vals[-1])} ({_fmt_signed_pct(ch['custody_pct_change'], 1)})", "600"),
        (ay(rem_vals[-1]), "#1E3A5F", "Remand", f"{_fmt_int(rem_vals[-1])} ({_fmt_signed_pct(ch['remand_pct_change'], 1)})", "700"),
        (ay(oth_vals[-1]) - 4, "#B45309", "Other custodial", f"{_fmt_int(oth_vals[-1])} ({_fmt_signed_pct(ch['other_custody_pct_change'], 1)})", "600"),
        (ay(sen_vals[-1]) + 7, "#0F766E", "Sentenced", f"{_fmt_int(sen_vals[-1])} ({_fmt_signed_pct(ch['sentenced_pct_change'], 1)})", "600"),
    ]
    for y_pos, col, name, val_txt, weight in label_specs_a:
        parts.append(
            f'<text x="{end_x:.1f}" y="{y_pos - 1:.1f}" font-family="system-ui,-apple-system,Segoe UI,Arial,sans-serif" font-size="9.5" font-weight="{weight}" fill="{col}">{name}</text>'
        )
        parts.append(
            f'<text x="{end_x:.1f}" y="{y_pos + 10.5:.1f}" font-family="system-ui,-apple-system,Segoe UI,Arial,sans-serif" font-size="9" fill="{col}">{val_txt}</text>'
        )

    # Panel B grid & y-axis
    for tick in (45, 50, 55, 60, 65, 70, 75, 80):
        y = by(tick)
        stroke = "#CBD2D9" if tick == 45 else "#ECEFF3"
        parts.append(f'<line x1="{bx0}" y1="{y:.1f}" x2="{bx1}" y2="{y:.1f}" stroke="{stroke}" stroke-width="1"/>')
        parts.append(
            f'<text x="{bx0 - 8}" y="{y + 3.5:.1f}" text-anchor="end" font-family="system-ui,-apple-system,Segoe UI,Arial,sans-serif" font-size="10" fill="#52606D">{tick}%</text>'
        )

    # Panel B x-axis labels (aligned with Panel A)
    for i, period in enumerate(periods):
        x = bx(i)
        parts.append(f'<line x1="{x:.1f}" y1="{by1}" x2="{x:.1f}" y2="{by1 + 4}" stroke="#9AA5B1" stroke-width="1"/>')
        parts.append(
            f'<text x="{x:.1f}" y="{by1 + 18}" text-anchor="middle" font-family="system-ui,-apple-system,Segoe UI,Arial,sans-serif" font-size="9.5" fill="#3E4C59">{period}</text>'
        )

    # Panel B series lines
    parts.append(
        f'<polyline fill="none" stroke="#64748B" stroke-width="2" stroke-dasharray="5,3" points="{polyline_pts(bx, by, alt_pcts)}"/>'
    )
    parts.append(
        f'<polyline fill="none" stroke="#1E3A5F" stroke-width="2.8" points="{polyline_pts(bx, by, pub_pcts)}"/>'
    )

    # Panel B points and direct value labels for EVERY year
    pub_offsets = [15, -10, 15, -10, -11]
    alt_offsets = [15, -10, 15, -10, -10]
    for i in range(len(periods)):
        x = bx(i)
        yp = by(pub_pcts[i])
        ya = by(alt_pcts[i])
        parts.append(f'<circle cx="{x:.1f}" cy="{ya:.1f}" r="3.2" fill="#ffffff" stroke="#64748B" stroke-width="1.8"/>')
        parts.append(f'<circle cx="{x:.1f}" cy="{yp:.1f}" r="3.8" fill="#1E3A5F"/>')
        anchor = "start" if i == 0 else ("end" if i == len(periods) - 1 else "middle")
        dx = 2 if i == 0 else (-2 if i == len(periods) - 1 else 0)
        parts.append(
            f'<text x="{x + dx:.1f}" y="{yp + pub_offsets[i]:.1f}" text-anchor="{anchor}" font-family="system-ui,-apple-system,Segoe UI,Arial,sans-serif" font-size="9.5" font-weight="700" fill="#1E3A5F">{pub_pcts[i]:.2f}%</text>'
        )
        parts.append(
            f'<text x="{x + dx:.1f}" y="{ya + alt_offsets[i]:.1f}" text-anchor="{anchor}" font-family="system-ui,-apple-system,Segoe UI,Arial,sans-serif" font-size="9" fill="#475569">{alt_pcts[i]:.2f}%</text>'
        )

    # Panel B right-hand direct labels with explicit denominators
    bx_lbl = bx1 + 8
    parts.append(
        f'<text x="{bx_lbl}" y="{by(alt_pcts[-1]) - 6:.1f}" font-family="system-ui,-apple-system,Segoe UI,Arial,sans-serif" font-size="9.5" font-weight="600" fill="#475569">Diagnostic share</text>'
    )
    parts.append(
        f'<text x="{bx_lbl}" y="{by(alt_pcts[-1]) + 5.5:.1f}" font-family="system-ui,-apple-system,Segoe UI,Arial,sans-serif" font-size="8.6" fill="#475569">Remand ÷ (Rem + Sent)</text>'
    )
    parts.append(
        f'<text x="{bx_lbl}" y="{by(alt_pcts[-1]) + 17:.1f}" font-family="system-ui,-apple-system,Segoe UI,Arial,sans-serif" font-size="9" font-weight="600" fill="#475569">{_fmt_signed_pct(ch["remand_share_excl_other_diff_pp"], 2, " pp")}</text>'
    )

    parts.append(
        f'<text x="{bx_lbl}" y="{by(pub_pcts[-1]) - 6:.1f}" font-family="system-ui,-apple-system,Segoe UI,Arial,sans-serif" font-size="9.5" font-weight="700" fill="#1E3A5F">Published share</text>'
    )
    parts.append(
        f'<text x="{bx_lbl}" y="{by(pub_pcts[-1]) + 5.5:.1f}" font-family="system-ui,-apple-system,Segoe UI,Arial,sans-serif" font-size="8.6" fill="#1E3A5F">Remand ÷ Total custody</text>'
    )
    parts.append(
        f'<text x="{bx_lbl}" y="{by(pub_pcts[-1]) + 17:.1f}" font-family="system-ui,-apple-system,Segoe UI,Arial,sans-serif" font-size="9.5" font-weight="700" fill="#1E3A5F">{_fmt_signed_pct(ch["remand_share_diff_pp"], 2, " pp")}</text>'
    )

    # Bottom source caption inside SVG
    parts.append(
        '<text x="14" y="344" font-family="system-ui,-apple-system,Segoe UI,Arial,sans-serif" font-size="9" fill="#52606D">Source: Adapted from Statistics Canada, Table 35-10-0014-01 (Ontario, 2019/2020–2023/2024). Independent calculations. Total community admissions (32,704 in 2023/2024) are excluded.</text>'
    )
    parts.append("</svg>")
    return "\n".join(parts)


def build_context_figure_svg(summary: dict) -> str:
    """Build Figure 2: Ontario 24-year historical breaks (left) and 4-province CCSS peer context (right)."""
    hist = summary["ontario_history"]
    ont_p = summary["ontario_primary"]
    peers = summary["ccss_peer_series"]
    peer_ch = summary["ccss_peer_change_2019_2023"]
    ont_ch = summary["ontario_change_2019_2023"]

    w, h = 940, 245
    # Panel A (left): 2000/2001 to 2023/2024 (24 periods)
    ax0, ax1, ay0, ay1 = 48, 462, 46, 194
    ymin, ymax = 48.0, 68.0

    def ax(i: int) -> float:
        return ax0 + (ax1 - ax0) * i / (len(hist) - 1)

    def ay(v: float) -> float:
        return ay1 - (ay1 - ay0) * (v - ymin) / (ymax - ymin)

    # Panel B (right): 2019/2020 to 2023/2024 (5 periods)
    bx0, bx1, by0, by1 = 548, 804, 46, 194
    bymin, bymax = 48.0, 68.0

    def bx(i: int) -> float:
        return bx0 + (bx1 - bx0) * i / (len(ont_p) - 1)

    def by(v: float) -> float:
        return by1 - (by1 - by0) * (v - bymin) / (bymax - bymin)

    parts: list[str] = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" role="img" aria-labelledby="fig2-title fig2-desc" style="width:100%;height:auto;display:block;background:#ffffff;">',
        '<title id="fig2-title">Ontario historical survey breaks (2000/2001–2023/2024) and balanced 4-province CCSS peer comparison (2019/2020–2023/2024)</title>',
        '<desc id="fig2-desc">Left panel plots Ontario remand share across three disconnected survey regimes: ACS (2000/2001–2002/2003), ICSS (2003/2004–2018/2019), and CCSS (2019/2020–2023/2024), marking the Note 9 break at 2019/2020. Right panel compares Ontario remand share (53.32% to 58.15%, +4.83 pp) with the balanced four-province CCSS peer group (Alberta, British Columbia, Nova Scotia, Saskatchewan: 57.26% to 64.41%, +7.16 pp).</desc>',
        '<rect x="0" y="0" width="940" height="245" fill="#ffffff"/>',
        '<text x="12" y="18" font-family="system-ui,-apple-system,Segoe UI,Arial,sans-serif" font-size="12" font-weight="700" fill="#1F2933">A. Ontario historical context: disconnected survey regimes</text>',
        '<text x="12" y="33" font-family="system-ui,-apple-system,Segoe UI,Arial,sans-serif" font-size="9.5" fill="#52606D">Remand share (%) — do not link trends across the 2019/2020 Note 9 break</text>',
        '<text x="506" y="18" font-family="system-ui,-apple-system,Segoe UI,Arial,sans-serif" font-size="12" font-weight="700" fill="#1F2933">B. Ontario vs 4 continuous-CCSS peers (AB, BC, NS, SK)</text>',
        '<text x="506" y="33" font-family="system-ui,-apple-system,Segoe UI,Arial,sans-serif" font-size="9.5" fill="#52606D">Ratio of summed counts; published national aggregate kept separate</text>',
        '<line x1="492" y1="10" x2="492" y2="218" stroke="#E4E7EB" stroke-width="1"/>',
    ]

    # Panel A grid
    for tick in (50, 55, 60, 65):
        y = ay(tick)
        parts.append(f'<line x1="{ax0}" y1="{y:.1f}" x2="{ax1}" y2="{y:.1f}" stroke="#ECEFF3" stroke-width="1"/>')
        parts.append(
            f'<text x="{ax0 - 6}" y="{y + 3.5:.1f}" text-anchor="end" font-family="system-ui,-apple-system,Segoe UI,Arial,sans-serif" font-size="9.5" fill="#52606D">{tick}%</text>'
        )
    parts.append(f'<line x1="{ax0}" y1="{ay1}" x2="{ax1}" y2="{ay1}" stroke="#CBD2D9" stroke-width="1"/>')

    # Break markers between index 2->3 (2003/2004 ICSS) and index 18->19 (2019/2020 CCSS)
    x_break1 = (ax(2) + ax(3)) / 2
    x_break2 = (ax(18) + ax(19)) / 2
    parts.append(f'<rect x="{x_break2:.1f}" y="{ay0}" width="{ax1 - x_break2:.1f}" height="{ay1 - ay0}" fill="#F4F7FA"/>')
    parts.append(f'<line x1="{x_break1:.1f}" y1="{ay0}" x2="{x_break1:.1f}" y2="{ay1}" stroke="#9AA5B1" stroke-width="1.2" stroke-dasharray="3,3"/>')
    parts.append(f'<line x1="{x_break2:.1f}" y1="{ay0}" x2="{x_break2:.1f}" y2="{ay1}" stroke="#B45309" stroke-width="1.6" stroke-dasharray="4,3"/>')
    parts.append(f'<text x="{x_break1 + 3:.1f}" y="{ay0 + 11}" font-family="system-ui,-apple-system,Segoe UI,Arial,sans-serif" font-size="8.5" fill="#52606D">ICSS (2003/04)</text>')
    parts.append(f'<text x="{x_break2 - 4:.1f}" y="{ay0 + 11}" text-anchor="end" font-family="system-ui,-apple-system,Segoe UI,Arial,sans-serif" font-size="8.5" font-weight="700" fill="#B45309">Note 9 break</text>')
    parts.append(f'<text x="{x_break2 + 4:.1f}" y="{ay0 + 11}" font-family="system-ui,-apple-system,Segoe UI,Arial,sans-serif" font-size="8.5" font-weight="700" fill="#1E3A5F">CCSS</text>')

    # Three disconnected regime polylines
    segments = [
        (range(0, 3), "#94A3B8", "1.8"),
        (range(3, 19), "#64748B", "2.0"),
        (range(19, 24), "#1E3A5F", "2.6"),
    ]
    for idx_range, color, sw in segments:
        pts = " ".join(f"{ax(i):.1f},{ay(hist[i]['remand_pct']):.1f}" for i in idx_range)
        parts.append(f'<polyline fill="none" stroke="{color}" stroke-width="{sw}" points="{pts}"/>')
    for i in range(19, 24):
        parts.append(f'<circle cx="{ax(i):.1f}" cy="{ay(hist[i]["remand_pct"]):.1f}" r="3" fill="#1E3A5F"/>')
    # Highlight 2018/19 vs 2019/20 step
    parts.append(f'<circle cx="{ax(18):.1f}" cy="{ay(hist[18]["remand_pct"]):.1f}" r="2.8" fill="#64748B"/>')
    parts.append(f'<text x="{ax(18) - 4:.1f}" y="{ay(hist[18]["remand_pct"]) - 6:.1f}" text-anchor="end" font-family="system-ui,-apple-system,Segoe UI,Arial,sans-serif" font-size="8.5" fill="#475569">63.5%</text>')
    parts.append(f'<text x="{ax(19) + 3:.1f}" y="{ay(hist[19]["remand_pct"]) + 13:.1f}" font-family="system-ui,-apple-system,Segoe UI,Arial,sans-serif" font-size="8.5" font-weight="700" fill="#1E3A5F">53.3%</text>')
    parts.append(f'<text x="{ax(23):.1f}" y="{ay(hist[23]["remand_pct"]) - 7:.1f}" text-anchor="end" font-family="system-ui,-apple-system,Segoe UI,Arial,sans-serif" font-size="8.5" font-weight="700" fill="#1E3A5F">58.2%</text>')

    # Selected x-axis ticks for Panel A
    for idx in (0, 5, 10, 15, 19, 23):
        x = ax(idx)
        parts.append(f'<line x1="{x:.1f}" y1="{ay1}" x2="{x:.1f}" y2="{ay1 + 4}" stroke="#9AA5B1" stroke-width="1"/>')
        short_lbl = hist[idx]["period"][:4] + "/" + hist[idx]["period"][7:]
        parts.append(
            f'<text x="{x:.1f}" y="{ay1 + 15}" text-anchor="middle" font-family="system-ui,-apple-system,Segoe UI,Arial,sans-serif" font-size="8.5" fill="#3E4C59">{short_lbl}</text>'
        )

    # Panel B grid
    for tick in (50, 55, 60, 65):
        y = by(tick)
        parts.append(f'<line x1="{bx0}" y1="{y:.1f}" x2="{bx1}" y2="{y:.1f}" stroke="#ECEFF3" stroke-width="1"/>')
        parts.append(
            f'<text x="{bx0 - 6}" y="{y + 3.5:.1f}" text-anchor="end" font-family="system-ui,-apple-system,Segoe UI,Arial,sans-serif" font-size="9.5" fill="#52606D">{tick}%</text>'
        )
    parts.append(f'<line x1="{bx0}" y1="{by1}" x2="{bx1}" y2="{by1}" stroke="#CBD2D9" stroke-width="1"/>')

    for i, r in enumerate(ont_p):
        x = bx(i)
        parts.append(f'<line x1="{x:.1f}" y1="{by1}" x2="{x:.1f}" y2="{by1 + 4}" stroke="#9AA5B1" stroke-width="1"/>')
        short_lbl = r["period"][:4] + "/" + r["period"][7:]
        parts.append(
            f'<text x="{x:.1f}" y="{by1 + 15}" text-anchor="middle" font-family="system-ui,-apple-system,Segoe UI,Arial,sans-serif" font-size="8.5" fill="#3E4C59">{short_lbl}</text>'
        )

    peer_pts = " ".join(f"{bx(i):.1f},{by(r['remand_pct']):.1f}" for i, r in enumerate(peers))
    ont_pts = " ".join(f"{bx(i):.1f},{by(r['remand_pct']):.1f}" for i, r in enumerate(ont_p))
    parts.append(f'<polyline fill="none" stroke="#0F766E" stroke-width="2.4" points="{peer_pts}"/>')
    parts.append(f'<polyline fill="none" stroke="#1E3A5F" stroke-width="2.6" points="{ont_pts}"/>')

    for i in range(len(ont_p)):
        parts.append(f'<rect x="{bx(i) - 3:.1f}" y="{by(peers[i]["remand_pct"]) - 3:.1f}" width="6" height="6" fill="#0F766E"/>')
        parts.append(f'<circle cx="{bx(i):.1f}" cy="{by(ont_p[i]["remand_pct"]):.1f}" r="3.4" fill="#1E3A5F"/>')

    # Direct endpoint values in Panel B
    parts.append(f'<text x="{bx(0) + 4:.1f}" y="{by(peers[0]["remand_pct"]) - 12:.1f}" text-anchor="start" font-family="system-ui,-apple-system,Segoe UI,Arial,sans-serif" font-size="8.8" font-weight="600" fill="#0F766E">{peers[0]["remand_pct"]:.2f}%</text>')
    parts.append(f'<text x="{bx(0) + 2:.1f}" y="{by(ont_p[0]["remand_pct"]) + 15:.1f}" font-family="system-ui,-apple-system,Segoe UI,Arial,sans-serif" font-size="8.8" font-weight="700" fill="#1E3A5F">{ont_p[0]["remand_pct"]:.2f}%</text>')

    bx_lbl = bx1 + 8
    y_peer_end = by(peers[-1]["remand_pct"])
    y_ont_end = by(ont_p[-1]["remand_pct"])
    parts.append(f'<text x="{bx_lbl}" y="{y_peer_end - 5:.1f}" font-family="system-ui,-apple-system,Segoe UI,Arial,sans-serif" font-size="9" font-weight="700" fill="#0F766E">4 CCSS peers: {peers[-1]["remand_pct"]:.2f}%</text>')
    parts.append(f'<text x="{bx_lbl}" y="{y_peer_end + 7:.1f}" font-family="system-ui,-apple-system,Segoe UI,Arial,sans-serif" font-size="8.5" fill="#0F766E">Share {_fmt_signed_pct(peer_ch["remand_share_diff_pp"], 2, " pp")}</text>')
    parts.append(f'<text x="{bx_lbl}" y="{y_peer_end + 18:.1f}" font-family="system-ui,-apple-system,Segoe UI,Arial,sans-serif" font-size="8.5" fill="#0F766E">Remand {_fmt_signed_pct(peer_ch["remand_pct_change"], 1)}</text>')

    parts.append(f'<text x="{bx_lbl}" y="{y_ont_end - 4:.1f}" font-family="system-ui,-apple-system,Segoe UI,Arial,sans-serif" font-size="9" font-weight="700" fill="#1E3A5F">Ontario: {ont_p[-1]["remand_pct"]:.2f}%</text>')
    parts.append(f'<text x="{bx_lbl}" y="{y_ont_end + 8:.1f}" font-family="system-ui,-apple-system,Segoe UI,Arial,sans-serif" font-size="8.5" fill="#1E3A5F">Share {_fmt_signed_pct(ont_ch["remand_share_diff_pp"], 2, " pp")}</text>')
    parts.append(f'<text x="{bx_lbl}" y="{y_ont_end + 19:.1f}" font-family="system-ui,-apple-system,Segoe UI,Arial,sans-serif" font-size="8.5" fill="#1E3A5F">Remand {_fmt_signed_pct(ont_ch["remand_pct_change"], 1)}</text>')

    parts.append(
        '<text x="12" y="234" font-family="system-ui,-apple-system,Segoe UI,Arial,sans-serif" font-size="8.5" fill="#52606D">Source: Adapted from Statistics Canada, Table 35-10-0014-01. Peers exclude PEI (2022/2023 CCSS break), ICSS (NL, NB), ACS (QC, MB, YT, NT, NU) and published aggregate.</text>'
    )
    parts.append("</svg>")
    return "\n".join(parts)


def build_national_overview_svg(summary: dict) -> str:
    """Build Figure 3 for the appendix: 2019/2020 vs 2023/2024 remand share across jurisdictions."""
    cov = summary["national_coverage"]
    non_agg = [r for r in cov if r["is_aggregate"] == 0]
    agg = [r for r in cov if r["is_aggregate"] == 1][0]
    ordered = sorted(non_agg, key=lambda r: r["share_2023_2024_pct"], reverse=True)

    w = 900
    row_h = 24
    top_pad = 64
    sep_h = 26
    bottom_pad = 44
    h = top_pad + len(ordered) * row_h + sep_h + row_h + bottom_pad

    x0, x1 = 232, 748

    def sx(pct: float) -> float:
        return x0 + (x1 - x0) * pct / 100.0

    parts: list[str] = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" role="img" aria-labelledby="fig3-title fig3-desc" style="width:100%;height:auto;display:block;background:#ffffff;">',
        '<title id="fig3-title">Remand share of custodial admissions by jurisdiction, 2019/2020 versus 2023/2024</title>',
        '<desc id="fig3-desc">Dumbbell chart comparing 2019/2020 and 2023/2024 remand shares across all 13 Canadian provinces and territories, with the published Provinces and territories aggregate displayed separately at the bottom.</desc>',
        f'<rect x="0" y="0" width="{w}" height="{h}" fill="#ffffff"/>',
        '<text x="14" y="22" font-family="system-ui,-apple-system,Segoe UI,Arial,sans-serif" font-size="13" font-weight="700" fill="#1F2933">Remand share by jurisdiction: 2019/2020 (open circle) to 2023/2024 (filled circle)</text>',
        '<text x="14" y="38" font-family="system-ui,-apple-system,Segoe UI,Arial,sans-serif" font-size="10" fill="#52606D">Unit: % of total custodial admission events. Inter-jurisdictional comparisons require caution (Notes 2, 4, 6, 7, 9, 14, 15).</text>',
    ]

    for tick in (0, 20, 40, 60, 80, 100):
        x = sx(tick)
        parts.append(f'<line x1="{x:.1f}" y1="{top_pad - 12}" x2="{x:.1f}" y2="{h - bottom_pad + 4}" stroke="#ECEFF3" stroke-width="1"/>')
        parts.append(f'<text x="{x:.1f}" y="{top_pad - 17}" text-anchor="middle" font-family="system-ui,-apple-system,Segoe UI,Arial,sans-serif" font-size="9.5" fill="#52606D">{tick}%</text>')

    def draw_row(r: dict, y: float, highlight_color: str) -> None:
        s19 = r["share_2019_2020_pct"]
        s23 = r["share_2023_2024_pct"]
        diff_pp = r["share_change_19_23_pp"]
        rem_chg = r["remand_change_19_23"]
        weight = "700" if r["geo"] in ("Ontario", "Provinces and territories") else "400"
        parts.append(f'<text x="{x0 - 10}" y="{y + 4:.1f}" text-anchor="end" font-family="system-ui,-apple-system,Segoe UI,Arial,sans-serif" font-size="10" font-weight="{weight}" fill="#1F2933">{_esc(r["geo"])}</text>')
        parts.append(f'<line x1="{sx(s19):.1f}" y1="{y:.1f}" x2="{sx(s23):.1f}" y2="{y:.1f}" stroke="{highlight_color}" stroke-width="2.2"/>')
        parts.append(f'<circle cx="{sx(s19):.1f}" cy="{y:.1f}" r="4.2" fill="#ffffff" stroke="{highlight_color}" stroke-width="1.8"/>')
        parts.append(f'<circle cx="{sx(s23):.1f}" cy="{y:.1f}" r="4.4" fill="{highlight_color}"/>')
        summary_txt = f"{s23:.1f}% ({_fmt_signed_pct(diff_pp, 1, ' pp')}; remand {_fmt_signed_int(rem_chg)})"
        parts.append(f'<text x="{x1 + 10}" y="{y + 3.5:.1f}" font-family="system-ui,-apple-system,Segoe UI,Arial,sans-serif" font-size="9" fill="#3E4C59">{summary_txt}</text>')

    for idx, r in enumerate(ordered):
        y = top_pad + idx * row_h + 8
        if r["geo"] == "Ontario":
            color = "#1E3A5F"
            parts.append(f'<rect x="8" y="{y - 11:.1f}" width="{w - 16}" height="22" fill="#F0F5FA"/>')
        elif r["peer_status"].startswith("Included"):
            color = "#0F766E"
        elif r["geo"] == "Prince Edward Island":
            color = "#B45309"
        else:
            color = "#64748B"
        draw_row(r, y, color)

    # Separate published aggregate band
    sep_y = top_pad + len(ordered) * row_h + 12
    parts.append(f'<line x1="12" y1="{sep_y:.1f}" x2="{w - 12}" y2="{sep_y:.1f}" stroke="#CBD2D9" stroke-width="1.2" stroke-dasharray="4,3"/>')
    parts.append(f'<text x="14" y="{sep_y + 12:.1f}" font-family="system-ui,-apple-system,Segoe UI,Arial,sans-serif" font-size="8.8" font-weight="600" fill="#52606D">Published aggregate (kept strictly separate; never summed with provinces)</text>')
    agg_y = sep_y + sep_h + 4
    parts.append(f'<rect x="8" y="{agg_y - 11:.1f}" width="{w - 16}" height="22" fill="#F8FAFC"/>')
    draw_row(agg, agg_y, "#334155")

    parts.append(
        f'<text x="14" y="{h - 12}" font-family="system-ui,-apple-system,Segoe UI,Arial,sans-serif" font-size="9" fill="#52606D">Colour key: Navy = Ontario (primary case); Teal = 4 continuous-CCSS peers (AB, BC, NS, SK); Amber = PEI (2022/2023 CCSS break); Slate = ICSS/ACS jurisdictions.</text>'
    )
    parts.append("</svg>")
    return "\n".join(parts)


def build_brief_html(summary: dict, fig1_svg: str, fig2_svg: str) -> str:
    """Build accessible two-page HTML/print briefing."""
    ont = summary["ontario_primary"]
    ch19 = summary["ontario_change_2019_2023"]
    ch20 = summary["ontario_sensitivity_2020_2023"]
    peer_ch = summary["ccss_peer_change_2019_2023"]
    peers = summary["ccss_peer_series"]

    # Breakdown table rows
    t1_rows = []
    for r in ont:
        yoy_rem = _fmt_signed_int(r["remand_yoy"]) if r["remand_yoy"] is not None else "—"
        yoy_pp = _fmt_signed_pct(r["remand_pct_yoy_pp"], 2, " pp") if r["remand_pct_yoy_pp"] is not None else "—"
        t1_rows.append(
            f"""<tr>
              <th scope="row">{r['period']}</th>
              <td class="num">{_fmt_int(r['remand'])}</td>
              <td class="num">{_fmt_int(r['sentenced'])}</td>
              <td class="num">{_fmt_int(r['other_custody'])}</td>
              <td class="num strong">{_fmt_int(r['custody'])}</td>
              <td class="num strong">{_fmt_pct(r['remand_pct'])}</td>
              <td class="num">{_fmt_pct(r['remand_pct_excl_other'])}</td>
              <td class="num">{yoy_rem}</td>
              <td class="num">{yoy_pp}</td>
              <td class="num">{_fmt_int(r['residual'])}</td>
              <td class="num sep-col">{_fmt_int(r['community'])}</td>
            </tr>"""
        )

    t1_rows.append(
        f"""<tr class="summary-row">
          <th scope="row">Change 2019/2020→2023/2024</th>
          <td class="num">{_fmt_signed_int(ch19['remand_diff'])}<br><span class="sub-pct">({_fmt_signed_pct(ch19['remand_pct_change'], 1)})</span></td>
          <td class="num">{_fmt_signed_int(ch19['sentenced_diff'])}<br><span class="sub-pct">({_fmt_signed_pct(ch19['sentenced_pct_change'], 1)})</span></td>
          <td class="num">{_fmt_signed_int(ch19['other_custody_diff'])}<br><span class="sub-pct">({_fmt_signed_pct(ch19['other_custody_pct_change'], 1)})</span></td>
          <td class="num strong">{_fmt_signed_int(ch19['custody_diff'])}<br><span class="sub-pct">({_fmt_signed_pct(ch19['custody_pct_change'], 1)})</span></td>
          <td class="num strong">{_fmt_signed_pct(ch19['remand_share_diff_pp'], 2, ' pp')}</td>
          <td class="num">{_fmt_signed_pct(ch19['remand_share_excl_other_diff_pp'], 2, ' pp')}</td>
          <td class="num">—</td>
          <td class="num">—</td>
          <td class="num">0</td>
          <td class="num sep-col">{_fmt_signed_int(ch19['community_diff'])}<br><span class="sub-pct">({_fmt_signed_pct(ch19['community_pct_change'], 1)})</span></td>
        </tr>"""
    )
    t1_rows.append(
        f"""<tr class="sensitivity-row">
          <th scope="row">Sensitivity 2020/2021→2023/2024</th>
          <td class="num">{_fmt_signed_int(ch20['remand_diff'])}<br><span class="sub-pct">({_fmt_signed_pct(ch20['remand_pct_change'], 1)})</span></td>
          <td class="num">{_fmt_signed_int(ch20['sentenced_diff'])}<br><span class="sub-pct">({_fmt_signed_pct(ch20['sentenced_pct_change'], 1)})</span></td>
          <td class="num">{_fmt_signed_int(ch20['other_custody_diff'])}<br><span class="sub-pct">({_fmt_signed_pct(ch20['other_custody_pct_change'], 1)})</span></td>
          <td class="num strong">{_fmt_signed_int(ch20['custody_diff'])}<br><span class="sub-pct">({_fmt_signed_pct(ch20['custody_pct_change'], 1)})</span></td>
          <td class="num strong">{_fmt_signed_pct(ch20['remand_share_diff_pp'], 2, ' pp')}</td>
          <td class="num">{_fmt_signed_pct(ch20['remand_share_excl_other_diff_pp'], 2, ' pp')}</td>
          <td class="num">—</td>
          <td class="num">—</td>
          <td class="num">0</td>
          <td class="num sep-col">{_fmt_signed_int(ch20['community_diff'])}<br><span class="sub-pct">({_fmt_signed_pct(ch20['community_pct_change'], 1)})</span></td>
        </tr>"""
    )

    return f"""<!DOCTYPE html>
<html lang="en-CA">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>How did the composition of adult custodial admissions change in Ontario? — Evidence Brief</title>
  <style>
    :root {{
      --navy: #1E3A5F;
      --teal: #0F766E;
      --amber: #B45309;
      --ink: #1F2933;
      --muted: #52606D;
      --border: #D9E2EC;
      --tint: #F4F7FA;
      --bg: #FFFFFF;
    }}
    * {{ box-sizing: border-box; }}
    html, body {{
      margin: 0;
      padding: 0;
      width: 100%;
      max-width: 100%;
      overflow-x: clip;
      background: var(--bg);
      color: var(--ink);
      font-family: system-ui, -apple-system, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
      font-size: 14px;
      line-height: 1.45;
    }}
    .skip-link {{
      position: absolute;
      left: -9999px;
      top: 0;
      background: var(--navy);
      color: #ffffff;
      padding: 8px 14px;
      z-index: 100;
      text-decoration: none;
      font-weight: 600;
    }}
    .skip-link:focus {{
      left: 12px;
      top: 12px;
      outline: 3px solid var(--amber);
    }}
    a {{ color: var(--navy); }}
    a:focus-visible, button:focus-visible, [tabindex]:focus-visible {{
      outline: 2.5px solid var(--amber);
      outline-offset: 2px;
    }}
    .brief-shell {{
      width: 100%;
      max-width: 1040px;
      margin: 0 auto;
      padding: 20px 24px 28px;
    }}
    .eyebrow, h1, h2, h3, p, .short-answer, .card, .question-box, footer {{
      overflow-wrap: break-word;
    }}
    .sub-pct {{
      font-size: 0.92em;
      color: var(--muted);
      font-weight: 500;
    }}
    .eyebrow {{
      font-size: 11px;
      letter-spacing: 0.08em;
      text-transform: uppercase;
      color: var(--muted);
      font-weight: 700;
      border-top: 3px solid var(--navy);
      padding-top: 8px;
      margin-bottom: 6px;
    }}
    h1 {{
      font-size: 24px;
      line-height: 1.2;
      margin: 0 0 10px;
      color: var(--ink);
      letter-spacing: -0.01em;
    }}
    h2 {{
      font-size: 15px;
      line-height: 1.25;
      margin: 14px 0 6px;
      color: var(--navy);
      border-bottom: 1px solid var(--border);
      padding-bottom: 3px;
    }}
    h3 {{
      font-size: 13px;
      line-height: 1.3;
      margin: 0 0 4px;
      color: var(--ink);
    }}
    p {{ margin: 0 0 8px; }}
    .short-answer {{
      background: var(--tint);
      border-left: 4px solid var(--navy);
      padding: 10px 14px;
      margin: 0 0 12px;
    }}
    .short-answer strong {{ color: var(--navy); }}
    .kpi-strip {{
      display: grid;
      grid-template-columns: repeat(4, minmax(0, 1fr));
      gap: 10px;
      margin: 0 0 12px;
    }}
    .kpi {{
      border: 1px solid var(--border);
      padding: 8px 10px;
      background: #ffffff;
    }}
    .kpi-label {{
      font-size: 10.5px;
      text-transform: uppercase;
      letter-spacing: 0.04em;
      color: var(--muted);
      font-weight: 600;
    }}
    .kpi-value {{
      font-size: 18px;
      font-weight: 700;
      color: var(--navy);
      font-variant-numeric: tabular-nums;
      margin: 2px 0;
    }}
    .kpi-note {{
      font-size: 11px;
      color: var(--muted);
      line-height: 1.3;
    }}
    .controls-bar {{
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: 8px;
      margin: 0 0 10px;
      padding: 8px 10px;
      border: 1px solid var(--border);
      background: #FAFBFD;
      font-size: 12px;
    }}
    .controls-bar button {{
      border: 1px solid var(--navy);
      background: #ffffff;
      color: var(--navy);
      padding: 4px 10px;
      font-size: 12px;
      font-weight: 600;
      cursor: pointer;
      border-radius: 3px;
    }}
    .controls-bar button[aria-pressed="true"] {{
      background: var(--navy);
      color: #ffffff;
    }}
    figure {{
      margin: 0 0 12px;
      border: 1px solid var(--border);
      padding: 6px;
      background: #ffffff;
    }}
    figcaption {{
      font-size: 11px;
      color: var(--muted);
      padding: 4px 6px 2px;
    }}
    .table-wrap {{
      width: 100%;
      max-width: 100%;
      overflow-x: auto;
      -webkit-overflow-scrolling: touch;
      margin: 6px 0 10px;
      border: 1px solid var(--border);
    }}
    table {{
      width: 100%;
      border-collapse: collapse;
      font-size: 11px;
      font-variant-numeric: tabular-nums;
    }}
    th, td {{
      padding: 4px 5px;
      border-bottom: 1px solid var(--border);
      text-align: left;
      vertical-align: top;
    }}
    thead th {{
      background: var(--tint);
      color: var(--ink);
      font-weight: 700;
      border-bottom: 1.5px solid var(--navy);
      white-space: nowrap;
    }}
    .num {{ text-align: right; white-space: nowrap; }}
    .strong {{ font-weight: 700; }}
    .sep-col {{ border-left: 2px solid var(--navy); background: #FAFBFD; }}
    tr.summary-row td, tr.summary-row th {{
      background: #F0F5FA;
      font-weight: 600;
      border-top: 1.5px solid var(--navy);
    }}
    tr.sensitivity-row td, tr.sensitivity-row th {{
      background: #FFFBF2;
      font-weight: 600;
    }}
    .two-col {{
      display: grid;
      grid-template-columns: repeat(2, minmax(0, 1fr));
      gap: 14px;
      margin: 6px 0 10px;
    }}
    .card {{
      border: 1px solid var(--border);
      padding: 9px 11px;
      background: #ffffff;
    }}
    .card ul {{
      margin: 4px 0 0 16px;
      padding: 0;
    }}
    .card li {{ margin-bottom: 4px; }}
    .question-box {{
      border: 1.5px solid var(--teal);
      background: #F2FAF9;
      padding: 9px 12px;
      margin: 8px 0 10px;
    }}
    .question-box strong {{ color: var(--teal); }}
    footer {{
      border-top: 1px solid var(--border);
      padding-top: 8px;
      margin-top: 10px;
      font-size: 11px;
      color: var(--muted);
    }}
    .sr-only {{
      position: absolute;
      width: 1px;
      height: 1px;
      overflow: hidden;
      clip: rect(0, 0, 0, 0);
      white-space: nowrap;
    }}
    .page-two {{ margin-top: 18px; }}
    @media (max-width: 720px) {{
      .brief-shell {{ padding: 14px 14px 20px; }}
      h1 {{ font-size: 20px; }}
      .kpi-strip {{ grid-template-columns: repeat(2, minmax(0, 1fr)); }}
      .two-col {{ grid-template-columns: 1fr; }}
    }}
    @media (max-width: 520px) {{
      .kpi-strip {{ grid-template-columns: 1fr; }}
    }}
    @page {{
      size: letter;
      margin: 0.42in 0.48in;
    }}
    @media print {{
      html, body {{
        font-size: 10pt;
        line-height: 1.32;
        background: #ffffff !important;
        -webkit-print-color-adjust: exact;
        print-color-adjust: exact;
      }}
      .brief-shell {{
        max-width: none;
        padding: 0;
        margin: 0;
      }}
      .screen-only {{ display: none !important; }}
      .eyebrow {{ font-size: 7.5pt; padding-top: 5px; margin-bottom: 4px; }}
      h1 {{ font-size: 16pt; margin-bottom: 6px; }}
      h2 {{ font-size: 10.5pt; margin: 8px 0 4px; padding-bottom: 2px; }}
      h3 {{ font-size: 9.2pt; margin: 0 0 3px; }}
      p {{ margin: 0 0 5px; font-size: 8.8pt; }}
      .short-answer {{ padding: 6px 10px; margin-bottom: 8px; }}
      .kpi-strip {{ gap: 6px; margin-bottom: 8px; }}
      .kpi {{ padding: 5px 7px; }}
      .kpi-label {{ font-size: 7pt; }}
      .kpi-value {{ font-size: 12.5pt; margin: 1px 0; }}
      .kpi-note {{ font-size: 7.3pt; }}
      figure {{ margin: 0 0 8px; padding: 3px; break-inside: avoid; }}
      figcaption {{ font-size: 7.5pt; padding: 2px 4px 1px; }}
      .table-wrap {{ overflow: visible; margin: 4px 0 6px; break-inside: avoid; }}
      table {{ font-size: 7.3pt; }}
      th, td {{ padding: 2.5px 3.5px; }}
      .page-two {{
        page-break-before: always;
        break-before: page;
        margin-top: 0;
      }}
      .two-col {{ gap: 9px; margin: 5px 0 7px; break-inside: avoid; }}
      .card {{ padding: 6px 8px; font-size: 8.4pt; }}
      .card li {{ margin-bottom: 2.5px; }}
      .question-box {{ padding: 6px 9px; margin: 6px 0 7px; font-size: 8.5pt; break-inside: avoid; }}
      footer {{ font-size: 7.4pt; padding-top: 5px; margin-top: 6px; }}
    }}
  </style>
</head>
<body>
  <a class="skip-link" href="#main-content">Skip to main content</a>
  <div class="brief-shell">
    <header>
      <div class="eyebrow">Evidence Brief &middot; Adult Correctional Admissions &middot; Ontario (2019/2020–2023/2024)</div>
      <h1>How did the composition of adult custodial admissions change in Ontario?</h1>
    </header>

    <main id="main-content">
      <section class="page-one" aria-label="Headline finding, paired chart, and annual breakdown">
        <div class="short-answer">
          <strong>Short answer:</strong> In 2023/2024, Ontario recorded <strong>42,045</strong> remand admissions out of <strong>72,299</strong> total custodial admissions, a remand share of <strong>58.15%</strong>—up <strong>+4.83 percentage points</strong> from <strong>53.32%</strong> in 2019/2020. Yet the number of remand admissions <strong>fell by 584 (−1.37%)</strong> over the same period. Remand counts and remand share moved in opposite directions because non-remand admissions contracted far more sharply: sentenced admissions dropped by <strong>5,251 (−29.46%)</strong> and other custodial statuses fell by <strong>1,810 (−9.29%)</strong>, shrinking the custodial denominator by <strong>7,645 (−9.56%)</strong>.
        </div>

        <div class="controls-bar screen-only" role="region" aria-label="Interactive baseline comparison">
          <span><strong>Compare baseline in summary cards:</strong></span>
          <button type="button" id="btn-base-2019" aria-pressed="true">Primary baseline: 2019/2020→2023/2024</button>
          <button type="button" id="btn-base-2020" aria-pressed="false">Sensitivity baseline: 2020/2021→2023/2024</button>
          <span id="baseline-status" aria-live="polite" style="color:var(--muted);">Showing pre-pandemic CCSS baseline (2019/2020).</span>
        </div>

        <div class="kpi-strip" aria-label="Headline figures">
          <div class="kpi">
            <div class="kpi-label">Remand admissions (2023/2024)</div>
            <div class="kpi-value" id="kpi-remand">42,045</div>
            <div class="kpi-note" id="kpi-remand-note">−584 (−1.37%) vs 2019/2020</div>
          </div>
          <div class="kpi">
            <div class="kpi-label">Total custodial admissions</div>
            <div class="kpi-value" id="kpi-custody">72,299</div>
            <div class="kpi-note" id="kpi-custody-note">−7,645 (−9.56%) vs 2019/2020</div>
          </div>
          <div class="kpi">
            <div class="kpi-label">Published remand share</div>
            <div class="kpi-value" id="kpi-share">58.15%</div>
            <div class="kpi-note" id="kpi-share-note">+4.83 pp vs 53.32% (Remand ÷ Total custody)</div>
          </div>
          <div class="kpi">
            <div class="kpi-label">Sentenced admissions</div>
            <div class="kpi-value" id="kpi-sentenced">12,571</div>
            <div class="kpi-note" id="kpi-sentenced-note">−5,251 (−29.46%) vs 2019/2020</div>
          </div>
        </div>

        <figure>
          {fig1_svg}
          <figcaption><strong>Figure 1.</strong> Ontario adult custodial admission counts (Panel A) and remand shares (Panel B), 2019/2020–2023/2024. The dashed diagnostic series in Panel B excludes <em>Other custodial statuses</em> from the denominator and answers a narrower question (remand share among remand and sentenced entries only). Complete underlying values appear in Table 1.</figcaption>
        </figure>

        <h2>Table 1. Ontario adult custodial admissions and remand share, 2019/2020–2023/2024</h2>
        <div class="table-wrap" tabindex="0" role="region" aria-label="Table 1: Ontario annual custodial admissions and separate community admissions">
          <table>
            <thead>
              <tr>
                <th scope="col">Fiscal year</th>
                <th scope="col" class="num">Remand</th>
                <th scope="col" class="num">Sentenced</th>
                <th scope="col" class="num">Other custodial</th>
                <th scope="col" class="num">Total custody</th>
                <th scope="col" class="num">Remand share</th>
                <th scope="col" class="num">Excl. other*</th>
                <th scope="col" class="num">Remand YoY</th>
                <th scope="col" class="num">Share YoY</th>
                <th scope="col" class="num">Residual</th>
                <th scope="col" class="num sep-col">Community&dagger;</th>
              </tr>
            </thead>
            <tbody>
              {''.join(t1_rows)}
            </tbody>
          </table>
        </div>
        <p style="font-size:10.5px;color:var(--muted);margin-bottom:0;">
          <em>Notes:</em> Units are admission events per fiscal year (April 1–March 31). Shares are computed at full floating-point precision before rounding to two decimal places; <code>Residual = Total custody − Remand − Sentenced − Other custodial statuses</code> (zero in every Ontario year). *Diagnostic share = <code>100 × Remand / (Remand + Sentenced)</code>, answering a distinct question excluding temporary detentions, lock-ups, parole and immigration holds. &dagger;<code>Total community admissions</code> (probation, conditional sentences, and other community programmes) are shown strictly separately and are never added to custodial admissions.
        </p>
      </section>

      <section class="page-two" aria-label="Mechanics, sensitivity, context, workload implications, and limitations">
        <h2>Why counts and shares diverged—and how baseline and denominator choices matter</h2>
        <div class="two-col">
          <div class="card">
            <h3>Denominator mechanics and consecutive-year reversals</h3>
            <p>A percentage share rises whenever its numerator falls more slowly—or grows faster—than its denominator. Between 2019/2020 and 2023/2024, Ontario’s remand admissions declined by 1.37%, whereas total custodial admissions fell nearly seven times faster (−9.56%), driven primarily by a 29.46% drop in sentenced admissions.</p>
            <p style="margin-bottom:0;">Opposite-sign shifts also occurred across consecutive years: in 2020/2021 (pandemic onset), remand fell by <strong>12,298 (−28.85%)</strong> while remand share <strong>rose +2.75 pp</strong> (to 56.08%) because sentenced entries nearly halved (−49.39%). In 2021/2022, remand edged <strong>up +177 (+0.58%)</strong> while share <strong>fell −1.28 pp</strong> (to 54.80%) as sentenced (+10.37%) and other custodial (+3.21%) admissions rebounded faster.</p>
          </div>
          <div class="card">
            <h3>Sensitivity: 2020/2021 baseline and alternative denominator</h3>
            <ul>
              <li><strong>Baseline shift (2020/2021→2023/2024):</strong> Starting from the pandemic trough reverses the remand count direction from <strong>−584 (−1.37%)</strong> to <strong>+11,714 (+38.62%)</strong> and narrows the share gain to <strong>+2.08 pp</strong> (56.08%→58.15%). Counts and share move in the same upward direction because the baseline captures pandemic recovery rather than net change from pre-pandemic levels.</li>
              <li><strong>Excluding <em>Other custodial statuses</em>:</strong> Remand’s share of <code>Remand + Sentenced</code> rose <strong>+6.46 pp</strong> (70.52%→76.98%) from 2019/2020, but was essentially flat (<strong>−0.10 pp</strong>, 77.08%→76.98%) from 2020/2021 because remand (+38.6%) and sentenced (+39.4%) rebounded at almost identical rates while other custody grew more slowly (+20.0%).</li>
            </ul>
          </div>
        </div>

        <figure>
          {fig2_svg}
          <figcaption><strong>Figure 2.</strong> Panel A shows Ontario’s longer series (2000/2001–2023/2024) with disconnected lines across the 2003/2004 (ICSS) and 2019/2020 (CCSS, Note 9) breaks. In 2019/2020, Ontario added legal hold types to <em>Other custodial statuses</em> (jumping from 4,782 to 19,493), making a continuous trend across 2018/2019→2019/2020 invalid. Panel B compares Ontario with the four provinces continuously on CCSS from 2019/2020 to 2023/2024 (Alberta, British Columbia, Nova Scotia, Saskatchewan), calculated as the ratio of summed counts: peer remand events fell −8.98% (39,630→36,071) while peer share rose +7.16 pp (57.26%→64.41%).</figcaption>
        </figure>

        <div class="two-col">
          <div class="card">
            <h3>Implications for interpreting correctional workload</h3>
            <ul>
              <li><strong>Do not infer inflow growth from share alone:</strong> A 4.83 pp rise in remand share does not mean Ontario facilities processed more remand entries than in 2019/2020; total custodial intake was 7,645 events lower and remand intake 584 events lower.</li>
              <li><strong>Composition still reshapes operational demand:</strong> Nearly three in five custodial admissions (58.15%) are now remand entries, which require rapid intake screening, bail-court scheduling, transport and short-term housing—different pressures from sentenced admissions, which declined by nearly 30%.</li>
              <li><strong>Track community supervision separately:</strong> Ontario community admissions grew +11.20% (29,409→32,704) over 2019/2020–2023/2024, signalling higher non-custodial supervision volume alongside lower custodial intake.</li>
            </ul>
          </div>
          <div class="card">
            <h3>Data limitations and scope boundaries</h3>
            <ul>
              <li><strong>Events, not unique people (Note 16):</strong> Each entry or status transfer (e.g., remand to sentenced custody) counts as an admission; one person can contribute multiple admissions in a fiscal year.</li>
              <li><strong>Provincial/territorial scope only:</strong> Excludes federal penitentiary admissions (sentences of two years or more), except federal inmates temporarily held prior to transfer (Note 3).</li>
              <li><strong>No causal or individual-level inference:</strong> Five annual aggregate totals support descriptive decomposition, not causal attribution of pandemic disruptions, bail policy decisions, judicial practice, length of stay, recidivism or programme effectiveness.</li>
              <li><strong>Inter-jurisdictional caution (Notes 2, 4, 6, 7, 9):</strong> Survey transitions (Ontario 2019/2020; PEI 2022/2023) and operational definitions restrict direct provincial comparisons.</li>
            </ul>
          </div>
        </div>

        <div class="question-box">
          <strong>One question requiring additional evidence:</strong> <em>Did Ontario’s average daily remand population and median time spent on remand increase between 2019/2020 and 2023/2024 even though annual remand admission events stayed slightly below 2019/2020 levels?</em> Because Table 35-10-0014-01 measures admission flows (entries) rather than custodial stock or duration, answering this requires pairing admission counts with average daily custody counts (Statistics Canada Table 35-10-0154-01) and episode-duration or release microdata.
        </div>

        <footer>
          <strong>Source &amp; attribution:</strong> Adapted from Statistics Canada, <em>Adult admissions to correctional services, 2000/2001–2023/2024</em>, <a href="{STATCAN_TABLE_URL}">Table 35-10-0014-01</a> (retrieved 20 December 2026), under the <a href="{STATCAN_LICENCE_URL}">Statistics Canada Open Licence</a>. All derived shares, differences and peer-group ratios are independent calculations; no endorsement by Statistics Canada is implied. Key source notes: Notes 1–4 (survey coverage &amp; national aggregate), Note 9 (Ontario 2003/2004 ICSS &amp; 2019/2020 CCSS/legal hold breaks), Notes 16–21 (admission event and status definitions). Full documentation: <a href="../METHODS.md">METHODS.md</a>, <a href="methods_and_national_appendix.html">Methods &amp; National Context Appendix</a>, and <a href="../DATA_SOURCES.md">DATA_SOURCES.md</a>.
        </footer>
      </section>
    </main>
  </div>

  <script>
    (function () {{
      var b19 = document.getElementById("btn-base-2019");
      var b20 = document.getElementById("btn-base-2020");
      if (!b19 || !b20) return;
      var views = {{
        "2019": {{
          remand: "−584 (−1.37%) vs 2019/2020",
          custody: "−7,645 (−9.56%) vs 2019/2020",
          share: "+4.83 pp vs 53.32% (Remand ÷ Total custody)",
          sentenced: "−5,251 (−29.46%) vs 2019/2020",
          status: "Showing pre-pandemic CCSS baseline (2019/2020): remand count fell while remand share rose."
        }},
        "2020": {{
          remand: "+11,714 (+38.62%) vs 2020/2021",
          custody: "+18,212 (+33.67%) vs 2020/2021",
          share: "+2.08 pp vs 56.08% (Remand ÷ Total custody)",
          sentenced: "+3,551 (+39.37%) vs 2020/2021",
          status: "Showing pandemic-trough sensitivity baseline (2020/2021): both remand count and remand share rose."
        }}
      }};
      function select(key) {{
        var v = views[key];
        document.getElementById("kpi-remand-note").textContent = v.remand;
        document.getElementById("kpi-custody-note").textContent = v.custody;
        document.getElementById("kpi-share-note").textContent = v.share;
        document.getElementById("kpi-sentenced-note").textContent = v.sentenced;
        document.getElementById("baseline-status").textContent = v.status;
        b19.setAttribute("aria-pressed", key === "2019" ? "true" : "false");
        b20.setAttribute("aria-pressed", key === "2020" ? "true" : "false");
      }}
      b19.addEventListener("click", function () {{ select("2019"); }});
      b20.addEventListener("click", function () {{ select("2020"); }});
    }})();
  </script>
</body>
</html>
"""


def build_appendix_html(summary: dict, fig3_svg: str) -> str:
    """Build accessible HTML Methods and National Context Appendix."""
    cov = summary["national_coverage"]
    peer_series = summary["ccss_peer_series"]
    peer_ch = summary["ccss_peer_change_2019_2023"]
    agg_series = summary["published_aggregate_primary"]
    agg_ch = summary["published_aggregate_change_2019_2023"]
    agg_audit = summary["aggregate_audit"]
    exceptions = summary["reconciliation_exceptions"]
    absent = summary["absent_core_rows"]
    zeros = summary["reported_zero_custodial"]
    notes = summary["metadata_notes"]

    cov_rows = []
    for r in cov:
        row_cls = "agg-row" if r["is_aggregate"] else ("ont-row" if r["geo"] == "Ontario" else "")
        cov_rows.append(
            f"""<tr class="{row_cls}">
              <th scope="row">{_esc(r['geo'])}</th>
              <td class="num">{r['custody_years_24']}/24</td>
              <td class="num">{r['complete_components_24']}/24</td>
              <td class="num">{r['community_years_24']}/24</td>
              <td class="num">{r['complete_2019_2024']}/5</td>
              <td>{_esc(r['regime_2019_2024'])}</td>
              <td>{_esc(r['notes'])}</td>
              <td><strong>{_esc(r['peer_status'])}</strong></td>
              <td>{_esc(r['peer_reason'])}</td>
            </tr>"""
        )

    peer_rows = []
    for p_row, a_row in zip(peer_series, agg_series):
        peer_rows.append(
            f"""<tr>
              <th scope="row">{p_row['period']}</th>
              <td class="num">{_fmt_int(p_row['remand'])}</td>
              <td class="num">{_fmt_int(p_row['sentenced'])}</td>
              <td class="num">{_fmt_int(p_row['other_custody'])}</td>
              <td class="num strong">{_fmt_int(p_row['custody'])}</td>
              <td class="num strong">{_fmt_pct(p_row['remand_pct'])}</td>
              <td class="num sep-col">{_fmt_int(a_row['remand'])}</td>
              <td class="num">{_fmt_int(a_row['custody'])}</td>
              <td class="num">{_fmt_pct(a_row['remand_pct'])}</td>
            </tr>"""
        )
    peer_rows.append(
        f"""<tr class="summary-row">
          <th scope="row">Change 2019/2020→2023/2024</th>
          <td class="num">{_fmt_signed_int(peer_ch['remand_diff'])} ({_fmt_signed_pct(peer_ch['remand_pct_change'], 1)})</td>
          <td class="num">{_fmt_signed_int(peer_ch['sentenced_diff'])} ({_fmt_signed_pct(peer_ch['sentenced_pct_change'], 1)})</td>
          <td class="num">{_fmt_signed_int(peer_ch['other_custody_diff'])} ({_fmt_signed_pct(peer_ch['other_custody_pct_change'], 1)})</td>
          <td class="num strong">{_fmt_signed_int(peer_ch['custody_diff'])} ({_fmt_signed_pct(peer_ch['custody_pct_change'], 1)})</td>
          <td class="num strong">{_fmt_signed_pct(peer_ch['remand_share_diff_pp'], 2, ' pp')}</td>
          <td class="num sep-col">{_fmt_signed_int(agg_ch['remand_diff'])} ({_fmt_signed_pct(agg_ch['remand_pct_change'], 1)})</td>
          <td class="num">{_fmt_signed_int(agg_ch['custody_diff'])} ({_fmt_signed_pct(agg_ch['custody_pct_change'], 1)})</td>
          <td class="num">{_fmt_signed_pct(agg_ch['remand_share_diff_pp'], 2, ' pp')}</td>
        </tr>"""
    )

    # Aggregate omission years (where fewer than 13 jurisdictions reported custody)
    omission_rows = []
    for a in agg_audit:
        if a["missing_custody_jurisdictions"] or a["missing_other_custody_jurisdictions"]:
            omission_rows.append(
                f"""<tr>
                  <th scope="row">{a['period']}</th>
                  <td class="num">{a['reporting_jurisdictions_count']}/13</td>
                  <td class="num">{_fmt_int(a['published_custody'])}</td>
                  <td class="num">{_fmt_int(a['diff_custody'])}</td>
                  <td>{_esc(', '.join(a['missing_custody_jurisdictions']) or 'None')}</td>
                  <td>{_esc(', '.join(a['missing_other_custody_jurisdictions']) or 'None')}</td>
                </tr>"""
            )

    # Reconciliation exceptions summary grouped by jurisdiction
    exc_by_geo: dict[str, list[dict]] = {}
    for ex in exceptions:
        exc_by_geo.setdefault(ex["geo"], []).append(ex)
    exc_rows = []
    for geo, items in sorted(exc_by_geo.items()):
        statuses = sorted({i["reconciliation_status"] for i in items})
        periods_txt = ", ".join(i["period"] for i in items)
        exc_rows.append(
            f"""<tr>
              <th scope="row">{_esc(geo)}</th>
              <td class="num">{len(items)}</td>
              <td>{_esc(', '.join(statuses))}</td>
              <td>{_esc(periods_txt)}</td>
            </tr>"""
        )

    # Key metadata notes table (Notes 1-4, 5-12, 14-21, 25-29)
    key_note_ids = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 14, 15, 16, 17, 18, 19, 20, 21, 26, 27, 28]
    note_rows = []
    for nid in key_note_ids:
        if nid in notes:
            note_rows.append(
                f"""<tr>
                  <th scope="row" class="num">{nid}</th>
                  <td>{_esc(notes[nid])}</td>
                </tr>"""
            )

    return f"""<!DOCTYPE html>
<html lang="en-CA">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Methods and National Context Appendix — Canadian Corrections Research</title>
  <style>
    :root {{
      --navy: #1E3A5F;
      --teal: #0F766E;
      --amber: #B45309;
      --ink: #1F2933;
      --muted: #52606D;
      --border: #D9E2EC;
      --tint: #F4F7FA;
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      background: #ffffff;
      color: var(--ink);
      font-family: system-ui, -apple-system, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
      font-size: 14px;
      line-height: 1.5;
    }}
    .skip-link {{
      position: absolute;
      left: -9999px;
      background: var(--navy);
      color: #ffffff;
      padding: 8px 14px;
      text-decoration: none;
    }}
    .skip-link:focus {{ left: 12px; top: 12px; outline: 3px solid var(--amber); }}
    a {{ color: var(--navy); }}
    a:focus-visible, [tabindex]:focus-visible {{ outline: 2.5px solid var(--amber); outline-offset: 2px; }}
    .wrap {{ max-width: 1060px; margin: 0 auto; padding: 24px; }}
    .eyebrow {{
      font-size: 11px;
      letter-spacing: 0.08em;
      text-transform: uppercase;
      color: var(--muted);
      font-weight: 700;
      border-top: 3px solid var(--navy);
      padding-top: 8px;
      margin-bottom: 6px;
    }}
    nav.toc {{
      display: flex;
      flex-wrap: wrap;
      gap: 12px;
      padding: 10px 12px;
      background: var(--tint);
      border: 1px solid var(--border);
      margin: 12px 0 18px;
      font-size: 12.5px;
    }}
    h1 {{ font-size: 24px; margin: 0 0 8px; }}
    h2 {{ font-size: 17px; color: var(--navy); border-bottom: 1.5px solid var(--border); padding-bottom: 4px; margin: 24px 0 10px; }}
    .table-wrap {{ overflow-x: auto; border: 1px solid var(--border); margin: 10px 0 16px; }}
    table {{ width: 100%; border-collapse: collapse; font-size: 12px; font-variant-numeric: tabular-nums; }}
    th, td {{ padding: 6px 8px; border-bottom: 1px solid var(--border); text-align: left; vertical-align: top; }}
    thead th {{ background: var(--tint); border-bottom: 1.5px solid var(--navy); font-weight: 700; }}
    .num {{ text-align: right; white-space: nowrap; }}
    .strong {{ font-weight: 700; }}
    .sep-col {{ border-left: 2px solid var(--navy); background: #FAFBFD; }}
    tr.ont-row {{ background: #F0F5FA; }}
    tr.agg-row {{ background: #F8FAFC; border-top: 2px solid var(--navy); }}
    tr.summary-row td, tr.summary-row th {{ background: #F0F5FA; font-weight: 600; border-top: 1.5px solid var(--navy); }}
    figure {{ margin: 12px 0 16px; border: 1px solid var(--border); padding: 8px; }}
    figcaption {{ font-size: 11.5px; color: var(--muted); padding: 6px 4px 2px; }}
    .callout {{ border-left: 4px solid var(--navy); background: var(--tint); padding: 10px 14px; margin: 10px 0 14px; }}
    footer {{ border-top: 1px solid var(--border); margin-top: 24px; padding-top: 10px; font-size: 12px; color: var(--muted); }}
    @media (max-width: 680px) {{ .wrap {{ padding: 14px; }} h1 {{ font-size: 20px; }} }}
  </style>
</head>
<body>
  <a class="skip-link" href="#main-content">Skip to main content</a>
  <div class="wrap">
    <header>
      <div class="eyebrow">Methods &amp; National Context Appendix &middot; Statistics Canada Table 35-10-0014-01</div>
      <h1>Coverage, methodological breaks, reconciliation audit, and national context</h1>
      <p>Companion technical appendix to the <a href="ontario_custodial_admissions_brief.html">Ontario Evidence Brief</a> (also available as a <a href="ontario_custodial_admissions_brief.pdf">two-page PDF</a>) and canonical <a href="../METHODS.md">METHODS.md</a>.</p>
      <nav class="toc" aria-label="Appendix sections">
        <a href="#coverage">1. Jurisdiction coverage &amp; peer eligibility</a>
        <a href="#balanced">2. Balanced 4-province CCSS peer group</a>
        <a href="#aggregate">3. Published aggregate audit (Note 4)</a>
        <a href="#reconciliation">4. Reconciliation &amp; missingness exceptions</a>
        <a href="#notes">5. Source metadata notes</a>
      </nav>
    </header>

    <main id="main-content">
      <section id="coverage">
        <h2>1. Jurisdiction coverage and balanced-comparison eligibility</h2>
        <div class="callout">
          <strong>Why a 24-year national panel cannot be pooled without breaks:</strong> Across 2000/2001–2023/2024, almost every jurisdiction transitioned across survey instruments (ACS &rarr; ICSS &rarr; CCSS) or experienced multi-year missing periods (Alberta, PEI, New Brunswick, British Columbia, Newfoundland and Labrador, Northwest Territories, Nunavut). Within the 2019/2020–2023/2024 primary window, all 13 individual jurisdictions publish numeric custodial cells, but only <strong>five provinces</strong>—<strong>Ontario</strong> plus the four peer provinces (<strong>Alberta, British Columbia, Nova Scotia, Saskatchewan</strong>)—reported continuously under CCSS with complete non-zero components and no mid-period survey transition.
        </div>

        <figure>
          {fig3_svg}
          <figcaption><strong>Figure A1.</strong> Remand share in 2019/2020 vs 2023/2024 across all 13 provinces and territories, with the published <em>Provinces and territories</em> aggregate shown strictly separately at the bottom.</figcaption>
        </figure>

        <div class="table-wrap" tabindex="0" role="region" aria-label="Jurisdiction coverage and peer inclusion table">
          <table>
            <thead>
              <tr>
                <th scope="col">Jurisdiction</th>
                <th scope="col" class="num">Custody (24y)</th>
                <th scope="col" class="num">All 4 cust. (24y)</th>
                <th scope="col" class="num">Community (24y)</th>
                <th scope="col" class="num">Complete (19–24)</th>
                <th scope="col">Survey regime (2019/2020–2023/2024)</th>
                <th scope="col">Notes</th>
                <th scope="col">Comparison status</th>
                <th scope="col">Documented rationale</th>
              </tr>
            </thead>
            <tbody>
              {''.join(cov_rows)}
            </tbody>
          </table>
        </div>
      </section>

      <section id="balanced">
        <h2>2. Balanced 4-province CCSS peer comparison vs separate published aggregate</h2>
        <p>The balanced peer series sums raw admission counts across <strong>Alberta, British Columbia, Nova Scotia and Saskatchewan</strong> and calculates remand share strictly as the <strong>ratio of summed counts</strong> (<code>100 × sum(Remand) / sum(Total custodial admissions)</code>), never as an unweighted average of provincial percentages. The published <em>Provinces and territories</em> aggregate is displayed strictly separately to the right of the divider and is never summed with provinces.</p>
        <div class="table-wrap" tabindex="0" role="region" aria-label="Balanced CCSS peer group and published aggregate comparison">
          <table>
            <thead>
              <tr>
                <th scope="col">Fiscal year</th>
                <th scope="col" class="num">4-peer Remand</th>
                <th scope="col" class="num">4-peer Sentenced</th>
                <th scope="col" class="num">4-peer Other</th>
                <th scope="col" class="num">4-peer Total custody</th>
                <th scope="col" class="num">4-peer Share</th>
                <th scope="col" class="num sep-col">Published agg. Remand</th>
                <th scope="col" class="num">Published agg. Custody</th>
                <th scope="col" class="num">Published agg. Share</th>
              </tr>
            </thead>
            <tbody>
              {''.join(peer_rows)}
            </tbody>
          </table>
        </div>
        <p>In the balanced four-province CCSS peer group, summed remand admissions fell by <strong>3,559 (−8.98%)</strong> while summed total custodial admissions fell by <strong>13,214 (−19.09%)</strong>, raising the peer remand share by <strong>+7.16 percentage points</strong> (57.26% to 64.41%). This mirrors Ontario’s opposite-sign pattern (remand −1.37%, share +4.83 pp), though inter-jurisdictional operational differences (Note 2) and Nova Scotia’s federal court-hold classification (Note 7) still warrant caution.</p>
      </section>

      <section id="aggregate">
        <h2>3. Published aggregate coverage audit (Note 4)</h2>
        <p>Across all 24 fiscal years, the published <em>Provinces and territories</em> custodial total equals the exact sum of the jurisdictions reporting in that year (<code>diff_custody = 0</code> in every year). However, because non-reporting jurisdictions are omitted from the published total (Note 4), national totals before 2018/2019 reflect changing geographic coverage rather than a constant Canada-wide denominator:</p>
        <div class="table-wrap" tabindex="0" role="region" aria-label="Years where published aggregate omits jurisdictions or components">
          <table>
            <thead>
              <tr>
                <th scope="col">Fiscal year</th>
                <th scope="col" class="num">Reporting cust.</th>
                <th scope="col" class="num">Published custody</th>
                <th scope="col" class="num">Published − sum</th>
                <th scope="col">Jurisdictions missing Total custody</th>
                <th scope="col">Jurisdictions missing Other custodial</th>
              </tr>
            </thead>
            <tbody>
              {''.join(omission_rows)}
            </tbody>
          </table>
        </div>
      </section>

      <section id="reconciliation">
        <h2>4. Reconciliation exceptions, absent rows, and reported zeroes</h2>
        <p>Across all <strong>336</strong> area-period rows (14 geographies &times; 24 fiscal years), there are <strong>zero</strong> rows where all four custodial measures are present and fail to reconcile (<code>Total custody − Remand − Sentenced − Other custodial = 0</code> in all 284 complete rows). The remaining <strong>52</strong> area-period exceptions arise entirely from missing custodial series (12 rows where all four custodial measures are <code>..</code>; 40 rows where <em>Other custodial statuses</em> is unavailable while total, remand and sentenced are reported—and in every one of those 40 rows, <code>Total custody = Remand + Sentenced</code> exactly):</p>
        <div class="table-wrap" tabindex="0" role="region" aria-label="Reconciliation exceptions by jurisdiction">
          <table>
            <thead>
              <tr>
                <th scope="col">Jurisdiction</th>
                <th scope="col" class="num">Exception rows</th>
                <th scope="col">Status type</th>
                <th scope="col">Fiscal years</th>
              </tr>
            </thead>
            <tbody>
              {''.join(exc_rows)}
            </tbody>
          </table>
        </div>
        <ul>
          <li><strong>Absent rows vs <code>STATUS=".."</code>:</strong> Exactly <strong>{len(absent)}</strong> core measure cells are physically absent from <code>35100014.csv</code> (all 15 are Nunavut <em>Other custodial statuses</em> from 2000/2001 to 2014/2015), whereas 169 published rows carry explicit <code>STATUS=".."</code>. Both are preserved as SQL <code>NULL</code> / missing and never coerced to zero.</li>
          <li><strong>Reported zeroes vs metadata notes:</strong> Exactly <strong>{len(zeros)}</strong> custodial cells carry a literal numeric <code>0</code> in <code>35100014.csv</code>—all in <em>Other custodial statuses</em> (Alberta 2005/2006–2011/2012, Northwest Territories 2016/2017–2023/2024, Nunavut 2019/2020–2023/2024, PEI 2014/2015–2016/2017, Yukon 2018/2019). Notably, Notes 11, 14 and 15 describe <em>Other custodial statuses</em> as unavailable for those respective spans in Alberta, Northwest Territories and Nunavut; retaining literal zeroes while flagging these notes prevents confusing administrative unavailability with zero true events.</li>
        </ul>
      </section>

      <section id="notes">
        <h2>5. Verbatim Statistics Canada metadata notes (Table 35-10-0014-01)</h2>
        <div class="table-wrap" tabindex="0" role="region" aria-label="Statistics Canada metadata notes">
          <table>
            <thead>
              <tr>
                <th scope="col" class="num">Note</th>
                <th scope="col">Official note text (from <code>35100014_MetaData.csv</code>)</th>
              </tr>
            </thead>
            <tbody>
              {''.join(note_rows)}
            </tbody>
          </table>
        </div>
      </section>
    </main>

    <footer>
      Adapted from Statistics Canada, <em>Adult admissions to correctional services, 2000/2001–2023/2024</em>, <a href="{STATCAN_TABLE_URL}">Table 35-10-0014-01</a>, under the <a href="{STATCAN_LICENCE_URL}">Statistics Canada Open Licence</a>. Independent calculations; no endorsement is implied.
    </footer>
  </div>
</body>
</html>
"""


def find_headless_browser() -> str | None:
    """Locate a local Chromium, Chrome, or Edge executable for offline print-to-PDF rendering."""
    candidates = [
        shutil.which("chrome"),
        shutil.which("google-chrome"),
        shutil.which("chromium"),
        shutil.which("chromium-browser"),
        shutil.which("msedge"),
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
        "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
        "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
    ]
    for cand in candidates:
        if cand and Path(cand).is_file():
            return str(Path(cand))
    return None


def count_pdf_pages(pdf_path: Path) -> int:
    """Count pages in a PDF using its /Type /Page object entries (stdlib-only)."""
    raw = pdf_path.read_bytes()
    # Match '/Type /Page' not followed by 's' (excludes '/Type /Pages')
    matches = re.findall(rb"/Type\s*/Page\b(?!s)", raw)
    return len(matches)


def render_pdf_and_preview(
    browser: str,
    brief_html: Path,
    pdf_path: Path,
    fig1_svg_path: Path,
    preview_png_path: Path,
) -> tuple[bool, int | None, bool]:
    """Render two-page PDF from brief_html and PNG preview from Figure 1 SVG."""
    pdf_ok = False
    pdf_pages: int | None = None
    png_ok = False

    with tempfile.TemporaryDirectory() as user_data:
        brief_uri = brief_html.resolve().as_uri()
        cmd_pdf = [
            browser,
            "--headless=new",
            "--disable-gpu",
            "--no-first-run",
            "--no-default-browser-check",
            f"--user-data-dir={user_data}",
            "--no-pdf-header-footer",
            f"--print-to-pdf={pdf_path.resolve()}",
            brief_uri,
        ]
        res = subprocess.run(cmd_pdf, capture_output=True, text=True, timeout=60)
        if res.returncode == 0 and pdf_path.is_file() and pdf_path.stat().st_size > 1000:
            pdf_ok = True
            pdf_pages = count_pdf_pages(pdf_path)

        # Render standalone crisp PNG preview of Figure 1 SVG via a minimal HTML wrapper
        preview_html = Path(user_data) / "preview_fig1.html"
        svg_text = fig1_svg_path.read_text(encoding="utf-8")
        preview_html.write_text(
            f"""<!DOCTYPE html><html><head><meta charset="utf-8"><style>
            html,body{{margin:0;padding:0;background:#ffffff;width:940px;height:358px;overflow:hidden;}}
            </style></head><body>{svg_text}</body></html>""",
            encoding="utf-8",
        )
        cmd_png = [
            browser,
            "--headless=new",
            "--disable-gpu",
            "--no-first-run",
            "--no-default-browser-check",
            "--hide-scrollbars",
            "--force-device-scale-factor=2",
            "--window-size=940,358",
            f"--user-data-dir={os.path.join(user_data, 'png')}",
            f"--screenshot={preview_png_path.resolve()}",
            preview_html.resolve().as_uri(),
        ]
        res_png = subprocess.run(cmd_png, capture_output=True, text=True, timeout=60)
        if res_png.returncode == 0 and preview_png_path.is_file() and preview_png_path.stat().st_size > 1000:
            png_ok = True

    return pdf_ok, pdf_pages, png_ok


def generate_reports(summary: dict, reports_dir: Path, render_pdf: bool = True) -> dict:
    """Write all SVG figures, accessible HTML documents, and optional PDF/PNG renders."""
    reports_dir.mkdir(exist_ok=True, parents=True)
    figures_dir = reports_dir / "figures"
    figures_dir.mkdir(exist_ok=True, parents=True)

    fig1_svg = build_paired_figure_svg(summary)
    fig2_svg = build_context_figure_svg(summary)
    fig3_svg = build_national_overview_svg(summary)

    fig1_path = figures_dir / "ontario_remand_count_vs_share.svg"
    fig2_path = figures_dir / "ontario_historical_and_peer_context.svg"
    fig3_path = figures_dir / "national_remand_share_overview.svg"
    fig1_path.write_text(fig1_svg, encoding="utf-8")
    fig2_path.write_text(fig2_svg, encoding="utf-8")
    fig3_path.write_text(fig3_svg, encoding="utf-8")

    brief_html = reports_dir / "ontario_custodial_admissions_brief.html"
    appendix_html = reports_dir / "methods_and_national_appendix.html"
    brief_html.write_text(build_brief_html(summary, fig1_svg, fig2_svg), encoding="utf-8")
    appendix_html.write_text(build_appendix_html(summary, fig3_svg), encoding="utf-8")

    info: dict = {
        "brief_html": str(brief_html),
        "appendix_html": str(appendix_html),
        "fig1_svg": str(fig1_path),
        "fig2_svg": str(fig2_path),
        "fig3_svg": str(fig3_path),
        "pdf_path": None,
        "pdf_pages": None,
        "preview_png": None,
        "renderer": None,
    }

    if render_pdf:
        browser = find_headless_browser()
        if browser:
            pdf_path = reports_dir / "ontario_custodial_admissions_brief.pdf"
            png_path = figures_dir / "ontario_remand_count_vs_share.png"
            pdf_ok, pdf_pages, png_ok = render_pdf_and_preview(
                browser, brief_html, pdf_path, fig1_path, png_path
            )
            info["renderer"] = Path(browser).name
            if pdf_ok:
                info["pdf_path"] = str(pdf_path)
                info["pdf_pages"] = pdf_pages
            if png_ok:
                info["preview_png"] = str(png_path)

    return info
