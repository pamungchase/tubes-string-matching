"""Plot PNG (matplotlib) untuk laporan. Dipakai oleh cli_benchmark.py."""
from __future__ import annotations

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from .datasets import SCENARIO_ORDER  # noqa: E402

COLORS = {"iteratif": "#1f77b4", "rekursif": "#d62728"}


def _scenarios(df):
    return [s for s in SCENARIO_ORDER if s in set(df.scenario)]


def plot_runtime(df, path: str, log: bool = False) -> None:
    scs = _scenarios(df)
    fig, axes = plt.subplots(1, len(scs), figsize=(4.6 * len(scs), 3.8), squeeze=False)
    for ax, sc in zip(axes[0], scs):
        d = df[df.scenario == sc]
        for algo, g in d[d.status == "OK"].groupby("algorithm"):
            g = g.sort_values("n")
            ax.errorbar(g.n, g.mean_ms, yerr=g.std_ms, marker="o", ms=4, capsize=2,
                        label=algo, color=COLORS.get(algo))
        skipped = d[(d.status != "OK")]
        if len(skipped):
            ax.text(0.03, 0.97, f"rekursif dilewati (guard) untuk n ≥ {skipped.n.min()}",
                    transform=ax.transAxes, va="top", fontsize=7, color="#b00")
        if log:
            ax.set_xscale("log"); ax.set_yscale("log")
        ax.set_title(sc); ax.set_xlabel("n (panjang teks)"); ax.set_ylabel("running time rata-rata (ms)")
        ax.grid(alpha=.3, which="both"); ax.legend(fontsize=8)
    fig.suptitle("Running time Naive String Matching — " + ("skala log-log" if log else "skala linear"))
    fig.tight_layout(); fig.savefig(path, dpi=150); plt.close(fig)


def plot_comparisons(df, path: str) -> None:
    """Operasi dasar terukur vs batas teoretis (n-m+1) dan (n-m+1)*m."""
    scs = _scenarios(df)
    fig, axes = plt.subplots(1, len(scs), figsize=(4.6 * len(scs), 3.8), squeeze=False)
    for ax, sc in zip(axes[0], scs):
        d = df[(df.scenario == sc)].sort_values("n")
        ok = d[d.status == "OK"]
        for algo, g in ok.groupby("algorithm"):
            ax.plot(g.n, g.comparisons.clip(lower=1), marker="o" if algo == "iteratif" else "x",
                    ms=5, ls="" if algo == "rekursif" else "-", label=f"{algo} (terukur)",
                    color=COLORS.get(algo))
        ref = d.drop_duplicates("n")
        ax.plot(ref.n, ref.bound_best.clip(lower=1), "k--", lw=1, label="n-m+1")
        ax.plot(ref.n, ref.bound_worst.clip(lower=1), "k:", lw=1.2, label="(n-m+1)·m")
        ax.set_xscale("log"); ax.set_yscale("log")
        ax.set_title(sc); ax.set_xlabel("n"); ax.set_ylabel("char_comparisons")
        ax.grid(alpha=.3, which="both"); ax.legend(fontsize=7)
    fig.suptitle("Operasi dasar terukur vs batas teoretis")
    fig.tight_layout(); fig.savefig(path, dpi=150); plt.close(fig)
