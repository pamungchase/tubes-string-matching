"""
Benchmark: pengukuran running time + operasi dasar, tanpa dependensi UI.

Potensi bias pengukuran (catat di laporan):
  * Warm-up      : run pertama membayar biaya cache CPU / alokasi awal -> dibuang (`warmup`).
                   CPython tidak punya JIT klasik, tapi 3.11+ memakai adaptive specializing
                   interpreter yang juga "memanas" setelah beberapa eksekusi.
  * Garbage coll.: GC siklik dapat menyela pengukuran. Default: gc.collect() sebelum tiap
                   repetisi lalu gc.disable() selama timer berjalan (dapat dimatikan).
  * Call stack   : versi rekursif membayar alokasi frame + push/pop per perbandingan. Ini
                   bagian dari analisis (konstanta c_op lebih besar), bukan noise.
  * Thread       : KEDUA algoritma dijalankan di thread dengan stack besar agar adil.
  * Timer        : time.perf_counter_ns (monotonic, resolusi ns); n kecil (<~20) mendekati
                   resolusi timer sehingga rasio kurang bermakna.
  * Mesin        : proses lain, frekuensi CPU/thermal throttling -> laporkan std & min.
"""
from __future__ import annotations

import gc
import statistics
import threading
import time
from typing import Callable, Dict, List, Optional, Sequence

import pandas as pd

from .datasets import SCENARIO_ORDER, build_scenario, theoretical_bounds
from .matchers import (DEFAULT_MAX_DEPTH, RecursionGuardError, check_recursion_guard,
                       naive_iterative, naive_recursive)

ALGO_ORDER = ["iteratif", "rekursif"]


def run_in_big_stack(fn: Callable, *args, size_mb: int = 256):
    """Jalankan fn di thread ber-stack besar (mencegah segfault pada rekursi dalam)."""
    box: Dict[str, object] = {}

    def target():
        try:
            box["v"] = fn(*args)
        except BaseException as e:  # noqa: BLE001 - diteruskan ke pemanggil
            box["e"] = e

    old = threading.stack_size()
    try:
        try:
            threading.stack_size(size_mb * 1024 * 1024)
        except (ValueError, RuntimeError):
            pass
        t = threading.Thread(target=target)
        t.start()
        t.join()
    except RuntimeError:                     # thread tak bisa dibuat -> jalan langsung
        return fn(*args)
    finally:
        try:
            threading.stack_size(old)
        except (ValueError, RuntimeError):
            pass
    if "e" in box:
        raise box["e"]  # type: ignore[misc]
    return box["v"]


def measure(call: Callable, repeats: int, warmup: int, disable_gc: bool):
    """Return (hasil_terakhir, [waktu_ns per repetisi])."""
    for _ in range(warmup):
        call()
    times: List[int] = []
    result = None
    gc_was_on = gc.isenabled()
    try:
        for _ in range(repeats):
            gc.collect()
            if disable_gc:
                gc.disable()
            t0 = time.perf_counter_ns()
            result = call()
            t1 = time.perf_counter_ns()
            if disable_gc and gc_was_on:
                gc.enable()
            times.append(t1 - t0)
    finally:
        if gc_was_on:
            gc.enable()
    return result, times


def _summ(times_ns: Sequence[int]):
    ms = [t / 1e6 for t in times_ns]
    return (statistics.fmean(ms),
            statistics.stdev(ms) if len(ms) > 1 else 0.0,
            min(ms))


def run_suite(scenarios: Sequence[str] = tuple(SCENARIO_ORDER), sizes: Sequence[int] = (10, 100, 1000),
              pattern: str = "bit.ly/gratis-hadiah", algos: Sequence[str] = tuple(ALGO_ORDER),
              repeats: int = 5, warmup: int = 1, max_depth: int = DEFAULT_MAX_DEPTH,
              seed: int = 42, hit_rate: float = 0.15, disable_gc: bool = True,
              node_ids: Optional[List[int]] = None,
              progress: Optional[Callable[[float, str], None]] = None):
    """Return (df_long, df_raw). df_long: satu baris per (skenario, n, algoritma)."""
    rows, raw = [], []
    sizes = sorted({int(s) for s in sizes if int(s) >= 1})
    total, done = len(scenarios) * len(sizes), 0
    for sc in scenarios:
        for n in sizes:
            text, pat, note = build_scenario(sc, n, pattern, seed, hit_rate, node_ids)
            m = len(pat)
            best_b, worst_b = theoretical_bounds(n, m)
            outs = {}
            for algo in algos:
                row = dict(scenario=sc, n=n, m=m, pattern_used=pat, algorithm=algo, status="OK",
                           note=note, comparisons=None, bound_best=best_b, bound_worst=worst_b,
                           matches=None, first_positions="", mean_ms=None, std_ms=None,
                           min_ms=None, repeats=repeats, consistent=None)
                try:
                    if algo == "rekursif":
                        check_recursion_guard(n, m, max_depth)
                        call = lambda: naive_recursive(text, pat, max_depth)  # noqa: E731
                    else:
                        call = lambda: naive_iterative(text, pat)             # noqa: E731
                    res, times = run_in_big_stack(measure, call, repeats, warmup, disable_gc)
                    mean, std, mn = _summ(times)
                    row.update(comparisons=res.comparisons, matches=res.count,
                               first_positions=",".join(map(str, res.positions[:10])),
                               mean_ms=mean, std_ms=std, min_ms=mn)
                    outs[algo] = res
                    raw += [dict(scenario=sc, n=n, algorithm=algo, rep=k + 1, time_ns=t)
                            for k, t in enumerate(times)]
                except RecursionGuardError as e:
                    row.update(status="SKIPPED_RECURSION_GUARD", note=f"{note} | {e}")
                except RecursionError:
                    row.update(status="RECURSION_ERROR", note=f"{note} | RecursionError saat eksekusi")
                rows.append(row)
            if len(outs) == 2:
                a, b = outs["iteratif"], outs["rekursif"]
                ok = a.positions == b.positions and a.comparisons == b.comparisons
                for r in rows[-len(algos):]:
                    r["consistent"] = ok
            done += 1
            if progress:
                progress(done / total, f"{sc} n={n}")
    return pd.DataFrame(rows), pd.DataFrame(raw)


def build_comparison_table(df: pd.DataFrame) -> pd.DataFrame:
    """Tabel lebar: satu baris per (skenario, n) dengan kolom iter_* dan rec_*."""
    keys = ["scenario", "n", "m"]
    cols = ["comparisons", "mean_ms", "std_ms", "matches", "status"]
    frames = []
    for algo, pre in (("iteratif", "iter_"), ("rekursif", "rec_")):
        sub = df[df.algorithm == algo]
        if len(sub):
            frames.append(sub[keys + cols].rename(columns={c: pre + c for c in cols}))
    out = frames[0]
    for f in frames[1:]:
        out = out.merge(f, on=keys, how="outer")
    if {"iter_mean_ms", "rec_mean_ms"} <= set(out.columns):
        out["rec_over_iter"] = out.rec_mean_ms / out.iter_mean_ms
        out["comparisons_equal"] = out.iter_comparisons == out.rec_comparisons
    order = {s: i for i, s in enumerate(SCENARIO_ORDER)}
    out = out.assign(_o=out.scenario.map(order)).sort_values(["_o", "n"]).drop(columns="_o")
    return out.reset_index(drop=True)
