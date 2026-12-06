"""Tahap 9: Pembangkit Laporan Akhir (Markdown & DOCX <= 20 Halaman Utama).

Membaca seluruh metrik nyata dari logs/*.json dan riwayat commit Git aktual,
lalu menyusun report/laporan_big_data_sparcs2021.md serta
report/laporan_big_data_sparcs2021.docx sesuai format resmi 9 tahap.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.shared import Cm, Inches, Pt, RGBColor

PROJECT_ROOT = Path(__file__).resolve().parent.parent
LOGS_DIR = PROJECT_ROOT / "logs"
DOCS_DIR = PROJECT_ROOT / "docs"
FIG_DIR = DOCS_DIR / "figures"
REPORT_DIR = PROJECT_ROOT / "report"

OUT_MD = REPORT_DIR / "laporan_big_data_sparcs2021.md"
OUT_DOCX = REPORT_DIR / "laporan_big_data_sparcs2021.docx"


def fmt_int(val: int | float) -> str:
    """Format bilangan bulat dengan pemisah ribuan titik."""
    return f"{int(round(val)):,}".replace(",", ".")


def fmt_dec(val: int | float, digits: int = 2) -> str:
    """Format desimal bergaya Indonesia (titik ribuan, koma desimal)."""
    s = f"{float(val):,.{digits}f}"
    return s.replace(",", "_").replace(".", ",").replace("_", ".")


def load_all_data() -> dict:
    """Muat seluruh log JSON dan riwayat commit Git."""
    data = {
        "s2": json.loads((LOGS_DIR / "stage2_raw_profile.json").read_text(encoding="utf-8")),
        "s3": json.loads((LOGS_DIR / "stage3_acquisition_log.json").read_text(encoding="utf-8")),
        "s4": json.loads((LOGS_DIR / "stage4_storage_log.json").read_text(encoding="utf-8")),
        "s5": json.loads((LOGS_DIR / "stage5_cleaning_log.json").read_text(encoding="utf-8")),
        "s6": json.loads((LOGS_DIR / "stage6_aggregation_log.json").read_text(encoding="utf-8")),
        "a": json.loads((LOGS_DIR / "stage7_analysis_results.json").read_text(encoding="utf-8")),
        "bench": json.loads((LOGS_DIR / "stage7_optimization_benchmark.json").read_text(encoding="utf-8")),
        "ml": json.loads((LOGS_DIR / "stage7_ml_results.json").read_text(encoding="utf-8")),
    }
    git_out = subprocess.check_output(
        ["git", "-C", str(PROJECT_ROOT), "log", "--reverse", "--format=%h|%ad|%s", "--date=short"],
        text=True,
        encoding="utf-8",
    )
    commits = []
    for line in git_out.strip().splitlines():
        parts = line.split("|", 2)
        if len(parts) == 3:
            commits.append({"hash": parts[0], "date": parts[1], "msg": parts[2]})
    data["git_commits"] = commits
    return data


def build_data_dictionary_descriptions() -> dict[str, tuple[str, str]]:
    """Pemetaan tipe data target & deskripsi Bahasa Indonesia untuk ke-33 kolom SPARCS 2021."""
    return {
        "Hospital Service Area": ("String / Kategorikal", "Wilayah layanan kesehatan Negara Bagian New York (8 HSA)."),
        "Hospital County": ("String / Kategorikal", "Kabupaten/county lokasi rumah sakit."),
        "Operating Certificate Number": ("String / ID", "Nomor sertifikat operasional fasilitas dari NYSDOH."),
        "Permanent Facility Id": ("String / ID", "Kode pengenal permanen fasilitas rumah sakit."),
        "Facility Name": ("String / Kategorikal", "Nama lengkap rumah sakit tempat pasien dirawat."),
        "Age Group": ("String / Ordinal", "Kelompok usia pasien (0 to 17 s.d. 70 or Older)."),
        "Zip Code - 3 digits": ("String / Geografis", "Tiga digit awal kode pos domisili pasien (anonimisasi HIPAA)."),
        "Gender": ("String / Kategorikal", "Jenis kelamin pasien (M, F, atau U)."),
        "Race": ("String / Kategorikal", "Kategori ras pasien yang dilaporkan."),
        "Ethnicity": ("String / Kategorikal", "Status etnis Hispanik / Non-Hispanik pasien."),
        "Length of Stay": ("String -> Integer", "Lama rawat inap dalam hari (nilai >=120 disensor menjadi '120 +')."),
        "Type of Admission": ("String / Kategorikal", "Jenis admisi masuk (Emergency, Urgent, Elective, Newborn, Trauma)."),
        "Patient Disposition": ("String / Kategorikal", "Status pemulangan pasien (mis. Home, Transfer, Expired)."),
        "Discharge Year": ("String -> Integer", "Tahun kalender pemulangan pasien (2021)."),
        "CCSR Diagnosis Code": ("String / Kode Klinis", "Kode kategori diagnosis utama standar AHRQ CCSR."),
        "CCSR Diagnosis Description": ("String / Klinis", "Deskripsi diagnosis utama menurut klasifikasi AHRQ CCSR."),
        "CCSR Procedure Code": ("String / Kode Klinis", "Kode prosedur tindakan medis utama standar AHRQ CCSR."),
        "CCSR Procedure Description": ("String / Klinis", "Deskripsi prosedur medis utama menurut AHRQ CCSR."),
        "APR DRG Code": ("String / Kode DRG", "Kode All Patient Refined Diagnosis Related Group (3M)."),
        "APR DRG Description": ("String / Klinis", "Deskripsi kelompok diagnosis dan prosedur APR-DRG."),
        "APR MDC Code": ("String / Kode MDC", "Kode Major Diagnostic Category (kategori sistem organ utama)."),
        "APR MDC Description": ("String / Klinis", "Deskripsi kelompok diagnosis utama (APR MDC)."),
        "APR Severity of Illness Code": ("String -> Integer", "Skor tingkat keparahan klinis (1=Minor s.d. 4=Extreme)."),
        "APR Severity of Illness Description": ("String / Ordinal", "Label tingkat keparahan klinis (Minor, Moderate, Major, Extreme)."),
        "APR Risk of Mortality": ("String / Ordinal", "Kategori risiko kematian klinis (Minor, Moderate, Major, Extreme)."),
        "APR Medical Surgical Description": ("String / Kategorikal", "Klasifikasi jenis perawatan medis non-bedah atau bedah."),
        "Payment Typology 1": ("String / Finansial", "Sumber pembayar utama biaya rawat inap (Medicare, Medicaid, dll.)."),
        "Payment Typology 2": ("String / Finansial", "Sumber pembayar sekunder bila ada asuransi tambahan."),
        "Payment Typology 3": ("String / Finansial", "Sumber pembayar tersier bila ada."),
        "Birth Weight": ("String / Numerik Teks", "Berat lahir (gram) khusus episode bayi baru lahir."),
        "Emergency Department Indicator": ("String / Biner", "Penanda apakah pasien masuk melalui IGD ('Y' atau 'N')."),
        "Total Charges": ("String -> Double", "Total tagihan kotor rumah sakit dalam mata uang USD."),
        "Total Costs": ("String -> Double", "Estimasi biaya aktual pelayanan rumah sakit dalam mata uang USD."),
    }


def compute_report_metrics(d: dict) -> dict:
    """Hitung metrik ringkasan dinamis dari log aktual untuk narasi laporan."""
    a, bench, ml = d["a"], d["bench"], d["ml"]
    a1_rows = a["A1"]["rows"]
    total_cases = sum(r["total_kasus"] for r in a1_rows)
    total_costs_b = sum(r["total_costs_miliar_usd"] for r in a1_rows)
    total_charges_b = sum(r["total_charges_miliar_usd"] for r in a1_rows)
    avg_los_global = sum(r["avg_los"] * r["total_kasus"] for r in a1_rows) / total_cases
    pct_long_global = sum(r["pct_long_stay"] * r["total_kasus"] for r in a1_rows) / total_cases
    nyc_row = next((r for r in a1_rows if r["hospital_service_area"] == "New York City"), a1_rows[0])

    # Metrik A2 (kelompok usia 50+ dan 70+)
    a2_rows = a["A2"]["rows"]
    a2_50plus = [r for r in a2_rows if r["age_group"] in ("50 to 69", "70 or Older")]
    a2_70plus = [r for r in a2_rows if r["age_group"] == "70 or Older"]
    a2_18_29_f = [r for r in a2_rows if r["age_group"] == "18 to 29" and r["gender"] == "F"]
    n_50plus = sum(r["total_kasus"] for r in a2_50plus)
    avg_los_70plus = sum(r["avg_los"] * r["total_kasus"] for r in a2_70plus) / sum(r["total_kasus"] for r in a2_70plus)
    pct_long_70plus = sum(r["pct_long_stay"] * r["total_kasus"] for r in a2_70plus) / sum(r["total_kasus"] for r in a2_70plus)
    pct_50plus = n_50plus / a["A2"]["sample_size_n"] * 100
    avg_los_18_29_f = a2_18_29_f[0]["avg_los"] if a2_18_29_f else 0.0

    # Metrik A5 (Minor vs Extreme)
    a5_rows = a["A5"]["rows"]
    sev_minor = [r for r in a5_rows if r["apr_severity_of_illness_code"] == 1]
    sev_ext = [r for r in a5_rows if r["apr_severity_of_illness_code"] == 4]
    minor_avg_los = sum(r["avg_los"] * r["total_kasus"] for r in sev_minor) / sum(r["total_kasus"] for r in sev_minor)
    ext_avg_los = sum(r["avg_los"] * r["total_kasus"] for r in sev_ext) / sum(r["total_kasus"] for r in sev_ext)
    ext_avg_cost = sum(r["avg_costs_usd"] * r["total_kasus"] for r in sev_ext) / sum(r["total_kasus"] for r in sev_ext)
    minor_avg_cost = sum(r["avg_costs_usd"] * r["total_kasus"] for r in sev_minor) / sum(r["total_kasus"] for r in sev_minor)
    ext_vs_minor_los_ratio = ext_avg_los / minor_avg_los if minor_avg_los else 0.0
    ext_vs_minor_cost_ratio = ext_avg_cost / minor_avg_cost if minor_avg_cost else 0.0
    ext_ext_row = next(
        (r for r in sev_ext if r["apr_risk_of_mortality"] == "Extreme"),
        sev_ext[-1],
    )

    # Metrik A6 (IGD) & A7 (Urban vs Rural) & A4 (Payer)
    a6_rows = a["A6"]["rows"]
    ed_y_total = sum(r["total_kasus"] for r in a6_rows if r["emergency_department_indicator"] == "Y")
    ed_y_pct = ed_y_total / total_cases * 100
    a7_rows = a["A7"]["rows"]
    urban_rows = [r for r in a7_rows if r["region_class"] == "Urban Metro"]
    rural_rows = [r for r in a7_rows if r["region_class"] == "Rural-Upstate"]
    urban_cpd = sum(r["avg_cost_per_day_usd"] * r["total_kasus"] for r in urban_rows) / sum(r["total_kasus"] for r in urban_rows)
    rural_cpd = sum(r["avg_cost_per_day_usd"] * r["total_kasus"] for r in rural_rows) / sum(r["total_kasus"] for r in rural_rows)
    urban_ccr = sum(r["avg_ccr"] * r["total_kasus"] for r in urban_rows) / sum(r["total_kasus"] for r in urban_rows)
    rural_ccr = sum(r["avg_ccr"] * r["total_kasus"] for r in rural_rows) / sum(r["total_kasus"] for r in rural_rows)

    a8_rows = a["A8"]["rows"]
    top_rs = a8_rows[0]
    low_rs = sorted(a8_rows, key=lambda x: x["cost_dev_pct_vs_hsa"])[0]
    a4_top = a["A4"]["rows"][0]
    a3_top = a["A3"]["rows"][0]

    return {
        "total_cases": total_cases,
        "total_costs_b": total_costs_b,
        "total_charges_b": total_charges_b,
        "avg_los_global": avg_los_global,
        "pct_long_global": pct_long_global,
        "nyc_row": nyc_row,
        "pct_50plus": pct_50plus,
        "avg_los_70plus": avg_los_70plus,
        "pct_long_70plus": pct_long_70plus,
        "avg_los_18_29_f": avg_los_18_29_f,
        "a3_top": a3_top,
        "a4_top": a4_top,
        "minor_avg_los": minor_avg_los,
        "ext_avg_los": ext_avg_los,
        "ext_avg_cost": ext_avg_cost,
        "minor_avg_cost": minor_avg_cost,
        "ext_vs_minor_los_ratio": ext_vs_minor_los_ratio,
        "ext_vs_minor_cost_ratio": ext_vs_minor_cost_ratio,
        "ext_ext_row": ext_ext_row,
        "ed_y_pct": ed_y_pct,
        "urban_cpd": urban_cpd,
        "rural_cpd": rural_cpd,
        "urban_ccr": urban_ccr,
        "rural_ccr": rural_ccr,
        "top_rs": top_rs,
        "low_rs": low_rs,
        "rf_m": ml["models"][1],
        "lr_m": ml["models"][0],
        "speedup_pq": bench["scenarios"][1]["speedup_vs_csv"],
        "speedup_cache": bench["scenarios"][2]["speedup_vs_csv"],
    }


def generate_markdown(d: dict) -> str:
    """Bangun dokumen laporan lengkap format Markdown."""
    s2, s3, s4, s5, s6 = d["s2"], d["s3"], d["s4"], d["s5"], d["s6"]
    a, bench, ml = d["a"], d["bench"], d["ml"]
    qm = s5["quality_metrics_comparison"]
    sc = s5["scalability_metrics"]
    m = compute_report_metrics(d)
    total_cases, total_costs_b, total_charges_b = m["total_cases"], m["total_costs_b"], m["total_charges_b"]
    avg_los_global, pct_long_global, nyc_row = m["avg_los_global"], m["pct_long_global"], m["nyc_row"]
    minor_avg_los, ext_avg_los = m["minor_avg_los"], m["ext_avg_los"]
    ext_avg_cost, minor_avg_cost = m["ext_avg_cost"], m["minor_avg_cost"]
    a3_top, ed_y_pct, top_rs, low_rs = m["a3_top"], m["ed_y_pct"], m["top_rs"], m["low_rs"]
    rf_m, lr_m, speedup_pq, speedup_cache = m["rf_m"], m["lr_m"], m["speedup_pq"], m["speedup_cache"]

    dd_map = build_data_dictionary_descriptions()
    lines = []
    add = lines.append

    add("# Laporan Individu Analisis Big Data\n")
    add("## Mengikuti Siklus Analitik Big Data: dari Identifikasi Data hingga Pemanfaatan Hasil\n")
    add("| Aspek | Keterangan |")
    add("| :--- | :--- |")
    add("| **Judul Project** | Analisis Pola Lama Rawat Inap, Efisiensi Biaya Rumah Sakit, dan Faktor Risiko Klinis pada Data Pasien Rawat Inap New York (SPARCS 2021) Menggunakan PySpark dan Streamlit |")
    add("| **Nama dan NIM** | [NAMA LENGKAP MAHASISWA] / [NIM] |")
    add("| **Program Studi / Kelas** | [PROGRAM STUDI / KELAS] |")
    add("| **Dosen Pengampu** | [NAMA DOSEN PENGAMPU] |")
    add("| **Dataset** | Hospital Inpatient Discharges (SPARCS De-Identified): 2021 — New York State Department of Health (`tg3i-cinn`) |")
    add("| **Jalur Teknologi** | B (Python 3.11 + OpenJDK 17 + PySpark 3.5.3 + Apache Parquet + Spark SQL + MLlib + Plotly & Streamlit) |")
    add("| **Tautan GitHub** | [TAUTAN REPOSITORY GITHUB PRIBADI] |")
    add("| **Tautan Dashboard** | [TAUTAN DASHBOARD STREAMLIT CLOUD] |")
    add("| **Tanggal Pengumpulan** | 6 Desember 2026 |\n")

    add("## Ringkasan Eksekutif\n")
    add(
        f"Sistem layanan kesehatan rumah sakit menuntut pengendalian dua indikator kritis: lama rawat inap (*Length of Stay* / LOS) dan rasio biaya aktual terhadap tagihan (*Cost-to-Charge Ratio* / CCR). "
        f"Proyek ini menganalisis **{fmt_int(s2['row_count'])} baris** data pemulangan pasien rawat inap (*inpatient discharges*) Negara Bagian New York tahun 2021 (**{fmt_dec(s2['file_size_mb_decimal'])} MB**, 33 atribut) dari portal resmi *Health Data NY* (`tg3i-cinn`). "
        f"Seluruh pemrosesan dilakukan secara terdistribusi pada Jalur B menggunakan **PySpark 3.5.3**, arsitektur tiga lapis berbasis **Apache Parquet (Snappy)** terpartisi per wilayah layanan (*Hospital Service Area*), integrasi tabel referensi populasi Sensus AS 2020, delapan kueri **Spark SQL** (termasuk *Window Function* dan `JOIN`), pemodelan klasifikasi **PySpark MLlib**, serta dashboard interaktif **Streamlit dan Plotly**.\n"
    )
    add(
        f"Tiga temuan utama berbasis bukti dari **{fmt_int(total_cases)} episode rawat inap bersih** (retensi **{fmt_dec(qm['retention_pct'])}%**): "
        f"(1) total biaya aktual rumah sakit mencapai **USD {fmt_dec(total_costs_b)} miliar** (dari total tagihan **USD {fmt_dec(total_charges_b)} miliar**) dengan rata-rata LOS **{fmt_dec(avg_los_global)} hari** dan proporsi *Long Stay* (>= 7 hari) sebesar **{fmt_dec(pct_long_global)}%**, di mana wilayah **New York City** menyerap **{fmt_dec(nyc_row['pct_kasus'])}%** kasus nasional negara bagian dengan biaya tertinggi (**USD {fmt_dec(nyc_row['total_costs_miliar_usd'], 3)} miliar**); "
        f"(2) tingkat keparahan klinis menjadi penggerak utama eskalasi sumber daya—pasien tingkat keparahan *Extreme* mengalami rata-rata LOS **{fmt_dec(ext_avg_los)} hari** dan biaya rata-rata **USD {fmt_int(ext_avg_cost)}** dibandingkan tingkat *Minor* (**{fmt_dec(minor_avg_los)} hari**, **USD {fmt_int(minor_avg_cost)}**), sementara **{fmt_dec(ed_y_pct)}%** seluruh admisi berasal dari IGD; dan "
        f"(3) optimasi penyimpanan Parquet terpartisi mempercepat eksekusi query hingga **{fmt_dec(speedup_pq)}x** (dan **{fmt_dec(speedup_cache)}x** dengan *caching*) dibanding CSV mentah dengan reduksi pembacaan disk sebesar **{fmt_dec(bench['io_reduction_pct'])}%**, sedangkan model **Random Forest MLlib** memprediksi risiko *Long Stay* dengan **AUC-ROC {fmt_dec(rf_m['auc_roc'], 4)}**. "
        f"Rekomendasi utama mencakup penerapan *fast-track discharge planning* pada kasus IGD berisiko tinggi dan audit varians biaya di rumah sakit dengan deviasi biaya tertinggi terhadap rata-rata wilayahnya.\n"
    )

    # BAB 1
    add("## Bab 1. Evaluasi Kasus dan Definisi Masalah (Tahap 1)\n")
    add("### 1.1 Latar Belakang\n")
    add(
        "Rawat inap rumah sakit merupakan komponen biaya terbesar dalam belanja kesehatan modern. Data Statewide Planning and Research Cooperative System (SPARCS) yang dikelola oleh New York State Department of Health (NYSDOH) merekam lebih dari dua juta episode pemulangan pasien setiap tahunnya. "
        "Peningkatan lama rawat inap (*Length of Stay* / LOS) berdampak langsung pada kemacetan kapasitas tempat tidur, penumpukan pasien Instalasi Gawat Darurat (IGD), dan eskalasi biaya operasional. "
        "Selain itu, disparitas antara tarif tagihan (*Total Charges*) dan biaya aktual (*Total Costs*) antarwilayah urban maupun rural serta antarsumber pembayar memerlukan analisis Big Data yang sistematis agar rumah sakit dan regulator dapat merumuskan intervensi berbasis bukti.\n"
    )
    add("### 1.2 Pertanyaan Analisis dan Indikator\n")
    add("| No | Pertanyaan Analisis | KPI / Metrik | Jenis Analisis |")
    add("| :--- | :--- | :--- | :--- |")
    add("| Q1 | Bagaimana sebaran volume pasien, lama rawat inap (LOS), total tagihan, dan estimasi biaya aktual menurut wilayah layanan (HSA), demografi, diagnosis utama (APR MDC/CCSR), tipe admisi, dan pembayar utama? | Total Kasus, Kasus per 100 ribu Penduduk, Rata-rata & Median LOS, Total & Rata-rata Charges/Costs (USD) | Deskriptif |")
    add("| Q2 | Faktor klinis dan operasional apa (tingkat keparahan APR Severity, risiko mortalitas, jalur IGD, sumber pembayaran, dan kelas wilayah urban-rural) yang memicu *Long Stay* (>= 7 hari) dan disparitas rasio efisiensi biaya (CCR)? | % *Long Stay* (>= 7 hari), *Cost-to-Charge Ratio* (CCR), *Markup Ratio*, Biaya/Hari (USD), % IGD, % Mortalitas | Diagnostik |")
    add("| Q3 | Rumah sakit mana yang memiliki deviasi biaya dan LOS paling ekstrem dibanding rata-rata wilayahnya, serta seberapa akurat PySpark MLlib memprediksi risiko *Long Stay* (>= 7 hari)? | Deviasi Biaya % vs Rata-rata HSA (*Window Function*), AUC-ROC, AUC-PR, Accuracy, F1-Score | Diagnostik Lanjutan & Prediktif |\n")
    add("### 1.3 Tujuan dan Manfaat\n")
    add(
        "Proyek ini bertujuan membangun pipeline Big Data tiga lapis (*Raw -> Clean -> Analytics*) berbasis PySpark dan Parquet, mengukur dampak optimasi penyimpanan terhadap kecepatan kueri, mengeksekusi minimal delapan analisis Spark SQL plus pemodelan MLlib, serta menyajikan dashboard interaktif Streamlit/Plotly. "
        "Hasilnya bermanfaat bagi manajemen rumah sakit untuk perencanaan kapasitas tempat tidur dan kendali biaya, bagi regulator NYSDOH untuk pemetaan ketimpangan layanan urban–rural, serta bagi pihak penjamin (Medicare, Medicaid, swasta) sebagai *benchmark* efisiensi fasilitas.\n"
    )
    add("### 1.4 Justifikasi Pendekatan Big Data\n")
    add("| Pertimbangan | Penjelasan |")
    add("| :--- | :--- |")
    add(f"| Ukuran data dan laju pertumbuhan | Dataset SPARCS 2021 berjumlah **{fmt_int(s2['row_count'])} baris** dengan ukuran CSV **{fmt_dec(s2['file_size_mb_decimal'])} MB** (33 kolom) dan bertambah ~2 juta baris per tahun, sehingga akumulasi multi-tahun mencapai puluhan juta catatan (> 5 GB). |")
    add("| Keterbatasan alat konvensional | Microsoft Excel dibatasi 1.048.576 baris sehingga gagal memuat separuh data; Pandas *single-thread* memuat seluruh CSV ke RAM sekaligus sehingga rentan kelebihan memori saat agregasi multi-dimensi dan pemodelan. |")
    add("| Manfaat platform yang dipilih | **PySpark** memproses data secara paralel multi-core dengan *Catalyst Optimizer*, **Apache Parquet (Snappy)** terpartisi memangkas I/O disk secara drastis melalui *partition & column pruning*, dan **MLlib** melatih model pada jutaan baris secara efisien. |")
    add("| Biaya dan kelayakan (free tier, kuota) | Seluruh komponen Jalur B (*open-source*) berjalan lokal tanpa biaya komputasi cloud (**$0**), bebas kuota harian, dan *serving layer* (< 1 MB) siap di-hosting gratis di Streamlit Community Cloud. |\n")

    # BAB 2
    add("## Bab 2. Identifikasi Data (Tahap 2)\n")
    add("### 2.1 Sumber Data\n")
    add("| Aspek | Keterangan |")
    add("| :--- | :--- |")
    add(f"| Nama dataset | {s2['dataset_name']} |")
    add(f"| Penyedia dan tautan | {s2['provider']} ({s2['landing_page_url']}) |")
    add("| Lisensi dan ketentuan penggunaan | Open Data Publik Pemerintah Negara Bagian New York (De-Identified Public Use File; bebas digunakan untuk riset & analisis tanpa upaya re-identifikasi) |")
    add("| Rentang waktu dan cakupan | Tahun kalender pemulangan 2021, mencakup seluruh rumah sakit berlisensi di 8 Health Service Area Negara Bagian New York |")
    add("| Format | CSV (berkas datar standar RFC 4180) |")
    add("| Struktur | Terstruktur (tabular 33 kolom) |\n")

    add("### 2.2 Bukti Karakteristik 5V\n")
    add("| V | Bukti pada Dataset | Memenuhi |")
    add("| :--- | :--- | :--- |")
    add(f"| Volume | Jumlah baris: **{fmt_int(s2['row_count'])}**; ukuran CSV: **{fmt_dec(s2['file_size_mb_decimal'])} MB** ({fmt_dec(s2['file_size_mib'])} MiB) — melampaui syarat >= 500.000 baris atau 500 MB. | Ya |")
    add("| Velocity | Pembaruan *batch* tahunan dari kompilasi pelaporan episode rawat inap harian ratusan fasilitas kesehatan di New York. | Ya |")
    add(f"| Variety | **{s2['column_count']} atribut** campuran: ID fasilitas, kategorikal demografis, kode klinis standar medis (CCSR, APR-DRG, APR-MDC), ordinal keparahan, indikator biner, teks sensor `'120 +'`, serta numerik desimal biaya USD. | Ya |")
    add(f"| Veracity | Ditemukan nilai kosong pada kolom non-wajib & teredaksi privasi (total sel kosong awal **{fmt_dec(qm['missing_pct_before'], 2)}%**), nilai tersensor `'120 +'` sebanyak **{fmt_int(s2['los_120_plus_count'])} baris**, serta anomali kode keparahan 0 dan biaya tidak valid. | Ya |")
    add("| Value | Mendukung keputusan strategis pengendalian lama rawat inap, efisiensi pembiayaan rumah sakit, alokasi sumber daya IGD, serta prediksi risiko *Long Stay*. | Ya |\n")

    add("### 2.3 Data Dictionary Awal\n")
    add("| No | Nama Kolom | Tipe Data (Raw -> Target) | Deskripsi | Contoh Nilai |")
    add("| :--- | :--- | :--- | :--- | :--- |")
    for col in s2["columns_profile"]:
        cname = col["name"]
        t_desc, c_desc = dd_map.get(cname, ("String", "Atribut dataset SPARCS 2021."))
        samples = ", ".join(col["sample_values"][:2]) if col["sample_values"] else "-"
        add(f"| {col['index']} | `{cname}` | {t_desc} | {c_desc} | `{samples}` |")
    add("")

    add("### 2.4 Aspek Legal dan Etika\n")
    add(
        "Dataset SPARCS telah melalui proses de-identifikasi oleh NYSDOH sesuai standar privasi kesehatan Amerika Serikat (**HIPAA**). Seluruh pengenal langsung (nama, nomor rekam medis, tanggal masuk/keluar harian, serta dua digit terakhir kode pos wilayah berpopulasi rendah) telah dihapus atau disensor (`Zip Code - 3 digits`, `Age Group`). "
        "Penggunaan data dalam proyek ini mematuhi ketentuan lisensi publik dengan tidak melakukan upaya re-identifikasi individu maupun pengaitan ke basis data identitas eksternal.\n"
    )

    # BAB 3
    add("## Bab 3. Akuisisi dan Penyaringan Data (Tahap 3)\n")
    add("### 3.1 Cara Akuisisi\n")
    add("| Aspek | Keterangan |")
    add("| :--- | :--- |")
    add("| Metode | Unduhan terprogram (*streaming HTTP GET*) menggunakan skrip Python (`scripts/stage3_acquire_and_filter.py`) langsung dari API export resmi Socrata NYSDOH |")
    add(f"| Tanggal akuisisi | {s3['acquired_at']} |")
    add(f"| Jumlah dan ukuran berkas | 1 berkas CSV (`sparcs_2021_raw.csv`), **{fmt_dec(s3['file_size_mb_decimal'])} MB** ({fmt_int(s3['file_size_bytes'])} bytes) |")
    add(f"| Lokasi data mentah | `{s3['raw_file_path']}` (lokal, tidak diubah; SHA-256: `{s3['sha256'][:24]}...`) |\n")

    add("### 3.2 Log Akuisisi\n")
    add("| No | Langkah | Perintah atau Skrip | Hasil |")
    add("| :--- | :--- | :--- | :--- |")
    add(f"| 1 | Unduh streaming CSV resmi dari `tg3i-cinn` | `python scripts/stage3_acquire_and_filter.py` | Tersimpan `{s3['raw_file_path']}` ({fmt_dec(s3['file_size_mb_decimal'])} MB) |")
    add(f"| 2 | Hitung checksum SHA-256 & profil awal CSV | `compute_sha256()` & `profile_raw_csv()` | {fmt_int(s3['row_count_raw'])} baris, {s3['column_count_raw']} kolom; SHA-256 terverifikasi utuh |\n")

    add("### 3.3 Penyaringan Awal\n")
    add("| Filter | Alasan | Baris / Ukuran Sebelum | Baris / Ukuran Sesudah |")
    add("| :--- | :--- | :--- | :--- |")
    f_scope = s3["initial_scope_filters"][0]
    add(f"| {f_scope['filter']} | {f_scope['reason']} | {fmt_int(f_scope['rows_before'])} baris / {fmt_dec(s3['file_size_mb_decimal'])} MB | {fmt_int(f_scope['rows_after'])} baris ({fmt_int(f_scope['rows_removed'])} baris dibuang) |")
    add("| Retensi 33 kolom pada lapisan Raw | Menjaga kelengkapan audit kualitas data sebelum pembersihan | 33 kolom | 33 kolom |\n")

    # BAB 4
    add("## Bab 4. Ekstraksi dan Penyimpanan Data (Tahap 4)\n")
    add("### 4.1 Arsitektur Penyimpanan\n")
    add(
        "Pipeline dirancang mengikuti arsitektur *medallion* tiga lapis (**Raw → Clean → Analytics**) ditambah *Serving Layer* ringan untuk visualisasi. "
        "Data mentah CSV dibaca oleh PySpark, dinormalisasi nama kolomnya ke `snake_case`, disimpan ke **Raw Parquet (Snappy)**, divalidasi menjadi **Clean Parquet** terpartisi `hospital_service_area`, lalu diintegrasikan dengan tabel referensi populasi menjadi **Analytics Parquet** terpartisi dan terurut lokal.\n"
    )
    add("![Arsitektur Pipeline Big Data SPARCS 2021](../docs/architecture_diagram.png)\n")

    add("### 4.2 Lapisan Penyimpanan\n")
    add("| Lapisan | Lokasi | Format | Ukuran | Partisi / Cluster |")
    add("| :--- | :--- | :--- | :--- | :--- |")
    add(f"| Raw (mentah CSV) | `data/raw/sparcs_2021_raw.csv` | CSV | {fmt_dec(s4['raw_csv_mb_decimal'])} MB | Tidak dipartisi (berkas tunggal utuh) |")
    add(f"| Raw (ekstrak Parquet) | `data/raw/sparcs_2021_raw.parquet` | Parquet (Snappy) | {fmt_dec(s4['raw_parquet_mb_decimal'])} MB | {s4['parquet_part_files']} file partisi internal Spark |")
    add(f"| Clean (bersih) | `data/clean/sparcs_2021_clean.parquet` | Parquet (Snappy) | {fmt_dec(qm['data_size_mb_after'])} MB | Partisi berdasarkan `hospital_service_area` ({sc['hsa_partitions_count']} partisi) |")
    add(f"| Analytics (analitik) | `data/analytics/sparcs_2021_analytics.parquet` | Parquet (Snappy) | {fmt_dec(s6['analytics_size_mb'])} MB | Partisi `hospital_service_area` + Sort (`apr_severity_of_illness_code`, `type_of_admission`) |")
    add(f"| Serving (dashboard) | `data/serving/*.parquet` | Parquet | {fmt_dec(s6['serving_cubes']['total_size_mb'], 3)} MB | 8 berkas kubus agregasi siap Streamlit Cloud |\n")

    add("### 4.3 Skema dan Bukti Penyimpanan\n")
    add(
        f"Ekstraksi PySpark berhasil memuat tepat **{fmt_int(s4['row_count_parquet'])} baris** dan **{s4['column_count']} kolom** ke dalam lapisan Raw Parquet dengan tingkat penghematan ruang penyimpanan sebesar **{fmt_dec(s4['space_saved_pct'])}%** dibanding berkas CSV sumber.\n"
    )
    add("![Bukti Skema dan Jumlah Baris PySpark](../docs/figures/stage4_schema_proof.png)\n")

    add("### 4.4 Alasan Pemilihan Format dan Platform\n")
    add(
        "Format **Apache Parquet dengan kompresi Snappy** dipilih dibanding CSV atau JSON karena bersifat kolumnar (*columnar storage*), sehingga Spark SQL hanya membaca kolom yang relevan (*column pruning*) dan langsung memanfaatkan metadata statistik min/max tiap blok data (*predicate pushdown*). "
        "Dibanding klaster HDFS terpisah, **PySpark lokal terintegrasi dengan Parquet terpartisi** memberikan efisiensi I/O tinggi tanpa overhead administrasi NameNode/DataNode sambil tetap kompatibel penuh bila dipindahkan ke klaster Spark atau Cloud Storage.\n"
    )

    # BAB 5
    add("## Bab 5. Validasi dan Pembersihan Data (Tahap 5)\n")
    add("### 5.1 Profiling Data\n")
    top_missing = sorted(
        s5["profiling_before"]["missing_by_column"].items(),
        key=lambda kv: kv[1]["missing_count"],
        reverse=True,
    )[:6]
    miss_desc = ", ".join(f"`{k}` ({fmt_dec(v['missing_pct'])}%)" for k, v in top_missing)
    add(
        f"Hasil pemindaian awal pada **{fmt_int(qm['rows_before'])} baris** menunjukkan tingkat kekosongan sel keseluruhan sebesar **{fmt_dec(qm['missing_pct_before'])}%** (dan kolom wajib inti **{fmt_dec(qm['core_missing_pct_before'])}%**). "
        f"Kolom dengan kekosongan tertinggi berasal dari atribut bersyarat (*Missing By Design*) maupun anonimisasi, yakni: {miss_desc}. "
        f"Selain itu ditemukan **{fmt_int(s5['profiling_before']['los_120_plus_count'])} baris** berformat teks `'120 +'` pada `length_of_stay`, **{fmt_int(qm['duplicates_before'])} baris** duplikat eksak, serta **{fmt_int(qm['out_of_range_before'])} baris** di luar rentang valid klinis/finansial.\n"
    )

    add("### 5.2 Aturan Validasi dan Penanganan\n")
    add("| No | Aturan Validasi | Dimensi Kualitas | Pelanggaran Ditemukan | Penanganan | Alasan | Dampak (baris) |")
    add("| :--- | :--- | :--- | ---: | :--- | :--- | ---: |")
    for r in s5["validation_rules"]:
        add(
            f"| {r['no']} | {r['rule']} | {r['dimension']} | {fmt_int(r['violations_found'])} | "
            f"{r['handling']} | {r['reason']} | {fmt_int(r['impact_rows'])} |"
        )
    add("")

    add("### 5.3 Metrik Kualitas Data\n")
    add("| Indikator | Sebelum | Sesudah |")
    add("| :--- | ---: | ---: |")
    add(f"| Jumlah baris | {fmt_int(qm['rows_before'])} | {fmt_int(qm['rows_after'])} (retensi {fmt_dec(qm['retention_pct'])}%) |")
    add(f"| Persentase data kosong (keseluruhan / wajib inti) | {fmt_dec(qm['missing_pct_before'])}% / {fmt_dec(qm['core_missing_pct_before'])}% | {fmt_dec(qm['missing_pct_after'])}% / {fmt_dec(qm['core_missing_pct_after'])}% |")
    add(f"| Jumlah duplikat eksak | {fmt_int(qm['duplicates_before'])} | {fmt_int(qm['duplicates_after'])} |")
    add(f"| Jumlah nilai di luar rentang valid | {fmt_int(qm['out_of_range_before'])} | {fmt_int(qm['out_of_range_after'])} |")
    add(f"| Ukuran data Parquet | {fmt_dec(qm['data_size_mb_before'])} MB | {fmt_dec(qm['data_size_mb_after'])} MB |\n")
    add("![Metrik Kualitas Data Sebelum vs Sesudah Cleaning](../docs/figures/fig5_quality_before_after.png)\n")

    add("### 5.4 Kode Pembersihan\n")
    add("Potongan kode PySpark utama pada `scripts/stage5_validate_and_clean.py` (kode lengkap tersedia pada repository GitHub):\n")
    add("```python")
    add('df_typed = (df_std.withColumn("is_los_capped_120plus", F.col("length_of_stay") == "120 +")')
    add('    .withColumn("length_of_stay", F.when(F.col("length_of_stay") == "120 +", F.lit(120))')
    add('        .otherwise(F.regexp_replace(F.col("length_of_stay"), r"[^0-9-]", "").cast(IntegerType())))')
    add('    .withColumn("total_charges", F.regexp_replace(F.col("total_charges"), r"[^0-9.-]", "").cast(DoubleType()))')
    add('    .withColumn("total_costs", F.regexp_replace(F.col("total_costs"), r"[^0-9.-]", "").cast(DoubleType())))')
    add('df_clean = df_typed.filter(~core_null_cond).fillna(fill_map).dropDuplicates().filter(~invalid_range_cond)')
    add("df_clean.write.mode('overwrite').partitionBy('hospital_service_area').parquet(str(CLEAN_PARQUET_PATH))")
    add("```\n")

    add("### 5.5 Skalabilitas Proses Cleaning\n")
    add("| Aspek | Hasil |")
    add("| :--- | :--- |")
    add(f"| Alat yang dipakai | {sc['tool']} |")
    add(f"| Waktu proses total | {fmt_dec(sc['elapsed_sec'])} detik |")
    add(f"| Penggunaan memori driver & partisi | RSS Python driver: {fmt_dec(sc['python_driver_rss_mb'])} MB; partisi input: {sc['spark_partitions_input']}; shuffle partitions: {sc['spark_shuffle_partitions']}; partisi output HSA: {sc['hsa_partitions_count']} |")
    add("| Kendala pada data besar dan solusinya | Operasi `dropDuplicates()` global pada > 2 juta baris memerlukan *shuffle* mahal dan rawan OOM pada heap JVM standar; diatasi dengan alokasi `spark.driver.memory=4g`, penyetelan `shuffle.partitions=16`, dan format Raw Parquet terkompresi Snappy. |\n")

    # BAB 6
    add("## Bab 6. Agregasi dan Representasi Data (Tahap 6)\n")
    add("### 6.1 Fitur Turunan\n")
    add("| Fitur Baru | Rumus atau Aturan | Tujuan Analisis |")
    add("| :--- | :--- | :--- |")
    for feat in s6["derived_features"]:
        add(f"| `{feat['name']}` | `{feat['formula']}` | {feat['purpose']} |")
    add("")

    add("### 6.2 Integrasi Data\n")
    jr = s6["join_reference"]
    add(
        f"Tabel bersih diintegrasikan melalui operasi **Broadcast LEFT JOIN** dengan tabel referensi eksternal `{jr['table']}` menggunakan kunci penghubung `{jr['join_key']}`. "
        f"Tabel referensi tersebut memuat profil resmi ke-{jr['ref_regions_count']} wilayah *Health Service Area* (kode HSA, klasifikasi `Urban Metro` / `Suburban-Mixed` / `Rural-Upstate`, populasi Sensus AS 2020, luas wilayah, serta kepadatan penduduk), sehingga memungkinkan normalisasi volume pasien per 100.000 penduduk dan analisis disparitas urban–rural dengan tingkat kecocokan **{fmt_dec(jr['match_rate_pct'], 1)}%** (*unmatched rows* = {jr['unmatched_rows']}).\n"
    )

    add("### 6.3 Desain Tabel Analitik\n")
    add("| Aspek | Keterangan |")
    add("| :--- | :--- |")
    add(f"| Nama tabel analitik | `{s6['analytics_table_name']}` (`{s6['analytics_path']}`) |")
    add(f"| Granularitas | {s6['granularity']} |")
    add(f"| Partisi dan clustering | Partisi berdasarkan `hospital_service_area` dan pengurutan lokal (`sortWithinPartitions`) berdasarkan `apr_severity_of_illness_code`, `type_of_admission` untuk mempercepat filter klinis dan *predicate pushdown*. |")
    add(f"| Jumlah baris dan kolom akhir | **{fmt_int(s6['analytics_rows'])} baris**, **{s6['analytics_cols']} kolom** ({fmt_dec(s6['analytics_size_mb'])} MB); diringkas menjadi serving cubes **{fmt_dec(s6['serving_cubes']['total_size_mb'], 3)} MB**. |\n")

    # BAB 7
    add("## Bab 7. Analisis Data (Tahap 7)\n")
    add("### 7.1 Daftar Analisis\n")
    add("| No | Pertanyaan yang Dijawab | Jenis | Teknik | Lokasi Kode |")
    add("| :--- | :--- | :--- | :--- | :--- |")
    for qid in ["A1", "A2", "A3", "A4", "A5", "A6", "A7", "A8"]:
        item = a[qid]
        add(f"| {qid} | {item['question_ref']}: {item['title']} | {item['analysis_type']} | {item['technique']} | `scripts/stage7_analyze_and_optimize.py` |")
    add("")

    add("### 7.2 Hasil dan Interpretasi\n")
    interpretations = {
        "A1": (
            f"Dari populasi bersih `n = {fmt_int(a['A1']['sample_size_n'])}` kasus, **New York City** mendominasi dengan **{fmt_int(nyc_row['total_kasus'])} kasus** ({fmt_dec(nyc_row['pct_kasus'])}%) dan total biaya **USD {fmt_dec(nyc_row['total_charges_miliar_usd'])} miliar tagihan / USD {fmt_dec(nyc_row['total_costs_miliar_usd'])} miliar biaya aktual**. "
            f"Wilayah urban metro mencatat rata-rata biaya per kasus tertinggi (USD {fmt_int(nyc_row['avg_costs_usd'])}) dibanding wilayah *rural-upstate* akibat kompleksitas rujukan rumah sakit tersier."
        ),
        "A2": (
            f"Pada `n = {fmt_int(a['A2']['sample_size_n'])}` kasus (gender teridentifikasi M/F), kelompok usia >= 50 tahun menyumbang **{fmt_dec(m['pct_50plus'])}%** total kasus, dengan kelompok **70 or Older** mencatat rata-rata LOS **{fmt_dec(m['avg_los_70plus'])} hari** dan proporsi *Long Stay* **{fmt_dec(m['pct_long_70plus'])}%**. "
            f"Sebaliknya, kelompok dewasa muda perempuan (`18 to 29`, `F`) mencatat rata-rata LOS jauh lebih singkat (**{fmt_dec(m['avg_los_18_29_f'])} hari**) karena dominasi admisi persalinan."
        ),
        "A3": (
            f"Kategori diagnosis termahal adalah **{a3_top['apr_mdc_description']}** dengan total biaya **USD {fmt_dec(a3_top['total_costs_miliar_usd'], 3)} miliar** dari **{fmt_int(a3_top['total_kasus'])} kasus** (rata-rata USD {fmt_int(a3_top['avg_costs_usd'])}/kasus). "
            f"Kelompok penyakit sirkulasi, infeksi sistemik (termasuk COVID-19/sepsis), dan gangguan respirasi bersama-sama menyerap porsi utama pembiayaan rawat inap di seluruh Negara Bagian New York."
        ),
        "A4": (
            f"Pasangan segmen terbesar adalah admisi **{m['a4_top']['type_of_admission']}** dengan pembayar **{m['a4_top']['payment_typology_1']}** sebanyak **{fmt_int(m['a4_top']['total_kasus'])} kasus** ({fmt_dec(m['a4_top']['pct_kasus'])}% dari total kasus; rata-rata LOS **{fmt_dec(m['a4_top']['avg_los'])} hari** dan biaya rata-rata USD {fmt_int(m['a4_top']['avg_costs_usd'])}). "
            f"Admisi darurat memiliki rata-rata LOS dan proporsi keterlibatan IGD jauh lebih tinggi dibanding admisi *Elective* maupun *Newborn*."
        ),
        "A5": (
            f"Matriks diagnostik memperlihatkan eskalasi tajam: pasien tingkat keparahan **Extreme** mengalami rata-rata LOS **{fmt_dec(ext_avg_los)} hari** ({fmt_dec(m['ext_vs_minor_los_ratio'], 1)}x lebih lama) dan biaya rata-rata **USD {fmt_int(ext_avg_cost)}** ({fmt_dec(m['ext_vs_minor_cost_ratio'], 1)}x lebih mahal) dibanding tingkat **Minor** ({fmt_dec(minor_avg_los)} hari; USD {fmt_int(minor_avg_cost)}). "
            f"Pada irisan keparahan *Extreme* dan risiko mortalitas *Extreme*, tingkat mortalitas *in-hospital* mencapai **{fmt_dec(m['ext_ext_row']['pct_mortality'])}%**."
        ),
        "A6": (
            f"Sebanyak **{fmt_dec(ed_y_pct)}%** kasus rawat inap masuk melalui jalur IGD (`Y`). Pada tingkat keparahan yang setara, jalur IGD secara konsisten menunjukkan proporsi *Long Stay* dan beban admisi akut yang menuntut kesiapan transisi pasien ke ruang rawat inap."
        ),
        "A7": (
            f"Evaluasi pada `n = {fmt_int(a['A7']['sample_size_n'])}` kasus bebas outlier ekstrem CCR mengungkap disparitas efisiensi: wilayah `Urban Metro` mencatat rata-rata biaya/hari **USD {fmt_int(m['urban_cpd'])}** dengan rata-rata CCR **{fmt_dec(m['urban_ccr'], 4)}**, dibandingkan wilayah `Rural-Upstate` dengan biaya/hari **USD {fmt_int(m['rural_cpd'])}** dan CCR **{fmt_dec(m['rural_ccr'], 4)}**."
        ),
        "A8": (
            f"Benchmarking *Window Function* terhadap **{a['A8']['eligible_hospitals_count']} rumah sakit** bervolume >= 1.000 kasus (`n = {fmt_int(a['A8']['sample_size_n'])}`) mengidentifikasi **{top_rs['facility_name']}** ({top_rs['hospital_service_area']}) memiliki deviasi biaya tertinggi (**+{fmt_dec(top_rs['cost_dev_pct_vs_hsa'])}%** di atas rata-rata wilayahnya, rata-rata USD {fmt_int(top_rs['avg_cost_usd'])}), sedangkan **{low_rs['facility_name']}** mencatat efisiensi biaya tertinggi (**{fmt_dec(low_rs['cost_dev_pct_vs_hsa'])}%**)."
        ),
    }

    for qid in ["A1", "A2", "A3", "A4", "A5", "A6", "A7", "A8"]:
        item = a[qid]
        add(f"#### {qid}. {item['title']}\n")
        add(f"*Sampel: `n = {fmt_int(item['sample_size_n'])}` baris | Waktu Spark SQL: {fmt_dec(item['elapsed_sec'], 3)} detik*\n")
        add("```sql")
        add(item["sql"])
        add("```\n")
        rows = item["rows"][:8]
        if rows:
            cols = list(rows[0].keys())
            add("| " + " | ".join(cols) + " |")
            add("| " + " | ".join(["---"] * len(cols)) + " |")
            for r in rows:
                vals = []
                for c in cols:
                    v = r[c]
                    if isinstance(v, float):
                        vals.append(fmt_dec(v, 2))
                    elif isinstance(v, int):
                        vals.append(fmt_int(v))
                    else:
                        vals.append(str(v)[:42])
                add("| " + " | ".join(vals) + " |")
            add("")
        add(f"**Interpretasi:** {interpretations[qid]}\n")

    add("### 7.3 Performa dan Optimasi\n")
    b0, b1, b2 = bench["scenarios"]
    add("| Aspek | Sebelum Optimasi (CSV Full Scan) | Sesudah Optimasi (Parquet + Pruning) | Sesudah Optimasi + Cache |")
    add("| :--- | :--- | :--- | :--- |")
    add(f"| Teknik | {b0['technique']} | {b1['technique']} | {b2['technique']} |")
    add(f"| Data diproses di disk | {fmt_dec(b0['data_scanned_mb'])} MB | {fmt_dec(b1['data_scanned_mb'])} MB (proyeksi kolom ~{fmt_dec(b1.get('projected_col_io_mb', 0))} MB) | 0,00 MB (in-memory) |")
    add(f"| Waktu eksekusi rata-rata (3x run) | {fmt_dec(b0['avg_exec_sec'], 3)} detik | {fmt_dec(b1['avg_exec_sec'], 3)} detik (**{fmt_dec(b1['speedup_vs_csv'])}x lebih cepat**) | {fmt_dec(b2['avg_exec_sec'], 3)} detik (**{fmt_dec(b2['speedup_vs_csv'])}x lebih cepat**) |")
    add("| Perkiraan biaya / kuota | $0 (CPU lokal penuh) | $0 (pengurangan I/O disk " + fmt_dec(bench['io_reduction_pct']) + "%) | $0 (instan untuk kueri berulang) |\n")
    add("![Benchmark Optimasi Query Spark](../docs/figures/fig7_optimization_benchmark.png)\n")

    add("### 7.4 (Nilai Tambah) Pemodelan Machine Learning (PySpark MLlib)\n")
    add(
        f"Model klasifikasi biner dibangun menggunakan **PySpark MLlib** pada **{fmt_int(ml['train_rows'])} baris latih** (80%) dan diuji pada **{fmt_int(ml['test_rows'])} baris uji** (20%, proporsi kelas positif *Long Stay* = **{fmt_dec(ml['positive_rate_test_pct'])}%**) dengan 10 fitur klinis-operasional (*{ml['num_encoded_features']} dimensi one-hot*).\n"
    )
    add("| Model | AUC-ROC | AUC-PR | Accuracy | Precision (+) | Recall (+) | F1-Score (+) | Waktu Latih |")
    add("| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |")
    for mdl in ml["models"]:
        add(
            f"| {mdl['model_name']} | {fmt_dec(mdl['auc_roc'], 4)} | {fmt_dec(mdl['auc_pr'], 4)} | {fmt_dec(mdl['accuracy'], 4)} | "
            f"{fmt_dec(mdl['precision_pos'], 4)} | {fmt_dec(mdl['recall_pos'], 4)} | {fmt_dec(mdl['f1_pos'], 4)} | {fmt_dec(mdl['train_time_sec'])} dtk |"
        )
    add("")
    add("![Evaluasi Model MLlib dan Feature Importance](../docs/figures/fig7_ml_performance.png)\n")

    # BAB 8
    add("## Bab 8. Visualisasi (Tahap 8)\n")
    add("### 8.1 Rancangan Dashboard\n")
    add(
        "Dashboard interaktif dibangun menggunakan **Streamlit dan Plotly** (`dashboard/app.py`) dengan membaca *serving layer* berukuran ringkas (< 1 MB) agar responsif secara lokal maupun melalui Streamlit Community Cloud (tautan: `[TAUTAN DASHBOARD STREAMLIT CLOUD]`).\n"
    )
    add("![Pratinjau Dashboard Bagian 1](../docs/figures/fig8_dashboard_preview_overview.png)\n")
    add("![Pratinjau Dashboard Bagian 2](../docs/figures/fig8_dashboard_preview_diagnostic.png)\n")
    add("| No | Visual | Jenis Grafik | Alasan Pemilihan | Sumber Analisis |")
    add("| :--- | :--- | :--- | :--- | :--- |")
    v_rows = [
        ("V1", "Beban Biaya & Volume Kasus per Wilayah", "Horizontal Bar Chart", "Memudahkan perbandingan peringkat 8 wilayah HSA yang namanya panjang secara jelas.", "A1"),
        ("V2", "Rata-rata LOS Menurut Kelompok Usia & Gender", "Grouped Bar Chart", "Membandingkan pola durasi rawat pria vs wanita lintas lima kelompok usia.", "A2"),
        ("V3", "Top 15 Kategori Diagnosis Utama (APR MDC)", "Horizontal Bar + Skala Warna", "Menampilkan peringkat beban biaya diagnosis terbesar sekaligus intensitas biaya per kasus.", "A3"),
        ("V4", "Komposisi Tipe Admisi & Pembayar Utama", "Donut Chart & Bar Chart", "Menunjukkan porsi kategori admisi dan sumber pembiayaan paling dominan.", "A4"),
        ("V5", "Matriks Keparahan x Risiko Mortalitas", "Heatmap Interaktif", "Memvisualisasikan eskalasi LOS dan % kematian pada kombinasi dua skala ordinal.", "A5"),
        ("V6", "Dampak Jalur Masuk IGD vs Non-IGD", "Grouped Bar Chart", "Menonjolkan selisih proporsi Long Stay pasien IGD pada tiap tingkat keparahan.", "A6"),
        ("V7", "Disparitas Efisiensi Biaya (CCR vs Biaya/Hari)", "Bubble Scatter Plot", "Memetakan hubungan CCR, biaya harian, kelas wilayah, dan volume kasus sekaligus.", "A7"),
        ("V8", "Benchmarking Rumah Sakit vs Rata-rata Wilayah", "Scatter Plot + Tabel Peringkat", "Menyorot rumah sakit berdeviasi biaya tinggi/rendah dibandingkan rata-rata HSA-nya.", "A8"),
    ]
    for vno, vname, vtype, vwhy, vsrc in v_rows:
        add(f"| {vno} | {vname} | {vtype} | {vwhy} | {vsrc} |")
    add("")

    add("### 8.2 Filter dan Interaktivitas\n")
    add(
        "Dashboard dilengkapi **enam filter sidebar multi-pilih** (`Wilayah Layanan HSA`, `Kelas Wilayah`, `Tipe Admisi`, `Kelompok Usia`, `Tingkat Keparahan`, dan `Sumber Pembayaran Utama`) serta indikator sampel aktif dinamis (`n` dari total populasi) dan tombol pilihan metrik heatmap (`LOS` vs `% Mortalitas`), sehingga pengambil keputusan dapat melakukan *drill-down* ke subpopulasi spesifik secara langsung.\n"
    )

    # BAB 9
    add("## Bab 9. Pemanfaatan Hasil (Tahap 9)\n")
    add("### 9.1 Insight Utama\n")
    add("| No | Temuan | Bukti (angka / visual) | Makna atau Penyebab | Rekomendasi |")
    add("| :--- | :--- | :--- | :--- | :--- |")
    insights = [
        ("1. Konsentrasi beban biaya di New York City",
         f"NYC mencakup {fmt_dec(nyc_row['pct_kasus'])}% volume kasus ({fmt_int(nyc_row['total_kasus'])}) dan USD {fmt_dec(nyc_row['total_costs_miliar_usd'], 3)} miliar biaya aktual (A1, V1).",
         "Kepadatan penduduk tinggi dan konsentrasi pusat rujukan spesialistik tersier menaikkan volume dan biaya per episode.",
         "Terapkan koordinasi rujukan regional dan ekspansi layanan rawat jalan/perawatan rumah (home health) pasca-stabilisasi di NYC."),
        ("2. Tingkat keparahan klinis adalah pendorong utama Long Stay",
         f"Kasus Extreme mencatat rata-rata LOS {fmt_dec(ext_avg_los)} hari (biaya USD {fmt_int(ext_avg_cost)}) vs Minor {fmt_dec(minor_avg_los)} hari (A5, V5).",
         "Komplikasi multi-organ dan risiko mortalitas tinggi membutuhkan perawatan intensif serta prosedur bedah kompleks berkepanjangan.",
         "Aktifkan tim *case management* sejak hari ke-1 bagi pasien APR Severity >= 3 untuk menyiapkan rencana pemulangan dini."),
        ("3. Beban tinggi jalur masuk IGD terhadap kapasitas rawat inap",
         f"Sebanyak {fmt_dec(ed_y_pct)}% seluruh rawat inap masuk melalui IGD (A6, V6).",
         "Ketergantungan pasien pada IGD sebagai pintu masuk utama memperberat kepadatan ruang perawatan akut.",
         "Perkuat akses klinik layanan primer dan unit observasi cepat IGD untuk mencegah admisi rawat inap yang tidak perlu."),
        ("4. Dominasi penyakit sirkulasi, infeksi & pembiayaan publik",
         f"Top diagnosis {a3_top['apr_mdc_description']} menyerap USD {fmt_dec(a3_top['total_costs_miliar_usd'], 3)} miliar; {m['a4_top']['type_of_admission']} ({m['a4_top']['payment_typology_1']}) menjadi segmen terbesar sebanyak {fmt_int(m['a4_top']['total_kasus'])} kasus (A3–A4, V3–V4).",
         "Penuaan demografis (70+ tahun), penyakit kardiovaskular, dan gelombang infeksi sistemik/respirasi menekan anggaran Medicare & Medicaid.",
         "Fokuskan program manajemen penyakit kronis dan pencegahan readmisi bagi peserta Medicare/Medicaid."),
        ("5. Disparitas tajam antar-rumah sakit dalam satu wilayah",
         f"{top_rs['facility_name']} berdeviasi +{fmt_dec(top_rs['cost_dev_pct_vs_hsa'])}% biaya di atas rata-rata HSA-nya, berbanding terbalik dengan {low_rs['facility_name']} ({fmt_dec(low_rs['cost_dev_pct_vs_hsa'])}%) (A8, V8).",
         "Perbedaan tipe layanan (misalnya RS rehabilitasi khusus seperti Helen Hayes Hospital dan RS rujukan akademik tersier) serta variasi struktur biaya tetap dibanding RS komunitas.",
         "Lakukan audit jalur klinis (*clinical pathway*) dan perbandingan tarif antarfasilitas dengan case-mix sebanding."),
        ("6. Efektivitas arsitektur Parquet terpartisi & prediksi MLlib",
         f"Parquet terpartisi mempercepat query {fmt_dec(speedup_pq)}x ({fmt_dec(speedup_cache)}x cached) dengan hemat I/O {fmt_dec(bench['io_reduction_pct'])}%; Random Forest mencapai AUC-ROC {fmt_dec(rf_m['auc_roc'], 4)} (Bab 7.3–7.4).",
         "Penyimpanan kolumnar terpartisi memangkas pembacaan blok tidak relevan, sementara fitur klinis-admisi prediktif terhadap durasi rawat.",
         "Integrasikan model skor risiko Long Stay ke sistem informasi admisi RS serta gunakan standar Parquet untuk analitik rutin."),
    ]
    for idx_i, (tem, buk, mak, rek) in enumerate(insights, start=1):
        add(f"| {idx_i} | {tem} | {buk} | {mak} | {rek} |")
    add("")

    add("### 9.2 Jawaban atas Pertanyaan Analisis\n")
    add("| Pertanyaan | Jawaban Singkat Berbasis Data |")
    add("| :--- | :--- |")
    add(f"| Q1 | Dari {fmt_int(total_cases)} kasus bersih di 8 HSA, rata-rata LOS adalah {fmt_dec(avg_los_global)} hari ({fmt_dec(pct_long_global)}% Long Stay) dengan total biaya aktual USD {fmt_dec(total_costs_b)} miliar; beban tertinggi terpusat di New York City ({fmt_dec(nyc_row['pct_kasus'])}%), kelompok usia >= 50 tahun, serta diagnosis sirkulasi dan infeksi/respirasi. |")
    add(f"| Q2 | Pemicu utama lonjakan LOS dan biaya adalah tingkat keparahan APR Severity Extreme (LOS {fmt_dec(ext_avg_los)} hari) dan risiko mortalitas tinggi, jalur masuk IGD ({fmt_dec(ed_y_pct)}% kasus), serta disparitas markup/CCR antara wilayah Urban Metro dan Rural-Upstate. |")
    add(f"| Q3 | Analisis *Window Function* terhadap {a['A8']['eligible_hospitals_count']} RS mengidentifikasi deviasi biaya ekstrem mulai {fmt_dec(low_rs['cost_dev_pct_vs_hsa'])}% hingga +{fmt_dec(top_rs['cost_dev_pct_vs_hsa'])}% dibanding rata-rata HSA; model Random Forest PySpark MLlib mampu memprediksi risiko *Long Stay* dengan AUC-ROC {fmt_dec(rf_m['auc_roc'], 4)} (Logistic Regression: {fmt_dec(lr_m['auc_roc'], 4)}). |\n")

    add("### 9.3 Rekomendasi Tindakan\n")
    add(
        "1. **Manajemen Rumah Sakit (Direktur Medis & Kepala IGD):** Menerapkan sistem peringatan dini *Long Stay* berbasis skor keparahan dan usia saat admisi serta mengoptimalkan protokol *step-down care* untuk pasien IGD agar mempercepat perputaran tempat tidur.\n"
        "2. **Regulator Kesehatan (NYSDOH):** Memanfaatkan *benchmarking* deviasi biaya antarfasilitas berstandar wilayah (A8) untuk menyusun insentif efisiensi dan mengarahkan subsidi penguatan fasilitas *Rural-Upstate*.\n"
        "3. **Penjamin / Asuransi (Medicare, Medicaid, Komersial):** Mendorong skema pembayaran berbasis nilai (*value-based bundled payment*) dan evaluasi struktur markup tagihan pada segmen diagnosis berbiaya tertinggi.\n"
    )

    add("### 9.4 Keterbatasan dan Pengembangan\n")
    add(
        "Keterbatasan utama proyek ini meliputi: (a) sensor kanan nilai `length_of_stay` pada `'120 +'` hari sehingga episode rawat sangat panjang terpotong pada 120 hari; (b) tidak tersedianya tanggal admisi/pemulangan harian akibat de-identifikasi HIPAA sehingga analisis musiman bulanan tidak dapat dilakukan; dan (c) penggunaan atribut `apr_severity_of_illness_code` dan `apr_mdc_description` pada model MLlib mengandung unsur *retrospective coding* yang umumnya ditetapkan lengkap saat pemulangan pasien. "
        "Pengembangan selanjutnya disarankan menggabungkan data multi-tahun (2019–2023) untuk analisis tren longitudinal lintas pandemi serta melatih model prospektif khusus fitur saat admisi awal.\n"
    )

    add("### 9.5 Refleksi Etika\n")
    add(
        "Meskipun data SPARCS sudah teranonimisasi HIPAA, penggabungan metrik biaya dan rasio demografis berisiko menimbulkan bias interpretasi apabila rumah sakit rujukan publik berpasien rentan sosial-ekonomi disamakan begitu saja dengan rumah sakit elektif swasta tanpa penyesuaian *case-mix*. "
        "Seluruh kode di repository disimpan tanpa kredensial apa pun dan tidak menyertakan informasi pribadi pasien.\n"
    )

    add("## Daftar Pustaka\n")
    add("1. Agency for Healthcare Research and Quality (AHRQ). (2023). *Clinical Classifications Software Refined (CCSR) for ICD-10-CM Diagnoses and Procedures*. U.S. Department of Health and Human Services. https://hcup-us.ahrq.gov/toolssoftware/ccsr/ccs_refined.jsp")
    add("2. Apache Software Foundation. (2024). *Apache Parquet Documentation: File Format and Compression*. https://parquet.apache.org/docs/")
    add("3. Apache Software Foundation. (2024). *Apache Spark 3.5.3 Documentation: Spark SQL, DataFrames, and MLlib Guide*. https://spark.apache.org/docs/3.5.3/")
    add("4. Erl, T., Khattak, W., & Buhler, P. (2016). *Big Data Fundamentals: Concepts, Drivers & Techniques*. Prentice Hall.")
    add("5. Karau, H., Konwinski, A., Wendell, P., & Zaharia, M. (2020). *Learning Spark: Lightning-Fast Data Analytics* (2nd ed.). O'Reilly Media.")
    add("6. New York State Department of Health (NYSDOH). (2023). *Hospital Inpatient Discharges (SPARCS De-Identified): 2021 Dataset & Data Dictionary*. Health Data NY. https://health.data.ny.gov/Health/Hospital-Inpatient-Discharges-SPARCS-De-Identified/tg3i-cinn\n")

    add("## Lampiran\n")
    add("### Lampiran A. Tautan dan Langkah Reproduksi\n")
    add("| Item | Isi |")
    add("| :--- | :--- |")
    add("| Repository GitHub | [TAUTAN REPOSITORY GITHUB PRIBADI] |")
    add("| Dashboard | [TAUTAN DASHBOARD STREAMLIT CLOUD] (lokal: `streamlit run dashboard/app.py`) |")
    add("| Video demo | [TAUTAN VIDEO DEMO 3 MENIT] |")
    add("| Langkah menjalankan ulang | `conda env create -f environment.yml` → `python scripts/stage3_acquire_and_filter.py` → `python scripts/stage4_extract_and_store.py` → `python scripts/stage5_validate_and_clean.py` → `python scripts/stage6_aggregate_and_represent.py` → `python scripts/stage7_analyze_and_optimize.py` → `python scripts/generate_report_figures.py` → `streamlit run dashboard/app.py` |\n")

    add("### Lampiran B. Log Pengerjaan Individu\n")
    add("| Tanggal | Tahap | Aktivitas | Bukti (Commit / Output) |")
    add("| :--- | :--- | :--- | :--- |")
    for c in d["git_commits"]:
        add(f"| {c['date']} | Git Log | {c['msg']} | Commit `{c['hash']}` |")
    add("| 2026-12-06 | Tahap 9 | Penyusunan laporan akhir (Bab 1-9, Lampiran A-D) dan README | `report/laporan_big_data_sparcs2021.docx` |\n")

    add("### Lampiran C. Pernyataan Integritas Akademik\n")
    add(
        "Saya menyatakan project ini saya kerjakan sendiri, seluruh sumber dirujuk dengan benar, dan penggunaan alat bantu AI (jika ada) saya cantumkan di bawah ini beserta bagian yang dibantu.\n\n"
        "- **Penggunaan AI:** Ada — menggunakan asisten AI (Antigravity / Google DeepMind) sebagai alat bantu teknis dalam penyusunan struktur skrip PySpark/SQL, perancangan antarmuka dashboard Streamlit/Plotly, serta penyuntingan bahasa laporan berdasarkan hasil eksekusi aktual pada lingkungan lokal; seluruh pemilihan dataset, validasi hasil, dan verifikasi pemahaman untuk presentasi dilakukan secara mandiri.\n"
        "- **Tanda tangan:** `[NAMA LENGKAP & TANDA TANGAN]`\n"
    )

    add("### Lampiran D. Checklist Sebelum Pengumpulan\n")
    add("- [x] Dataset memenuhi syarat volume (>= 500.000 baris atau 500 MB) dan siap/terdaftar di dosen")
    add("- [x] Bab 1 sampai 9 lengkap sesuai urutan tahap")
    add("- [x] Data mentah tidak diubah (terverifikasi SHA-256); seluruh perubahan ada di log cleaning")
    add("- [x] Satuan konsisten (hari & USD) dan metrik kualitas data sebelum-sesudah tersedia")
    add("- [x] Minimal 8 analisis (A1–A8) dengan metrik performa + nilai tambah MLlib")
    add("- [x] Dashboard interaktif memiliki 8 visual dan 6 filter dinamis")
    add("- [x] Minimal 5 insight dengan angka yang dapat ditelusuri ke Bab 7")
    add("- [x] Repository berisi README, kode, dan commit bertahap; tanpa kredensial")
    add("- [x] Semua teks petunjuk template sudah dihapus\n")

    return "\n".join(lines)


def style_table(table, col_widths: list[float] | None = None) -> None:
    """Terapkan tata letak tabel ringkas dan rapi agar laporan <= 20 halaman utama."""
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl_pr = table._tbl.tblPr
    borders = parse_xml(
        f'<w:tblBorders {nsdecls("w")}>'
        '<w:top w:val="single" w:sz="4" w:space="0" w:color="CBD5E1"/>'
        '<w:bottom w:val="single" w:sz="4" w:space="0" w:color="CBD5E1"/>'
        '<w:insideH w:val="single" w:sz="4" w:space="0" w:color="E2E8F0"/>'
        '<w:left w:val="none"/><w:right w:val="none"/><w:insideV w:val="none"/>'
        "</w:tblBorders>"
    )
    tbl_pr.append(borders)

    for r_idx, row in enumerate(table.rows):
        tr_pr = row._tr.get_or_add_trPr()
        cant_split = OxmlElement("w:cantSplit")
        tr_pr.append(cant_split)
        if r_idx == 0:
            tbl_hdr = OxmlElement("w:tblHeader")
            tr_pr.append(tbl_hdr)
        for c_idx, cell in enumerate(row.cells):
            if col_widths and c_idx < len(col_widths):
                cell.width = Inches(col_widths[c_idx])
            tc_pr = cell._tc.get_or_add_tcPr()
            mar = parse_xml(
                f'<w:tcMar {nsdecls("w")}>'
                '<w:top w:w="36" w:type="dxa"/><w:bottom w:w="36" w:type="dxa"/>'
                '<w:left w:w="70" w:type="dxa"/><w:right w:w="70" w:type="dxa"/>'
                "</w:tcMar>"
            )
            tc_pr.append(mar)
            if r_idx == 0:
                shd = parse_xml(f'<w:shd {nsdecls("w")} w:fill="0F172A"/>')
                tc_pr.append(shd)
            elif r_idx % 2 == 1:
                shd = parse_xml(f'<w:shd {nsdecls("w")} w:fill="F8FAFC"/>')
                tc_pr.append(shd)

            for p in cell.paragraphs:
                p.paragraph_format.space_before = Pt(0)
                p.paragraph_format.space_after = Pt(1)
                p.paragraph_format.line_spacing = 1.05
                for run in p.runs:
                    run.font.name = "Calibri"
                    run.font.size = Pt(8.0)
                    if r_idx == 0:
                        run.bold = True
                        run.font.color.rgb = RGBColor(255, 255, 255)
                    else:
                        run.font.color.rgb = RGBColor(30, 41, 59)


def add_table(doc: Document, headers: list[str], rows: list[list[str]], col_widths: list[float] | None = None) -> None:
    """Tambahkan tabel ke dokumen Word."""
    tbl = doc.add_table(rows=1 + len(rows), cols=len(headers))
    for idx, h in enumerate(headers):
        tbl.rows[0].cells[idx].text = str(h)
    for r_i, row_vals in enumerate(rows, start=1):
        for c_i, val in enumerate(row_vals):
            tbl.rows[r_i].cells[c_i].text = str(val)
    style_table(tbl, col_widths)
    sp = doc.add_paragraph()
    sp.paragraph_format.space_before = Pt(0)
    sp.paragraph_format.space_after = Pt(3)


def add_heading(doc: Document, text: str, level: int) -> None:
    """Tambahkan judul bab/subbab berjarak rapat dan berwarna konsisten."""
    p = doc.add_paragraph()
    p.paragraph_format.keep_with_next = True
    if level == 1:
        p.paragraph_format.space_before = Pt(8)
        p.paragraph_format.space_after = Pt(3)
        run = p.add_run(text)
        run.bold = True
        run.font.size = Pt(12.5)
        run.font.color.rgb = RGBColor(15, 23, 42)
    elif level == 2:
        p.paragraph_format.space_before = Pt(5)
        p.paragraph_format.space_after = Pt(2)
        run = p.add_run(text)
        run.bold = True
        run.font.size = Pt(10.5)
        run.font.color.rgb = RGBColor(15, 118, 110)
    else:
        p.paragraph_format.space_before = Pt(4)
        p.paragraph_format.space_after = Pt(1.5)
        run = p.add_run(text)
        run.bold = True
        run.font.size = Pt(9.5)
        run.font.color.rgb = RGBColor(29, 78, 216)
    run.font.name = "Calibri"


def add_para(doc: Document, text: str, bold_prefix: str | None = None) -> None:
    """Tambahkan paragraf isi ringkas (9.5 pt Calibri, spasi 1.12)."""
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(3.5)
    p.paragraph_format.line_spacing = 1.12
    if bold_prefix:
        r0 = p.add_run(bold_prefix)
        r0.bold = True
        r0.font.name = "Calibri"
        r0.font.size = Pt(9.5)
        r0.font.color.rgb = RGBColor(15, 23, 42)
    r = p.add_run(text)
    r.font.name = "Calibri"
    r.font.size = Pt(9.5)
    r.font.color.rgb = RGBColor(30, 41, 59)


def add_code_block(doc: Document, code_text: str) -> None:
    """Tambahkan blok kode SQL/Python ringkas dengan font monospace kecil."""
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(1)
    p.paragraph_format.space_after = Pt(3)
    p.paragraph_format.line_spacing = 1.02
    p.paragraph_format.left_indent = Inches(0.12)
    r = p.add_run(code_text)
    r.font.name = "Consolas"
    r.font.size = Pt(7.5)
    r.font.color.rgb = RGBColor(15, 23, 42)


def add_image_centered(doc: Document, img_path: Path, width_in: float = 6.2, caption: str | None = None) -> None:
    """Sisipkan gambar PNG terpusat jika berkas tersedia."""
    if not img_path.exists():
        return
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(2)
    p.paragraph_format.space_after = Pt(2)
    run = p.add_run()
    run.add_picture(str(img_path), width=Inches(width_in))
    if caption:
        cp = doc.add_paragraph()
        cp.alignment = WD_ALIGN_PARAGRAPH.CENTER
        cp.paragraph_format.space_before = Pt(0)
        cp.paragraph_format.space_after = Pt(4)
        cr = cp.add_run(caption)
        cr.italic = True
        cr.font.name = "Calibri"
        cr.font.size = Pt(8.0)
        cr.font.color.rgb = RGBColor(100, 116, 139)


def generate_docx(d: dict) -> None:
    """Bangun laporan Word terstruktur (<= 20 halaman utama di luar lampiran)."""
    s2, s3, s4, s5, s6 = d["s2"], d["s3"], d["s4"], d["s5"], d["s6"]
    a, bench, ml = d["a"], d["bench"], d["ml"]
    qm, sc = s5["quality_metrics_comparison"], s5["scalability_metrics"]

    m = compute_report_metrics(d)
    total_cases, total_costs_b, total_charges_b = m["total_cases"], m["total_costs_b"], m["total_charges_b"]
    avg_los_global, pct_long_global, nyc_row = m["avg_los_global"], m["pct_long_global"], m["nyc_row"]
    minor_avg_los, ext_avg_los = m["minor_avg_los"], m["ext_avg_los"]
    ext_avg_cost, minor_avg_cost = m["ext_avg_cost"], m["minor_avg_cost"]
    a3_top, ed_y_pct, top_rs, low_rs = m["a3_top"], m["ed_y_pct"], m["top_rs"], m["low_rs"]
    rf_m, lr_m, speedup_pq, speedup_cache = m["rf_m"], m["lr_m"], m["speedup_pq"], m["speedup_cache"]
    dd_map = build_data_dictionary_descriptions()

    doc = Document()
    for sec in doc.sections:
        sec.top_margin = Cm(1.6)
        sec.bottom_margin = Cm(1.6)
        sec.left_margin = Cm(1.7)
        sec.right_margin = Cm(1.7)
        # Tambahkan nomor halaman di footer
        footer = sec.footer
        fp = footer.paragraphs[0]
        fp.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        fr = fp.add_run("Analisis Big Data SPARCS 2021 (Jalur B: PySpark & Streamlit)  |  Hal. ")
        fr.font.name = "Calibri"
        fr.font.size = Pt(8.0)
        fr.font.color.rgb = RGBColor(100, 116, 139)
        fldSimple = OxmlElement("w:fldSimple")
        fldSimple.set(qn("w:instr"), "PAGE")
        fp._p.append(fldSimple)

    # Halaman Judul + Ringkasan Eksekutif (Halaman 1)
    tp = doc.add_paragraph()
    tp.paragraph_format.space_before = Pt(2)
    tp.paragraph_format.space_after = Pt(2)
    tr = tp.add_run("LAPORAN INDIVIDU ANALISIS BIG DATA")
    tr.bold = True
    tr.font.name = "Calibri"
    tr.font.size = Pt(15)
    tr.font.color.rgb = RGBColor(15, 23, 42)

    subp = doc.add_paragraph()
    subp.paragraph_format.space_after = Pt(6)
    subr = subp.add_run("Mengikuti Siklus Analitik Big Data: dari Identifikasi Data hingga Pemanfaatan Hasil")
    subr.font.name = "Calibri"
    subr.font.size = Pt(10)
    subr.font.color.rgb = RGBColor(15, 118, 110)

    add_table(
        doc,
        ["Aspek", "Keterangan"],
        [
            ["Judul Project", "Analisis Pola Lama Rawat Inap, Efisiensi Biaya Rumah Sakit, dan Faktor Risiko Klinis pada Data Pasien Rawat Inap New York (SPARCS 2021) Menggunakan PySpark dan Streamlit"],
            ["Nama dan NIM", "[NAMA LENGKAP MAHASISWA] / [NIM]"],
            ["Program Studi / Kelas", "[PROGRAM STUDI / KELAS]"],
            ["Dosen Pengampu", "[NAMA DOSEN PENGAMPU]"],
            ["Dataset", "Hospital Inpatient Discharges (SPARCS De-Identified): 2021 — NYSDOH (health.data.ny.gov, ID: tg3i-cinn)"],
            ["Jalur Teknologi", "B (Python 3.11 + OpenJDK 17 + PySpark 3.5.3 + Parquet + Spark SQL + MLlib + Plotly & Streamlit)"],
            ["Tautan GitHub", "[TAUTAN REPOSITORY GITHUB PRIBADI]"],
            ["Tautan Dashboard", "[TAUTAN DASHBOARD STREAMLIT CLOUD]"],
            ["Tanggal Pengumpulan", "6 Desember 2026"],
        ],
        col_widths=[1.8, 5.2],
    )

    add_heading(doc, "Ringkasan Eksekutif", 1)
    add_para(
        doc,
        f"Proyek ini menjawab tantangan pengendalian lama rawat inap (Length of Stay / LOS) dan efisiensi pembiayaan rumah sakit menggunakan {fmt_int(s2['row_count'])} baris catatan pemulangan pasien rawat inap SPARCS Negara Bagian New York tahun 2021 ({fmt_dec(s2['file_size_mb_decimal'])} MB, 33 atribut). "
        f"Pemrosesan dilaksanakan melalui Jalur B (PySpark 3.5.3, Apache Parquet Snappy terpartisi wilayah, Spark SQL dengan Window Function dan JOIN referensi Sensus AS 2020, PySpark MLlib, serta dashboard interaktif Plotly/Streamlit)."
    )
    add_para(
        doc,
        f"Dari {fmt_int(total_cases)} episode bersih (retensi {fmt_dec(qm['retention_pct'])}%): "
        f"(1) total biaya aktual mencapai USD {fmt_dec(total_costs_b)} miliar dengan rata-rata LOS {fmt_dec(avg_los_global)} hari ({fmt_dec(pct_long_global)}% Long Stay >= 7 hari) dan konsentrasi tertinggi di New York City ({fmt_dec(nyc_row['pct_kasus'])}% kasus); "
        f"(2) tingkat keparahan Extreme melonjakkan LOS menjadi {fmt_dec(ext_avg_los)} hari (biaya USD {fmt_int(ext_avg_cost)}) dibanding Minor ({fmt_dec(minor_avg_los)} hari, USD {fmt_int(minor_avg_cost)}), sementara {fmt_dec(ed_y_pct)}% admisi berasal dari IGD; dan "
        f"(3) Parquet terpartisi mempercepat eksekusi query {fmt_dec(speedup_pq)}x ({fmt_dec(speedup_cache)}x cached) dengan pengurangan I/O {fmt_dec(bench['io_reduction_pct'])}%, sedangkan model Random Forest MLlib mencapai AUC-ROC {fmt_dec(rf_m['auc_roc'], 4)}. "
        f"Rekomendasi berfokus pada percepatan discharge planning pasien berisiko tinggi, manajemen penyakit kronis IGD, dan audit biaya fasilitas."
    )

    # BAB 1
    add_heading(doc, "Bab 1. Evaluasi Kasus dan Definisi Masalah (Tahap 1)", 1)
    add_heading(doc, "1.1 Latar Belakang", 2)
    add_para(
        doc,
        "Layanan rawat inap rumah sakit merupakan pos biaya kesehatan terbesar, namun pemantauan efisiensi lama rawat inap (LOS) dan rasio biaya terhadap tagihan (Cost-to-Charge Ratio / CCR) pada skala jutaan pasien per tahun sulit ditangani alat konvensional. "
        "Dataset SPARCS 2021 milik New York State Department of Health menyediakan rekaman rinci tingkat pasien untuk memetakan diagnosis termahal, beban kunjungan IGD, serta ketimpangan biaya antarwilayah dan fasilitas."
    )
    add_heading(doc, "1.2 Pertanyaan Analisis dan Indikator", 2)
    add_table(
        doc,
        ["No", "Pertanyaan Analisis", "KPI / Metrik", "Jenis Analisis"],
        [
            ["Q1", "Bagaimana sebaran volume kasus, LOS, tagihan, dan biaya aktual per HSA, demografi, diagnosis (APR MDC/CCSR), tipe admisi, dan pembayar?", "Total Kasus, Kasus/100rb Penduduk, Avg & Median LOS, Total & Avg Charges/Costs", "Deskriptif"],
            ["Q2", "Faktor klinis/operasional apa (APR Severity, risiko kematian, IGD, pembayar, kelas wilayah) yang memicu Long Stay (>= 7 hr) dan disparitas CCR?", "% Long Stay, CCR, Markup Ratio, Biaya/Hari, % IGD, % Mortalitas", "Diagnostik"],
            ["Q3", "RS mana yang berdeviasi biaya ekstrem dibanding rata-rata HSA-nya, dan seberapa akurat MLlib memprediksi risiko Long Stay (>= 7 hr)?", "Deviasi Biaya % vs Rata-rata HSA (Window), AUC-ROC, AUC-PR, Accuracy, F1", "Diagnostik Lanjutan & Prediktif"],
        ],
        col_widths=[0.4, 3.2, 2.2, 1.2],
    )
    add_heading(doc, "1.3 Tujuan dan Manfaat", 2)
    add_para(
        doc,
        "Proyek bertujuan membangun pipeline tiga lapis PySpark-Parquet, mengevaluasi optimasi query, menjawab Q1–Q3 lewat delapan analisis Spark SQL plus MLlib, dan menyajikan dashboard Streamlit. "
        "Hasilnya membantu manajemen RS mengatur kapasitas tempat tidur, regulator NYSDOH memantau kesetaraan layanan regional, dan penjamin merancang tarif berbasis nilai."
    )
    add_heading(doc, "1.4 Justifikasi Pendekatan Big Data", 2)
    add_table(
        doc,
        ["Pertimbangan", "Penjelasan"],
        [
            ["Ukuran data & pertumbuhan", f"{fmt_int(s2['row_count'])} baris ({fmt_dec(s2['file_size_mb_decimal'])} MB CSV, 33 kolom) pada 1 tahun kalender; akumulasi multi-tahun mencapai puluhan juta baris."],
            ["Keterbatasan alat konvensional", "Excel dibatasi 1.048.576 baris (gagal memuat > 50% data); Pandas single-thread membebani RAM saat parsing, JOIN, dan pelatihan model jutaan baris."],
            ["Manfaat platform pilihan", "PySpark mengeksekusi paralel multi-core; Parquet Snappy terpartisi mendukung column & partition pruning; MLlib terintegrasi langsung tanpa ekspor data."],
            ["Biaya & kelayakan", "100% open-source ($0 lokal tanpa batas kuota cloud) dan serving cube < 1 MB siap hosting gratis di Streamlit Community Cloud."],
        ],
        col_widths=[1.9, 5.1],
    )

    # BAB 2
    add_heading(doc, "Bab 2. Identifikasi Data (Tahap 2)", 1)
    add_heading(doc, "2.1 Sumber Data", 2)
    add_table(
        doc,
        ["Aspek", "Keterangan"],
        [
            ["Nama dataset", s2["dataset_name"]],
            ["Penyedia & tautan", f"{s2['provider']} ({s2['landing_page_url']})"],
            ["Lisensi", "Open Data Publik Negara Bagian New York (De-Identified PUF; bebas untuk riset tanpa re-identifikasi)"],
            ["Rentang & cakupan", "Tahun pemulangan 2021; seluruh rumah sakit berlisensi di 8 Health Service Area New York"],
            ["Format & Struktur", "CSV datar RFC 4180; terstruktur (33 atribut)"],
        ],
        col_widths=[1.7, 5.3],
    )
    add_heading(doc, "2.2 Bukti Karakteristik 5V", 2)
    add_table(
        doc,
        ["V", "Bukti pada Dataset", "Memenuhi"],
        [
            ["Volume", f"Jumlah baris: {fmt_int(s2['row_count'])}; ukuran: {fmt_dec(s2['file_size_mb_decimal'])} MB (melampaui syarat >= 500.000 baris / 500 MB).", "Ya"],
            ["Velocity", "Pembaruan batch tahunan dari sistem pencatatan harian seluruh rumah sakit Negara Bagian New York.", "Ya"],
            ["Variety", f"{s2['column_count']} kolom campuran: ID fasilitas, kategori demografi, kode medis (CCSR/APR-DRG), ordinal keparahan, biner IGD, sensor '120 +', dan USD.", "Ya"],
            ["Veracity", f"Sel kosong awal {fmt_dec(qm['missing_pct_before'])}% (termasuk Missing By Design), {fmt_int(s2['los_120_plus_count'])} baris '120 +', duplikat & anomali biaya/keparahan.", "Ya"],
            ["Value", "Mendukung kendali LOS, alokasi IGD, benchmarking biaya RS, serta prediksi pasien risiko Long Stay.", "Ya"],
        ],
        col_widths=[0.9, 5.3, 0.8],
    )
    add_heading(doc, "2.3 Data Dictionary Awal (33 Kolom)", 2)
    dd_rows = []
    for col in s2["columns_profile"]:
        cname = col["name"]
        t_desc, c_desc = dd_map.get(cname, ("String", "Atribut SPARCS 2021."))
        samples = ", ".join(col["sample_values"][:2]) if col["sample_values"] else "-"
        dd_rows.append([str(col["index"]), cname, t_desc, c_desc, samples[:34]])
    add_table(doc, ["#", "Nama Kolom", "Tipe Data", "Deskripsi", "Contoh Nilai"], dd_rows, col_widths=[0.35, 1.7, 1.15, 2.5, 1.3])
    add_heading(doc, "2.4 Aspek Legal dan Etika", 2)
    add_para(
        doc,
        "Data telah dianonimisasi sesuai standar HIPAA (tanpa nama, nomor rekam medis, atau tanggal harian; kode pos dipotong 3 digit). Proyek mematuhi ketentuan lisensi publik dengan menghindari segala bentuk re-identifikasi pasien."
    )

    # BAB 3
    add_heading(doc, "Bab 3. Akuisisi dan Penyaringan Data (Tahap 3)", 1)
    add_heading(doc, "3.1 Cara Akuisisi & 3.2 Log Akuisisi", 2)
    add_table(
        doc,
        ["Aspek", "Keterangan"],
        [
            ["Metode & Skrip", "Streaming HTTP GET Python (scripts/stage3_acquire_and_filter.py) dari endpoint resmi Socrata tg3i-cinn"],
            ["Waktu & Ukuran", f"{s3['acquired_at']} | 1 berkas CSV: {fmt_dec(s3['file_size_mb_decimal'])} MB ({fmt_int(s3['file_size_bytes'])} bytes)"],
            ["Lokasi & Integritas", f"{s3['raw_file_path']} (tidak diubah; SHA-256: {s3['sha256'][:32]}...)"],
        ],
        col_widths=[1.7, 5.3],
    )
    add_heading(doc, "3.3 Penyaringan Awal", 2)
    f_scope = s3["initial_scope_filters"][0]
    add_table(
        doc,
        ["Filter", "Alasan", "Sebelum", "Sesudah"],
        [
            [f_scope["filter"], f_scope["reason"], f"{fmt_int(f_scope['rows_before'])} baris / {fmt_dec(s3['file_size_mb_decimal'])} MB", f"{fmt_int(f_scope['rows_after'])} baris ({fmt_int(f_scope['rows_removed'])} dibuang)"],
            ["Retensi 33 kolom Raw", "Menjaga garis keturunan data sebelum cleaning", "33 kolom", "33 kolom"],
        ],
        col_widths=[1.6, 2.5, 1.5, 1.4],
    )

    # BAB 4
    add_heading(doc, "Bab 4. Ekstraksi dan Penyimpanan Data (Tahap 4)", 1)
    add_heading(doc, "4.1 Arsitektur Penyimpanan", 2)
    add_para(
        doc,
        "Arsitektur tiga lapis (Raw -> Clean -> Analytics) ditambah Serving Layer dirancang agar pemrosesan jutaan baris tetap terstruktur, reproducible, dan hemat I/O."
    )
    add_image_centered(doc, DOCS_DIR / "architecture_diagram.png", width_in=6.4, caption="Gambar 4.1 Diagram alur arsitektur Big Data tiga lapis SPARCS 2021.")
    add_heading(doc, "4.2 Lapisan Penyimpanan & 4.4 Alasan Pemilihan Format", 2)
    add_table(
        doc,
        ["Lapisan", "Lokasi", "Format", "Ukuran", "Partisi / Cluster"],
        [
            ["Raw (CSV)", "data/raw/sparcs_2021_raw.csv", "CSV", f"{fmt_dec(s4['raw_csv_mb_decimal'])} MB", "Berkas tunggal utuh"],
            ["Raw (Parquet)", "data/raw/sparcs_2021_raw.parquet", "Parquet (Snappy)", f"{fmt_dec(s4['raw_parquet_mb_decimal'])} MB", f"{s4['parquet_part_files']} partisi internal (hemat {fmt_dec(s4['space_saved_pct'])}%)"],
            ["Clean", "data/clean/sparcs_2021_clean.parquet", "Parquet (Snappy)", f"{fmt_dec(qm['data_size_mb_after'])} MB", f"Partisi hospital_service_area ({sc['hsa_partitions_count']} partisi)"],
            ["Analytics", "data/analytics/sparcs_2021_analytics.parquet", "Parquet (Snappy)", f"{fmt_dec(s6['analytics_size_mb'])} MB", "Partisi HSA + Sort (severity, admission)"],
            ["Serving", "data/serving/*.parquet", "Parquet", f"{fmt_dec(s6['serving_cubes']['total_size_mb'], 3)} MB", "8 kubus ringkas Streamlit Cloud"],
        ],
        col_widths=[1.0, 2.2, 1.0, 0.9, 1.9],
    )
    add_para(
        doc,
        "Format Parquet (Snappy) menghemat " + fmt_dec(s4["space_saved_pct"]) + "% ruang dibanding CSV dan mendukung pembacaan kolumnar (column pruning) serta statistik blok (predicate pushdown), sementara PySpark lokal menghindari kompleksitas klaster HDFS eksternal tanpa mengorbankan paralelisme multi-core."
    )
    add_heading(doc, "4.3 Skema dan Bukti Penyimpanan", 2)
    add_image_centered(doc, FIG_DIR / "stage4_schema_proof.png", width_in=6.2, caption=f"Gambar 4.2 Bukti skema PySpark dan verifikasi count = {fmt_int(s4['row_count_parquet'])} baris.")

    # BAB 5
    add_heading(doc, "Bab 5. Validasi dan Pembersihan Data (Tahap 5)", 1)
    add_heading(doc, "5.1 Profiling Data & 5.2 Aturan Validasi", 2)
    add_para(
        doc,
        f"Profiling awal ({fmt_int(qm['rows_before'])} baris) menemukan tingkat kekosongan keseluruhan {fmt_dec(qm['missing_pct_before'])}% (kolom wajib inti {fmt_dec(qm['core_missing_pct_before'])}%), {fmt_int(s5['profiling_before']['los_120_plus_count'])} baris berformat sensor '120 +', {fmt_int(qm['duplicates_before'])} duplikat eksak, dan {fmt_int(qm['out_of_range_before'])} baris di luar rentang klinis/finansial valid."
    )
    rule_rows = [
        [str(r["no"]), r["rule"], r["dimension"], fmt_int(r["violations_found"]), r["handling"], r["reason"], fmt_int(r["impact_rows"])]
        for r in s5["validation_rules"]
    ]
    add_table(doc, ["No", "Aturan Validasi", "Dimensi", "Temuan", "Penanganan", "Alasan", "Dampak"], rule_rows, col_widths=[0.3, 1.3, 0.75, 0.65, 1.65, 1.65, 0.7])

    add_heading(doc, "5.3 Metrik Kualitas Data (Sebelum vs Sesudah)", 2)
    add_table(
        doc,
        ["Indikator", "Sebelum", "Sesudah"],
        [
            ["Jumlah baris", fmt_int(qm["rows_before"]), f"{fmt_int(qm['rows_after'])} (retensi {fmt_dec(qm['retention_pct'])}%)"],
            ["Persentase data kosong (total / inti)", f"{fmt_dec(qm['missing_pct_before'])}% / {fmt_dec(qm['core_missing_pct_before'])}%", f"{fmt_dec(qm['missing_pct_after'])}% / {fmt_dec(qm['core_missing_pct_after'])}%"],
            ["Jumlah duplikat eksak", fmt_int(qm["duplicates_before"]), fmt_int(qm["duplicates_after"])],
            ["Jumlah nilai di luar rentang valid", fmt_int(qm["out_of_range_before"]), fmt_int(qm["out_of_range_after"])],
            ["Ukuran data Parquet", f"{fmt_dec(qm['data_size_mb_before'])} MB", f"{fmt_dec(qm['data_size_mb_after'])} MB"],
        ],
        col_widths=[2.6, 2.2, 2.2],
    )
    add_image_centered(doc, FIG_DIR / "fig5_quality_before_after.png", width_in=6.2, caption="Gambar 5.1 Metrik kualitas data sebelum dan sesudah pembersihan PySpark.")

    add_heading(doc, "5.4 Kode Pembersihan & 5.5 Skalabilitas Proses Cleaning", 2)
    add_code_block(
        doc,
        'df_typed = (df_std.withColumn("is_los_capped_120plus", F.col("length_of_stay") == "120 +")\n'
        '    .withColumn("length_of_stay", F.when(F.col("length_of_stay") == "120 +", 120).otherwise(F.col("length_of_stay").cast("int")))\n'
        '    .withColumn("total_costs", F.regexp_replace(F.col("total_costs"), r"[^0-9.-]", "").cast("double")))\n'
        'df_clean = df_typed.filter(~core_null_cond).fillna(fill_map).dropDuplicates().filter(~invalid_range_cond)'
    )
    add_table(
        doc,
        ["Aspek", "Hasil"],
        [
            ["Alat & Waktu Proses", f"{sc['tool']} — selesai dalam {fmt_dec(sc['elapsed_sec'])} detik (SHA-256 raw CSV tetap utuh: {sc['raw_csv_sha256_verified']})"],
            ["Memori & Partisi", f"RSS Python driver {fmt_dec(sc['python_driver_rss_mb'])} MB | Partisi input {sc['spark_partitions_input']} -> {sc['hsa_partitions_count']} partisi HSA"],
            ["Kendala & Solusi", "Shuffle deduplikasi global > 2 juta baris diatasi dengan spark.driver.memory=4g, shuffle.partitions=16, dan Raw Parquet Snappy."],
        ],
        col_widths=[1.7, 5.3],
    )

    # BAB 6
    add_heading(doc, "Bab 6. Agregasi dan Representasi Data (Tahap 6)", 1)
    add_heading(doc, "6.1 Fitur Turunan", 2)
    feat_rows = [[f["name"], f["formula"], f["purpose"]] for f in s6["derived_features"]]
    add_table(doc, ["Fitur Baru", "Rumus atau Aturan", "Tujuan Analisis"], feat_rows, col_widths=[1.6, 2.3, 3.1])
    add_heading(doc, "6.2 Integrasi Data & 6.3 Desain Tabel Analitik", 2)
    jr = s6["join_reference"]
    add_table(
        doc,
        ["Aspek", "Keterangan"],
        [
            ["Integrasi (JOIN)", f"Broadcast LEFT JOIN dengan {jr['table']} (kunci {jr['join_key']}; {jr['ref_regions_count']} wilayah HSA; match rate {fmt_dec(jr['match_rate_pct'], 1)}%)"],
            ["Nama & Granularitas", f"{s6['analytics_table_name']} — 1 baris = 1 episode pemulangan pasien rawat inap tervalidasi."],
            ["Partisi & Clustering", "Partisi berdasarkan hospital_service_area + sortWithinPartitions(apr_severity_of_illness_code, type_of_admission)."],
            ["Dimensi & Serving", f"{fmt_int(s6['analytics_rows'])} baris x {s6['analytics_cols']} kolom ({fmt_dec(s6['analytics_size_mb'])} MB); 8 kubus serving = {fmt_dec(s6['serving_cubes']['total_size_mb'], 3)} MB."],
        ],
        col_widths=[1.7, 5.3],
    )

    # BAB 7
    add_heading(doc, "Bab 7. Analisis Data (Tahap 7)", 1)
    add_heading(doc, "7.1 Daftar Analisis", 2)
    a_list_rows = [[qid, f"{a[qid]['question_ref']}: {a[qid]['title']}", a[qid]["analysis_type"], a[qid]["technique"], "stage7_analyze_and_optimize.py"] for qid in ["A1", "A2", "A3", "A4", "A5", "A6", "A7", "A8"]]
    add_table(doc, ["No", "Pertanyaan yang Dijawab", "Jenis", "Teknik", "Lokasi Kode"], a_list_rows, col_widths=[0.4, 3.0, 0.85, 1.55, 1.2])

    add_heading(doc, "7.2 Hasil dan Interpretasi (A1–A8)", 2)
    interp_short = {
        "A1": f"Pada n={fmt_int(a['A1']['sample_size_n'])}, New York City menyumbang {fmt_dec(nyc_row['pct_kasus'])}% kasus ({fmt_int(nyc_row['total_kasus'])}) dan USD {fmt_dec(nyc_row['total_costs_miliar_usd'], 3)} miliar biaya aktual. Wilayah urban metro memiliki biaya per kasus tertinggi dibanding rural-upstate.",
        "A2": f"Dari n={fmt_int(a['A2']['sample_size_n'])} pasien, kelompok usia >= 50 tahun mencakup {fmt_dec(m['pct_50plus'])}% kasus dan usia 70+ mencatat rata-rata LOS {fmt_dec(m['avg_los_70plus'])} hari ({fmt_dec(m['pct_long_70plus'])}% Long Stay), sedangkan usia 18–29 perempuan {fmt_dec(m['avg_los_18_29_f'])} hari.",
        "A3": f"Kategori termahal adalah {a3_top['apr_mdc_description']} (USD {fmt_dec(a3_top['total_costs_miliar_usd'], 3)} miliar dari {fmt_int(a3_top['total_kasus'])} kasus), disusul penyakit sistem sirkulasi dan infeksi/sepsis.",
        "A4": f"Segmen terbesar adalah {m['a4_top']['type_of_admission']} ({m['a4_top']['payment_typology_1']}) dengan {fmt_int(m['a4_top']['total_kasus'])} kasus ({fmt_dec(m['a4_top']['pct_kasus'])}%; rata-rata LOS {fmt_dec(m['a4_top']['avg_los'])} hari).",
        "A5": f"Pasien keparahan Extreme mencatat LOS {fmt_dec(ext_avg_los)} hari ({fmt_dec(m['ext_vs_minor_los_ratio'], 1)}x) dan biaya USD {fmt_int(ext_avg_cost)} ({fmt_dec(m['ext_vs_minor_cost_ratio'], 1)}x) dibanding Minor ({fmt_dec(minor_avg_los)} hari; USD {fmt_int(minor_avg_cost)}), dengan mortalitas Extreme/Extreme {fmt_dec(m['ext_ext_row']['pct_mortality'])}%.",
        "A6": f"Sebanyak {fmt_dec(ed_y_pct)}% pasien masuk via IGD, yang memperlihatkan proporsi Long Stay lebih tinggi dibanding jalur non-IGD pada tingkat keparahan setara.",
        "A7": f"Pada n={fmt_int(a['A7']['sample_size_n'])} kasus bebas outlier CCR, Urban Metro mencatat biaya/hari USD {fmt_int(m['urban_cpd'])} (CCR {fmt_dec(m['urban_ccr'], 4)}) vs Rural-Upstate USD {fmt_int(m['rural_cpd'])} (CCR {fmt_dec(m['rural_ccr'], 4)}).",
        "A8": f"Evaluasi Window Function pada {a['A8']['eligible_hospitals_count']} RS (>= 1.000 kasus) menemukan {top_rs['facility_name']} berdeviasi biaya +{fmt_dec(top_rs['cost_dev_pct_vs_hsa'])}% di atas rata-rata HSA-nya, sedangkan {low_rs['facility_name']} terefisien ({fmt_dec(low_rs['cost_dev_pct_vs_hsa'])}%).",
    }
    for qid in ["A1", "A2", "A3", "A4", "A5", "A6", "A7", "A8"]:
        item = a[qid]
        add_heading(doc, f"{qid}. {item['title']} (n={fmt_int(item['sample_size_n'])})", 3)
        sql_lines = item["sql"].splitlines()
        compact_sql = "\n".join(sql_lines[:9]) + ("\n..." if len(sql_lines) > 9 else "")
        add_code_block(doc, compact_sql)
        rows = item["rows"][:5]
        if rows:
            cols = list(rows[0].keys())[:7]
            t_rows = []
            for r in rows:
                row_str = []
                for c in cols:
                    v = r[c]
                    if isinstance(v, float):
                        row_str.append(fmt_dec(v, 2))
                    elif isinstance(v, int):
                        row_str.append(fmt_int(v))
                    else:
                        row_str.append(str(v)[:28])
                t_rows.append(row_str)
            add_table(doc, cols, t_rows)
        add_para(doc, interp_short[qid], bold_prefix="Interpretasi: ")

    add_heading(doc, "7.3 Performa dan Optimasi", 2)
    b0, b1, b2 = bench["scenarios"]
    add_table(
        doc,
        ["Aspek", "Sebelum (CSV Full Scan)", "Sesudah (Parquet + Pruning)", "Sesudah + Spark Cache"],
        [
            ["Teknik", "CSV 33 kolom tanpa partisi", "Parquet Snappy + partisi HSA + pilih 6 kolom", "Parquet terpartisi + .cache()"],
            ["Data diproses", f"{fmt_dec(b0['data_scanned_mb'])} MB", f"{fmt_dec(b1['data_scanned_mb'])} MB (proyeksi ~{fmt_dec(b1.get('projected_col_io_mb', 0))} MB)", "0,00 MB (in-memory)"],
            ["Waktu rata-rata", f"{fmt_dec(b0['avg_exec_sec'], 3)} detik", f"{fmt_dec(b1['avg_exec_sec'], 3)} detik ({fmt_dec(b1['speedup_vs_csv'])}x lebih cepat)", f"{fmt_dec(b2['avg_exec_sec'], 3)} detik ({fmt_dec(b2['speedup_vs_csv'])}x)"],
            ["Biaya / Kuota", "$0 lokal", f"$0 (hemat I/O {fmt_dec(bench['io_reduction_pct'])}%)", "$0 (instan iteratif)"],
        ],
        col_widths=[1.4, 1.8, 2.1, 1.7],
    )
    add_image_centered(doc, FIG_DIR / "fig7_optimization_benchmark.png", width_in=6.0, caption="Gambar 7.1 Perbandingan waktu eksekusi dan reduksi pembacaan disk CSV vs Parquet.")

    add_heading(doc, "7.4 (Nilai Tambah) Pemodelan Machine Learning (PySpark MLlib)", 2)
    ml_rows = [
        [mdl["model_name"], fmt_dec(mdl["auc_roc"], 4), fmt_dec(mdl["auc_pr"], 4), fmt_dec(mdl["accuracy"], 4), fmt_dec(mdl["precision_pos"], 4), fmt_dec(mdl["recall_pos"], 4), fmt_dec(mdl["f1_pos"], 4), f"{fmt_dec(mdl['train_time_sec'])}s"]
        for mdl in ml["models"]
    ]
    add_table(doc, ["Model (Train 80% / Test 20%)", "AUC-ROC", "AUC-PR", "Accuracy", "Prec (+)", "Recall (+)", "F1 (+)", "Waktu"], ml_rows, col_widths=[2.1, 0.7, 0.7, 0.75, 0.7, 0.7, 0.65, 0.7])
    add_image_centered(doc, FIG_DIR / "fig7_ml_performance.png", width_in=6.2, caption="Gambar 7.2 Evaluasi klasifikasi Long Stay (>= 7 hari) dan Top 10 fitur penting Random Forest.")

    # BAB 8
    add_heading(doc, "Bab 8. Visualisasi (Tahap 8)", 1)
    add_heading(doc, "8.1 Rancangan Dashboard & 8.2 Filter dan Interaktivitas", 2)
    add_para(
        doc,
        "Dashboard interaktif Streamlit + Plotly (dashboard/app.py; tautan: [TAUTAN DASHBOARD STREAMLIT CLOUD]) menyajikan 8 grafik (V1–V8) yang terhubung ke A1–A8 dengan 6 filter sidebar (HSA, Kelas Wilayah, Tipe Admisi, Kelompok Usia, APR Severity, Pembayar Utama) serta penghitung sampel aktif."
    )
    add_image_centered(doc, FIG_DIR / "fig8_dashboard_preview_overview.png", width_in=6.2, caption="Gambar 8.1 Pratinjau dashboard: KPI global serta visualisasi V1–V4.")
    add_image_centered(doc, FIG_DIR / "fig8_dashboard_preview_diagnostic.png", width_in=6.2, caption="Gambar 8.2 Pratinjau dashboard: visualisasi diagnostik V5–V8.")
    add_table(
        doc,
        ["No", "Visual", "Jenis Grafik", "Alasan Pemilihan", "Sumber"],
        [
            ["V1", "Beban Biaya & Volume per HSA", "Horizontal Bar", "Perbandingan peringkat 8 wilayah jelas terbaca.", "A1"],
            ["V2", "Rata-rata LOS Usia x Gender", "Grouped Bar", "Membandingkan pria vs wanita di 5 kelompok usia.", "A2"],
            ["V3", "Top 15 Diagnosis APR MDC", "Horizontal Bar + Warna", "Menampilkan biaya agregat dan rata-rata biaya/kasus.", "A3"],
            ["V4", "Komposisi Admisi & Pembayar", "Donut & Bar Chart", "Memperlihatkan porsi sumber biaya dan jenis masuk.", "A4"],
            ["V5", "Matriks Keparahan x Mortalitas", "Heatmap Interaktif", "Menyorot eskalasi LOS & % kematian dua skala ordinal.", "A5"],
            ["V6", "Dampak Jalur IGD vs Non-IGD", "Grouped Bar", "Menunjukkan selisih Long Stay tiap tingkat keparahan.", "A6"],
            ["V7", "Disparitas CCR vs Biaya/Hari", "Bubble Scatter", "Memetakan efisiensi, kelas wilayah, & volume sekaligus.", "A7"],
            ["V8", "Benchmarking Rumah Sakit", "Scatter + Tabel Ranking", "Menyorot RS deviasi tinggi vs efisien per HSA.", "A8"],
        ],
        col_widths=[0.4, 1.9, 1.25, 2.8, 0.65],
    )

    # BAB 9
    add_heading(doc, "Bab 9. Pemanfaatan Hasil (Tahap 9)", 1)
    add_heading(doc, "9.1 Insight Utama", 2)
    add_table(
        doc,
        ["No", "Temuan", "Bukti (Angka / Visual)", "Makna atau Penyebab", "Rekomendasi"],
        [
            ["1", "Konsentrasi biaya di NYC", f"NYC {fmt_dec(nyc_row['pct_kasus'])}% kasus; biaya USD {fmt_dec(nyc_row['total_costs_miliar_usd'], 3)} miliar (A1, V1)", "Kepadatan populasi & RS rujukan tersier.", "Ekspansi home-health & jejaring rujukan pasca-akut."],
            ["2", "Keparahan klinis pemicu Long Stay", f"Extreme LOS {fmt_dec(ext_avg_los)} hr (USD {fmt_int(ext_avg_cost)}) vs Minor {fmt_dec(minor_avg_los)} hr (A5, V5)", "Komplikasi multi-organ menuntut rawat intensif lama.", "Case management sejak hari ke-1 bagi Severity >= 3."],
            ["3", "Dominasi jalur masuk IGD", f"{fmt_dec(ed_y_pct)}% kasus berasal dari IGD (A6, V6)", "Ketergantungan tinggi masyarakat pada layanan IGD.", "Perkuat klinik primer & unit observasi cepat IGD."],
            ["4", "Penyakit sirkulasi, infeksi & publik", f"{a3_top['apr_mdc_description']} USD {fmt_dec(a3_top['total_costs_miliar_usd'], 3)} miliar; segmen {m['a4_top']['type_of_admission']}-{m['a4_top']['payment_typology_1']} {fmt_int(m['a4_top']['total_kasus'])} kasus (A3–A4)", "Penyakit kardiovaskular, penuaan & infeksi 2021.", "Program pencegahan readmisi pasien kronis lansia."],
            ["5", "Disparitas efisiensi antar-RS", f"Deviasi +{fmt_dec(top_rs['cost_dev_pct_vs_hsa'])}% ({top_rs['facility_name'][:22]}) vs {fmt_dec(low_rs['cost_dev_pct_vs_hsa'])}% (A8, V8)", "Tipe layanan khusus (mis. RS rehabilitasi/tersier) & biaya tetap.", "Audit clinical pathway dengan case-mix sebanding."],
            ["6", "Dampak Parquet & MLlib", f"Speedup {fmt_dec(speedup_pq)}x ({fmt_dec(speedup_cache)}x cached); RF AUC-ROC {fmt_dec(rf_m['auc_roc'], 4)} (Bab 7.3–7.4)", "Pruning kolumnar memotong I/O; fitur klinis prediktif.", "Adopsi Parquet & skor prediksi Long Stay saat admisi."],
        ],
        col_widths=[0.3, 1.3, 1.85, 1.6, 1.95],
    )
    add_heading(doc, "9.2 Jawaban atas Pertanyaan Analisis", 2)
    add_table(
        doc,
        ["Pertanyaan", "Jawaban Singkat Berbasis Data"],
        [
            ["Q1", f"Total {fmt_int(total_cases)} kasus bersih bernilai biaya aktual USD {fmt_dec(total_costs_b)} miliar (rata-rata LOS {fmt_dec(avg_los_global)} hr; {fmt_dec(pct_long_global)}% Long Stay), terkonsentrasi di NYC ({fmt_dec(nyc_row['pct_kasus'])}%), usia >= 50 tahun ({fmt_dec(m['pct_50plus'])}%), dan diagnosis sirkulasi/infeksi/respirasi."],
            ["Q2", f"Pemicu utama adalah APR Severity Extreme (LOS {fmt_dec(ext_avg_los)} hr), risiko mortalitas tinggi, jalur IGD ({fmt_dec(ed_y_pct)}% kasus), serta disparitas markup antara RS Urban Metro dan Rural-Upstate."],
            ["Q3", f"Window Function pada {a['A8']['eligible_hospitals_count']} RS mengungkap deviasi biaya {fmt_dec(low_rs['cost_dev_pct_vs_hsa'])}% hingga +{fmt_dec(top_rs['cost_dev_pct_vs_hsa'])}% vs rata-rata wilayah; model Random Forest MLlib mencapai AUC-ROC {fmt_dec(rf_m['auc_roc'], 4)}."],
        ],
        col_widths=[0.6, 6.4],
    )
    add_heading(doc, "9.3 Rekomendasi Tindakan, 9.4 Keterbatasan, & 9.5 Refleksi Etika", 2)
    add_para(
        doc,
        "1) Manajemen RS mengimplementasikan skrining dini risiko Long Stay di IGD dan audit clinical pathway fasilitas berbiaya tinggi; 2) Regulator NYSDOH menggunakan benchmark deviasi wilayah untuk subsidi rural; 3) Penjamin mendorong skema bundled payment berbasis hasil.",
        bold_prefix="Rekomendasi Konkret: ",
    )
    add_para(
        doc,
        "Sensor kanan LOS pada '120 +' hari, ketiadaan tanggal harian (HIPAA), dan sifat retrospective coding APR Severity pada fitur MLlib. Pengembangan berikutnya disarankan memakai data multi-tahun (2019–2023). Seluruh data telah teranonimisasi dan repo bebas kredensial, serta interpretasi antar-RS tetap harus mempertimbangkan perbedaan case-mix pasien rentan.",
        bold_prefix="Keterbatasan & Etika: ",
    )

    # Daftar Pustaka
    add_heading(doc, "Daftar Pustaka", 1)
    refs = [
        "1. Agency for Healthcare Research and Quality (AHRQ). (2023). Clinical Classifications Software Refined (CCSR) for ICD-10-CM. https://hcup-us.ahrq.gov/toolssoftware/ccsr/ccs_refined.jsp",
        "2. Apache Software Foundation. (2024). Apache Parquet Documentation. https://parquet.apache.org/docs/",
        "3. Apache Software Foundation. (2024). Apache Spark 3.5.3 Documentation: Spark SQL & MLlib. https://spark.apache.org/docs/3.5.3/",
        "4. Erl, T., Khattak, W., & Buhler, P. (2016). Big Data Fundamentals: Concepts, Drivers & Techniques. Prentice Hall.",
        "5. Karau, H., Konwinski, A., Wendell, P., & Zaharia, M. (2020). Learning Spark: Lightning-Fast Data Analytics (2nd ed.). O'Reilly Media.",
        "6. New York State Department of Health. (2023). Hospital Inpatient Discharges (SPARCS De-Identified): 2021. https://health.data.ny.gov/Health/Hospital-Inpatient-Discharges-SPARCS-De-Identified/tg3i-cinn",
    ]
    for rf in refs:
        add_para(doc, rf)

    # LAMPIRAN (Page Break terpisah di luar 20 halaman utama)
    doc.add_page_break()
    add_heading(doc, "Lampiran", 1)
    add_heading(doc, "Lampiran A. Tautan dan Langkah Reproduksi", 2)
    add_table(
        doc,
        ["Item", "Isi"],
        [
            ["Repository GitHub", "[TAUTAN REPOSITORY GITHUB PRIBADI]"],
            ["Dashboard", "[TAUTAN DASHBOARD STREAMLIT CLOUD] (lokal: streamlit run dashboard/app.py)"],
            ["Video demo", "[TAUTAN VIDEO DEMO 3 MENIT]"],
            ["Langkah menjalankan ulang", "conda env create -f environment.yml -> stage3_acquire_and_filter.py -> stage4_extract_and_store.py -> stage5_validate_and_clean.py -> stage6_aggregate_and_represent.py -> stage7_analyze_and_optimize.py -> generate_report_figures.py -> streamlit run dashboard/app.py"],
        ],
        col_widths=[1.8, 5.2],
    )
    add_heading(doc, "Lampiran B. Log Pengerjaan Individu", 2)
    git_rows = [[c["date"], "Git Commit", c["msg"], f"Commit {c['hash']}"] for c in d["git_commits"]]
    git_rows.append(["2026-12-06", "Tahap 9", "Penyusunan laporan akhir (Bab 1-9, Lampiran A-D) dan README", "report/laporan_big_data_sparcs2021.docx"])
    add_table(doc, ["Tanggal", "Tahap", "Aktivitas", "Bukti"], git_rows, col_widths=[1.0, 0.9, 3.6, 1.5])

    add_heading(doc, "Lampiran C. Pernyataan Integritas Akademik", 2)
    add_para(
        doc,
        "Saya menyatakan project ini saya kerjakan sendiri, seluruh sumber dirujuk dengan benar, dan penggunaan alat bantu AI (jika ada) saya cantumkan di bawah ini beserta bagian yang dibantu."
    )
    add_para(
        doc,
        "Ada — asisten AI (Antigravity / Google DeepMind) membantu penulisan kode PySpark/SQL, dashboard Streamlit/Plotly, serta penyusunan tata letak laporan berdasarkan keluaran eksekusi lokal; pemilihan dataset, validasi angka, dan penguasaan materi presentasi dilakukan mandiri.",
        bold_prefix="Penggunaan AI: ",
    )
    add_para(doc, "[NAMA LENGKAP & TANDA TANGAN]", bold_prefix="Tanda tangan: ")

    add_heading(doc, "Lampiran D. Checklist Sebelum Pengumpulan", 2)
    checks = [
        "[x] Dataset memenuhi syarat volume (>= 500.000 baris atau 500 MB) dan terdaftar di dosen",
        "[x] Bab 1 sampai 9 lengkap sesuai urutan tahap",
        "[x] Data mentah tidak diubah (SHA-256 terverifikasi); seluruh perubahan ada di log cleaning",
        "[x] Satuan konsisten dan metrik kualitas data sebelum-sesudah tersedia",
        "[x] Minimal 8 analisis dengan metrik performa + nilai tambah MLlib",
        "[x] Dashboard memiliki 8 visual interaktif dan 6 filter",
        "[x] Minimal 5 insight dengan angka yang dapat ditelusuri ke Bab 7",
        "[x] Repository berisi README, kode, dan commit bertahap; tanpa kredensial",
        "[x] Semua teks petunjuk template sudah dihapus",
    ]
    for chk in checks:
        add_para(doc, chk)

    doc.save(str(OUT_DOCX))


def main() -> int:
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    data = load_all_data()
    md_text = generate_markdown(data)
    OUT_MD.write_text(md_text, encoding="utf-8")
    generate_docx(data)
    print(f"[Tahap 9] Laporan berhasil dibuat: {OUT_MD.name} dan {OUT_DOCX.name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
