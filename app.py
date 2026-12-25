"""UI Streamlit — hanya presentasi. Semua logika ada di paket `engine/` (mudah diaudit)."""
import html

import altair as alt
import pandas as pd
import streamlit as st

from engine.benchmark import build_comparison_table, run_suite
from engine.datasets import (DEFAULT_PATTERN, DEFAULT_SIZES, MAX_CUSTOM_SIZE, SCENARIO_LABELS,
                             SCENARIO_ORDER, parse_snap_node_ids)
from engine.matchers import (DEFAULT_MAX_DEPTH, RecursionGuardError, naive_iterative,
                             naive_recursive)

st.set_page_config(page_title="Naive String Matching — AKA", page_icon="🔎", layout="wide")
st.title("🔎 Deteksi URL Mencurigakan di Media Sosial")
st.caption("Naive String Matching · Iteratif vs Rekursif · teoretis O(n·m) · CII2C2 Analisis Kompleksitas Algoritma")

# ------------------------------------------------------------- SIDEBAR ------
sb = st.sidebar
sb.header("⚙️ Konfigurasi")
mode = sb.radio("Mode algoritma", ["Iteratif", "Rekursif", "Bandingkan keduanya"], index=2)
algos = {"Iteratif": ["iteratif"], "Rekursif": ["rekursif"],
         "Bandingkan keduanya": ["iteratif", "rekursif"]}[mode]
pattern = sb.text_input("Pola URL / keyword mencurigakan", DEFAULT_PATTERN)
scenarios = sb.multiselect("Preset skenario", SCENARIO_ORDER, default=SCENARIO_ORDER,
                           format_func=lambda k: SCENARIO_LABELS[k])
sizes_sel = sb.multiselect("Ukuran masukan n (panjang teks)", DEFAULT_SIZES, default=DEFAULT_SIZES)
custom = sb.text_input("Ukuran custom (pisahkan koma)", "", placeholder="mis. 2500, 20000")
with sb.expander("Pengukuran & guard"):
    repeats = st.slider("Repetisi (rata-rata)", 1, 20, 5)
    warmup = st.slider("Warm-up run (dibuang)", 0, 5, 1)
    disable_gc = st.checkbox("Matikan GC saat timer berjalan", True)
    max_depth = st.number_input("Guard kedalaman rekursi", 500, 200_000, DEFAULT_MAX_DEPTH, step=500,
                                help="Rekursif dilewati bila estimasi kedalaman (≈ n+100) melebihi nilai ini.")
    seed = st.number_input("Seed generator", 0, 10**6, 42)
    hit_rate = st.slider("Hit-rate URL mencurigakan (average)", 0.0, 1.0, 0.15, 0.05)
    snap_file = st.file_uploader("(Opsional) edge list SNAP Ego-Facebook/Twitter", type=["txt", "csv"])
run = sb.button("▶️ Jalankan benchmark", type="primary", width="stretch")

sizes = set(sizes_sel)
bad = []
for tok in custom.replace(";", ",").split(","):
    tok = tok.strip()
    if tok:
        if tok.isdigit() and 1 <= int(tok) <= MAX_CUSTOM_SIZE:
            sizes.add(int(tok))
        else:
            bad.append(tok)
if bad:
    sb.warning(f"Diabaikan (harus bilangan bulat 1–{MAX_CUSTOM_SIZE:,}): {', '.join(bad)}")

if run:
    if not pattern:
        st.error("Pola tidak boleh kosong.")
    elif not scenarios or not sizes:
        st.error("Pilih minimal satu skenario dan satu ukuran n.")
    else:
        node_ids = None
        if snap_file is not None:
            node_ids = parse_snap_node_ids(snap_file.getvalue().decode("utf-8", "ignore").splitlines())
        bar = st.progress(0.0, "Memulai…")
        df, raw = run_suite(scenarios, sorted(sizes), pattern, algos, repeats, warmup, int(max_depth),
                            int(seed), hit_rate, disable_gc, node_ids,
                            progress=lambda f, msg: bar.progress(min(f, 1.0), msg))
        bar.empty()
        st.session_state.update(df=df, raw=raw, max_depth=int(max_depth))

