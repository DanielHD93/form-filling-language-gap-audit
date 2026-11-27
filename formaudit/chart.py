"""chart.png / chart.svg: field accuracy and gap to German per language, with intervals and delta.

Left: field accuracy per language with 95 % bootstrap intervals; the vertical line marks German.
Right: gap to German (language minus German) with the paired, Bonferroni-adjusted intervals the
verdicts use, German at 0 and the threshold at -delta. Everything is read from the summary rows,
so the chart always matches summary.csv. Same style as the companion ASR audit.
"""

from __future__ import annotations

from pathlib import Path

SURFACE, INK, INK2 = "#ffffff", "#191919", "#666666"
GRID, AXIS = "#e7e7e7", "#c2c2c2"
SERIES = "#257de0"          # categorical slot 1; German stays neutral
REFERENCE = "#666666"
VERDICT_EN = {"met": "met", "missed": "missed", "open": "open"}


def _style_axis(ax) -> None:
    ax.set_facecolor(SURFACE)
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color(AXIS)
    ax.spines["bottom"].set_linewidth(0.8)
    ax.grid(axis="x", color=GRID, linewidth=0.8, linestyle="-")
    ax.set_axisbelow(True)
    ax.tick_params(axis="both", colors=INK2, labelsize=9.5, length=0)
    ax.tick_params(axis="y", labelcolor=INK, labelsize=10)


def _f(row: dict, key: str) -> float:
    return float(row[key])


def write_chart(rows: list[dict], cfg: dict, out_dir: Path) -> list[Path]:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    plt.rcParams.update({"font.family": ["Segoe UI", "DejaVu Sans"], "svg.hashsalt": "form-filling-language-gap-audit",
                         "axes.titlelocation": "left"})
    ref = cfg["reference_language"]
    system = rows[0]["system"]
    data = {r["language"]: r for r in rows if r["system"] == system}
    names = {code: spec["name_en"] for code, spec in cfg["languages"].items()}
    comps = sorted((l for l in cfg["languages"] if l != ref), key=lambda l: -_f(data[l], "acc_pct"))
    order = [ref] + comps
    delta = float(cfg["statistics"]["delta_pp"])

    fig, (left, right) = plt.subplots(1, 2, figsize=(11, 5.6), facecolor=SURFACE, sharey=True,
                                      gridspec_kw={"wspace": 0.12})
    for ax in (left, right):
        _style_axis(ax)

    ref_acc = _f(data[ref], "acc_pct")
    left.axvline(ref_acc, color=REFERENCE, linewidth=1.2, zorder=1)
    lo_min = 100.0
    for y, lang in enumerate(order):
        r = data[lang]
        color = REFERENCE if lang == ref else SERIES
        lo, hi, val = _f(r, "acc_ci95_lo"), _f(r, "acc_ci95_hi"), _f(r, "acc_pct")
        lo_min = min(lo_min, lo)
        left.hlines(y, lo, hi, color=color, linewidth=2, capstyle="round", zorder=2)
        left.plot(val, y, "o", ms=8, mfc=color, mec=SURFACE, mew=1.5, zorder=3)
    span = 100.0 - lo_min
    left.set_xlim(max(0.0, lo_min - 0.08 * span - 0.5), 100.0 + 0.04 * span + 0.2)
    left.set_title("Field accuracy (%) · 95 % interval", fontsize=11, color=INK, fontweight="semibold", pad=22)
    left.annotate("German", xy=(ref_acc, 1.0), xycoords=("data", "axes fraction"), xytext=(-4, 4),
                  textcoords="offset points", ha="right", va="bottom", fontsize=9, color=INK2)

    right.axvline(0, color=REFERENCE, linewidth=1.2, zorder=1)
    right.axvline(-delta, color=INK, linewidth=1.2, linestyle=(0, (4, 3)), zorder=1)
    lo_min, hi_max = -delta, 0.0
    for y, lang in enumerate(order):
        if lang == ref:
            continue
        r = data[lang]
        lo, hi, val = _f(r, "gap_ci_lo"), _f(r, "gap_ci_hi"), _f(r, "gap_pp")
        lo_min, hi_max = min(lo_min, lo), max(hi_max, hi)
        right.hlines(y, lo, hi, color=SERIES, linewidth=2, capstyle="round", zorder=2)
        right.plot(val, y, "o", ms=8, mfc=SERIES, mec=SURFACE, mew=1.5, zorder=3)
        right.annotate(VERDICT_EN[r["verdict"]], xy=(1.0, y), xycoords=("axes fraction", "data"), xytext=(6, 0),
                       textcoords="offset points", va="center", ha="left", fontsize=9, color=INK2)
    span = hi_max - lo_min
    right.set_xlim(lo_min - 0.06 * span, hi_max + 0.06 * span)
    right.set_title("Gap to German (pp) · joint 95 % interval", fontsize=11, color=INK, fontweight="semibold", pad=22)
    right.annotate("German", xy=(0, 1.0), xycoords=("data", "axes fraction"), xytext=(4, 4),
                   textcoords="offset points", ha="left", va="bottom", fontsize=9, color=INK2)
    right.annotate(f"−δ = −{delta:g} pp", xy=(-delta, 1.0), xycoords=("data", "axes fraction"), xytext=(-4, 4),
                   textcoords="offset points", ha="right", va="bottom", fontsize=9, color=INK)

    left.set_yticks(range(len(order)), [names[l] for l in order])
    left.set_ylim(len(order) - 0.5, -0.5)

    first = data[ref]
    st = cfg["statistics"]
    level = float(next(r["gap_ci_level"] for r in data.values() if r["gap_ci_level"])) * 100
    note = (f"{first['households']} synthetic households, the same in every language · {first['model']}, "
            f"{first['runs']} runs per message, 12 fields per form · paired cluster bootstrap over households, "
            f"{int(st['bootstrap_reps']):,} replicates\n"
            f"Gap intervals Bonferroni-adjusted for {len(comps)} comparisons ({level:.2f} % each) · δ is an "
            f"illustrative threshold · met: interval above −δ, missed: below −δ, open: interval includes −δ")
    fig.text(0.015, 0.015, note, fontsize=8.5, color=INK2, ha="left", va="bottom", linespacing=1.5)
    fig.subplots_adjust(left=0.13, right=0.93, top=0.87, bottom=0.17)

    out_dir.mkdir(parents=True, exist_ok=True)
    paths = [out_dir / "chart.png", out_dir / "chart.svg"]
    fig.savefig(paths[0], dpi=200, facecolor=SURFACE, metadata={"Software": None})
    fig.savefig(paths[1], facecolor=SURFACE, metadata={"Date": None, "Creator": None})
    plt.close(fig)
    paths[1].write_bytes(paths[1].read_bytes().replace(b"\r\n", b"\n"))   # LF on every platform
    return paths
