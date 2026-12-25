# Naive String Matching — Deteksi URL Mencurigakan di Media Sosial
Tugas Besar **CII2C2 Analisis Kompleksitas Algoritma** · Iteratif vs Rekursif · teoretis **O(n·m)**

## Struktur folder
```
tubes_string_matching/
├── app.py                 # UI Streamlit (presentasi saja)
├── cli_benchmark.py       # benchmark CLI -> CSV + PNG (tanpa UI)
├── requirements.txt
├── engine/
│   ├── matchers.py        # naive_iterative, naive_recursive, guard rekursi, operasi dasar
│   ├── datasets.py        # generator sintetis, preset skenario, loader SNAP (opsional)
│   ├── benchmark.py       # timer perf_counter_ns, warm-up, repetisi, tabel perbandingan
│   └── plotting.py        # grafik matplotlib (linear & log-log)
├── tests/test_engine.py   # verifikasi vs regex, rumus best/worst, guard
└── results/               # contoh output CLI
```
## Instalasi (Python 3.10+)
```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```
## Menjalankan
```bash
streamlit run app.py                                   # aplikasi web
python cli_benchmark.py                                # semua skenario, n default -> results/
python cli_benchmark.py --sizes 1 10 100 1000 --repeats 7 --max-depth 5000 --outdir out
python cli_benchmark.py --scenarios worst --pattern "bit.ly/gratis" --snap facebook_combined.txt
python -m pytest -q                                    # uji engine
```
Output CLI: `results_long.csv`, `comparison.csv`, `raw_runs.csv` (waktu tiap repetisi),
`environment.txt`, `runtime_linear.png`, `runtime_log.png`, `comparisons.png`.

## Metrik
| Metrik | Cara |
|---|---|
| `comparisons` | penghitung eksplisit tiap `T[i+j] != P[j]` |
| `mean_ms / std_ms / min_ms` | `perf_counter_ns`, warm-up dibuang, rata-rata N repetisi, `gc.collect()` + GC dimatikan saat timer |
| `matches`, `first_positions` | jumlah & 10 indeks pertama kecocokan |
| `bound_best / bound_worst` | (n-m+1) dan (n-m+1)·m sebagai pembanding teori |
| `consistent` | posisi & jumlah perbandingan iteratif == rekursif |

## Preset skenario
* **best** – karakter pertama pola tak pernah muncul → C = n-m+1
* **average** – postingan sintetis acak (+ @mention dari node SNAP bila ada) → ≈ linear
* **worst** – teks `aaa…a`, pola `aa…ab` (panjang = pola user) → C = (n-m+1)·m
* **near_miss** – prefiks URL berulang yang gagal di karakter terakhir (realistis)

## Guard rekursi
Kedalaman terdalam ≈ n+2 frame. Jika n+2+100 > *guard* (default 12 000, bisa diubah), rekursif **dilewati sebelum jalan** dan baris tabel
diberi `status = SKIPPED_RECURSION_GUARD` + catatan; `RecursionError` saat jalan ditandai `RECURSION_ERROR`.
UI menampilkan peringatan di bawah grafik. Kedua algoritma dijalankan di thread ber-stack 256 MB agar adil & aman.

## Catatan untuk laporan
* Dataset SNAP Ego-Facebook/Twitter adalah **graf**, bukan teks; dipakai sebagai sumber `@user<id>` sintetis. Tanpa file, semuanya jalan offline.
* Bias pengukuran: warm-up/specializing interpreter, GC, overhead call stack (rekursif ≈ 2–4× lebih lambat walau operasi dasar identik),
  resolusi timer untuk n kecil, beban mesin. Laporkan std/min dan `environment.txt`.
* Hasil `results/` hanyalah contoh dari mesin pengembang; jalankan ulang di mesin Anda untuk data laporan.