# ----------------------------------------------------------------- TABS -----
tab_res, tab_tbl, tab_demo, tab_theory = st.tabs(
    ["📈 Grafik & Ringkasan", "📋 Tabel & Ekspor", "🧪 Demo Detektor", "📚 Teori & Catatan"])

df = st.session_state.get("df")


def chart(d, y, ylabel, log):
    d = d[(d.status == "OK") & (d[y] > 0)].copy()
    d["skenario"] = d.scenario
    scale = alt.Scale(type="log") if log else alt.Scale(type="linear", zero=True)
    c = (alt.Chart(d).mark_line(point=True)
         .encode(x=alt.X("n:Q", scale=scale, title="n (panjang teks)"),
                 y=alt.Y(f"{y}:Q", scale=scale, title=ylabel),
                 color=alt.Color("algorithm:N", title="Algoritma",
                                 scale=alt.Scale(domain=["iteratif", "rekursif"], range=["#1f77b4", "#d62728"])),
                 tooltip=["scenario", "n", "algorithm", alt.Tooltip(f"{y}:Q", format=",.4f")])
         .properties(width=330, height=240))
    return c.facet(facet=alt.Facet("skenario:N", title=None, sort=SCENARIO_ORDER), columns=2)


with tab_res:
    if df is None:
        st.info("Atur konfigurasi di sidebar lalu klik **Jalankan benchmark**.")
    else:
        ok = df[df.status == "OK"]
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Titik uji", len(df))
        c2.metric("Berhasil", len(ok))
        c3.metric("Dilewati / gagal", len(df) - len(ok))
        if "consistent" in df and df.consistent.notna().any():
            c4.metric("Hasil iteratif = rekursif", "✅ semua sama" if df.consistent.dropna().all() else "❌ ada beda")
        l, r = st.columns(2)
        metric = l.selectbox("Metrik", ["Running time rata-rata (ms)", "Operasi dasar (char_comparisons)"])
        log = r.radio("Skala sumbu", ["Linear", "Log (log-log)"], horizontal=True) != "Linear"
        y, yl = ("mean_ms", "ms") if metric.startswith("Running") else ("comparisons", "char_comparisons")
        st.altair_chart(chart(df, y, yl, log))
        skipped = df[df.status != "OK"]
        if len(skipped):
            msg = "; ".join(f"**{s}**: n ∈ {sorted(g.n.tolist())}" for s, g in skipped.groupby("scenario"))
            st.warning(f"⚠️ Guard rekursi aktif (batas {st.session_state.get('max_depth')}). "
                       f"Titik berikut TIDAK digambar untuk rekursif — {msg}. "
                       "Naikkan guard di sidebar bila ingin mencoba (risiko lambat/memori).")
        st.caption("Titik n sangat kecil (≲20) mendekati resolusi timer; baca operasi dasar sebagai bukti utama.")

with tab_tbl:
    if df is None:
        st.info("Belum ada hasil.")
    else:
        comp = build_comparison_table(df)
        st.subheader("Perbandingan Iteratif vs Rekursif")
        st.dataframe(comp.round(5), width="stretch", hide_index=True)
        st.download_button("⬇️ Ekspor CSV (tabel perbandingan)", comp.to_csv(index=False).encode("utf-8"),
                           "comparison.csv", "text/csv")
        with st.expander("Data lengkap (long format, termasuk batas teoretis & catatan)"):
            st.dataframe(df.round(5), width="stretch", hide_index=True)
            st.download_button("⬇️ Ekspor CSV (long)", df.to_csv(index=False).encode("utf-8"),
                               "results_long.csv", "text/csv")
        raw = st.session_state.get("raw")
        if raw is not None and len(raw):
            st.download_button("⬇️ Ekspor CSV (waktu mentah tiap repetisi)", raw.to_csv(index=False).encode("utf-8"),
                               "raw_runs.csv", "text/csv")
        st.caption("`status`: OK · SKIPPED_RECURSION_GUARD (dilewati sebelum jalan) · RECURSION_ERROR (RecursionError saat jalan).")


