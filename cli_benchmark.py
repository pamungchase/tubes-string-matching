#!/usr/bin/env python3
"""CLI benchmark: reproduksi data tabel & grafik mentah (CSV + PNG) tanpa UI.

Contoh:
  python cli_benchmark.py
  python cli_benchmark.py --sizes 1 10 100 1000 10000 --repeats 7 --outdir results
  python cli_benchmark.py --scenarios worst near_miss --pattern "bit.ly/gratis" --max-depth 5000
  python cli_benchmark.py --snap facebook_combined.txt
"""
import argparse
import os
import platform
import sys

from engine.benchmark import ALGO_ORDER, build_comparison_table, run_suite
from engine.datasets import (DEFAULT_PATTERN, DEFAULT_SIZES, MAX_CUSTOM_SIZE, SCENARIO_ORDER,
                             load_snap_node_ids)
from engine.matchers import DEFAULT_MAX_DEPTH


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--pattern", default=DEFAULT_PATTERN, help="pola URL/keyword mencurigakan")
    p.add_argument("--sizes", type=int, nargs="+", default=DEFAULT_SIZES)
    p.add_argument("--scenarios", nargs="+", choices=SCENARIO_ORDER, default=SCENARIO_ORDER)
    p.add_argument("--algos", nargs="+", choices=ALGO_ORDER, default=ALGO_ORDER)
    p.add_argument("--repeats", type=int, default=5)
    p.add_argument("--warmup", type=int, default=1)
    p.add_argument("--max-depth", type=int, default=DEFAULT_MAX_DEPTH, help="guard kedalaman rekursi")
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--hit-rate", type=float, default=0.15)
    p.add_argument("--keep-gc", action="store_true", help="jangan matikan GC saat timer berjalan")
    p.add_argument("--snap", help="(opsional) file edge list SNAP untuk @mention sintetis")
    p.add_argument("--outdir", default="results")
    p.add_argument("--no-plots", action="store_true")
    a = p.parse_args()

    if max(a.sizes) > MAX_CUSTOM_SIZE:
        p.error(f"ukuran maksimum {MAX_CUSTOM_SIZE}")
    node_ids = load_snap_node_ids(a.snap) if a.snap else None
    os.makedirs(a.outdir, exist_ok=True)

    def prog(frac, msg):
        print(f"\r[{frac*100:5.1f}%] {msg:<30}", end="", file=sys.stderr, flush=True)

    df, raw = run_suite(a.scenarios, a.sizes, a.pattern, a.algos, a.repeats, a.warmup, a.max_depth,
                        a.seed, a.hit_rate, not a.keep_gc, node_ids, prog)
    print(file=sys.stderr)
    comp = build_comparison_table(df)
    df.to_csv(f"{a.outdir}/results_long.csv", index=False)
    comp.to_csv(f"{a.outdir}/comparison.csv", index=False)
    raw.to_csv(f"{a.outdir}/raw_runs.csv", index=False)
    with open(f"{a.outdir}/environment.txt", "w", encoding="utf-8") as f:
        f.write(f"python={platform.python_version()}\nimpl={platform.python_implementation()}\n"
                f"machine={platform.platform()}\ncpu={platform.processor()}\nargs={vars(a)}\n")
    if not a.no_plots:
        from engine.plotting import plot_comparisons, plot_runtime
        plot_runtime(df, f"{a.outdir}/runtime_linear.png", log=False)
        plot_runtime(df, f"{a.outdir}/runtime_log.png", log=True)
        plot_comparisons(df, f"{a.outdir}/comparisons.png")

    import pandas as pd
    with pd.option_context("display.width", 200, "display.max_columns", 30, "display.float_format", "{:.4f}".format):
        print(comp.drop(columns=[c for c in ("m",) if c in comp.columns]).to_string(index=False))
    skipped = df[df.status != "OK"]
    if len(skipped):
        print(f"\n[CATATAN] {len(skipped)} titik tidak dijalankan/gagal (lihat kolom status), "
              f"mis. rekursif n >= {skipped.n.min()} melewati guard {a.max_depth}.")
    print(f"\nOutput tersimpan di: {os.path.abspath(a.outdir)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
