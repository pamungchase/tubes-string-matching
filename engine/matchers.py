"""
Engine algoritma: Naive String Matching (iteratif vs rekursif).

Masalah : cari SEMUA indeks kemunculan (termasuk yang overlap) pola P (panjang m)
          di dalam teks T (panjang n).
Input size        : n = len(T)   (m dianggap parameter tetap/kecil)
Operasi dasar     : perbandingan karakter  T[i+j] != P[j]   -> variabel `comparisons`
Teoretis          : best  = n-m+1          (karakter pertama selalu tidak cocok)   -> Theta(n)
                    worst = (n-m+1) * m    (m-1 karakter cocok lalu gagal)         -> Theta(n*m)
                    -> secara umum O(n*m)

Kedua versi sengaja memakai LOGIKA YANG SAMA persis (jumlah perbandingan harus identik),
sehingga perbedaan running time murni berasal dari gaya implementasi
(loop vs. pemanggilan fungsi bertingkat / overhead call stack).

Relasi rekurensi versi rekursif (k = jumlah alignment tersisa, j = karakter pola yang dicek):
    scan(k)       = scan(k-1) + M(0)        , scan(0) = 0   (k = n-m+1 -> n-m+1 kali M)
    M(j)          = 1 + M(j+1)  (jika cocok) , M(m) = 0, M(gagal) = 1
    worst: M = m  =>  C(n,m) = (n-m+1) * m  in O(n*m)
Kedalaman rekursi maksimum ~ (n-m+1) + (m+1) = n+2 frame  (bukan n*m, karena scan -> match_from
bukan satu rantai tunggal).
"""
from __future__ import annotations

import sys
from dataclasses import dataclass
from typing import List

# Batas default kedalaman rekursi yang BOLEH dicoba (guard). Dapat diubah dari UI/CLI.
DEFAULT_MAX_DEPTH = 12_000
# Cadangan frame untuk pemanggil (thread wrapper, measure, dsb.)
RECURSION_MARGIN = 100


class RecursionGuardError(RuntimeError):
    """Dilempar SEBELUM eksekusi bila kedalaman rekursi yang dibutuhkan melewati batas guard."""

    def __init__(self, needed: int, max_depth: int):
        super().__init__(
            f"Kedalaman rekursi dibutuhkan ~{needed} > batas guard {max_depth}"
        )
        self.needed = needed
        self.max_depth = max_depth


@dataclass
class MatchResult:
    positions: List[int]   # indeks awal setiap kemunculan pola
    comparisons: int       # jumlah operasi dasar (perbandingan karakter)

    @property
    def count(self) -> int:
        return len(self.positions)


def _validate(pattern: str) -> None:
    if not pattern:
        raise ValueError("Pola (pattern) tidak boleh kosong.")


# ---------------------------------------------------------------- ITERATIF ---
def naive_iterative(text: str, pattern: str) -> MatchResult:
    _validate(pattern)
    n, m = len(text), len(pattern)
    positions: List[int] = []
    comparisons = 0
    for i in range(n - m + 1):          # alignment i = 0 .. n-m  (kosong bila m > n)
        j = 0
        while j < m:
            comparisons += 1             # <-- OPERASI DASAR
            if text[i + j] != pattern[j]:
                break
            j += 1
        if j == m:
            positions.append(i)
    return MatchResult(positions, comparisons)


# ---------------------------------------------------------------- REKURSIF ---
def required_recursion_depth(n: int, m: int) -> int:
    """Estimasi frame terdalam: scan() sedalam (n-m+1) + match_from() sedalam (m+1)."""
    if n < m:
        return 1
    return n + 2


def check_recursion_guard(n: int, m: int, max_depth: int) -> int:
    """Lempar RecursionGuardError bila estimasi kedalaman + margin melewati max_depth."""
    needed = required_recursion_depth(n, m) + RECURSION_MARGIN
    if needed > max_depth:
        raise RecursionGuardError(needed, max_depth)
    return needed


def naive_recursive(text: str, pattern: str, max_depth: int = DEFAULT_MAX_DEPTH) -> MatchResult:
    """State recursion: scan(i) menjelajah posisi teks, match_from(i, j) menjelajah karakter pola.

    Bias pengukuran: setiap perbandingan = 1 pemanggilan fungsi Python (alokasi frame,
    push/pop call stack) -> konstanta jauh lebih besar dari iteratif; memori O(n) untuk stack.
    Python tidak melakukan tail-call optimization.
    """
    _validate(pattern)
    n, m = len(text), len(pattern)
    needed = check_recursion_guard(n, m, max_depth)

    old_limit = sys.getrecursionlimit()
    raised = old_limit < needed
    if raised:
        sys.setrecursionlimit(needed)

    positions: List[int] = []
    comparisons = 0
    last_start = n - m

    def match_from(i: int, j: int) -> bool:
        nonlocal comparisons
        if j == m:                       # seluruh pola cocok
            return True
        comparisons += 1                 # <-- OPERASI DASAR
        if text[i + j] != pattern[j]:
            return False
        return match_from(i, j + 1)

    def scan(i: int) -> None:
        if i > last_start:               # basis rekursi: alignment habis
            return
        if match_from(i, 0):
            positions.append(i)
        scan(i + 1)

    try:
        scan(0)
    finally:
        if raised:
            sys.setrecursionlimit(old_limit)
    return MatchResult(positions, comparisons)