def merge_spans(spans):
    out = []
    for s, e in sorted(spans):
        if out and s <= out[-1][1]:
            out[-1][1] = max(out[-1][1], e)
        else:
            out.append([s, e])
    return out


with tab_demo:
    st.subheader("Detektor URL mencurigakan pada satu postingan")
    sample = ("Halo semua! Cek promo di https://bit.ly/gratis-hadiah sekarang.\n"
              "Berita resmi: https://kompas.com/abc123\n"
              "Awas penipuan http://bit.ly/gratis-hadiah-2025 dan klik gratis di sini!")
    txt = st.text_area("Teks postingan", sample, height=140)
    pats = st.text_area("Daftar pola (satu per baris)", "bit.ly/gratis\nklik gratis", height=80)
    alg = st.radio("Algoritma", ["iteratif", "rekursif"], horizontal=True)
    spans, rows = [], []
    for p in [x for x in pats.splitlines() if x]:
        try:
            res = naive_iterative(txt, p) if alg == "iteratif" else naive_recursive(txt, p, int(max_depth))
            spans += [(i, i + len(p)) for i in res.positions]
            rows.append(dict(pola=p, jumlah=res.count, indeks=str(res.positions), char_comparisons=res.comparisons))
        except RecursionGuardError as e:
            rows.append(dict(pola=p, jumlah=None, indeks="DILEWATI: " + str(e), char_comparisons=None))
    if rows:
        st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")
    out, pos = [], 0
    for s, e in merge_spans(spans):
        out += [html.escape(txt[pos:s]), "<mark>", html.escape(txt[s:e]), "</mark>"]
        pos = e
    out.append(html.escape(txt[pos:]))
    st.markdown("<div style='white-space:pre-wrap;font-family:monospace'>" + "".join(out) + "</div>",
                unsafe_allow_html=True)

with tab_theory:
    st.markdown(r"""
### Kerangka analisis (5 langkah)
1. **Input size**: $n=|T|$ (panjang teks), $m=|P|$ (panjang pola, parameter).
2. **Operasi dasar**: perbandingan karakter `T[i+j] != P[j]` (`char_comparisons`).
3. **Kasus**: *best* — karakter pertama pola tak pernah cocok → $C=n-m+1$; *worst* — $m-1$ karakter cocok lalu gagal → $C=(n-m+1)\,m$; *average* (teks acak) ≈ $(n-m+1)\cdot\frac{1}{1-1/|\Sigma|}$, mendekati linear.
4. **Iteratif**: $C(n,m)=\sum_{i=0}^{n-m}\sum_{j=0}^{m-1}1=(n-m+1)\,m$ (worst). **Rekursif**: 
   $S(k)=S(k-1)+M(0)$, $S(0)=0$ dan $M(j)=M(j+1)+1$, $M(m)=0$ ⇒ $S=(n-m+1)\,m$.
5. **Order of growth**: $O(n\cdot m)$; best $\Theta(n)$. Untuk $m$ tetap, worst-case $\Theta(n)$ dengan konstanta $m$.

### Beda iteratif vs rekursif
* Jumlah operasi dasar **identik** (dibuktikan oleh kolom `comparisons_equal`).
* Rekursif membayar 1 pemanggilan fungsi per perbandingan → konstanta $c_{op}$ lebih besar, dan memakai
  stack $\approx n+2$ frame ⇒ perlu **guard** (Python tak punya tail-call optimization).

### Potensi bias pengukuran
Warm-up/specializing interpreter · GC (dimatikan sementara saat timer) · overhead call stack ·
resolusi timer untuk $n$ kecil · beban proses lain/thermal throttling → laporkan rata-rata, std, dan min.

### Catatan dataset
SNAP Ego-Facebook/Twitter adalah **graf**, bukan teks; di sini node id dipakai sebagai `@mention`
sintetis. Tanpa file SNAP, generator sintetis berbasis pola URL berjalan penuh secara offline.
Preset *worst* memakai pola degeneratif (`aa…ab`) karena pola URL nyata tidak bisa memicu partial match maksimum.
""")
