#!/usr/bin/env python3
"""Regenerate writeup Figures 2 and 3 from analysis/stats.json + artifacts.

Run after reproduce_stats.py:
    python3 analysis/build_figures.py [--root <repo-root>]

Writes figures/figure2-score-vs-cost.png/.svg and
figures/figure3-failure-breakdown.png/.svg under the repository root.
PNGs are the Kaggle Media Gallery uploads; SVGs are the committed
copies (the GitHub connector cannot store binary files).
Figure 1 (architecture) is unchanged and not regenerated here.
"""

import argparse
import json
import os
import sys

import matplotlib
matplotlib.use("Agg")
matplotlib.rcParams["svg.fonttype"] = "none"
import matplotlib.pyplot as plt
from matplotlib.patches import Patch

GREEN = "#1e7d46"
GREEN_L = "#5da271"
BLUE = "#2f6fb2"
RED = "#c23b2e"
TAN = "#e0a458"
GREY = "#444444"


def _shrink(path):
    """Palette-quantize a saved chart PNG in place.

    Flat-colour charts compress well and stay crisp; the smaller file also
    keeps the figure pushable through the GitHub connector's
    argument-size limit.
    """
    from PIL import Image
    im = Image.open(path).convert("RGB")
    im.quantize(colors=128, method=Image.MEDIANCUT).save(path, optimize=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=None)
    args = ap.parse_args()
    root = args.root
    if root is None:
        here = os.path.dirname(os.path.abspath(__file__))
        for cand in (os.getcwd(), os.path.dirname(here), here):
            if os.path.isdir(os.path.join(cand, "artifacts")):
                root = cand
                break
    if root is None:
        sys.exit("repository root not found; pass --root")
    stats = json.load(open(os.path.join(root, "analysis", "stats.json")))
    manifest = json.load(open(os.path.join(root, "artifacts", "manifest.json")))
    figdir = os.path.join(root, "figures")
    os.makedirs(figdir, exist_ok=True)

    tasks = []
    for tid, t in manifest["tasks"].items():
        traj = json.load(open(os.path.join(root, "artifacts", tid, "trajectory.json")))
        tasks.append((tid, traj["final_metrics"]["total_steps"], t["reward"]))

    # ---------------- Figure 2: reward vs steps with band CIs ----------------
    bands = stats["bands"]
    fig, ax = plt.subplots(figsize=(10, 6.2), dpi=150)
    ax.axvspan(15, 60, color="#e8f3e8", zorder=0)
    ax.axvspan(60, 100, color="#e6eef7", zorder=0)
    ax.axvspan(100, 172, color="#f7e9e6", zorder=0)
    spans = [("under_60", 15, 60, "under 60 steps"), ("60_99", 60, 100, "60–99 steps"),
             ("100_plus", 100, 172, "100+ steps")]
    for name, x0, x1, label in spans:
        b = bands[name]
        ax.hlines(b["mean"], x0, x1, colors=GREY, linestyles="--", linewidth=1.1, zorder=2)
        cx = (x0 + x1) / 2
        ax.errorbar(cx, b["mean"],
                    yerr=[[b["mean"] - b["ci95"][0]], [b["ci95"][1] - b["mean"]]],
                    color=GREY, capsize=4, linewidth=1.2, zorder=3)
        ax.text(cx, b["ci95"][1] + 0.045,
                f"{label}\nmean {b['mean']:.3f} (n={b['n']})\n95% CI [{b['ci95'][0]:.2f}, {b['ci95'][1]:.2f}]",
                ha="center", va="bottom", fontsize=8.5, color="#222222")
    labels = {
        "data-center-site-model": ("1.0 · data-center-\nsite-model (39 steps)", (0, -34)),
        "backfeed-energization-reply": ("1.0 · backfeed-energization-\nreply (69 steps)", (10, 10)),
        "data-hall-mep-routing": ("0.0 · data-hall-mep-\nrouting (124 steps)", (0, 12)),
        "data-hall-mep-routing-offset": ("0.0 · data-hall-mep-\nrouting-offset (160 steps)", (-6, 14)),
        "foundation-strategy": ("0.0 · foundation-\nstrategy (73 steps)", (0, 12)),
        "solar-witness-test-package": ("0.0 · solar-witness-\ntest-package (22 steps)", (14, 10)),
    }
    for tid, steps, reward in tasks:
        if reward == 1.0:
            ax.scatter(steps, reward, s=110, color=GREEN, edgecolors="white", zorder=5)
        elif reward == 0.0:
            ax.scatter(steps, reward, s=110, color=RED, edgecolors="white", zorder=5)
        else:
            ax.scatter(steps, reward, s=55, color=BLUE, edgecolors="white", zorder=4)
        if tid in labels:
            txt, off = labels[tid]
            ax.annotate(txt, (steps, reward), textcoords="offset points", xytext=off,
                        ha="center", fontsize=8.5,
                        arrowprops=dict(arrowstyle="-", color="#555555", lw=0.7))
    ax.set_xlim(15, 172)
    ax.set_ylim(-0.06, 1.14)
    ax.set_yticks([0, 0.2, 0.4, 0.6, 0.8, 1.0])
    ax.set_xlabel("Agent steps per task")
    ax.set_ylabel("Reward (0.0 – 1.0)")
    ax.set_title(f"More steps, worse scores — dev score {stats['dev_score']:.4f} over 29 tasks "
                 f"(r = {stats['pearson_steps_reward']:.2f}, Spearman {stats['spearman_steps_reward']:.2f})",
                 fontsize=12.5)
    ax.grid(axis="y", color="#dddddd", linewidth=0.6, zorder=0)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    fig.tight_layout()
    p2 = os.path.join(figdir, "figure2-score-vs-cost.png")
    fig.savefig(p2)
    fig.savefig(p2[:-4] + ".svg")
    plt.close(fig)
    _shrink(p2)
    print("wrote", p2, "and .svg")

    # ---------------- Figure 3: failure breakdown ----------------
    rewards = [r for _, _, r in tasks]
    band_counts = [
        ("Perfect 1.0", sum(1 for r in rewards if r == 1.0), GREEN),
        ("High 0.8–0.99", sum(1 for r in rewards if 0.8 <= r < 1.0), GREEN_L),
        ("Mid 0.5–0.79", sum(1 for r in rewards if 0.5 <= r < 0.8), BLUE),
        ("Low-partial 0.2–0.49", sum(1 for r in rewards if 0.2 <= r < 0.5), TAN),
        ("Zero 0.0", sum(1 for r in rewards if r == 0.0), RED),
    ]
    p4g = stats["p4"]["by_grading"]
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13, 5.6), dpi=150,
                                   gridspec_kw={"width_ratios": [1.15, 1]})
    left = 0
    for label, n, color in band_counts:
        ax1.barh(0, n, left=left, color=color, edgecolor="white", height=0.62)
        ax1.text(left + n / 2, 0, str(n), ha="center", va="center",
                 fontsize=13, fontweight="bold",
                 color="white" if color in (GREEN, BLUE, RED) else "#222222")
        left += n
    ax1.set_xlim(0, 29)
    ax1.set_ylim(-0.55, 0.55)
    ax1.set_yticks([])
    ax1.set_xlabel("Tasks")
    ax1.set_title("Tasks by reward band", fontsize=12)
    ax1.legend(handles=[Patch(color=c, label=f"{l}  (n={n})") for l, n, c in band_counts],
               loc="upper center", bbox_to_anchor=(0.5, -0.32), ncol=2, frameon=False, fontsize=9)
    for s in ("top", "right", "left"):
        ax1.spines[s].set_visible(False)

    rows = [
        ("Constraint misses /\npartial credit (P4)", None),
        ("Self-validated;\ncontract gate failed (P1)", 2),
        ("Tool-call loop,\nno delivery (P2)", 1),
        ("Cut short\nmid-investigation (P3)", 1),
    ]
    seg_colors = {"rubric": BLUE, "checks": "#7aa7cf", "checks-judge": "#b9cfe4"}
    y = list(range(len(rows)))[::-1]
    for yi, (label, n) in zip(y, rows):
        if n is None:
            left = 0
            for g in ("rubric", "checks", "checks-judge"):
                gn = p4g.get(g, 0)
                ax2.barh(yi, gn, left=left, color=seg_colors[g], edgecolor="white", height=0.55)
                if gn >= 5:
                    ax2.text(left + gn / 2, yi, f"{g} {gn}", ha="center", va="center",
                             fontsize=8.5, color="white" if g == "rubric" else "#1c3a57")
                else:
                    ax2.annotate(f"{g} {gn}", (left + gn / 2, yi + 0.28),
                                 ha="center", va="bottom", fontsize=8.5, color="#1c3a57")
                left += gn
            ax2.text(left + 0.4, yi, str(left), va="center", fontsize=12, fontweight="bold")
        else:
            ax2.barh(yi, n, color=RED, edgecolor="white", height=0.55)
            ax2.text(n + 0.4, yi, str(n), va="center", fontsize=12, fontweight="bold")
    ax2.set_yticks(y)
    ax2.set_yticklabels([r[0] for r in rows], fontsize=9.5)
    ax2.set_xlim(0, 26)
    ax2.set_xlabel("Tasks")
    ax2.set_title("Failure patterns (4 zero-score tasks + 23 partial)", fontsize=12)
    ax2.grid(axis="x", color="#dddddd", linewidth=0.6)
    ax2.set_axisbelow(True)
    for s in ("top", "right", "left"):
        ax2.spines[s].set_visible(False)
    fig.suptitle(f"Dev-set failure breakdown — 29 tasks, mean reward {stats['dev_score']:.4f}",
                 fontsize=13.5, y=1.02)
    fig.tight_layout()
    p3 = os.path.join(figdir, "figure3-failure-breakdown.png")
    fig.savefig(p3, bbox_inches="tight")
    fig.savefig(p3[:-4] + ".svg", bbox_inches="tight")
    plt.close(fig)
    _shrink(p3)
    print("wrote", p3, "and .svg")


if __name__ == "__main__":
    main()
