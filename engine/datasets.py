"""
Generator data & preset skenario (best / average / worst / near-miss).

Referensi dataset: Stanford SNAP (ego-Facebook / ego-Twitter) berisi GRAF pertemanan
(edge list "u v"), bukan teks postingan. Karena itu:
  * node id dari SNAP (opsional) dipakai sebagai @mention pada postingan sintetis, dan
  * jika file SNAP tidak ada (offline), generator sintetis tetap berjalan penuh.
"""
from __future__ import annotations

import math
import random
import string
from typing import Iterable, List, Optional, Tuple

DEFAULT_PATTERN = "bit.ly/gratis-hadiah"
DEFAULT_SIZES = [1, 10, 20, 50, 100, 500, 1000, 5000, 10000]
MAX_CUSTOM_SIZE = 1_000_000

SCENARIO_LABELS = {
    "best": "Best case (tak ada kecocokan karakter pertama)",
    "average": "Average case (teks postingan sintetis acak)",
    "worst": "Worst case (aaa…a vs aa…ab, partial match maksimum)",
    "near_miss": "Near-miss URL (prefiks URL berulang, gagal di karakter terakhir)",
}
SCENARIO_ORDER = list(SCENARIO_LABELS)

_WORDS = ("halo info promo gratis klik link cek diskon viral berita mantap setuju bagikan "
          "komentar terima kasih hari ini kita bisa ikuti akun resmi ya").split()
_BENIGN = ["example.com", "kompas.com", "detik.com", "wikipedia.org", "github.com"]


# ----------------------------------------------------------------- SNAP -----
def parse_snap_node_ids(lines: Iterable[str], limit: int = 5000) -> List[int]:
    """Ambil node id unik dari edge list SNAP (baris '#...' diabaikan)."""
    ids = set()
    for line in lines:
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        for tok in line.split()[:2]:
            if tok.isdigit():
                ids.add(int(tok))
        if len(ids) >= limit:
            break
    return sorted(ids)


def load_snap_node_ids(path: str, limit: int = 5000) -> List[int]:
    with open(path, encoding="utf-8", errors="ignore") as f:
        return parse_snap_node_ids(f, limit)


# ------------------------------------------------------- teks sintetis ------
def _suspicious_token(pattern: str, rng: random.Random) -> str:
    if "." in pattern and "://" not in pattern:
        return rng.choice(["http://", "https://"]) + pattern
    return pattern


def _build_post(rng: random.Random, pattern: str, hit_rate: float, node_ids: Optional[List[int]]) -> str:
    parts = [rng.choice(_WORDS) for _ in range(rng.randint(3, 8))]
    if node_ids and rng.random() < 0.3:
        parts.insert(rng.randrange(len(parts) + 1), f"@user{rng.choice(node_ids)}")
    if rng.random() < 0.2:
        parts.append("#" + rng.choice(_WORDS))
    if rng.random() < 0.3:
        slug = "".join(rng.choices(string.ascii_lowercase + string.digits, k=rng.randint(4, 8)))
        parts.append(f"https://{rng.choice(_BENIGN)}/{slug}")
    if rng.random() < hit_rate:
        parts.insert(rng.randrange(len(parts) + 1), _suspicious_token(pattern, rng))
    return " ".join(parts)


def make_average_text(n: int, pattern: str, seed: int = 42, hit_rate: float = 0.15,
                      node_ids: Optional[List[int]] = None) -> str:
    rng = random.Random(seed)
    chunks, total = [], 0
    while total < n:
        post = _build_post(rng, pattern, hit_rate, node_ids)
        chunks.append(post)
        total += len(post) + 1
    return "\n".join(chunks)[:n]


# --------------------------------------------------------- skenario ---------
def _pick_filler(pattern: str) -> str:
    for ch in "xzqjkvw#~0123456789":
        if ch not in pattern:
            return ch
    for code in range(0x21, 0x7F):
        if chr(code) not in pattern:
            return chr(code)
    return "\x00"


def build_scenario(key: str, n: int, pattern: str, seed: int = 42, hit_rate: float = 0.15,
                   node_ids: Optional[List[int]] = None) -> Tuple[str, str, str]:
    """Return (text, pattern_used, catatan). Panjang text selalu tepat n."""
    m = len(pattern)
    if key == "best":
        # Karakter pertama pola tidak pernah muncul -> tiap alignment 1 perbandingan.
        return _pick_filler(pattern) * n, pattern, "C=n-m+1 (Theta(n))"
    if key == "average":
        return make_average_text(n, pattern, seed, hit_rate, node_ids), pattern, \
            f"teks sintetis, hit_rate={hit_rate}, seed={seed}"
    if key == "worst":
        # Pola URL asli tak bisa memicu worst case umum -> pola diganti degeneratif sepanjang m.
        pat = "a" * (m - 1) + "b"
        return "a" * n, pat, f"pola diganti '{pat[:12]}{'…' if m > 12 else ''}' (len={m}); C=(n-m+1)*m"
    if key == "near_miss":
        last = "#" if pattern[-1] != "#" else "!"
        unit = pattern[:-1] + last
        text = (unit * math.ceil(n / len(unit)))[:n]
        return text, pattern, "URL hampir cocok berulang (m-1 karakter cocok lalu gagal)"
    raise ValueError(f"Skenario tidak dikenal: {key}")


def theoretical_bounds(n: int, m: int) -> Tuple[int, int]:
    """(batas best, batas worst) jumlah perbandingan karakter."""
    k = max(0, n - m + 1)
    return k, k * m
