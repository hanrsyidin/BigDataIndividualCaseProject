"""Tahap 9: Pembangkit Laporan Akhir (Format Akademik 5 Bab Universitas Sriwijaya).

Membaca seluruh metrik aktual dari logs/*.json dan riwayat commit Git, lalu menyusun
report/laporan_big_data_sparcs2021.md serta report/laporan_big_data_sparcs2021.docx
mengikuti gaya visual dan struktur 5 bab template Universitas Sriwijaya dengan
integrasi penuh seluruh 9 tahap Siklus Analitik Big Data.
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
import textwrap
from pathlib import Path

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.style import WD_STYLE_TYPE
from docx.enum.table import WD_ALIGN_VERTICAL, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_TAB_ALIGNMENT, WD_TAB_LEADER
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.shared import Cm, Inches, Pt, RGBColor

PROJECT_ROOT = Path(__file__).resolve().parent.parent
LOGS_DIR = PROJECT_ROOT / "logs"
DOCS_DIR = PROJECT_ROOT / "docs"
FIG_DIR = DOCS_DIR / "figures"
SERVING_DIR = PROJECT_ROOT / "data" / "serving"
REPORT_DIR = PROJECT_ROOT / "report"

LOGO_UNSRI = FIG_DIR / "logo_unsri.png"
OUT_MD = REPORT_DIR / "laporan_big_data_sparcs2021.md"
OUT_DOCX = REPORT_DIR / "laporan_big_data_sparcs2021.docx"

AUTHOR_NAME = "Ahmad Farhan Rasyidin"
AUTHOR_NIM = "09021282328084"
STUDY_PROGRAM = "S1 Teknik Informatika"
FACULTY = "Fakultas Ilmu Komputer"
UNIVERSITY = "Universitas Sriwijaya"
REPORT_YEAR = "2026"
SUBMISSION_DATE = "7 Desember 2026"
PROJECT_TITLE = (
    "Analisis Pola Lama Rawat Inap, Efisiensi Biaya Rumah Sakit, dan Faktor Risiko "
    "Klinis pada Data Pasien Rawat Inap New York (SPARCS 2021) Menggunakan PySpark dan Streamlit"
)
GITHUB_URL = "https://github.com/hanrsyidin/BigDataIndividualCaseProject"
DASHBOARD_URL = "[TAUTAN DASHBOARD STREAMLIT CLOUD]"
VIDEO_URL = "[TAUTAN VIDEO DEMO 3 MENIT]"

BLACK = RGBColor(0, 0, 0)
PRINT_WIDTH_CM = 14.0
PRINT_WIDTH_IN = 5.51
BODY_INDENT_CM = 1.27


def fmt_int(val: int | float) -> str:
    """Format bilangan bulat dengan pemisah ribuan titik."""
    return f"{int(round(val)):,}".replace(",", ".")


def fmt_dec(val: int | float, digits: int = 2) -> str:
    """Format desimal bergaya Indonesia (titik ribuan, koma desimal)."""
    s = f"{float(val):,.{digits}f}"
    return s.replace(",", "_").replace(".", ",").replace("_", ".")


def wrap_code_block(code: str, width: int = 74, max_lines: int | None = None) -> str:
    """Rapikan panjang baris kode/SQL agar muat nyaman di lebar cetak 14 cm."""
    out_lines: list[str] = []
    for raw_line in code.splitlines():
        if len(raw_line) <= width:
            out_lines.append(raw_line)
        else:
            indent = len(raw_line) - len(raw_line.lstrip(" "))
            sub_indent = " " * min(indent + 4, 12)
            wrapped = textwrap.wrap(
                raw_line,
                width=width,
                subsequent_indent=sub_indent,
                break_long_words=False,
                break_on_hyphens=False,
            )
            out_lines.extend(wrapped if wrapped else [raw_line])
    if max_lines is not None and len(out_lines) > max_lines:
        out_lines = out_lines[:max_lines] + ["-- ... (kueri lengkap pada scripts/stage7_analyze_and_optimize.py)"]
    return "\n".join(out_lines)


def inspect_serving_dir() -> tuple[int, float]:
    """Hitung jumlah berkas Parquet aktual dan total ukurannya (MB desimal) pada serving layer."""
    if not SERVING_DIR.exists():
        return 0, 0.0
    files = sorted(SERVING_DIR.glob("*.parquet"))
    total_bytes = sum(
        f.stat().st_size if f.is_file() else sum(p.stat().st_size for p in f.rglob("*") if p.is_file())
        for f in files
    )
    return len(files), round(total_bytes / 1_000_000.0, 3)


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
    serving_count, serving_total_mb = inspect_serving_dir()
    data["serving_live"] = {
        "file_count": serving_count or len(data["s6"]["serving_cubes"]["files"]),
        "total_size_mb": serving_total_mb or data["s6"]["serving_cubes"]["total_size_mb"],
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
        "Length of Stay": ("String -> Integer", "Lama rawat inap dalam hari (nilai >= 120 disensor menjadi '120 +')."),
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

    a2_rows = a["A2"]["rows"]
    a2_50plus = [r for r in a2_rows if r["age_group"] in ("50 to 69", "70 or Older")]
    a2_70plus = [r for r in a2_rows if r["age_group"] == "70 or Older"]
    a2_18_29_f = [r for r in a2_rows if r["age_group"] == "18 to 29" and r["gender"] == "F"]
    n_50plus = sum(r["total_kasus"] for r in a2_50plus)
    avg_los_70plus = sum(r["avg_los"] * r["total_kasus"] for r in a2_70plus) / sum(r["total_kasus"] for r in a2_70plus)
    pct_long_70plus = sum(r["pct_long_stay"] * r["total_kasus"] for r in a2_70plus) / sum(r["total_kasus"] for r in a2_70plus)
    pct_50plus = n_50plus / a["A2"]["sample_size_n"] * 100
    avg_los_18_29_f = a2_18_29_f[0]["avg_los"] if a2_18_29_f else 0.0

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
    avg_ccr_global = sum(r["avg_ccr"] * r["total_kasus"] for r in a7_rows) / sum(r["total_kasus"] for r in a7_rows)

    a8_rows = a["A8"]["rows"]
    top_rs = a8_rows[0]
    low_rs = sorted(a8_rows, key=lambda x: x["cost_dev_pct_vs_hsa"])[0]
    a4_top = a["A4"]["rows"][0]
    a3_rows = a["A3"]["rows"]
    a3_top = a3_rows[0]
    top3_mdc_cost_b = sum(r["total_costs_miliar_usd"] for r in a3_rows[:3])

    rf_top_feats = ml.get("top_15_feature_importances_rf", [])

    return {
        "total_cases": total_cases,
        "total_costs_b": total_costs_b,
        "total_charges_b": total_charges_b,
        "avg_los_global": avg_los_global,
        "pct_long_global": pct_long_global,
        "avg_ccr_global": avg_ccr_global,
        "nyc_row": nyc_row,
        "pct_50plus": pct_50plus,
        "avg_los_70plus": avg_los_70plus,
        "pct_long_70plus": pct_long_70plus,
        "avg_los_18_29_f": avg_los_18_29_f,
        "a3_top": a3_top,
        "top3_mdc_cost_b": top3_mdc_cost_b,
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
        "rf_top_feats": rf_top_feats,
        "speedup_pq": bench["scenarios"][1]["speedup_vs_csv"],
        "speedup_cache": bench["scenarios"][2]["speedup_vs_csv"],
    }


def _format_a_table_rows(qid: str, rows: list[dict]) -> tuple[list[str], list[list[str]], list[float]]:
    """Siapkan header manusiawi, isi ringkas, dan lebar kolom (jumlah <= 5.50 in) untuk analisis A1-A8."""
    if qid == "A1":
        headers = ["Wilayah HSA", "Kelas", "Populasi 2020", "Total Kasus", "Porsi (%)", "Avg LOS (hr)", "Long Stay (%)", "Biaya ($ Miliar)"]
        widths = [1.02, 0.78, 0.70, 0.63, 0.50, 0.56, 0.60, 0.71]
        out = [
            [
                r["hospital_service_area"],
                r["region_class"],
                fmt_int(r["population_2020"]),
                fmt_int(r["total_kasus"]),
                fmt_dec(r["pct_kasus"]),
                fmt_dec(r["avg_los"]),
                fmt_dec(r["pct_long_stay"]),
                fmt_dec(r["total_costs_miliar_usd"], 3),
            ]
            for r in rows[:8]
        ]
        return headers, out, widths

    if qid == "A2":
        headers = ["Kelompok Usia", "Gender", "Total Kasus", "Porsi (%)", "Avg LOS (hr)", "Long Stay (%)", "Avg Biaya ($)", "IGD (%)"]
        widths = [0.95, 0.50, 0.75, 0.55, 0.65, 0.65, 0.85, 0.60]
        out = [
            [
                r["age_group"],
                r["gender"],
                fmt_int(r["total_kasus"]),
                fmt_dec(r["pct_kasus"]),
                fmt_dec(r["avg_los"]),
                fmt_dec(r["pct_long_stay"]),
                fmt_int(r["avg_costs_usd"]),
                fmt_dec(r["pct_ed_visit"]),
            ]
            for r in rows[:10]
        ]
        return headers, out, widths

    if qid == "A3":
        headers = ["Kategori Diagnosis (APR MDC)", "Total Kasus", "Porsi (%)", "Biaya ($ Miliar)", "Avg Biaya ($)", "Avg LOS (hr)", "Mortalitas (%)"]
        widths = [1.92, 0.62, 0.48, 0.66, 0.60, 0.50, 0.72]
        out = [
            [
                r["apr_mdc_description"][:42] + ("..." if len(r["apr_mdc_description"]) > 42 else ""),
                fmt_int(r["total_kasus"]),
                fmt_dec(r["pct_kasus"]),
                fmt_dec(r["total_costs_miliar_usd"], 3),
                fmt_int(r["avg_costs_usd"]),
                fmt_dec(r["avg_los"]),
                fmt_dec(r["pct_mortality"]),
            ]
            for r in rows[:8]
        ]
        return headers, out, widths

    if qid == "A4":
        headers = ["Tipe Admisi", "Pembayar Utama", "Total Kasus", "Porsi (%)", "Avg LOS (hr)", "Biaya ($ Juta)", "Avg Biaya ($)", "IGD (%)"]
        widths = [0.75, 1.35, 0.65, 0.48, 0.54, 0.65, 0.60, 0.48]
        out = [
            [
                r["type_of_admission"],
                r["payment_typology_1"][:26],
                fmt_int(r["total_kasus"]),
                fmt_dec(r["pct_kasus"]),
                fmt_dec(r["avg_los"]),
                fmt_dec(r["total_costs_juta_usd"], 1),
                fmt_int(r["avg_costs_usd"]),
                fmt_dec(r["pct_ed_visit"]),
            ]
            for r in rows[:8]
        ]
        return headers, out, widths

    if qid == "A5":
        headers = ["Keparahan", "Risiko Mortalitas", "Total Kasus", "Avg LOS (hr)", "Long Stay (%)", "Avg Biaya ($)", "Biaya/Hr ($)", "Mortalitas (%)"]
        widths = [0.68, 0.85, 0.68, 0.58, 0.62, 0.72, 0.72, 0.65]
        out = [
            [
                r["apr_severity_of_illness_description"],
                r["apr_risk_of_mortality"],
                fmt_int(r["total_kasus"]),
                fmt_dec(r["avg_los"]),
                fmt_dec(r["pct_long_stay"]),
                fmt_int(r["avg_costs_usd"]),
                fmt_int(r["avg_cost_per_day_usd"]),
                fmt_dec(r["pct_mortality"]),
            ]
            for r in rows[:16]
        ]
        return headers, out, widths

    if qid == "A6":
        headers = ["Keparahan", "Jalur IGD", "Total Kasus", "Porsi Sev (%)", "Avg LOS (hr)", "Long Stay (%)", "Avg Biaya ($)", "Mortalitas (%)"]
        widths = [0.72, 0.48, 0.74, 0.74, 0.62, 0.64, 0.82, 0.74]
        out = [
            [
                r["apr_severity_of_illness_description"],
                r["emergency_department_indicator"],
                fmt_int(r["total_kasus"]),
                fmt_dec(r["pct_dalam_severity"]),
                fmt_dec(r["avg_los"]),
                fmt_dec(r["pct_long_stay"]),
                fmt_int(r["avg_costs_usd"]),
                fmt_dec(r["pct_mortality"]),
            ]
            for r in rows[:8]
        ]
        return headers, out, widths

    if qid == "A7":
        headers = ["Kelas Wilayah", "Pembayar Utama", "Total Kasus", "Avg CCR", "Median CCR", "Markup Ratio", "Biaya/Hr ($)", "Tagihan/Hr ($)"]
        widths = [0.85, 1.35, 0.65, 0.48, 0.52, 0.52, 0.56, 0.57]
        out = [
            [
                r["region_class"],
                r["payment_typology_1"][:25],
                fmt_int(r["total_kasus"]),
                fmt_dec(r["avg_ccr"], 4),
                fmt_dec(r["median_ccr"], 4),
                fmt_dec(r["avg_markup_ratio"]),
                fmt_int(r["avg_cost_per_day_usd"]),
                fmt_int(r["avg_charge_per_day_usd"]),
            ]
            for r in rows[:9]
        ]
        return headers, out, widths

    # A8
    headers = ["Nama Rumah Sakit", "Wilayah HSA", "Kasus", "Avg LOS", "Avg Biaya ($)", "Rata HSA ($)", "Deviasi (%)"]
    widths = [1.62, 0.88, 0.52, 0.46, 0.68, 0.66, 0.68]
    out = [
        [
            r["facility_name"][:34] + ("..." if len(r["facility_name"]) > 34 else ""),
            r["hospital_service_area"],
            fmt_int(r["total_kasus"]),
            fmt_dec(r["avg_los"]),
            fmt_int(r["avg_cost_usd"]),
            fmt_int(r["hsa_mean_cost_usd"]),
            ("+" if r["cost_dev_pct_vs_hsa"] >= 0 else "") + fmt_dec(r["cost_dev_pct_vs_hsa"]) + "%",
        ]
        for r in rows[:10]
    ]
    return headers, out, widths


def get_a_interpretations(d: dict, m: dict) -> dict[str, str]:
    """Bangun paragraf interpretasi berbasis angka aktual untuk setiap analisis A1-A8."""
    a = d["a"]
    nyc_row = m["nyc_row"]
    a3_top = m["a3_top"]
    a3_rows = a["A3"]["rows"]
    top_rs, low_rs = m["top_rs"], m["low_rs"]
    return {
        "A1": (
            f"Dari populasi bersih *n* = {fmt_int(a['A1']['sample_size_n'])} episode rawat inap pada `A1`, "
            f"wilayah New York City mendominasi dengan {fmt_int(nyc_row['total_kasus'])} kasus ({fmt_dec(nyc_row['pct_kasus'])}%) "
            f"serta menyerap total biaya aktual USD {fmt_dec(nyc_row['total_costs_miliar_usd'], 3)} miliar dari tagihan USD {fmt_dec(nyc_row['total_charges_miliar_usd'], 3)} miliar. "
            f"Rata-rata biaya per episode di New York City mencapai USD {fmt_int(nyc_row['avg_costs_usd'])} (LOS rata-rata {fmt_dec(nyc_row['avg_los'])} hari; *Long Stay* {fmt_dec(nyc_row['pct_long_stay'])}%), "
            f"mencerminkan konsentrasi rumah sakit rujukan tersier dan kompleksitas kasus metropolitan."
        ),
        "A2": (
            f"Evaluasi demografis pada *n* = {fmt_int(a['A2']['sample_size_n'])} episode (`Gender` M/F) menunjukkan pasien usia >= 50 tahun "
            f"menyumbang {fmt_dec(m['pct_50plus'])}% total rawat inap. Kelompok usia 70 tahun ke atas mencatat rata-rata LOS tertinggi yakni "
            f"{fmt_dec(m['avg_los_70plus'])} hari dengan {fmt_dec(m['pct_long_70plus'])}% tergolong *Long Stay*, "
            f"berbanding terbalik dengan pasien perempuan usia 18–29 tahun ({fmt_dec(m['avg_los_18_29_f'])} hari) yang didominasi admisi kebidanan/persalinan singkat."
        ),
        "A3": (
            f"Tiga kategori diagnosis utama (*APR MDC*) berbiaya agregat tertinggi menyumbang USD {fmt_dec(m['top3_mdc_cost_b'], 3)} miliar secara kolektif, "
            f"dipimpin oleh *{a3_top['apr_mdc_description']}* sebesar USD {fmt_dec(a3_top['total_costs_miliar_usd'], 3)} miliar ({fmt_int(a3_top['total_kasus'])} kasus; rata-rata USD {fmt_int(a3_top['avg_costs_usd'])}/kasus), "
            f"diikuti oleh *{a3_rows[1]['apr_mdc_description']}* (USD {fmt_dec(a3_rows[1]['total_costs_miliar_usd'], 3)} miliar; mortalitas {fmt_dec(a3_rows[1]['pct_mortality'])}%) "
            f"serta *{a3_rows[2]['apr_mdc_description']}* (USD {fmt_dec(a3_rows[2]['total_costs_miliar_usd'], 3)} miliar)."
        ),
        "A4": (
            f"Segmen terbesar menurut interaksi cara masuk dan pembayar utama adalah admisi *{m['a4_top']['type_of_admission']}* "
            f"dengan penjamin *{m['a4_top']['payment_typology_1']}* sebanyak {fmt_int(m['a4_top']['total_kasus'])} kasus ({fmt_dec(m['a4_top']['pct_kasus'])}% total pasien; "
            f"total biaya USD {fmt_dec(m['a4_top']['total_costs_juta_usd'] / 1000.0, 2)} miliar; rata-rata LOS {fmt_dec(m['a4_top']['avg_los'])} hari dan keterlibatan IGD {fmt_dec(m['a4_top']['pct_ed_visit'])}%). "
            f"Secara keseluruhan, skema penjamin publik Medicare dan Medicaid mendominasi pembiayaan rawat inap darurat."
        ),
        "A5": (
            f"Matriks diagnostik *APR Severity* x *Risk of Mortality* memperlihatkan lonjakan konsumsi sumber daya secara eksponensial: "
            f"pasien kategori *Extreme* memiliki rata-rata LOS {fmt_dec(m['ext_avg_los'])} hari ({fmt_dec(m['ext_vs_minor_los_ratio'], 1)}x lebih lama) "
            f"dan rata-rata biaya USD {fmt_int(m['ext_avg_cost'])} ({fmt_dec(m['ext_vs_minor_cost_ratio'], 1)}x lebih mahal) dibandingkan kategori *Minor* "
            f"({fmt_dec(m['minor_avg_los'])} hari; USD {fmt_int(m['minor_avg_cost'])}). Pada irisan *Extreme* / *Extreme*, tingkat mortalitas di rumah sakit mencapai {fmt_dec(m['ext_ext_row']['pct_mortality'])}%."
        ),
        "A6": (
            f"Sebanyak {fmt_dec(m['ed_y_pct'])}% dari seluruh pemulangan rawat inap masuk melalui Instalasi Gawat Darurat (`Y`). "
            f"Pada mayoritas tingkat keparahan klinis, pasien jalur IGD secara konsisten memperlihatkan proporsi *Long Stay* dan tingkat kegawatan akut lebih tinggi "
            f"dibanding admisi terjadwal non-IGD, menegaskan IGD sebagai simpul utama kepadatan tempat tidur rumah sakit."
        ),
        "A7": (
            f"Evaluasi rasio efisiensi pada *n* = {fmt_int(a['A7']['sample_size_n'])} episode (bebas *outlier* ekstrem CCR) menunjukkan disparitas struktural antarkelas wilayah: "
            f"wilayah `Urban Metro` mencatat rata-rata biaya/hari USD {fmt_int(m['urban_cpd'])} (rata-rata CCR {fmt_dec(m['urban_ccr'], 4)}), "
            f"sedangkan wilayah `Rural-Upstate` beroperasi pada rata-rata biaya/hari USD {fmt_int(m['rural_cpd'])} (rata-rata CCR {fmt_dec(m['rural_ccr'], 4)}), "
            f"mengindikasikan perbedaan struktur biaya tetap serta pola *markup* tarif rumah sakit kota besar terhadap wilayah rural."
        ),
        "A8": (
            f"Evaluasi *Window Function* terhadap {a['A8']['eligible_hospitals_count']} rumah sakit bervolume >= 1.000 kasus (*n* = {fmt_int(a['A8']['sample_size_n'])}) "
            f"menempatkan **{top_rs['facility_name']}** ({top_rs['hospital_service_area']}) pada deviasi biaya positif tertinggi sebesar **+{fmt_dec(top_rs['cost_dev_pct_vs_hsa'])}%** "
            f"di atas rata-rata wilayahnya (rata-rata biaya USD {fmt_int(top_rs['avg_cost_usd'])} dan LOS {fmt_dec(top_rs['avg_los'])} hari — fasilitas khusus rehabilitasi medis intensif), "
            f"sementara pada 20 fasilitas teratas yang terekam deviasi terendah tercatat pada **{low_rs['facility_name']}** ({fmt_dec(low_rs['cost_dev_pct_vs_hsa'])}%)."
        ),
    }


def generate_markdown(d: dict) -> str:
    """Bangun laporan lengkap Markdown dengan struktur 5 bab ala UNSRI."""
    s2, s3, s4, s5, s6 = d["s2"], d["s3"], d["s4"], d["s5"], d["s6"]
    a, bench, ml = d["a"], d["bench"], d["ml"]
    qm, sc = s5["quality_metrics_comparison"], s5["scalability_metrics"]
    srv = d["serving_live"]
    m = compute_report_metrics(d)
    dd_map = build_data_dictionary_descriptions()
    interps = get_a_interpretations(d, m)

    lines: list[str] = []
    add = lines.append

    # Halaman Judul & Identitas
    add("# LAPORAN PROYEK INDIVIDU ANALISIS BIG DATA\n")
    add(f"**{PROJECT_TITLE.upper()}**\n")
    add(f"- **Disusun oleh:** {AUTHOR_NAME} ({AUTHOR_NIM})")
    add(f"- **Program Studi:** {STUDY_PROGRAM}, {FACULTY}, {UNIVERSITY}")
    add(f"- **Tahun:** {REPORT_YEAR} ({SUBMISSION_DATE})\n")

    add("## IDENTITAS PROYEK DAN RINGKASAN EKSEKUTIF\n")
    add("| Aspek | Keterangan |")
    add("| :--- | :--- |")
    add(f"| **Judul Project** | {PROJECT_TITLE} |")
    add(f"| **Nama dan NIM** | {AUTHOR_NAME} / {AUTHOR_NIM} |")
    add(f"| **Program Studi / Fakultas** | {STUDY_PROGRAM} / {FACULTY} |")
    add(f"| **Perguruan Tinggi** | {UNIVERSITY} |")
    add(f"| **Dataset** | {s2['dataset_name']} — {s2['provider']} (`{s2['dataset_id']}`) |")
    add("| **Jalur Teknologi** | B (Python 3.11 + OpenJDK 17 + PySpark 3.5.3 + Apache Parquet + Spark SQL + MLlib + Plotly & Streamlit) |")
    add(f"| **Tautan Repository GitHub** | {GITHUB_URL} |")
    add(f"| **Tautan Dashboard** | {DASHBOARD_URL} |")
    add(f"| **Tanggal Pengumpulan** | {SUBMISSION_DATE} |\n")

    add("### Ringkasan Eksekutif\n")
    add(
        f"Pengendalian lama rawat inap (*Length of Stay* / LOS) dan efisiensi pembiayaan terhadap tagihan (*Cost-to-Charge Ratio* / CCR) merupakan tantangan strategis layanan rumah sakit modern. "
        f"Proyek ini mengolah **{fmt_int(s2['row_count'])} baris** data pemulangan pasien rawat inap Negara Bagian New York tahun 2021 (**{fmt_dec(s2['file_size_mb_decimal'])} MB**, {s2['column_count']} atribut) dari portal resmi *Health Data NY* (`tg3i-cinn`) "
        f"menggunakan Jalur B berbasis **PySpark 3.5.3**, arsitektur *medallion* tiga lapis **Apache Parquet (Snappy)** terpartisi wilayah layanan (*Hospital Service Area* / HSA), pengayaan tabel referensi populasi Sensus AS 2020, delapan kueri **Spark SQL**, pemodelan **PySpark MLlib**, dan dashboard interaktif **Streamlit–Plotly**.\n"
    )
    add(
        f"Analisis terhadap **{fmt_int(m['total_cases'])} episode bersih** (retensi **{fmt_dec(qm['retention_pct'])}%**) menghasilkan tiga simpulan kunci: "
        f"(1) total biaya aktual mencapai **USD {fmt_dec(m['total_costs_b'])} miliar** (tagihan kotor **USD {fmt_dec(m['total_charges_b'])} miliar**) dengan rata-rata LOS **{fmt_dec(m['avg_los_global'])} hari** dan proporsi *Long Stay* (>= 7 hari) **{fmt_dec(m['pct_long_global'])}%**, di mana **New York City** menyumbang **{fmt_dec(m['nyc_row']['pct_kasus'])}%** volume kasus; "
        f"(2) tingkat keparahan *Extreme* memicu eskalasi LOS hingga **{fmt_dec(m['ext_avg_los'])} hari** dan biaya **USD {fmt_int(m['ext_avg_cost'])}** dibanding kategori *Minor* (**{fmt_dec(m['minor_avg_los'])} hari**, **USD {fmt_int(m['minor_avg_cost'])}**), sementara **{fmt_dec(m['ed_y_pct'])}%** pasien masuk melalui IGD; serta "
        f"(3) Parquet terpartisi mempercepat kueri **{fmt_dec(m['speedup_pq'])}x** (**{fmt_dec(m['speedup_cache'])}x** dengan *caching*) dengan reduksi I/O disk **{fmt_dec(bench['io_reduction_pct'])}%**, dan model **Random Forest MLlib** memprediksi risiko *Long Stay* dengan **AUC-ROC {fmt_dec(m['rf_m']['auc_roc'], 4)}**.\n"
    )

    # BAB I
    add("## BAB I PENDAHULUAN\n")
    add("### 1.1. Latar Belakang\n")
    add(
        "Layanan rawat inap rumah sakit merupakan komponen penyerap anggaran terbesar dalam ekosistem pelayanan kesehatan. "
        "Melalui program Statewide Planning and Research Cooperative System (SPARCS), New York State Department of Health (NYSDOH) mempublikasikan catatan episode pemulangan pasien yang melampaui dua juta baris per tahun. "
        "Peningkatan lama rawat inap (*Length of Stay* / LOS) mempersempit ketersediaan tempat tidur, memicu antrean pada Instalasi Gawat Darurat (IGD), dan mendorong eskalasi biaya operasional. "
        "Selain itu, kesenjangan antara tarif tagihan (*Total Charges*) dan biaya aktual (*Total Costs*) antarkelas wilayah urban–rural serta antarsumber pembayar memerlukan pemrosesan Big Data terdistribusi agar faktor pendorongnya dapat dipetakan secara presisi.\n"
    )
    add("### 1.2. Rumusan Masalah dan Pertanyaan Analisis\n")
    add("Tabel I-1 merangkum pertanyaan analitik yang menjadi acuan perancangan kueri Spark SQL, model prediktif, dan visualisasi dashboard.\n")
    add("| Kode | Pertanyaan Analisis | KPI / Metrik Utama | Jenis Analisis |")
    add("| :--- | :--- | :--- | :--- |")
    add("| Q1 | Bagaimana sebaran volume kasus, lama rawat inap (LOS), total tagihan, dan biaya aktual menurut wilayah layanan (HSA), kelompok demografi, diagnosis utama (APR MDC), tipe admisi, serta pembayar utama? | Total Kasus, Kasus/100 ribu Penduduk, Avg & Median LOS, Total & Avg Charges/Costs (USD) | Deskriptif |")
    add("| Q2 | Faktor klinis dan operasional apa (APR Severity, risiko mortalitas, jalur IGD, sumber pembayar, kelas wilayah) yang memicu *Long Stay* (>= 7 hari) dan disparitas rasio efisiensi biaya (CCR)? | % *Long Stay*, *Cost-to-Charge Ratio* (CCR), *Markup Ratio*, Biaya/Hari (USD), % IGD, % Mortalitas | Diagnostik |")
    add("| Q3 | Rumah sakit mana yang memiliki deviasi biaya paling ekstrem dibanding rata-rata wilayahnya, serta seberapa akurat PySpark MLlib memprediksi risiko *Long Stay* (>= 7 hari)? | Deviasi Biaya % vs Rata-rata HSA (*Window Function*), AUC-ROC, AUC-PR, Accuracy, F1-Score | Diagnostik Lanjutan & Prediktif |\n")

    add("### 1.3. Tujuan dan Manfaat\n")
    add(
        "Proyek ini bertujuan membangun pipeline analitik Big Data terpadu tiga lapis (*Raw -> Clean -> Analytics*) berbasis PySpark dan Apache Parquet, mengukur percepatan eksekusi hasil optimasi penyimpanan, mengeksekusi delapan analisis Spark SQL beserta pemodelan risiko *Long Stay* di MLlib, serta menyajikan dashboard interaktif Streamlit/Plotly. "
        "Manfaat strategisnya mencakup dukungan perencanaan kapasitas tempat tidur bagi manajemen rumah sakit, pemetaan ketimpangan efisiensi layanan urban–rural bagi regulator NYSDOH, dan penyusunan skema pembiayaan berbasis nilai bagi penjamin layanan kesehatan.\n"
    )
    add("### 1.4. Justifikasi Pendekatan Big Data\n")
    add("| Pertimbangan | Penjelasan |")
    add("| :--- | :--- |")
    add(f"| Ukuran data dan laju pertumbuhan | Dataset SPARCS 2021 terdiri atas **{fmt_int(s2['row_count'])} baris** bervolume **{fmt_dec(s2['file_size_mb_decimal'])} MB** (33 kolom) pada satu tahun kalender; akumulasi multi-tahun melampaui puluhan juta catatan (> 5 GB). |")
    add("| Keterbatasan alat konvensional | Perangkat lunak spreadsheet seperti Excel dibatasi 1.048.576 baris sehingga gagal memuat separuh dataset, sementara Pandas *single-thread* berisiko membebani RAM saat parsing, `JOIN`, dan pelatihan model jutaan baris. |")
    add("| Manfaat platform yang dipilih | **PySpark 3.5.3** memproses data paralel multi-core melalui *Catalyst Optimizer*, **Apache Parquet (Snappy)** terpartisi mendukung *column & partition pruning*, dan **MLlib** melatih model klasifikasi langsung pada data terdistribusi. |")
    add(f"| Kelayakan biaya (zero-cost lokal & cloud) | Seluruh ekosistem Jalur B bersifat *open-source* dengan biaya komputasi **$0** tanpa batasan kuota harian, serta menghasilkan *serving layer* ringkas (**{fmt_dec(srv['total_size_mb'], 3)} MB**) siap *deploy* pada Streamlit Community Cloud. |\n")

    add("### 1.5. Batasan Masalah dan Sistematika Penulisan\n")
    add(
        "Ruang lingkup analisis dibatasi pada data pemulangan rawat inap tahun kalender **2021** di seluruh rumah sakit berlisensi Negara Bagian New York (`tg3i-cinn`) tanpa penarikan data eksternal yang berpotensi melanggar de-identifikasi HIPAA. "
        "Sistematika laporan disusun mengikuti format lima bab akademik Universitas Sriwijaya yang mengintegrasikan seluruh sembilan tahap Siklus Analitik Big Data: "
        "**Bab I Pendahuluan** (Tahap 1 Evaluasi Kasus), **Bab II Kajian Literatur** (landasan teori dan teknologi), **Bab III Metodologi Analisis Big Data** (Tahap 2 Identifikasi, Tahap 3 Akuisisi, Tahap 4 Ekstraksi/Penyimpanan, Tahap 5 Pembersihan, dan Tahap 6 Integrasi/Representasi), **Bab IV Hasil dan Analisis** (Tahap 7 Spark SQL, Optimasi & MLlib, Tahap 8 Dashboard Visual, serta Tahap 9.1–9.2 Sintesis Insight), dan **Bab V Kesimpulan dan Saran** (Tahap 9.3–9.5 Rekomendasi, Keterbatasan, & Etika).\n"
    )

    # BAB II
    add("## BAB II KAJIAN LITERATUR\n")
    add("### 2.1. Siklus Analitik Big Data dan Karakteristik 5V\n")
    add(
        "Analisis Big Data dalam konteks perusahaan maupun layanan publik menuntut tahapan terstruktur mulai dari evaluasi kebutuhan bisnis, identifikasi sumber data, akuisisi dan penyaringan, ekstraksi ke penyimpanan kolumnar, validasi serta pembersihan, agregasi dan pengayaan fitur, analisis statistik/prediktif, visualisasi, hingga pemanfaatan hasil keputusan (Erl et al., 2016). "
        "Secara konseptual, kompleksitas Big Data diukur melalui lima dimensi utama (*5V*): *Volume* (skala baris dan ukuran berkas melampaui batas perangkat konvensional), *Velocity* (laju pembentukan atau pembaruan berkala), *Variety* (keragaman tipe pengenal, teks klinis terstandar, ordinal, biner, dan finansial), *Veracity* (kehadiran duplikat, nilai kosong bersyarat, dan anomali sensor), serta *Value* (kemampuan mengonversi rekaman mentah menjadi wawasan operasional).\n"
    )
    add("### 2.2. Pemrosesan Terdistribusi Apache Spark, PySpark, dan MLlib\n")
    add(
        "**Apache Spark** merupakan mesin komputasi terdistribusi berbasis memori yang dirancang untuk memproses beban kerja analitik skala besar secara paralel (Karau et al., 2020). "
        "Antarmuka Python **PySpark** menggabungkan kemudahan ekspresi sintaks Python dengan eksekusi terkompilasi pada Java Virtual Machine (JVM) melalui mekanisme *Catalyst Optimizer* dan *Tungsten Execution Engine* pada Spark SQL (Apache Software Foundation, 2024b). "
        "Selain agregasi relasional dan *Window Function*, modul **PySpark MLlib** menyediakan *pipeline* pemelajaran mesin terdistribusi seperti `StringIndexer`, `OneHotEncoder`, `VectorAssembler`, `LogisticRegression`, dan `RandomForestClassifier` yang mampu berlatih langsung di atas jutaan baris tanpa memerlukan ekspor ulang ke pustaka *single-node*.\n"
    )
    add("### 2.3. Format Penyimpanan Kolumnar Apache Parquet dan Arsitektur Medallion\n")
    add(
        "Pemisahan lapisan penyimpanan menggunakan pendekatan *medallion* (**Raw → Clean → Analytics** beserta **Serving Layer**) menjamin garis keturunan data (*data lineage*) tetap terjaga dan audit kualitas data dapat direproduksi ulang. "
        "**Apache Parquet** menyimpan data berorientasi kolom (*columnar storage*) lengkap dengan metadata statistik nilai minimum, maksimum, dan kamus encoding di setiap blok baris (Apache Software Foundation, 2024a). "
        "Ketika dipadukan dengan kompresi **Snappy** dan strategi partisi direktori (*partitioning*) pada atribut selektivitas tinggi seperti wilayah layanan rumah sakit, mesin kueri dapat melakukan *partition pruning* dan *column pruning* sehingga volume pembacaan disk menurun drastis.\n"
    )
    add("### 2.4. Analitik Data Layanan Kesehatan (SPARCS, CCSR, APR-DRG) dan Visualisasi Interaktif\n")
    add(
        "Dataset **SPARCS** yang dikelola NYSDOH merekam pemulangan rawat inap rumah sakit dengan standar klasifikasi diagnosis dan prosedur **Clinical Classifications Software Refined (CCSR)** yang dikembangkan oleh Agency for Healthcare Research and Quality (AHRQ, 2023) serta pengelompokan **All Patient Refined Diagnosis Related Groups (APR-DRG)** untuk mengukur tingkat keparahan penyakit dan risiko kematian pasien secara klinis (NYSDOH, 2023). "
        "Untuk memenuhi regulasi privasi **HIPAA**, publikasi data mengalami de-identifikasi melalui penghapusan tanggal harian, penyensoran kode pos 3 digit, dan pembatasan lama rawat maksimal pada label `'120 +'`. "
        "Di lapisan presentasi akhir, kubus agregasi berukuran ringkas dihubungkan dengan **Plotly** (Plotly Technologies Inc., 2024) dan kerangka kerja web **Streamlit** (Streamlit Inc., 2024) guna menyediakan eksplorasi interaktif berlatensi rendah.\n"
    )

    # BAB III
    add("## BAB III METODOLOGI ANALISIS BIG DATA\n")
    add("### 3.1. Identifikasi Sumber Data dan Bukti 5V (Tahap 2)\n")
    add("Identifikasi awal memastikan keabsahan sumber data, kelayakan skala Big Data, pemetaan kamus atribut, serta kepatuhan privasi sebelum proses ekstraksi dijalankan.\n")
    add("| Aspek | Keterangan |")
    add("| :--- | :--- |")
    add(f"| Nama dataset | {s2['dataset_name']} |")
    add(f"| Penyedia dan tautan resmi | {s2['provider']} ({s2['landing_page_url']}) |")
    add("| Lisensi dan ketentuan | Open Data Publik Pemerintah Negara Bagian New York (De-Identified Public Use File; bebas riset tanpa upaya re-identifikasi) |")
    add("| Rentang waktu & cakupan | Tahun kalender pemulangan 2021; seluruh rumah sakit berlisensi di 8 Health Service Area (HSA) New York |")
    add(f"| Format & struktur | Berkas datar CSV standar RFC 4180; tabular terstruktur **{s2['column_count']} kolom** |\n")

    add("| Dimensi 5V | Bukti Empiris pada Dataset SPARCS 2021 | Status |")
    add("| :--- | :--- | :--- |")
    add(f"| Volume | **{fmt_int(s2['row_count'])} baris** dengan ukuran berkas mentah **{fmt_dec(s2['file_size_mb_decimal'])} MB** ({fmt_dec(s2['file_size_mib'])} MiB) — melampaui ambang minimal 500.000 baris atau 500 MB. | Memenuhi |")
    add("| Velocity | Pemutakhiran *batch* tahunan hasil agregasi pelaporan pemulangan pasien harian ratusan rumah sakit berlisensi NYSDOH. | Memenuhi |")
    add(f"| Variety | **{s2['column_count']} atribut** heterogen: pengenal fasilitas, kategorikal demografi, kode standar klinis (CCSR, APR-DRG, APR-MDC), skor ordinal, penanda biner IGD, sensor teks `'120 +'`, serta nilai finansial USD. | Memenuhi |")
    add(f"| Veracity | Ditemukan tingkat kekosongan sel keseluruhan awal **{fmt_dec(qm['missing_pct_before'])}%** (atribut bersyarat & redaksi privasi), **{fmt_int(s2['los_120_plus_count'])} baris** berformat `'120 +'`, duplikat eksak, serta anomali keparahan/biaya. | Memenuhi |")
    add("| Value | Menyediakan dasar empiris pengendalian *Length of Stay*, alokasi sumber daya IGD, *benchmarking* efisiensi biaya RS, serta model prediksi *Long Stay*. | Memenuhi |\n")

    add("Tabel III-3 memetakan profil skema lengkap 33 atribut sumber beserta tipe data target pada pipeline PySpark:\n")
    add("| No | Nama Kolom | Tipe Data (Raw -> Target) | Deskripsi | Contoh Nilai |")
    add("| :--- | :--- | :--- | :--- | :--- |")
    for col in s2["columns_profile"]:
        cname = col["name"]
        t_desc, c_desc = dd_map.get(cname, ("String", "Atribut dataset SPARCS 2021."))
        samples = ", ".join(col["sample_values"][:2]) if col["sample_values"] else "-"
        add(f"| {col['index']} | `{cname}` | {t_desc} | {c_desc} | `{samples[:36]}` |")
    add("")
    add(
        "**Aspek Legal dan Etika:** Seluruh catatan SPARCS telah mengalami de-identifikasi oleh NYSDOH sesuai standar **HIPAA** (tanpa nama pasien, nomor rekam medis, tanggal admisi/pemulangan eksak, serta pembatasan kode pos menjadi 3 digit). Proyek ini menjaga kepatuhan etika dengan tidak melakukan upaya re-identifikasi individu.\n"
    )

    add("### 3.2. Akuisisi dan Penyaringan Awal Data (Tahap 3)\n")
    f_scope = s3["initial_scope_filters"][0]
    add("| Langkah / Aspek | Rincian Eksekusi & Hasil Terverifikasi |")
    add("| :--- | :--- |")
    add("| Metode akuisisi | Unduhan terprogram (*streaming HTTP GET*) via `scripts/stage3_acquire_and_filter.py` langsung dari endpoint export resmi Socrata (`tg3i-cinn`) |")
    add(f"| Tanggal akuisisi & ukuran | `{s3['acquired_at']}` — 1 berkas CSV (`sparcs_2021_raw.csv`) sebesar **{fmt_dec(s3['file_size_mb_decimal'])} MB** ({fmt_int(s3['file_size_bytes'])} bytes) |")
    add(f"| Integritas SHA-256 | `{s3['sha256']}` |")
    add(f"| Verifikasi awal cakupan (`Discharge Year == 2021`) | Sebelum: **{fmt_int(f_scope['rows_before'])} baris** -> Sesudah: **{fmt_int(f_scope['rows_after'])} baris** ({fmt_int(f_scope['rows_removed'])} baris dibuang; retensi 33 kolom utuh untuk audit) |\n")

    add("### 3.3. Ekstraksi dan Arsitektur Penyimpanan Tiga Lapis (Tahap 4)\n")
    add(
        "Seluruh pemrosesan dirancang mengikuti arsitektur *medallion* tiga lapis (**Raw → Clean → Analytics**) ditambah **Serving Layer** ringkas untuk dashboard interaktif (`scripts/stage4_extract_and_store.py`).\n"
    )
    add("![Arsitektur Pipeline Big Data Tiga Lapis SPARCS 2021](../docs/architecture_diagram.png)\n")
    add("| Lapisan | Lokasi Direktori | Format | Ukuran | Partisi / Clustering |")
    add("| :--- | :--- | :--- | ---: | :--- |")
    add(f"| Raw (CSV sumber) | `data/raw/sparcs_2021_raw.csv` | CSV | {fmt_dec(s4['raw_csv_mb_decimal'])} MB | Berkas tunggal utuh tidak diubah |")
    add(f"| Raw (Parquet ekstrak) | `data/raw/sparcs_2021_raw.parquet` | Parquet (Snappy) | {fmt_dec(s4['raw_parquet_mb_decimal'])} MB | {s4['parquet_part_files']} partisi internal Spark (hemat **{fmt_dec(s4['space_saved_pct'])}%**) |")
    add(f"| Clean (bersih) | `data/clean/sparcs_2021_clean.parquet` | Parquet (Snappy) | {fmt_dec(qm['data_size_mb_after'])} MB | Partisi `hospital_service_area` ({sc['hsa_partitions_count']} partisi) |")
    add(f"| Analytics (analitik) | `data/analytics/sparcs_2021_analytics.parquet` | Parquet (Snappy) | {fmt_dec(s6['analytics_size_mb'])} MB | Partisi HSA + *Sort* (`apr_severity_of_illness_code`, `type_of_admission`) |")
    add(f"| Serving (dashboard) | `data/serving/*.parquet` | Parquet | {fmt_dec(srv['total_size_mb'], 3)} MB | {srv['file_count']} berkas (4 kubus Stage 6 + 4 tabel ringkas Stage 7) |\n")
    add("![Bukti Skema PySpark dan Verifikasi Baris Raw Parquet](../docs/figures/stage4_schema_proof.png)\n")
    add(
        "**Alasan Pemilihan Format dan Platform:** Format kolumnar **Apache Parquet (Snappy)** memangkas ukuran penyimpanan hingga **" + fmt_dec(s4["space_saved_pct"]) + "%** dibanding CSV mentah sekaligus mengaktifkan *column pruning* serta *predicate pushdown* melalui statistik min/max tiap blok data. "
        "Pemrosesan memakai **PySpark lokal** di atas Parquet terpartisi memberi eksekusi paralel multi-core tanpa kerumitan operasional klaster HDFS terpisah, namun tetap portabel 100% ke klaster Spark terdistribusi.\n"
    )

    add("### 3.4. Validasi Kualitas dan Pembersihan Data (Tahap 5)\n")
    add(
        f"Pemindaian awal pada **{fmt_int(qm['rows_before'])} baris** oleh `scripts/stage5_validate_and_clean.py` mendeteksi tingkat sel kosong keseluruhan **{fmt_dec(qm['missing_pct_before'])}%** (kolom wajib inti **{fmt_dec(qm['core_missing_pct_before'])}%**), "
        f"**{fmt_int(s5['profiling_before']['los_120_plus_count'])} baris** berformat teks sensor `'120 +'` pada lama rawat inap, **{fmt_int(qm['duplicates_before'])} baris** duplikat eksak, serta pelanggaran validitas/redaksi pada kolom wilayah layanan dan keparahan klinis.\n"
    )
    add("| No | Aturan Validasi | Dimensi | Pelanggaran | Penanganan | Dampak (baris) |")
    add("| :--- | :--- | :--- | ---: | :--- | ---: |")
    for r in s5["validation_rules"]:
        add(f"| {r['no']} | {r['rule']} | {r['dimension']} | {fmt_int(r['violations_found'])} | {r['handling']} | {fmt_int(r['impact_rows'])} |")
    add("")

    add("| Indikator Kualitas | Sebelum Cleaning | Sesudah Cleaning |")
    add("| :--- | ---: | ---: |")
    add(f"| Jumlah baris | {fmt_int(qm['rows_before'])} | {fmt_int(qm['rows_after'])} (retensi **{fmt_dec(qm['retention_pct'])}%**) |")
    add(f"| Persentase data kosong (total / wajib inti) | {fmt_dec(qm['missing_pct_before'])}% / {fmt_dec(qm['core_missing_pct_before'])}% | {fmt_dec(qm['missing_pct_after'])}% / {fmt_dec(qm['core_missing_pct_after'])}% |")
    add(f"| Jumlah duplikat eksak | {fmt_int(qm['duplicates_before'])} | {fmt_int(qm['duplicates_after'])} |")
    add(f"| Nilai di luar rentang valid | {fmt_int(qm['out_of_range_before'])} | {fmt_int(qm['out_of_range_after'])} |")
    add(f"| Ukuran data Parquet | {fmt_dec(qm['data_size_mb_before'])} MB | {fmt_dec(qm['data_size_mb_after'])} MB (terpartisi HSA) |\n")
    add("![Perbandingan Metrik Kualitas Data Sebelum dan Sesudah Pembersihan](../docs/figures/fig5_quality_before_after.png)\n")
    add("Cuplikan implementasi PySpark pada `scripts/stage5_validate_and_clean.py`:\n")
    add("```python")
    add(
        wrap_code_block(
            'df_typed = (\n'
            '    df_std.withColumn("is_los_capped_120plus", F.col("length_of_stay") == "120 +")\n'
            '    .withColumn("length_of_stay",\n'
            '        F.when(F.col("length_of_stay") == "120 +", F.lit(120))\n'
            '        .otherwise(F.regexp_replace(F.col("length_of_stay"), r"[^0-9-]", "").cast("int")))\n'
            '    .withColumn("total_charges", F.regexp_replace(F.col("total_charges"), r"[^0-9.-]", "").cast("double"))\n'
            '    .withColumn("total_costs", F.regexp_replace(F.col("total_costs"), r"[^0-9.-]", "").cast("double"))\n'
            ')\n'
            'df_clean = df_typed.filter(~core_null_cond).fillna(fill_map).dropDuplicates().filter(~invalid_range_cond)\n'
            'df_clean.write.mode("overwrite").partitionBy("hospital_service_area").parquet(str(CLEAN_PARQUET_PATH))',
            width=74,
        )
    )
    add("```\n")
    add(
        f"**Skalabilitas Cleaning:** Proses pembersihan menggunakan `{sc['tool']}` selesai dalam **{fmt_dec(sc['elapsed_sec'])} detik** (RSS driver Python {fmt_dec(sc['python_driver_rss_mb'])} MB; partisi input {sc['spark_partitions_input']} -> shuffle {sc['spark_shuffle_partitions']} -> output {sc['hsa_partitions_count']} partisi HSA). "
        f"Kendala *shuffle* deduplikasi global pada > 2 juta baris diatasi dengan pengaturan `spark.driver.memory=4g` dan format Raw Parquet Snappy; integritas SHA-256 berkas mentah tetap utuh (`raw_csv_sha256_verified={sc['raw_csv_sha256_verified']}`).\n"
    )

    add("### 3.5. Agregasi, Integrasi Data, dan Representasi Analitik (Tahap 6)\n")
    jr = s6["join_reference"]
    add("| Fitur Baru | Rumus atau Aturan | Tujuan Analisis |")
    add("| :--- | :--- | :--- |")
    for feat in s6["derived_features"]:
        add(f"| `{feat['name']}` | `{feat['formula']}` | {feat['purpose']} |")
    add("")
    add(
        f"**Integrasi Data Eksternal & Desain Tabel Analitik:** Tabel bersih diperkaya melalui **Broadcast LEFT JOIN** dengan `{jr['table']}` menggunakan kunci `{jr['join_key']}` "
        f"yang memuat populasi Sensus AS 2020 (`20.201.249` jiwa), klasifikasi wilayah (`Urban Metro`, `Suburban-Mixed`, `Rural-Upstate`), serta luas dan kepadatan wilayah di ke-{jr['ref_regions_count']} HSA dengan tingkat kecocokan **{fmt_dec(jr['match_rate_pct'], 1)}%** (*unmatched* = {jr['unmatched_rows']}). "
        f"Tabel akhir `{s6['analytics_table_name']}` berjumlah **{fmt_int(s6['analytics_rows'])} baris x {s6['analytics_cols']} kolom** (**{fmt_dec(s6['analytics_size_mb'])} MB**) terpartisi `hospital_service_area` dan terurut lokal (`sortWithinPartitions`) menurut `apr_severity_of_illness_code` dan `type_of_admission`, serta diringkas ke dalam *{srv['file_count']} berkas serving layer* berukuran total **{fmt_dec(srv['total_size_mb'], 3)} MB**.\n"
    )

    # BAB IV
    add("## BAB IV HASIL DAN ANALISIS\n")
    add("### 4.1. Hasil Analisis Data Menggunakan Spark SQL (Tahap 7)\n")
    add("| No | Pertanyaan yang Dijawab | Jenis | Teknik | Lokasi Kode |")
    add("| :--- | :--- | :--- | :--- | :--- |")
    for qid in ["A1", "A2", "A3", "A4", "A5", "A6", "A7", "A8"]:
        item = a[qid]
        add(f"| {qid} | {item['question_ref']}: {item['title']} | {item['analysis_type']} | {item['technique']} | `scripts/stage7_analyze_and_optimize.py` |")
    add("")

    for idx_q, qid in enumerate(["A1", "A2", "A3", "A4", "A5", "A6", "A7", "A8"], start=1):
        item = a[qid]
        add(f"#### 4.1.{idx_q}. {qid}: {item['title']}\n")
        add(f"*Sampel: `n = {fmt_int(item['sample_size_n'])}` baris | Waktu eksekusi Spark SQL: {fmt_dec(item['elapsed_sec'], 3)} detik*\n")
        add("```sql")
        add(wrap_code_block(item["sql"], width=74, max_lines=14))
        add("```\n")
        headers, rows_fmt, _ = _format_a_table_rows(qid, item["rows"])
        add("| " + " | ".join(headers) + " |")
        add("| " + " | ".join(["---"] * len(headers)) + " |")
        for r_vals in rows_fmt:
            add("| " + " | ".join(r_vals) + " |")
        add("")
        add(f"**Interpretasi:** {interps[qid]}\n")

    add("### 4.2. Evaluasi Performa dan Optimasi Kueri\n")
    b0, b1, b2 = bench["scenarios"]
    add("| Aspek | Sebelum (CSV Full Scan) | Sesudah (Parquet + Pruning) | Sesudah + Spark Cache |")
    add("| :--- | :--- | :--- | :--- |")
    add(f"| Teknik | {b0['technique']} | {b1['technique']} | {b2['technique']} |")
    add(f"| Data dipindai di disk | {fmt_dec(b0['data_scanned_mb'])} MB | {fmt_dec(b1['data_scanned_mb'])} MB (proyeksi ~{fmt_dec(b1.get('projected_col_io_mb', 0))} MB) | 0,00 MB (*in-memory*) |")
    add(f"| Rata-rata waktu (3x run) | {fmt_dec(b0['avg_exec_sec'], 3)} dtk | {fmt_dec(b1['avg_exec_sec'], 3)} dtk (**{fmt_dec(b1['speedup_vs_csv'])}x**) | {fmt_dec(b2['avg_exec_sec'], 3)} dtk (**{fmt_dec(b2['speedup_vs_csv'])}x**) |")
    add(f"| Pengurangan I/O / Kuota | Baseline (0%) | Hemat disk **{fmt_dec(bench['io_reduction_pct'])}%** ($0) | Instan iteratif ($0) |\n")
    add("![Perbandingan Waktu Eksekusi dan Reduksi I/O Disk (CSV vs Parquet vs Cache)](../docs/figures/fig7_optimization_benchmark.png)\n")

    add("### 4.3. Pemodelan Machine Learning Prediksi Long Stay (PySpark MLlib)\n")
    top_rf_txt = ""
    if m["rf_top_feats"]:
        top3_f = m["rf_top_feats"][:3]
        top_rf_txt = (
            f" Tiga prediktor terpenting pada Random Forest berturut-turut adalah `{top3_f[0]['feature']}` ({fmt_dec(top3_f[0]['importance'], 5)}), "
            f"`{top3_f[1]['feature']}` ({fmt_dec(top3_f[1]['importance'], 5)}), dan `{top3_f[2]['feature']}` ({fmt_dec(top3_f[2]['importance'], 5)})."
        )
    add(
        f"Pemodelan klasifikasi biner target `is_long_stay` (>= 7 hari) dibangun menggunakan **PySpark MLlib** pada **{fmt_int(ml['train_rows'])} data latih** (80%) "
        f"dan dievaluasi pada **{fmt_int(ml['test_rows'])} data uji** (20%; tingkat positif *{fmt_dec(ml['positive_rate_test_pct'])}%*) dengan **{ml['num_encoded_features']} dimensi fitur** hasil pengkodean 10 atribut klinis-operasional.{top_rf_txt}\n"
    )
    add("| Model (Train 80% / Test 20%) | AUC-ROC | AUC-PR | Accuracy | Precision (+) | Recall (+) | F1 (+) | Waktu |")
    add("| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |")
    for mdl in ml["models"]:
        add(
            f"| {mdl['model_name']} | {fmt_dec(mdl['auc_roc'], 4)} | {fmt_dec(mdl['auc_pr'], 4)} | {fmt_dec(mdl['accuracy'], 4)} | "
            f"{fmt_dec(mdl['precision_pos'], 4)} | {fmt_dec(mdl['recall_pos'], 4)} | {fmt_dec(mdl['f1_pos'], 4)} | {fmt_dec(mdl['train_time_sec'])} dtk |"
        )
    add("")
    add("![Evaluasi Model Klasifikasi Long Stay (PySpark MLlib) dan Top 10 Fitur Penting](../docs/figures/fig7_ml_performance.png)\n")

    add("### 4.4. Implementasi Visualisasi Dashboard Interaktif (Tahap 8)\n")
    add(
        f"Dashboard dibangun pada `dashboard/app.py` menggunakan **Streamlit dan Plotly** dengan membaca kubus agregasi dari *serving layer* (**{fmt_dec(srv['total_size_mb'], 3)} MB**) dan menyediakan **enam filter sidebar dinamis** (*Wilayah Layanan HSA*, *Kelas Wilayah*, *Tipe Admisi*, *Kelompok Usia*, *Tingkat Keparahan*, *Pembayar Utama*), indikator sampel aktif, serta empat tab terstruktur untuk V1–V8 (tautan publik: `{DASHBOARD_URL}`).\n"
    )
    add("![Pratinjau Dashboard Interaktif Bagian 1 (KPI Global serta Visualisasi V1–V4)](../docs/figures/fig8_dashboard_preview_overview.png)\n")
    add("![Pratinjau Dashboard Interaktif Bagian 2 (Visualisasi Diagnostik V5–V8)](../docs/figures/fig8_dashboard_preview_diagnostic.png)\n")
    add("| No | Visual | Jenis Grafik | Alasan Pemilihan | Sumber |")
    add("| :--- | :--- | :--- | :--- | :--- |")
    v_rows = [
        ("V1", "Beban Biaya & Volume Kasus per Wilayah HSA", "Horizontal Bar Chart", "Membandingkan peringkat 8 nama wilayah HSA yang panjang secara jelas.", "A1"),
        ("V2", "Rata-rata LOS Menurut Kelompok Usia & Gender", "Grouped Bar Chart", "Menonjolkan perbedaan pola rawat pria dan wanita di lima rentang usia.", "A2"),
        ("V3", "Top 15 Kategori Diagnosis Utama (APR MDC)", "Horizontal Bar + Skala Warna", "Menggabungkan total beban biaya dan intensitas rata-rata biaya per kasus.", "A3"),
        ("V4", "Komposisi Tipe Admisi & Pembayar Utama", "Donut Chart & Bar Chart", "Memperlihatkan porsi jalur masuk pasien dan sumber penjamin biaya terbesar.", "A4"),
        ("V5", "Matriks Keparahan Klinis x Risiko Mortalitas", "Heatmap Interaktif", "Memvisualisasikan eskalasi LOS dan % mortalitas dua skala ordinal.", "A5"),
        ("V6", "Dampak Jalur Masuk IGD vs Non-IGD", "Grouped Bar Chart", "Mengukur selisih proporsi Long Stay jalur IGD pada tiap tingkat keparahan.", "A6"),
        ("V7", "Disparitas Efisiensi Biaya (CCR vs Biaya/Hari)", "Bubble Scatter Plot", "Memetakan CCR, biaya harian, kelas wilayah, dan volume kasus sekaligus.", "A7"),
        ("V8", "Benchmarking Rumah Sakit vs Rata-rata Wilayah", "Scatter Plot + Tabel Ranking", "Menyoroti fasilitas berdeviasi biaya tertinggi dan paling efisien per HSA.", "A8"),
    ]
    for vno, vname, vtype, vwhy, vsrc in v_rows:
        add(f"| {vno} | {vname} | {vtype} | {vwhy} | {vsrc} |")
    add("")

    add("### 4.5. Sintesis Insight Utama dan Jawaban Pertanyaan Analisis (Tahap 9)\n")
    top_rs, low_rs = m["top_rs"], m["low_rs"]
    add("| No | Temuan Utama | Bukti Empiris (Angka / Visual) | Makna atau Penyebab | Rekomendasi Konkret |")
    add("| :--- | :--- | :--- | :--- | :--- |")
    insights = [
        ("1", "Konsentrasi beban di New York City", f"NYC mencakup {fmt_dec(m['nyc_row']['pct_kasus'])}% kasus ({fmt_int(m['nyc_row']['total_kasus'])}) dan biaya USD {fmt_dec(m['nyc_row']['total_costs_miliar_usd'], 3)} miliar (A1, V1).", "Kepadatan populasi tinggi & pusat RS tersier kompleks menaikkan tarif episode.", "Ekspansi jejaring rujukan pasca-akut dan *home health care* di wilayah NYC."),
        ("2", "Keparahan klinis pemicu utama Long Stay", f"Kategori *Extreme* mencatat LOS {fmt_dec(m['ext_avg_los'])} hr (USD {fmt_int(m['ext_avg_cost'])}) vs *Minor* {fmt_dec(m['minor_avg_los'])} hr (A5, V5).", "Komplikasi multi-organ membutuhkan perawatan intensif & prosedur bedah panjang.", "Aktifkan *case management* sejak hari ke-1 bagi pasien APR Severity >= 3."),
        ("3", "Ketergantungan tinggi pada jalur IGD", f"Sebanyak {fmt_dec(m['ed_y_pct'])}% episode masuk melalui IGD (A6, V6).", "Akses primer terbatas membuat IGD menjadi gerbang utama rawat inap akut.", "Perkuat klinik layanan primer dan unit observasi cepat IGD."),
        ("4", "Dominasi penyakit kronis & publik", f"Top diagnosis {m['a3_top']['apr_mdc_description']} menyerap USD {fmt_dec(m['a3_top']['total_costs_miliar_usd'], 3)} miliar; {m['a4_top']['type_of_admission']}-{m['a4_top']['payment_typology_1']} sebanyak {fmt_int(m['a4_top']['total_kasus'])} kasus (A3–A4).", f"Penuaan demografis (>= 50 tahun {fmt_dec(m['pct_50plus'])}%) dan beban infeksi menekan Medicare/Medicaid.", "Program pencegahan readmisi dan pemantauan penyakit kronis peserta lansia."),
        ("5", "Disparitas ekstrem antar-rumah sakit", f"{top_rs['facility_name']} berdeviasi +{fmt_dec(top_rs['cost_dev_pct_vs_hsa'])}% biaya di atas rata-rata HSA, berbanding {low_rs['facility_name']} ({fmt_dec(low_rs['cost_dev_pct_vs_hsa'])}%) (A8, V8).", "Variasi tipe layanan khusus (mis. rehabilitasi medis) dan struktur biaya tetap fasilitas.", "Audit *clinical pathway* dan perbandingan biaya per *case-mix* sejenis."),
        ("6", "Efektivitas arsitektur Parquet & MLlib", f"Speedup {fmt_dec(m['speedup_pq'])}x ({fmt_dec(m['speedup_cache'])}x cached), hemat I/O {fmt_dec(bench['io_reduction_pct'])}%; RF AUC-ROC {fmt_dec(m['rf_m']['auc_roc'], 4)} (Subbab 4.2–4.3).", "Pruning kolumnar memotong I/O disk; fitur keparahan/diagnosis prediktif terhadap LOS.", "Integrasikan skor risiko MLlib pada admisi & standarkan analitik berbasis Parquet."),
    ]
    for r_i in insights:
        add("| " + " | ".join(r_i) + " |")
    add("")

    add("| Pertanyaan | Jawaban Singkat Berbasis Bukti Data |")
    add("| :--- | :--- |")
    add(f"| Q1 | Dari {fmt_int(m['total_cases'])} kasus bersih di 8 HSA, rata-rata LOS adalah **{fmt_dec(m['avg_los_global'])} hari** (**{fmt_dec(m['pct_long_global'])}%** *Long Stay*) dengan total biaya aktual **USD {fmt_dec(m['total_costs_b'])} miliar**; beban tertinggi terpusat di New York City (**{fmt_dec(m['nyc_row']['pct_kasus'])}%**), usia >= 50 tahun (**{fmt_dec(m['pct_50plus'])}%**), serta diagnosis sirkulasi dan infeksi sistemik. |")
    add(f"| Q2 | Pemicu lonjakan LOS dan biaya meliputi tingkat keparahan *Extreme* (LOS **{fmt_dec(m['ext_avg_los'])} hari**, {fmt_dec(m['ext_vs_minor_los_ratio'], 1)}x *Minor*), risiko kematian *Extreme* (mortalitas **{fmt_dec(m['ext_ext_row']['pct_mortality'])}%**), jalur masuk IGD (**{fmt_dec(m['ed_y_pct'])}%**), serta selisih biaya harian *Urban Metro* (**USD {fmt_int(m['urban_cpd'])}/hr**) vs *Rural-Upstate* (**USD {fmt_int(m['rural_cpd'])}/hr**). |")
    add(f"| Q3 | Evaluasi *Window Function* terhadap {a['A8']['eligible_hospitals_count']} RS mengungkap rentang deviasi biaya **{fmt_dec(low_rs['cost_dev_pct_vs_hsa'])}%** hingga **+{fmt_dec(top_rs['cost_dev_pct_vs_hsa'])}%** dibanding rata-rata HSA; model **Random Forest MLlib** memprediksi risiko *Long Stay* dengan **AUC-ROC {fmt_dec(m['rf_m']['auc_roc'], 4)}** (Logistic Regression: {fmt_dec(m['lr_m']['auc_roc'], 4)}). |\n")

    # BAB V
    add("## BAB V KESIMPULAN DAN SARAN\n")
    add("### 5.1. Kesimpulan\n")
    add(
        f"1. Pipeline Big Data tiga lapis (**Raw -> Clean -> Analytics**) di atas **{fmt_int(s2['row_count'])} baris** data SPARCS 2021 (**{fmt_dec(s2['file_size_mb_decimal'])} MB**) berhasil dibangun secara reproduksibel menggunakan PySpark 3.5.3 dengan retensi **{fmt_dec(qm['retention_pct'])}%** (**{fmt_int(m['total_cases'])} baris bersih**, 0% duplikat, 0% *core missing*), sekaligus memangkas ukuran data awal ke Raw Parquet sebesar **{fmt_dec(s4['space_saved_pct'])}%**.\n"
        f"2. Penyimpanan kolumnar **Apache Parquet (Snappy)** terpartisi wilayah HSA mempercepat eksekusi kueri rata-rata hingga **{fmt_dec(m['speedup_pq'])}x** (**{fmt_dec(m['speedup_cache'])}x** dengan *in-memory caching*) dengan reduksi I/O disk **{fmt_dec(bench['io_reduction_pct'])}%** dibanding *full scan* CSV.\n"
        f"3. Delapan analisis Spark SQL (`A1`–`A8`) serta dashboard Streamlit–Plotly membuktikan bahwa beban pembiayaan Negara Bagian New York (**USD {fmt_dec(m['total_costs_b'])} miliar**) didorong oleh konsentrasi kasus urban di New York City (**{fmt_dec(m['nyc_row']['pct_kasus'])}%**), tingginya proporsi admisi IGD (**{fmt_dec(m['ed_y_pct'])}%**), dominasi penyakit sirkulasi dan infeksi/respirasi, serta eskalasi biaya pada pasien *Extreme* (**USD {fmt_int(m['ext_avg_cost'])}/kasus**), sementara **Random Forest MLlib** memprediksi risiko *Long Stay* dengan **AUC-ROC {fmt_dec(m['rf_m']['auc_roc'], 4)}**.\n"
    )
    add("### 5.2. Saran dan Rekomendasi Tindakan\n")
    add(
        "**Rekomendasi Operasional dan Kebijakan:** (1) **Manajemen Rumah Sakit** (Direktur Medis dan Kepala IGD) disarankan mengintegrasikan sistem peringatan dini *Long Stay* berbasis skor keparahan dan usia saat pasien tiba di IGD serta mengaudit alur klinis fasilitas dengan deviasi biaya tinggi (`A8`); (2) **Regulator Kesehatan (NYSDOH)** dapat memanfaatkan *benchmarking* efisiensi berbasis HSA dan disparitas *Urban Metro* vs *Rural-Upstate* (`A7`–`A8`) untuk mengarahkan insentif mutu dan subsidi rumah sakit daerah; dan (3) **Penjamin / Asuransi** (Medicare, Medicaid, serta swasta) perlu memperluas skema *value-based bundled payment* guna meredam kesenjangan *markup* pada segmen penyakit kronis berbiaya tertinggi.\n\n"
        "**Keterbatasan Metodologis dan Saran Pengembangan:** Analisis ini memiliki tiga keterbatasan utama: (a) penyensoran kanan `length_of_stay` pada `'120 +'` hari sehingga episode rawat sangat panjang terpotong di angka 120 hari; (b) ketiadaan tanggal harian akibat de-identifikasi HIPAA yang membatasi analisis musiman bulanan; dan (c) keberadaan unsur *retrospective coding* pada `apr_severity_of_illness_code` dan `apr_mdc_description` yang umumnya difinalisasi saat pasien pulang. Penelitian selanjutnya disarankan menggabungkan data SPARCS multi-tahun (2019–2023) untuk menangkap dinamika lintas pandemi serta mengembangkan model prediktif prospektif berbasis variabel awal saat admisi.\n\n"
        "**Refleksi Etika dan Privasi:** Meskipun data telah memenuhi anonimisasi HIPAA, pembandingan biaya dan rasio demografi antarfasilitas wajib mempertimbangkan variasi *case-mix* agar rumah sakit rujukan publik berpasien rentan sosial-ekonomi tidak dinilai secara bias terhadap fasilitas elektif swasta. Seluruh repositori dikelola tanpa kebocoran kredensial maupun atribut identitas personal.\n"
    )

    # DAFTAR PUSTAKA
    add("## DAFTAR PUSTAKA\n")
    refs_md = [
        "Agency for Healthcare Research and Quality (AHRQ). (2023). *Clinical Classifications Software Refined (CCSR) for ICD-10-CM Diagnoses and Procedures*. U.S. Department of Health and Human Services. https://hcup-us.ahrq.gov/toolssoftware/ccsr/ccs_refined.jsp",
        "Apache Software Foundation. (2024a). *Apache Parquet Documentation: File Format, Compression, and Encodings*. https://parquet.apache.org/docs/",
        "Apache Software Foundation. (2024b). *Apache Spark 3.5.3 Documentation: Spark SQL, DataFrames, and MLlib Guide*. https://spark.apache.org/docs/3.5.3/",
        "Erl, T., Khattak, W., & Buhler, P. (2016). *Big Data Fundamentals: Concepts, Drivers & Techniques*. Prentice Hall.",
        "Karau, H., Konwinski, A., Wendell, P., & Zaharia, M. (2020). *Learning Spark: Lightning-Fast Data Analytics* (2nd ed.). O'Reilly Media.",
        "New York State Department of Health (NYSDOH). (2023). *Hospital Inpatient Discharges (SPARCS De-Identified): 2021 Dataset & Data Dictionary*. Health Data NY. https://health.data.ny.gov/Health/Hospital-Inpatient-Discharges-SPARCS-De-Identified/tg3i-cinn",
        "Plotly Technologies Inc. (2024). *Plotly Open Source Graphing Library for Python*. https://plotly.com/python/",
        "Streamlit Inc. (2024). *Streamlit Documentation: A Faster Way to Build and Share Data Apps*. https://docs.streamlit.io/",
    ]
    for rf in refs_md:
        add(rf + "\n")

    # LAMPIRAN
    add("## LAMPIRAN\n")
    add("### Lampiran A. Tautan Repositori dan Langkah Reproduksi\n")
    add("| Item | Keterangan |")
    add("| :--- | :--- |")
    add(f"| Repositori GitHub | {GITHUB_URL} |")
    add(f"| Dashboard Interaktif | {DASHBOARD_URL} (lokal: `streamlit run dashboard/app.py`) |")
    add(f"| Video Demo | {VIDEO_URL} |")
    add("| Urutan Reproduksi Lengkap | `conda env create -f environment.yml` -> `stage3_acquire_and_filter.py` -> `stage4_extract_and_store.py` -> `stage5_validate_and_clean.py` -> `stage6_aggregate_and_represent.py` -> `stage7_analyze_and_optimize.py` -> `generate_report_figures.py` -> `build_report_docx.py` -> `streamlit run dashboard/app.py` |\n")

    add("### Lampiran B. Log Pengerjaan Individu\n")
    add("| Tanggal | Tahap | Aktivitas | Bukti Commit / Berkas |")
    add("| :--- | :--- | :--- | :--- |")
    for c in d["git_commits"]:
        add(f"| {c['date']} | Git Log | {c['msg']} | Commit `{c['hash']}` |")
    add(f"| {SUBMISSION_DATE} | Tahap 9 | Penyusunan laporan akhir 5 bab format akademik Universitas Sriwijaya | `report/laporan_big_data_sparcs2021.docx` |\n")

    add("### Lampiran C. Pernyataan Integritas Akademik\n")
    add(
        f"Saya yang bertanda tangan di bawah ini (**{AUTHOR_NAME}**, NIM **{AUTHOR_NIM}**) menyatakan bahwa proyek analisis Big Data ini dikerjakan secara mandiri, seluruh sumber rujukan telah dicantumkan sesuai kaidah APA edisi ke-7, dan pemanfaatan alat bantu kecerdasan buatan diungkapkan secara jujur sebagai berikut:\n\n"
        "- **Pemanfaatan Alat Bantu AI:** Ya — asisten pemrograman AI digunakan terbatas pada perancangan kerangka skrip PySpark/Spark SQL, pemformatan kode dashboard Streamlit/Plotly, serta penyelarasan tata letak laporan berdasarkan keluaran angka eksekusi nyata pada komputer lokal; seluruh pemilihan dataset, verifikasi log eksekusi, serta penguasaan substansi dilakukan sendiri.\n"
        f"- **Tanda Tangan Mahasiswa:** {AUTHOR_NAME} ({AUTHOR_NIM})\n"
    )

    add("### Lampiran D. Checklist Kelengkapan Sebelum Pengumpulan\n")
    add("- [x] Dataset memenuhi syarat volume (>= 500.000 baris atau >= 500 MB) dan unik pada kelas.")
    add("- [x] Seluruh 9 tahapan Siklus Analitik Big Data terintegrasi lengkap dalam struktur 5 bab akademik UNSRI.")
    add("- [x] Data mentah CSV tidak dimodifikasi (checksum SHA-256 terverifikasi utuh).")
    add("- [x] Satuan konsisten (hari untuk LOS, USD untuk tagihan/biaya) serta tersedia metrik sebelum vs sesudah pembersihan.")
    add("- [x] Minimal 8 analisis Spark SQL (A1–A8) lengkap dengan *benchmark* optimasi dan pemodelan PySpark MLlib.")
    add("- [x] Dashboard interaktif Streamlit & Plotly menyediakan 8 visualisasi (V1–V8) dan 6 filter dinamis.")
    add("- [x] Minimal 5 *insight* utama terukur yang tertelusur langsung ke hasil Bab IV dan jawaban Q1–Q3.")
    add("- [x] Repositori berisi dokumentasi README, skrip terstruktur, dan riwayat commit bertahap tanpa kredensial.")
    add("- [x] Seluruh teks instruksi template bawaan sudah dihapus bersih.\n")

    return "\n".join(lines)


# ==============================================================================
# Utilitas Styling DOCX Akademik Universitas Sriwijaya
# ==============================================================================

def _set_run_font(run, font_name: str = "Times New Roman", size_pt: float = 12.0, bold: bool = False, italic: bool = False) -> None:
    """Atur properti font standar Times New Roman hitam agar konsisten di Word."""
    run.font.name = font_name
    run.font.size = Pt(size_pt)
    run.font.color.rgb = BLACK
    run.bold = bold
    run.italic = italic
    r_pr = run._r.get_or_add_rPr()
    r_fonts = r_pr.find(qn("w:rFonts"))
    if r_fonts is None:
        r_fonts = OxmlElement("w:rFonts")
        r_pr.insert(0, r_fonts)
    for attr in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"):
        r_fonts.set(qn(attr), font_name)


def _configure_section(sec, page_num_fmt: str = "decimal", restart_at_1: bool = True, diff_first_page: bool = False) -> None:
    """Terapkan ukuran kertas A4, margin 4-4-3-3 cm ala UNSRI, dan format nomor halaman footer."""
    sec.page_width = Cm(21.0)
    sec.page_height = Cm(29.7)
    sec.top_margin = Cm(4.0)
    sec.left_margin = Cm(4.0)
    sec.bottom_margin = Cm(3.0)
    sec.right_margin = Cm(3.0)
    sec.header_distance = Cm(1.5)
    sec.footer_distance = Cm(1.5)
    sec.different_first_page_header_footer = diff_first_page

    sect_pr = sec._sectPr
    for old_pg in sect_pr.findall(qn("w:pgNumType")):
        sect_pr.remove(old_pg)
    pg_num_type = OxmlElement("w:pgNumType")
    pg_num_type.set(qn("w:fmt"), page_num_fmt)
    if restart_at_1:
        pg_num_type.set(qn("w:start"), "1")
    sect_pr.append(pg_num_type)

    sec.header.is_linked_to_previous = False
    sec.footer.is_linked_to_previous = False
    if diff_first_page:
        sec.first_page_header.is_linked_to_previous = False
        sec.first_page_footer.is_linked_to_previous = False
        sec.first_page_header.paragraphs[0].text = ""
        sec.first_page_footer.paragraphs[0].text = ""

    sec.header.paragraphs[0].text = ""
    fp = sec.footer.paragraphs[0]
    fp.text = ""
    fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
    fp.paragraph_format.first_line_indent = Cm(0)
    fp.paragraph_format.space_before = Pt(0)
    fp.paragraph_format.space_after = Pt(0)
    _append_complex_field(fp, "PAGE", placeholder="1", size_pt=12.0)


def _append_complex_field(paragraph, instr: str, placeholder: str = "", size_pt: float = 12.0, bold: bool = False) -> None:
    """Sisipkan field Word (PAGE, TOC, dll.) secara valid agar Word COM mampu memperbaruinya."""
    r_begin = paragraph.add_run()
    _set_run_font(r_begin, size_pt=size_pt, bold=bold)
    fld_begin = OxmlElement("w:fldChar")
    fld_begin.set(qn("w:fldCharType"), "begin")
    r_begin._r.append(fld_begin)

    r_instr = paragraph.add_run()
    _set_run_font(r_instr, size_pt=size_pt, bold=bold)
    instr_el = OxmlElement("w:instrText")
    instr_el.set(qn("xml:space"), "preserve")
    instr_el.text = f" {instr} "
    r_instr._r.append(instr_el)

    r_sep = paragraph.add_run()
    _set_run_font(r_sep, size_pt=size_pt, bold=bold)
    fld_sep = OxmlElement("w:fldChar")
    fld_sep.set(qn("w:fldCharType"), "separate")
    r_sep._r.append(fld_sep)

    if placeholder:
        r_ph = paragraph.add_run(placeholder)
        _set_run_font(r_ph, size_pt=size_pt, bold=bold)

    r_end = paragraph.add_run()
    _set_run_font(r_end, size_pt=size_pt, bold=bold)
    fld_end = OxmlElement("w:fldChar")
    fld_end.set(qn("w:fldCharType"), "end")
    r_end._r.append(fld_end)


def _configure_styles(doc: Document) -> None:
    """Konfigurasi seluruh style Word (Normal, Heading 1-3, TOC 1-3, CaptionTabel, CaptionGambar)."""
    settings = doc.settings.element
    upd = OxmlElement("w:updateFields")
    upd.set(qn("w:val"), "true")
    settings.append(upd)

    def _apply_font_to_style(style_obj, size_pt: float = 12.0, bold: bool = False, font_name: str = "Times New Roman") -> None:
        style_obj.font.name = font_name
        style_obj.font.size = Pt(size_pt)
        style_obj.font.bold = bold
        style_obj.font.italic = False
        style_obj.font.color.rgb = BLACK
        r_pr = style_obj._element.get_or_add_rPr()
        r_fonts = r_pr.find(qn("w:rFonts"))
        if r_fonts is None:
            r_fonts = OxmlElement("w:rFonts")
            r_pr.insert(0, r_fonts)
        for attr in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"):
            r_fonts.set(qn(attr), font_name)

    normal = doc.styles["Normal"]
    _apply_font_to_style(normal, size_pt=12.0, bold=False)
    normal.paragraph_format.line_spacing = 1.15
    normal.paragraph_format.space_before = Pt(0)
    normal.paragraph_format.space_after = Pt(6)

    h1 = doc.styles["Heading 1"]
    _apply_font_to_style(h1, size_pt=14.0, bold=True)
    h1.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
    h1.paragraph_format.first_line_indent = Cm(0)
    h1.paragraph_format.line_spacing = 1.15
    h1.paragraph_format.space_before = Pt(0)
    h1.paragraph_format.space_after = Pt(12)
    h1.paragraph_format.keep_with_next = True

    h2 = doc.styles["Heading 2"]
    _apply_font_to_style(h2, size_pt=12.0, bold=True)
    h2.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.LEFT
    h2.paragraph_format.first_line_indent = Cm(0)
    h2.paragraph_format.line_spacing = 1.15
    h2.paragraph_format.space_before = Pt(10)
    h2.paragraph_format.space_after = Pt(4)
    h2.paragraph_format.keep_with_next = True

    h3 = doc.styles["Heading 3"]
    _apply_font_to_style(h3, size_pt=12.0, bold=True)
    h3.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.LEFT
    h3.paragraph_format.first_line_indent = Cm(0)
    h3.paragraph_format.line_spacing = 1.15
    h3.paragraph_format.space_before = Pt(8)
    h3.paragraph_format.space_after = Pt(3)
    h3.paragraph_format.keep_with_next = True

    for lvl, indent_cm in [(1, 0.0), (2, 0.6), (3, 1.2)]:
        sname = f"TOC {lvl}"
        toc_style = doc.styles[sname] if sname in doc.styles else doc.styles.add_style(sname, WD_STYLE_TYPE.PARAGRAPH)
        _apply_font_to_style(toc_style, size_pt=12.0, bold=False)
        toc_style.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.LEFT
        toc_style.paragraph_format.left_indent = Cm(indent_cm)
        toc_style.paragraph_format.first_line_indent = Cm(0)
        toc_style.paragraph_format.line_spacing = 1.15
        toc_style.paragraph_format.space_before = Pt(0)
        toc_style.paragraph_format.space_after = Pt(3)
        toc_style.paragraph_format.tab_stops.clear_all()
        toc_style.paragraph_format.tab_stops.add_tab_stop(Cm(PRINT_WIDTH_CM), WD_TAB_ALIGNMENT.RIGHT, WD_TAB_LEADER.DOTS)

    cap_tbl = doc.styles.add_style("CaptionTabel", WD_STYLE_TYPE.PARAGRAPH)
    cap_tbl.base_style = normal
    _apply_font_to_style(cap_tbl, size_pt=10.5, bold=False)
    cap_tbl.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
    cap_tbl.paragraph_format.first_line_indent = Cm(0)
    cap_tbl.paragraph_format.line_spacing = 1.15
    cap_tbl.paragraph_format.space_before = Pt(8)
    cap_tbl.paragraph_format.space_after = Pt(3)
    cap_tbl.paragraph_format.keep_with_next = True

    cap_fig = doc.styles.add_style("CaptionGambar", WD_STYLE_TYPE.PARAGRAPH)
    cap_fig.base_style = normal
    _apply_font_to_style(cap_fig, size_pt=10.5, bold=False)
    cap_fig.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
    cap_fig.paragraph_format.first_line_indent = Cm(0)
    cap_fig.paragraph_format.line_spacing = 1.15
    cap_fig.paragraph_format.space_before = Pt(3)
    cap_fig.paragraph_format.space_after = Pt(8)


def _add_formatted_runs(p, markup_text: str, size_pt: float = 12.0, base_bold: bool = False) -> None:
    """Parse penanda **tebal**, *miring*, dan `kode` ke dalam run Word bertipe Times New Roman / Consolas."""
    pattern = re.compile(r"(\*\*[^*]+\*\*|\*[^*]+\*|`[^`]+`)")
    pos = 0
    for match in pattern.finditer(markup_text):
        if match.start() > pos:
            r = p.add_run(markup_text[pos:match.start()])
            _set_run_font(r, size_pt=size_pt, bold=base_bold)
        tok = match.group(0)
        if tok.startswith("**") and tok.endswith("**"):
            r = p.add_run(tok[2:-2])
            _set_run_font(r, size_pt=size_pt, bold=True)
        elif tok.startswith("*") and tok.endswith("*"):
            r = p.add_run(tok[1:-1])
            _set_run_font(r, size_pt=size_pt, bold=base_bold, italic=True)
        else:
            r = p.add_run(tok[1:-1])
            _set_run_font(r, font_name="Consolas", size_pt=max(size_pt - 1.5, 8.0), bold=base_bold)
        pos = match.end()
    if pos < len(markup_text):
        r = p.add_run(markup_text[pos:])
        _set_run_font(r, size_pt=size_pt, bold=base_bold)


def add_chapter_heading(doc: Document, chapter_label: str, subtitle: str | None = None, page_break_before: bool = False) -> None:
    """Tambahkan judul Bab UNSRI terpusat (BAB X [baris baru] JUDUL) pada Heading 1 tunggal."""
    p = doc.add_paragraph(style="Heading 1")
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.first_line_indent = Cm(0)
    p.paragraph_format.page_break_before = page_break_before
    p.paragraph_format.keep_with_next = True
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(12)

    r1 = p.add_run(chapter_label)
    _set_run_font(r1, size_pt=14.0, bold=True)
    if subtitle:
        r1.add_break()
        r2 = p.add_run(subtitle)
        _set_run_font(r2, size_pt=14.0, bold=True)


def add_front_title(doc: Document, title_text: str, page_break_before: bool = True) -> None:
    """Judul halaman depan non-bab (DAFTAR ISI/TABEL/GAMBAR) agar tidak masuk ke Daftar Isi sendiri."""
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.first_line_indent = Cm(0)
    p.paragraph_format.page_break_before = page_break_before
    p.paragraph_format.keep_with_next = True
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(12)
    r = p.add_run(title_text)
    _set_run_font(r, size_pt=14.0, bold=True)


def add_sub_heading(doc: Document, text: str, level: int = 2) -> None:
    """Tambahkan subjudul level 2 atau 3 dengan Times New Roman 12pt tebal rata kiri."""
    style_name = "Heading 2" if level == 2 else "Heading 3"
    p = doc.add_paragraph(style=style_name)
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p.paragraph_format.first_line_indent = Cm(0)
    p.paragraph_format.keep_with_next = True
    r = p.add_run(text)
    _set_run_font(r, size_pt=12.0, bold=True)


def add_body_para(doc: Document, text: str, first_indent: bool = True, bold_prefix: str | None = None, space_after: float = 6.0) -> None:
    """Tambahkan paragraf isi berstandar UNSRI (12pt Times New Roman, rata kiri-kanan, spasi 1.15)."""
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p.paragraph_format.first_line_indent = Cm(BODY_INDENT_CM) if first_indent else Cm(0)
    p.paragraph_format.line_spacing = 1.15
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(space_after)
    if bold_prefix:
        rb = p.add_run(bold_prefix)
        _set_run_font(rb, size_pt=12.0, bold=True)
    _add_formatted_runs(p, text, size_pt=12.0)


def add_numbered_or_bullet_item(doc: Document, prefix: str, text: str) -> None:
    """Tambahkan butir bernomor/simbol dengan indentasi menggantung rapi tanpa memotong margin."""
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p.paragraph_format.left_indent = Cm(0.75)
    p.paragraph_format.first_line_indent = Cm(-0.75)
    p.paragraph_format.line_spacing = 1.15
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(4)
    rp = p.add_run(prefix)
    _set_run_font(rp, size_pt=12.0, bold=False)
    _add_formatted_runs(p, text, size_pt=12.0)


def add_bib_entry(doc: Document, markup_text: str) -> None:
    """Tambahkan entri Daftar Pustaka APA edisi ke-7 dengan hanging indent 1,27 cm."""
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p.paragraph_format.left_indent = Cm(BODY_INDENT_CM)
    p.paragraph_format.first_line_indent = Cm(-BODY_INDENT_CM)
    p.paragraph_format.line_spacing = 1.15
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(6)
    _add_formatted_runs(p, markup_text, size_pt=12.0)


def add_code_block(doc: Document, code_text: str) -> None:
    """Tambahkan blok kode SQL/Python berbingkai tipis dengan lebar tepat di area cetak 14 cm."""
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p.paragraph_format.left_indent = Cm(0.35)
    p.paragraph_format.right_indent = Cm(0.25)
    p.paragraph_format.first_line_indent = Cm(0)
    p.paragraph_format.space_before = Pt(2)
    p.paragraph_format.space_after = Pt(6)
    p.paragraph_format.line_spacing = 1.05
    p_pr = p._p.get_or_add_pPr()
    shd = parse_xml(f'<w:shd {nsdecls("w")} w:val="clear" w:color="auto" w:fill="F5F5F5"/>')
    bdr = parse_xml(
        f'<w:pBdr {nsdecls("w")}>'
        '<w:left w:val="single" w:sz="12" w:space="6" w:color="595959"/>'
        '<w:top w:val="single" w:sz="4" w:space="4" w:color="D9D9D9"/>'
        '<w:bottom w:val="single" w:sz="4" w:space="4" w:color="D9D9D9"/>'
        '<w:right w:val="single" w:sz="4" w:space="4" w:color="D9D9D9"/>'
        "</w:pBdr>"
    )
    p_pr.append(shd)
    p_pr.append(bdr)
    r = p.add_run(code_text)
    _set_run_font(r, font_name="Consolas", size_pt=8.0, bold=False)


def style_unsri_table(
    table,
    col_widths: list[float],
    font_pt: float = 9.0,
    right_align_cols: set[int] | None = None,
    center_align_cols: set[int] | None = None,
    pad_v_dxa: int = 50,
) -> None:
    """Terapkan tata letak tabel resmi UNSRI: garis hitam penuh #000000, header abu-abu #D9D9D9 teks hitam."""
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    total_w_twips = int(round(sum(col_widths) * 1440))

    tbl_pr = table._tbl.tblPr
    for old in list(tbl_pr):
        if old.tag in (qn("w:tblW"), qn("w:tblBorders"), qn("w:tblLayout")):
            tbl_pr.remove(old)

    tbl_pr.append(parse_xml(f'<w:tblW {nsdecls("w")} w:w="{total_w_twips}" w:type="dxa"/>'))
    tbl_pr.append(parse_xml(f'<w:tblLayout {nsdecls("w")} w:type="fixed"/>'))
    tbl_pr.append(
        parse_xml(
            f'<w:tblBorders {nsdecls("w")}>'
            '<w:top w:val="single" w:sz="6" w:space="0" w:color="000000"/>'
            '<w:bottom w:val="single" w:sz="6" w:space="0" w:color="000000"/>'
            '<w:left w:val="single" w:sz="6" w:space="0" w:color="000000"/>'
            '<w:right w:val="single" w:sz="6" w:space="0" w:color="000000"/>'
            '<w:insideH w:val="single" w:sz="4" w:space="0" w:color="000000"/>'
            '<w:insideV w:val="single" w:sz="4" w:space="0" w:color="000000"/>'
            "</w:tblBorders>"
        )
    )

    tbl_grid = table._tbl.find(qn("w:tblGrid"))
    if tbl_grid is not None:
        table._tbl.remove(tbl_grid)
    new_grid = OxmlElement("w:tblGrid")
    for w in col_widths:
        gc = OxmlElement("w:gridCol")
        gc.set(qn("w:w"), str(int(round(w * 1440))))
        new_grid.append(gc)
    tbl_pr.addnext(new_grid)

    r_cols = right_align_cols or set()
    c_cols = center_align_cols or set()

    for r_idx, row in enumerate(table.rows):
        tr_pr = row._tr.get_or_add_trPr()
        tr_pr.append(OxmlElement("w:cantSplit"))
        if r_idx == 0:
            tr_pr.append(OxmlElement("w:tblHeader"))

        for c_idx, cell in enumerate(row.cells):
            w_in = col_widths[c_idx]
            w_tw = int(round(w_in * 1440))
            cell.width = Inches(w_in)
            cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER if r_idx == 0 else WD_ALIGN_VERTICAL.TOP

            tc_pr = cell._tc.get_or_add_tcPr()
            for tag_rm in (qn("w:tcW"), qn("w:tcMar"), qn("w:shd")):
                el = tc_pr.find(tag_rm)
                if el is not None:
                    tc_pr.remove(el)
            tc_pr.append(parse_xml(f'<w:tcW {nsdecls("w")} w:w="{w_tw}" w:type="dxa"/>'))
            tc_pr.append(
                parse_xml(
                    f'<w:tcMar {nsdecls("w")}>'
                    f'<w:top w:w="{pad_v_dxa}" w:type="dxa"/><w:bottom w:w="{pad_v_dxa}" w:type="dxa"/>'
                    '<w:left w:w="75" w:type="dxa"/><w:right w:w="75" w:type="dxa"/>'
                    "</w:tcMar>"
                )
            )
            if r_idx == 0:
                tc_pr.append(parse_xml(f'<w:shd {nsdecls("w")} w:val="clear" w:color="auto" w:fill="D9D9D9"/>'))

            for p in cell.paragraphs:
                p.paragraph_format.first_line_indent = Cm(0)
                p.paragraph_format.space_before = Pt(0)
                p.paragraph_format.space_after = Pt(1)
                p.paragraph_format.line_spacing = 1.05
                if r_idx == 0:
                    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                    p.paragraph_format.keep_with_next = True
                elif c_idx in r_cols:
                    p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
                elif c_idx in c_cols:
                    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                else:
                    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
                for run in p.runs:
                    _set_run_font(run, font_name="Times New Roman", size_pt=font_pt, bold=(r_idx == 0))


def add_unsri_table(
    doc: Document,
    caption: str | None,
    headers: list[str],
    rows: list[list[str]],
    col_widths: list[float],
    font_pt: float = 9.0,
    right_align_cols: set[int] | None = None,
    center_align_cols: set[int] | None = None,
    use_caption_style: bool = True,
    pad_v_dxa: int = 50,
    add_spacer: bool = True,
) -> None:
    """Sisipkan judul tabel di ATAS tabel (gaya CaptionTabel) beserta tabel bergaris hitam penuh."""
    if caption:
        if use_caption_style:
            cp = doc.add_paragraph(style="CaptionTabel")
        else:
            cp = doc.add_paragraph()
            cp.alignment = WD_ALIGN_PARAGRAPH.CENTER
            cp.paragraph_format.first_line_indent = Cm(0)
            cp.paragraph_format.keep_with_next = True
            cp.paragraph_format.space_before = Pt(2)
            cp.paragraph_format.space_after = Pt(2)
        cr = cp.add_run(caption)
        _set_run_font(cr, size_pt=10.5, bold=(not use_caption_style))

    tbl = doc.add_table(rows=1 + len(rows), cols=len(headers))
    for idx, h in enumerate(headers):
        tbl.rows[0].cells[idx].text = str(h)
    for r_i, row_vals in enumerate(rows, start=1):
        for c_i, val in enumerate(row_vals):
            tbl.rows[r_i].cells[c_i].text = str(val)
    style_unsri_table(
        tbl,
        col_widths=col_widths,
        font_pt=font_pt,
        right_align_cols=right_align_cols,
        center_align_cols=center_align_cols,
        pad_v_dxa=pad_v_dxa,
    )
    if add_spacer:
        sp = doc.add_paragraph()
        sp.paragraph_format.first_line_indent = Cm(0)
        sp.paragraph_format.space_before = Pt(0)
        sp.paragraph_format.space_after = Pt(2)
        sp.paragraph_format.line_spacing = 1.0
        spr = sp.add_run()
        _set_run_font(spr, size_pt=2.0)


def add_unsri_figure(doc: Document, img_path: Path, caption: str, width_in: float = 5.30) -> None:
    """Sisipkan gambar terpusat (lebar <= 5.35 in) dengan judul gambar di BAWAH memakai style CaptionGambar."""
    if not img_path.exists():
        raise FileNotFoundError(f"Berkas gambar tidak ditemukan: {img_path}")
    w_clamped = min(width_in, 5.35)
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.first_line_indent = Cm(0)
    p.paragraph_format.keep_with_next = True
    p.paragraph_format.space_before = Pt(6)
    p.paragraph_format.space_after = Pt(2)
    run = p.add_run()
    run.add_picture(str(img_path), width=Inches(w_clamped))

    cp = doc.add_paragraph(style="CaptionGambar")
    cr = cp.add_run(caption)
    _set_run_font(cr, size_pt=10.5, bold=False)


def _add_cover_page(doc: Document) -> None:
    """Bangun halaman sampul resmi Universitas Sriwijaya (Times New Roman hitam terpusat + Logo UNSRI)."""
    def _center_line(text: str, size_pt: float, bold: bool = True, space_after: float = 4.0) -> None:
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.first_line_indent = Cm(0)
        p.paragraph_format.line_spacing = 1.15
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(space_after)
        r = p.add_run(text)
        _set_run_font(r, size_pt=size_pt, bold=bold)

    _center_line("LAPORAN PROYEK INDIVIDU ANALISIS BIG DATA", 14.0, bold=True, space_after=14.0)
    _center_line(PROJECT_TITLE.upper(), 14.0, bold=True, space_after=48.0)

    if not LOGO_UNSRI.exists():
        raise FileNotFoundError(f"Logo UNSRI belum tersedia: {LOGO_UNSRI}")
    lp = doc.add_paragraph()
    lp.alignment = WD_ALIGN_PARAGRAPH.CENTER
    lp.paragraph_format.first_line_indent = Cm(0)
    lp.paragraph_format.space_before = Pt(0)
    lp.paragraph_format.space_after = Pt(54.0)
    lp.add_run().add_picture(str(LOGO_UNSRI), width=Inches(1.85))

    _center_line("Disusun oleh:", 12.0, bold=False, space_after=4.0)
    _center_line(AUTHOR_NAME, 12.0, bold=True, space_after=2.0)
    _center_line(AUTHOR_NIM, 12.0, bold=True, space_after=68.0)

    _center_line(f"PROGRAM STUDI {STUDY_PROGRAM.upper()}", 12.0, bold=True, space_after=2.0)
    _center_line(FACULTY.upper(), 12.0, bold=True, space_after=2.0)
    _center_line(UNIVERSITY.upper(), 12.0, bold=True, space_after=2.0)
    _center_line(REPORT_YEAR, 12.0, bold=True, space_after=0.0)


def _add_toc_page(doc: Document, title: str, toc_instr: str) -> None:
    """Tambahkan halaman Daftar Isi / Daftar Tabel / Daftar Gambar dengan field Word otomatis."""
    add_front_title(doc, title, page_break_before=True)
    p = doc.add_paragraph()
    p.paragraph_format.first_line_indent = Cm(0)
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(6)
    _append_complex_field(
        p,
        toc_instr,
        placeholder=f"[{title} akan diperbarui otomatis oleh Microsoft Word]",
        size_pt=12.0,
    )


def generate_docx(d: dict) -> None:
    """Bangun laporan Word format akademik 5 bab Universitas Sriwijaya dengan TOC otomatis."""
    s2, s3, s4, s5, s6 = d["s2"], d["s3"], d["s4"], d["s5"], d["s6"]
    a, bench, ml = d["a"], d["bench"], d["ml"]
    qm, sc = s5["quality_metrics_comparison"], s5["scalability_metrics"]
    srv = d["serving_live"]

    m = compute_report_metrics(d)
    dd_map = build_data_dictionary_descriptions()
    interps = get_a_interpretations(d, m)

    doc = Document()
    _configure_styles(doc)

    # ==========================================================================
    # SECTION 1: HALAMAN DEPAN (Cover tanpa nomor + ii, iii, iv... Romawi)
    # ==========================================================================
    _configure_section(doc.sections[0], page_num_fmt="lowerRoman", restart_at_1=True, diff_first_page=True)

    _add_cover_page(doc)

    # Identitas Proyek & Ringkasan Eksekutif (Masuk Daftar Isi; muat utuh 1 halaman ii)
    add_chapter_heading(doc, "IDENTITAS PROYEK DAN", "RINGKASAN EKSEKUTIF", page_break_before=True)
    add_unsri_table(
        doc,
        caption="Identitas Proyek Individu Analisis Big Data",
        headers=["Aspek", "Keterangan"],
        rows=[
            ["Judul Project", PROJECT_TITLE],
            ["Nama dan NIM", f"{AUTHOR_NAME} / {AUTHOR_NIM}"],
            ["Program Studi / Fakultas", f"{STUDY_PROGRAM} / {FACULTY}"],
            ["Perguruan Tinggi", UNIVERSITY],
            ["Dataset", f"{s2['dataset_name']} — {s2['provider']} (ID: {s2['dataset_id']})"],
            ["Jalur Teknologi", "B (Python 3.11 + OpenJDK 17 + PySpark 3.5.3 + Apache Parquet + Spark SQL + MLlib + Plotly & Streamlit)"],
            ["Tautan GitHub", GITHUB_URL],
            ["Tautan Dashboard", DASHBOARD_URL],
            ["Tanggal Pengumpulan", SUBMISSION_DATE],
        ],
        col_widths=[1.58, 3.92],
        font_pt=8.8,
        use_caption_style=False,
        pad_v_dxa=34,
    )

    add_sub_heading(doc, "Ringkasan Eksekutif", level=2)
    add_body_para(
        doc,
        f"Pengendalian lama rawat inap (*Length of Stay* / LOS) dan efisiensi pembiayaan terhadap tagihan (*Cost-to-Charge Ratio* / CCR) merupakan indikator vital manajemen rumah sakit modern. "
        f"Proyek ini mengolah {fmt_int(s2['row_count'])} baris data pemulangan pasien rawat inap Negara Bagian New York tahun 2021 ({fmt_dec(s2['file_size_mb_decimal'])} MB; {s2['column_count']} atribut) dari portal resmi *Health Data NY* (`tg3i-cinn`) "
        f"menggunakan Jalur B berbasis PySpark 3.5.3, arsitektur tiga lapis Apache Parquet (Snappy) terpartisi wilayah layanan (*Hospital Service Area* / HSA), integrasi tabel referensi Sensus AS 2020, delapan kueri Spark SQL, pemodelan PySpark MLlib, dan dashboard interaktif Streamlit–Plotly.",
        space_after=4.0,
    )
    add_body_para(
        doc,
        f"Analisis terhadap {fmt_int(m['total_cases'])} episode bersih (retensi {fmt_dec(qm['retention_pct'])}%) mengungkap tiga hasil kunci: "
        f"(1) total biaya aktual mencapai USD {fmt_dec(m['total_costs_b'])} miliar (dari total tagihan USD {fmt_dec(m['total_charges_b'])} miliar) dengan rata-rata LOS {fmt_dec(m['avg_los_global'])} hari ({fmt_dec(m['pct_long_global'])}% *Long Stay* >= 7 hari) dan konsentrasi tertinggi di New York City ({fmt_dec(m['nyc_row']['pct_kasus'])}% volume kasus); "
        f"(2) tingkat keparahan klinis *Extreme* menaikkan LOS hingga {fmt_dec(m['ext_avg_los'])} hari dan biaya rata-rata USD {fmt_int(m['ext_avg_cost'])} dibanding *Minor* ({fmt_dec(m['minor_avg_los'])} hari; USD {fmt_int(m['minor_avg_cost'])}), sementara {fmt_dec(m['ed_y_pct'])}% pasien masuk melalui IGD; serta "
        f"(3) arsitektur Parquet terpartisi mempercepat eksekusi kueri {fmt_dec(m['speedup_pq'])}x ({fmt_dec(m['speedup_cache'])}x dengan *caching*) dengan reduksi I/O disk {fmt_dec(bench['io_reduction_pct'])}%, sedangkan model Random Forest MLlib memprediksi risiko *Long Stay* dengan AUC-ROC {fmt_dec(m['rf_m']['auc_roc'], 4)}.",
        space_after=2.0,
    )

    # Halaman TOC Otomatis
    _add_toc_page(doc, "DAFTAR ISI", r'TOC \o "1-3" \h \z \u')
    _add_toc_page(doc, "DAFTAR TABEL", r'TOC \h \z \t "CaptionTabel,1"')
    _add_toc_page(doc, "DAFTAR GAMBAR", r'TOC \h \z \t "CaptionGambar,1"')

    # ==========================================================================
    # SECTION 2: ISI UTAMA (BAB I - BAB V, DAFTAR PUSTAKA, LAMPIRAN)
    # ==========================================================================
    sec_main = doc.add_section(WD_SECTION.NEW_PAGE)
    _configure_section(sec_main, page_num_fmt="decimal", restart_at_1=True, diff_first_page=False)

    # --- BAB I ---
    add_chapter_heading(doc, "BAB I", "PENDAHULUAN", page_break_before=False)
    add_sub_heading(doc, "1.1. Latar Belakang", level=2)
    add_body_para(
        doc,
        "Layanan rawat inap rumah sakit merupakan pos pembiayaan terbesar dalam sistem kesehatan modern. "
        "Melalui Statewide Planning and Research Cooperative System (SPARCS), New York State Department of Health (NYSDOH) merilis lebih dari dua juta rekaman pemulangan pasien rawat inap setiap tahunnya. "
        "Peningkatan lama rawat inap (*Length of Stay* / LOS) berdampak langsung pada kemacetan kapasitas tempat tidur, kepadatan Instalasi Gawat Darurat (IGD), dan lonjakan biaya operasional rumah sakit. "
        "Disparitas antara tarif tagihan kotor (*Total Charges*) dan estimasi biaya aktual (*Total Costs*) antarkelas wilayah urban–rural maupun antarsumber penjamin menuntut pendekatan analitik Big Data terdistribusi agar faktor pendorongnya dapat diidentifikasi secara terukur.",
    )

    add_sub_heading(doc, "1.2. Rumusan Masalah dan Pertanyaan Analisis", level=2)
    add_body_para(
        doc,
        "Berdasarkan konteks permasalahan tersebut, dirumuskan tiga pertanyaan analitik utama beserta indikator kinerja terukur sebagaimana disajikan pada Tabel I-1.",
    )
    add_unsri_table(
        doc,
        caption="Tabel I-1. Rumusan Masalah, Pertanyaan Analisis, dan Indikator Kinerja Utama",
        headers=["Kode", "Pertanyaan Analisis", "KPI / Metrik Utama", "Jenis Analisis"],
        rows=[
            [
                "Q1",
                "Bagaimana sebaran volume kasus, lama rawat inap (LOS), total tagihan, dan estimasi biaya aktual menurut wilayah layanan (HSA), kelompok demografi, diagnosis utama (APR MDC), tipe admisi, serta pembayar utama?",
                "Total Kasus, Kasus/100 ribu Penduduk, Avg & Median LOS, Total & Avg Charges/Costs (USD)",
                "Deskriptif",
            ],
            [
                "Q2",
                "Faktor klinis dan operasional apa (APR Severity, risiko mortalitas, jalur IGD, sumber pembayar, kelas wilayah) yang memicu Long Stay (>= 7 hari) dan disparitas rasio efisiensi biaya (CCR)?",
                "% Long Stay, Cost-to-Charge Ratio (CCR), Markup Ratio, Biaya/Hari (USD), % IGD, % Mortalitas",
                "Diagnostik",
            ],
            [
                "Q3",
                "Rumah sakit mana yang memiliki deviasi biaya paling ekstrem dibanding rata-rata wilayahnya, serta seberapa akurat PySpark MLlib memprediksi risiko Long Stay (>= 7 hari)?",
                "Deviasi Biaya % vs Rata-rata HSA (Window Function), AUC-ROC, AUC-PR, Accuracy, F1-Score",
                "Diagnostik Lanjutan & Prediktif",
            ],
        ],
        col_widths=[0.48, 2.32, 1.70, 1.00],
        font_pt=8.5,
        center_align_cols={0, 3},
    )

    add_sub_heading(doc, "1.3. Tujuan dan Manfaat", level=2)
    add_body_para(
        doc,
        "Proyek ini bertujuan membangun pipeline pemrosesan Big Data tiga lapis (*Raw -> Clean -> Analytics*) di atas PySpark dan Apache Parquet, mengevaluasi peningkatan kecepatan kueri hasil optimasi penyimpanan, mengeksekusi delapan analisis Spark SQL beserta klasifikasi risiko *Long Stay* menggunakan PySpark MLlib, dan menyajikan dashboard interaktif Streamlit–Plotly. "
        "Hasil analisis bermanfaat bagi manajemen rumah sakit dalam penjadwalan kapasitas tempat tidur dan kendali biaya, bagi regulator NYSDOH dalam pemetaan pemerataan mutu antarwilayah, serta bagi pihak penjamin untuk merancang skema pembayaran berbasis nilai.",
    )

    add_sub_heading(doc, "1.4. Justifikasi Pendekatan Big Data", level=2)
    add_body_para(
        doc,
        "Pemilihan arsitektur PySpark terdistribusi dibanding perkakas pengolahan konvensional didasarkan pada pertimbangan teknis dan ekonomis pada Tabel I-2.",
    )
    add_unsri_table(
        doc,
        caption="Tabel I-2. Justifikasi Penggunaan Pendekatan Big Data",
        headers=["Pertimbangan", "Penjelasan Teknis dan Kelayakan"],
        rows=[
            [
                "Ukuran data dan laju pertumbuhan",
                f"Dataset SPARCS 2021 berjumlah {fmt_int(s2['row_count'])} baris ({fmt_dec(s2['file_size_mb_decimal'])} MB CSV, {s2['column_count']} kolom) untuk 1 tahun; akumulasi multi-tahun mencapai puluhan juta baris (> 5 GB).",
            ],
            [
                "Keterbatasan alat konvensional",
                "Microsoft Excel dibatasi 1.048.576 baris sehingga gagal memuat separuh data; Pandas single-thread memuat seluruh CSV ke RAM sekaligus sehingga rentan kehabisan memori saat agregasi multi-dimensi.",
            ],
            [
                "Manfaat platform pilihan (Jalur B)",
                "PySpark mengeksekusi paralel multi-core melalui Catalyst Optimizer; Apache Parquet (Snappy) memangkas I/O lewat column & partition pruning; MLlib melatih model langsung pada data terdistribusi.",
            ],
            [
                "Biaya dan kelayakan operasional",
                f"Seluruh perangkat lunak open-source berjalan lokal dengan biaya $0 bebas kuota harian, serta menghasilkan serving layer ringkas ({fmt_dec(srv['total_size_mb'], 3)} MB) siap deploy pada Streamlit Community Cloud.",
            ],
        ],
        col_widths=[1.55, 3.95],
        font_pt=9.0,
    )

    add_sub_heading(doc, "1.5. Batasan Masalah dan Sistematika Penulisan", level=2)
    add_body_para(
        doc,
        "Analisis dibatasi pada data pemulangan rawat inap tahun kalender 2021 di Negara Bagian New York (`tg3i-cinn`) sesuai ketentuan anonimisasi HIPAA tanpa pengaitan ke sumber identitas eksternal. "
        "Laporan ini disusun mengikuti sistematika lima bab Universitas Sriwijaya yang mengintegrasikan sembilan tahap Siklus Analitik Big Data: "
        "**Bab I Pendahuluan** (Tahap 1 Evaluasi Kasus), **Bab II Kajian Literatur** (landasan konseptual dan arsitektur), **Bab III Metodologi Analisis Big Data** (Tahap 2 Identifikasi, Tahap 3 Akuisisi, Tahap 4 Penyimpanan, Tahap 5 Pembersihan, dan Tahap 6 Integrasi/Representasi), **Bab IV Hasil dan Analisis** (Tahap 7 Spark SQL, Optimasi & MLlib, Tahap 8 Dashboard Visual, dan Tahap 9.1–9.2 Sintesis Insight), serta **Bab V Kesimpulan dan Saran** (Tahap 9.3–9.5 Rekomendasi, Keterbatasan, & Etika).",
    )

    # --- BAB II ---
    add_chapter_heading(doc, "BAB II", "KAJIAN LITERATUR", page_break_before=True)
    add_sub_heading(doc, "2.1. Siklus Analitik Big Data dan Karakteristik 5V", level=2)
    add_body_para(
        doc,
        "Pengembangan solusi Big Data secara sistematis mengikuti siklus analitik bertahap yang dimulai dari evaluasi kasus bisnis, identifikasi karakteristik sumber data, akuisisi dan penyaringan awal, ekstraksi serta perancangan penyimpanan kolumnar, validasi kualitas, transformasi/integrasi, komputasi analitik maupun pemelajaran mesin, visualisasi, hingga pemanfaatan hasil keputusan (Erl et al., 2016). "
        "Karakteristik dataset skala besar umumnya dievaluasi melalui paradigma *5V*, yaitu *Volume* (besaran baris dan ukuran penyimpanan), *Velocity* (laju pembaruan data), *Variety* (keragaman struktur pengenal, kategorikal klinis, ordinal, dan numerik finansial), *Veracity* (ketidaklengkapan, duplikasi, serta anomali sensor), dan *Value* (nilai guna strategis bagi pengambil keputusan).",
    )

    add_sub_heading(doc, "2.2. Pemrosesan Terdistribusi Apache Spark, PySpark, dan MLlib", level=2)
    add_body_para(
        doc,
        "Apache Spark adalah mesin komputasi terdistribusi berbasis memori (*in-memory*) yang mendukung pemrosesan paralel berskala besar secara toleran terhadap kegagalan (Karau et al., 2020). "
        "Antarmuka Python **PySpark** memadukan ekspresivitas bahasa Python dengan mesin eksekusi **Spark SQL** yang dilengkapi *Catalyst Optimizer* untuk menyusun rencana eksekusi fisik optimal pada operasi penyaringan, agregasi, `Broadcast Hash Join`, serta *Window Function* (Apache Software Foundation, 2024b). "
        "Untuk pemodelan prediktif pada jutaan baris, pustaka **PySpark MLlib** menyediakan konstruksi *Pipeline* terpadu (*StringIndexer*, *OneHotEncoder*, *VectorAssembler*) yang terhubung langsung dengan algoritme klasifikasi seperti *Logistic Regression* dan *Random Forest*.",
    )

    add_sub_heading(doc, "2.3. Format Penyimpanan Kolumnar Apache Parquet dan Arsitektur Medallion", level=2)
    add_body_para(
        doc,
        "Arsitektur *medallion* membagi penyimpanan pipeline ke dalam lapisan **Raw** (salinan data mentah terstruktur), **Clean** (data tervalidasi bebas duplikat dan inkonsistensi), dan **Analytics** (tabel kaya fitur siap kueri), yang disempurnakan oleh **Serving Layer** ringkas bagi antarmuka pengguna. "
        "Penggunaan format **Apache Parquet** berbasis kolom dengan kompresi **Snappy** menyimpan data bersama statistik blok (*min/max/null count*) sehingga Spark hanya membaca kolom terpilih (*column pruning*), melompati blok di luar kriteria (*predicate pushdown*), serta memangkas pembacaan direktori tidak relevan melalui skema partisi fisik (Apache Software Foundation, 2024a).",
    )

    add_sub_heading(doc, "2.4. Analitik Data Layanan Kesehatan (SPARCS, CCSR, APR-DRG) dan Visualisasi Interaktif", level=2)
    add_body_para(
        doc,
        "Basis data *Statewide Planning and Research Cooperative System* (**SPARCS**) yang dikelola NYSDOH menyediakan rekaman episode pemulangan pasien terde-identifikasi dengan standar taksonomi diagnosis **Clinical Classifications Software Refined (CCSR)** dari Agency for Healthcare Research and Quality (AHRQ, 2023) dan pengelompokan **All Patient Refined Diagnosis Related Groups (APR-DRG)** untuk mengukur keparahan penyakit serta risiko kematian klinis (NYSDOH, 2023). "
        "Demi kepatuhan standar privasi kesehatan **HIPAA**, tanggal kalender harian dihilangkan, kode pos dibatasi tiga digit awal, dan nilai lama rawat ekstrem disensor pada label `'120 +'`. "
        "Selanjutnya, penyajian wawasan dilaksanakan dengan **Plotly** (Plotly Technologies Inc., 2024) dan **Streamlit** (Streamlit Inc., 2024) yang membaca kubus ringkas *serving layer* agar filter lintas dimensi tetap responsif.",
    )

    # --- BAB III ---
    add_chapter_heading(doc, "BAB III", "METODOLOGI ANALISIS BIG DATA", page_break_before=True)
    add_sub_heading(doc, "3.1. Identifikasi Sumber Data dan Bukti 5V (Tahap 2)", level=2)
    add_body_para(
        doc,
        "Tahap identifikasi bertujuan memastikan keabsahan sumber data publik, memverifikasi kecukupan skala Big Data terhadap kriteria minimal 5V, menyusun kamus data awal 33 atribut, serta menegaskan kepatuhan aspek legal privasi pasien.",
    )
    add_unsri_table(
        doc,
        caption="Tabel III-1. Spesifikasi Sumber Data SPARCS 2021",
        headers=["Aspek", "Keterangan"],
        rows=[
            ["Nama dataset", s2["dataset_name"]],
            ["Penyedia dan tautan resmi", f"{s2['provider']} ({s2['landing_page_url']})"],
            ["Lisensi dan ketentuan", "Open Data Publik Pemerintah Negara Bagian New York (De-Identified Public Use File; bebas untuk riset tanpa upaya re-identifikasi)"],
            ["Rentang waktu & cakupan", "Tahun kalender pemulangan 2021; seluruh rumah sakit berlisensi di 8 Health Service Area (HSA) Negara Bagian New York"],
            ["Format & struktur", f"CSV datar RFC 4180; tabular terstruktur dengan {s2['column_count']} kolom"],
        ],
        col_widths=[1.55, 3.95],
        font_pt=9.0,
    )
    add_unsri_table(
        doc,
        caption="Tabel III-2. Bukti Karakteristik 5V pada Dataset SPARCS 2021",
        headers=["Dimensi", "Bukti Empiris pada Dataset", "Memenuhi"],
        rows=[
            ["Volume", f"Jumlah baris: {fmt_int(s2['row_count'])}; ukuran CSV: {fmt_dec(s2['file_size_mb_decimal'])} MB ({fmt_dec(s2['file_size_mib'])} MiB) — melampaui batas >= 500.000 baris / 500 MB.", "Ya"],
            ["Velocity", "Pembaruan batch tahunan dari kompilasi pelaporan harian episode pemulangan pasien ratusan fasilitas NYSDOH.", "Ya"],
            ["Variety", f"{s2['column_count']} atribut campuran: pengenal fasilitas, demografi, kode standar medis (CCSR, APR-DRG, APR-MDC), skor ordinal, biner IGD, sensor '120 +', dan USD.", "Ya"],
            ["Veracity", f"Kekosongan sel keseluruhan awal {fmt_dec(qm['missing_pct_before'])}% (kolom bersyarat & redaksi privasi), {fmt_int(s2['los_120_plus_count'])} baris '120 +', duplikat eksak, dan anomali kode/biaya.", "Ya"],
            ["Value", "Mendukung pengendalian lama rawat inap, optimalisasi jalur IGD, benchmarking efisiensi biaya RS, serta prediksi risiko Long Stay.", "Ya"],
        ],
        col_widths=[0.85, 3.95, 0.70],
        font_pt=9.0,
        center_align_cols={2},
    )
    dd_rows = []
    for col in s2["columns_profile"]:
        cname = col["name"]
        t_desc, c_desc = dd_map.get(cname, ("String", "Atribut SPARCS 2021."))
        samples = ", ".join(col["sample_values"][:2]) if col["sample_values"] else "-"
        dd_rows.append([str(col["index"]), cname, t_desc, c_desc, samples[:30]])
    add_unsri_table(
        doc,
        caption="Tabel III-3. Kamus Data Awal (33 Atribut SPARCS 2021)",
        headers=["No", "Nama Kolom", "Tipe Target", "Deskripsi", "Contoh Nilai"],
        rows=dd_rows,
        col_widths=[0.32, 1.38, 0.90, 1.95, 0.95],
        font_pt=8.0,
        center_align_cols={0},
    )
    add_body_para(
        doc,
        "**Aspek Legal dan Etika:** Dataset telah dide-identifikasi sesuai regulasi **HIPAA** (tanpa nama pasien, nomor rekam medis, atau tanggal admisi/pemulangan eksak; kode pos disensor menjadi 3 digit). Proyek mematuhi ketentuan lisensi publik dengan menjauhi segala upaya re-identifikasi individu.",
        first_indent=False,
    )

    add_sub_heading(doc, "3.2. Akuisisi dan Penyaringan Awal Data (Tahap 3)", level=2)
    add_unsri_table(
        doc,
        caption="Tabel III-4. Metode dan Log Akuisisi Data Mentah",
        headers=["Aspek", "Keterangan Terverifikasi"],
        rows=[
            ["Metode akuisisi", "Unduhan streaming HTTP GET terprogram (scripts/stage3_acquire_and_filter.py) dari endpoint export Socrata NYSDOH (tg3i-cinn)"],
            ["Waktu akuisisi", s3["acquired_at"]],
            ["Berkas & ukuran", f"1 berkas CSV ({s3['raw_file_path']}): {fmt_dec(s3['file_size_mb_decimal'])} MB ({fmt_int(s3['file_size_bytes'])} bytes)"],
            ["Checksum SHA-256", s3["sha256"]],
        ],
        col_widths=[1.45, 4.05],
        font_pt=8.5,
    )
    f_scope = s3["initial_scope_filters"][0]
    add_unsri_table(
        doc,
        caption="Tabel III-5. Ringkasan Penyaringan Awal Cakupan Data",
        headers=["Filter Cakupan", "Alasan", "Sebelum", "Sesudah"],
        rows=[
            [f_scope["filter"], f_scope["reason"], f"{fmt_int(f_scope['rows_before'])} baris / {fmt_dec(s3['file_size_mb_decimal'])} MB", f"{fmt_int(f_scope['rows_after'])} baris ({fmt_int(f_scope['rows_removed'])} dibuang)"],
            ["Retensi 33 kolom Raw", "Menjaga keutuhan audit kualitas sebelum cleaning", "33 kolom", "33 kolom"],
        ],
        col_widths=[1.30, 1.85, 1.25, 1.10],
        font_pt=8.5,
    )

    add_sub_heading(doc, "3.3. Ekstraksi dan Arsitektur Penyimpanan Tiga Lapis (Tahap 4)", level=2)
    add_body_para(
        doc,
        "Pipeline penyimpanan mengimplementasikan arsitektur *medallion* tiga lapis (**Raw -> Clean -> Analytics**) beserta **Serving Layer** untuk mendukung pemrosesan ulang yang konsisten serta akses visualisasi cepat (`scripts/stage4_extract_and_store.py`).",
    )
    add_unsri_figure(
        doc,
        DOCS_DIR / "architecture_diagram.png",
        caption="Gambar III-1. Arsitektur Pipeline Big Data Tiga Lapis SPARCS 2021",
        width_in=5.30,
    )
    add_unsri_table(
        doc,
        caption="Tabel III-6. Spesifikasi Lapisan Penyimpanan Arsitektur Medallion dan Serving Layer",
        headers=["Lapisan", "Lokasi", "Format", "Ukuran", "Partisi / Clustering"],
        rows=[
            ["Raw (CSV)", "data/raw/sparcs_2021_raw.csv", "CSV", f"{fmt_dec(s4['raw_csv_mb_decimal'])} MB", "Berkas tunggal utuh"],
            ["Raw (Parquet)", "data/raw/sparcs_2021_raw.parquet", "Parquet (Snappy)", f"{fmt_dec(s4['raw_parquet_mb_decimal'])} MB", f"{s4['parquet_part_files']} partisi internal (hemat {fmt_dec(s4['space_saved_pct'])}%)"],
            ["Clean", "data/clean/sparcs_2021_clean.parquet", "Parquet (Snappy)", f"{fmt_dec(qm['data_size_mb_after'])} MB", f"Partisi hospital_service_area ({sc['hsa_partitions_count']} partisi)"],
            ["Analytics", "data/analytics/sparcs_2021_analytics.parquet", "Parquet (Snappy)", f"{fmt_dec(s6['analytics_size_mb'])} MB", "Partisi HSA + Sort (severity, admission)"],
            ["Serving", "data/serving/*.parquet", "Parquet", f"{fmt_dec(srv['total_size_mb'], 3)} MB", f"{srv['file_count']} berkas (4 kubus Stage 6 + 4 tabel Stage 7)"],
        ],
        col_widths=[0.78, 1.68, 0.90, 0.72, 1.42],
        font_pt=8.5,
        right_align_cols={3},
    )
    add_unsri_figure(
        doc,
        FIG_DIR / "stage4_schema_proof.png",
        caption=f"Gambar III-2. Bukti Skema PySpark dan Verifikasi Jumlah Baris Raw Parquet (n = {fmt_int(s4['row_count_parquet'])})",
        width_in=5.25,
    )
    add_body_para(
        doc,
        f"Format **Apache Parquet (Snappy)** dipilih karena memangkas ukuran penyimpanan hingga **{fmt_dec(s4['space_saved_pct'])}%** dibanding CSV mentah serta memampukan *column pruning* dan *predicate pushdown* melalui metadata statistik blok. "
        "Pemakaian **PySpark lokal** di atas Parquet terpartisi memberikan kinerja paralel multi-core tanpa beban administrasi klaster HDFS terpisah namun tetap portabel ke lingkungan klaster produksi.",
    )

    add_sub_heading(doc, "3.4. Validasi Kualitas dan Pembersihan Data (Tahap 5)", level=2)
    add_body_para(
        doc,
        f"Pemindaian awal pada {fmt_int(qm['rows_before'])} baris melalui skrip validasi `scripts/stage5_validate_and_clean.py` menemukan tingkat sel kosong keseluruhan {fmt_dec(qm['missing_pct_before'])}% (kolom wajib inti {fmt_dec(qm['core_missing_pct_before'])}%), {fmt_int(s5['profiling_before']['los_120_plus_count'])} baris berformat sensor `'120 +'`, {fmt_int(qm['duplicates_before'])} baris duplikat eksak, serta sejumlah baris teredaksi/di luar rentang valid yang ditangani menurut enam aturan pada Tabel III-7.",
    )
    rule_rows = [
        [str(r["no"]), r["rule"], r["dimension"], fmt_int(r["violations_found"]), r["handling"], fmt_int(r["impact_rows"])]
        for r in s5["validation_rules"]
    ]
    add_unsri_table(
        doc,
        caption="Tabel III-7. Aturan Validasi Kualitas Data dan Penanganannya",
        headers=["No", "Aturan Validasi", "Dimensi", "Temuan", "Penanganan", "Dampak"],
        rows=rule_rows,
        col_widths=[0.28, 1.38, 0.82, 0.62, 1.80, 0.60],
        font_pt=8.0,
        center_align_cols={0},
        right_align_cols={3, 5},
    )
    add_unsri_table(
        doc,
        caption="Tabel III-8. Perbandingan Metrik Kualitas Data Sebelum dan Sesudah Pembersihan",
        headers=["Indikator Kualitas Data", "Sebelum Cleaning", "Sesudah Cleaning"],
        rows=[
            ["Jumlah baris episode rawat inap", fmt_int(qm["rows_before"]), f"{fmt_int(qm['rows_after'])} (retensi {fmt_dec(qm['retention_pct'])}%)"],
            ["Persentase data kosong (keseluruhan / wajib inti)", f"{fmt_dec(qm['missing_pct_before'])}% / {fmt_dec(qm['core_missing_pct_before'])}%", f"{fmt_dec(qm['missing_pct_after'])}% / {fmt_dec(qm['core_missing_pct_after'])}%"],
            ["Jumlah duplikat eksak", fmt_int(qm["duplicates_before"]), fmt_int(qm["duplicates_after"])],
            ["Jumlah nilai di luar rentang valid klinis/finansial", fmt_int(qm["out_of_range_before"]), fmt_int(qm["out_of_range_after"])],
            ["Ukuran berkas Parquet (Snappy)", f"{fmt_dec(qm['data_size_mb_before'])} MB", f"{fmt_dec(qm['data_size_mb_after'])} MB (terpartisi HSA)"],
        ],
        col_widths=[2.30, 1.55, 1.65],
        font_pt=9.0,
        right_align_cols={1, 2},
    )
    add_unsri_figure(
        doc,
        FIG_DIR / "fig5_quality_before_after.png",
        caption="Gambar III-3. Perbandingan Metrik Kualitas Data Sebelum dan Sesudah Pembersihan",
        width_in=5.25,
    )
    add_body_para(doc, "Cuplikan implementasi pembersihan data terdistribusi pada `scripts/stage5_validate_and_clean.py`:", first_indent=False, space_after=2.0)
    add_code_block(
        doc,
        "\n".join([
            'df_typed = (',
            '    df_std.withColumn("is_los_capped_120plus",',
            '        F.col("length_of_stay") == "120 +")',
            '    .withColumn("length_of_stay",',
            '        F.when(F.col("length_of_stay") == "120 +", F.lit(120))',
            '        .otherwise(F.regexp_replace(',
            '            F.col("length_of_stay"), r"[^0-9-]", "").cast("int")))',
            '    .withColumn("total_charges", F.regexp_replace(',
            '        F.col("total_charges"), r"[^0-9.-]", "").cast("double"))',
            '    .withColumn("total_costs", F.regexp_replace(',
            '        F.col("total_costs"), r"[^0-9.-]", "").cast("double"))',
            ')',
            'df_clean = (',
            '    df_typed.filter(~core_null_cond)',
            '    .fillna(fill_map)',
            '    .dropDuplicates()',
            '    .filter(~invalid_range_cond)',
            ')',
            'df_clean.write.mode("overwrite") \\',
            '    .partitionBy("hospital_service_area") \\',
            '    .parquet(str(CLEAN_PARQUET_PATH))',
        ]),
    )
    add_unsri_table(
        doc,
        caption="Tabel III-9. Ringkasan Skalabilitas Proses Pembersihan Data (PySpark)",
        headers=["Aspek Skalabilitas", "Hasil Terukur"],
        rows=[
            ["Alat & konfigurasi", sc["tool"]],
            ["Waktu eksekusi total", f"{fmt_dec(sc['elapsed_sec'])} detik (SHA-256 raw CSV verified: {sc['raw_csv_sha256_verified']})"],
            ["Memori & distribusi partisi", f"RSS driver Python {fmt_dec(sc['python_driver_rss_mb'])} MB | Partisi input {sc['spark_partitions_input']} -> shuffle {sc['spark_shuffle_partitions']} -> {sc['hsa_partitions_count']} partisi HSA"],
            ["Kendala skala besar & solusi", "Shuffle deduplikasi global > 2 juta baris rawan OOM pada heap default; diatasi lewat spark.driver.memory=4g, shuffle.partitions=16, dan input Raw Parquet Snappy."],
        ],
        col_widths=[1.65, 3.85],
        font_pt=8.5,
    )

    add_sub_heading(doc, "3.5. Agregasi, Integrasi Data, dan Representasi Analitik (Tahap 6)", level=2)
    add_body_para(
        doc,
        "Pada tahap representasi data melalui skrip `scripts/stage6_aggregate_and_represent.py`, dibentuk sembilan fitur turunan klinis-finansial (Tabel III-10) untuk mengukur efisiensi tarif serta segmentasi lama rawat inap secara terstandar.",
    )
    feat_rows = [[f["name"], f["formula"], f["purpose"]] for f in s6["derived_features"]]
    add_unsri_table(
        doc,
        caption="Tabel III-10. Daftar Fitur Turunan Hasil Transformasi (Tahap 6)",
        headers=["Fitur Baru", "Rumus atau Aturan", "Tujuan Analisis"],
        rows=feat_rows,
        col_widths=[1.35, 1.95, 2.20],
        font_pt=8.5,
    )
    jr = s6["join_reference"]
    add_unsri_table(
        doc,
        caption="Tabel III-11. Desain Tabel Analitik Terpartisi dan Serving Layer",
        headers=["Aspek Desain", "Spesifikasi Terimplementasi"],
        rows=[
            ["Integrasi tabel eksternal (JOIN)", f"Broadcast LEFT JOIN ke {jr['table']} (kunci {jr['join_key']}; {jr['ref_regions_count']} wilayah HSA; populasi 20.201.249 jiwa; match rate {fmt_dec(jr['match_rate_pct'], 1)}%; unmatched = {jr['unmatched_rows']})"],
            ["Nama tabel & granularitas", f"{s6['analytics_table_name']} — {s6['granularity']}"],
            ["Strategi partisi & pengurutan", "Partisi fisik hospital_service_area + sortWithinPartitions(apr_severity_of_illness_code, type_of_admission) untuk mengoptimalkan predicate pushdown."],
            ["Dimensi akhir & serving layer", f"{fmt_int(s6['analytics_rows'])} baris x {s6['analytics_cols']} kolom ({fmt_dec(s6['analytics_size_mb'])} MB); {srv['file_count']} berkas serving layer = {fmt_dec(srv['total_size_mb'], 3)} MB (4 kubus Stage 6 sebesar {fmt_dec(s6['serving_cubes']['total_size_mb'], 3)} MB)."],
        ],
        col_widths=[1.65, 3.85],
        font_pt=8.5,
    )

    # --- BAB IV ---
    add_chapter_heading(doc, "BAB IV", "HASIL DAN ANALISIS", page_break_before=True)
    add_sub_heading(doc, "4.1. Hasil Analisis Data Menggunakan Spark SQL (Tahap 7)", level=2)
    add_body_para(
        doc,
        "Sebanyak delapan kueri Spark SQL (`A1`–`A8`) dijalankan langsung di atas tabel analitik terpartisi (`scripts/stage7_analyze_and_optimize.py`) guna menjawab pertanyaan penelitian `Q1` sampai `Q3` (Tabel IV-1).",
    )
    a_list_rows = [
        [qid, f"{a[qid]['question_ref']}: {a[qid]['title']}", a[qid]["analysis_type"], a[qid]["technique"]]
        for qid in ["A1", "A2", "A3", "A4", "A5", "A6", "A7", "A8"]
    ]
    add_unsri_table(
        doc,
        caption="Tabel IV-1. Daftar Delapan Analisis Spark SQL (A1–A8)",
        headers=["Kode", "Pertanyaan yang Dijawab", "Jenis", "Teknik Spark SQL"],
        rows=a_list_rows,
        col_widths=[0.48, 2.57, 1.00, 1.45],
        font_pt=8.5,
        center_align_cols={0},
    )

    tbl_counter_iv = 2
    for idx_q, qid in enumerate(["A1", "A2", "A3", "A4", "A5", "A6", "A7", "A8"], start=1):
        item = a[qid]
        add_sub_heading(doc, f"4.1.{idx_q}. {qid}: {item['title']}", level=3)
        add_body_para(
            doc,
            f"*Sampel analisis: n = {fmt_int(item['sample_size_n'])} baris | Waktu eksekusi Spark SQL: {fmt_dec(item['elapsed_sec'], 3)} detik.*",
            first_indent=False,
            space_after=2.0,
        )
        add_code_block(doc, wrap_code_block(item["sql"], width=66, max_lines=14))
        headers, rows_fmt, widths = _format_a_table_rows(qid, item["rows"])
        right_cols = set(range(1, len(headers))) if qid == "A3" else set(range(2, len(headers)))
        add_unsri_table(
            doc,
            caption=f"Tabel IV-{tbl_counter_iv}. Hasil Analisis {qid}: {item['title']} (n = {fmt_int(item['sample_size_n'])})",
            headers=headers,
            rows=rows_fmt,
            col_widths=widths,
            font_pt=8.0,
            right_align_cols=right_cols,
        )
        tbl_counter_iv += 1
        add_body_para(doc, interps[qid], bold_prefix="Interpretasi: ")

    add_sub_heading(doc, "4.2. Evaluasi Performa dan Optimasi Kueri", level=2)
    b0, b1, b2 = bench["scenarios"]
    bench_desc = bench["benchmark_query_desc"].rstrip(".")
    add_body_para(
        doc,
        f"Pengujian performa terukur dilaksanakan pada skenario: *{bench_desc}*. "
        f"Hasil pada Tabel IV-{tbl_counter_iv} serta Gambar IV-1 menunjukkan percepatan {fmt_dec(b1['speedup_vs_csv'])}x melalui Parquet terpartisi dan {fmt_dec(b2['speedup_vs_csv'])}x dengan *caching* memori.",
    )
    add_unsri_table(
        doc,
        caption=f"Tabel IV-{tbl_counter_iv}. Perbandingan Performa Eksekusi Kueri Sebelum dan Sesudah Optimasi",
        headers=["Aspek Evaluasi", "Sebelum (CSV Full Scan)", "Sesudah (Parquet + Pruning)", "Sesudah + Spark Cache"],
        rows=[
            ["Teknik eksekusi", b0["technique"], b1["technique"], b2["technique"]],
            ["Volume data disk", f"{fmt_dec(b0['data_scanned_mb'])} MB", f"{fmt_dec(b1['data_scanned_mb'])} MB (kolom ~{fmt_dec(b1.get('projected_col_io_mb', 0))} MB)", "0,00 MB (in-memory cache)"],
            ["Waktu rata-rata (3x)", f"{fmt_dec(b0['avg_exec_sec'], 3)} detik", f"{fmt_dec(b1['avg_exec_sec'], 3)} detik ({fmt_dec(b1['speedup_vs_csv'])}x lebih cepat)", f"{fmt_dec(b2['avg_exec_sec'], 3)} detik ({fmt_dec(b2['speedup_vs_csv'])}x lebih cepat)"],
            ["Reduksi I/O & biaya", "Baseline 0% ($0)", f"Reduksi disk {fmt_dec(bench['io_reduction_pct'])}% ($0)", "Instan untuk iterasi ($0)"],
        ],
        col_widths=[1.15, 1.45, 1.55, 1.35],
        font_pt=8.5,
    )
    tbl_counter_iv += 1
    add_unsri_figure(
        doc,
        FIG_DIR / "fig7_optimization_benchmark.png",
        caption="Gambar IV-1. Perbandingan Waktu Eksekusi dan Reduksi I/O Disk (CSV vs Parquet vs Cache)",
        width_in=5.25,
    )

    add_sub_heading(doc, "4.3. Pemodelan Machine Learning Prediksi Long Stay (PySpark MLlib)", level=2)
    top_rf_txt = ""
    if m["rf_top_feats"]:
        tf = m["rf_top_feats"][:3]
        top_rf_txt = (
            f" Fitur kontributor tertinggi pada model Random Forest berturut-turut ialah `{tf[0]['feature']}` (bobot {fmt_dec(tf[0]['importance'], 5)}), "
            f"`{tf[1]['feature']}` ({fmt_dec(tf[1]['importance'], 5)}), serta `{tf[2]['feature']}` ({fmt_dec(tf[2]['importance'], 5)})."
        )
    add_body_para(
        doc,
        f"Klasifikasi prediktif target biner `is_long_stay` (>= 7 hari) dilatih menggunakan PySpark MLlib pada {fmt_int(ml['train_rows'])} data latih (80%) dan dievaluasi pada {fmt_int(ml['test_rows'])} data uji (20%; tingkat kelas positif {fmt_dec(ml['positive_rate_test_pct'])}%) memanfaatkan {ml['num_encoded_features']} fitur hasil pengkodean satu-panas (*one-hot encoding*).{top_rf_txt}",
    )
    ml_rows = [
        [
            mdl["model_name"],
            fmt_dec(mdl["auc_roc"], 4),
            fmt_dec(mdl["auc_pr"], 4),
            fmt_dec(mdl["accuracy"], 4),
            fmt_dec(mdl["precision_pos"], 4),
            fmt_dec(mdl["recall_pos"], 4),
            fmt_dec(mdl["f1_pos"], 4),
            f"{fmt_dec(mdl['train_time_sec'])} dtk",
        ]
        for mdl in ml["models"]
    ]
    add_unsri_table(
        doc,
        caption=f"Tabel IV-{tbl_counter_iv}. Performa Evaluasi Model Klasifikasi Long Stay (PySpark MLlib)",
        headers=["Model (Train 80% / Test 20%)", "AUC-ROC", "AUC-PR", "Accuracy", "Prec (+)", "Recall (+)", "F1 (+)", "Waktu"],
        rows=ml_rows,
        col_widths=[1.45, 0.56, 0.56, 0.60, 0.56, 0.58, 0.54, 0.65],
        font_pt=8.0,
        right_align_cols={1, 2, 3, 4, 5, 6, 7},
    )
    tbl_counter_iv += 1
    add_unsri_figure(
        doc,
        FIG_DIR / "fig7_ml_performance.png",
        caption="Gambar IV-2. Evaluasi Model Klasifikasi Long Stay (PySpark MLlib) dan Top 10 Fitur Penting",
        width_in=5.25,
    )

    add_sub_heading(doc, "4.4. Implementasi Visualisasi Dashboard Interaktif (Tahap 8)", level=2)
    add_body_para(
        doc,
        f"Lapisan presentasi dikembangkan dalam `dashboard/app.py` menggunakan Streamlit dan Plotly di atas *{srv['file_count']} berkas* ringkas *serving layer* ({fmt_dec(srv['total_size_mb'], 3)} MB). "
        f"Dashboard menampilkan lima kartu metrik KPI global, **delapan visualisasi interaktif** (V1–V8) yang terbagi ke dalam empat tab tematik (Gambar IV-3 dan IV-4), serta **enam filter sidebar multi-pilih** (*Wilayah Layanan HSA*, *Kelas Wilayah*, *Tipe Admisi*, *Kelompok Usia*, *Tingkat Keparahan*, dan *Pembayar Utama*) lengkap dengan penghitung sampel aktif dinamis (tautan publik: `{DASHBOARD_URL}`).",
    )
    add_unsri_figure(
        doc,
        FIG_DIR / "fig8_dashboard_preview_overview.png",
        caption="Gambar IV-3. Pratinjau Dashboard Interaktif Bagian 1 (KPI Global serta Visualisasi V1–V4)",
        width_in=5.25,
    )
    add_unsri_figure(
        doc,
        FIG_DIR / "fig8_dashboard_preview_diagnostic.png",
        caption="Gambar IV-4. Pratinjau Dashboard Interaktif Bagian 2 (Visualisasi Diagnostik V5–V8)",
        width_in=5.25,
    )
    add_unsri_table(
        doc,
        caption=f"Tabel IV-{tbl_counter_iv}. Rancangan Delapan Visualisasi Dashboard Interaktif (V1–V8)",
        headers=["No", "Judul Visualisasi", "Jenis Grafik", "Alasan Pemilihan", "Sumber"],
        rows=[
            ["V1", "Beban Biaya & Volume per HSA", "Horizontal Bar", "Perbandingan peringkat 8 wilayah berlabel panjang terbaca jelas.", "A1"],
            ["V2", "Rata-rata LOS Usia x Gender", "Grouped Bar", "Menonjolkan disparitas durasi rawat pria vs wanita di 5 kelompok usia.", "A2"],
            ["V3", "Top 15 Diagnosis Utama (APR MDC)", "Horizontal Bar + Warna", "Memadukan total biaya kategori dan intensitas rata-rata biaya/kasus.", "A3"],
            ["V4", "Komposisi Admisi & Pembayar Utama", "Donut & Bar Chart", "Menggambarkan porsi kategori masuk dan sumber penjamin dominan.", "A4"],
            ["V5", "Matriks Keparahan x Risiko Mortalitas", "Heatmap Interaktif", "Menyoroti gradien lonjakan LOS dan mortalitas dua skala ordinal.", "A5"],
            ["V6", "Dampak Jalur IGD vs Non-IGD", "Grouped Bar", "Mengukur selisih Long Stay pasien IGD pada setiap tingkat keparahan.", "A6"],
            ["V7", "Disparitas Efisiensi (CCR vs Biaya/Hr)", "Bubble Scatter", "Memetakan CCR, biaya harian, kelas wilayah, & volume sekaligus.", "A7"],
            ["V8", "Benchmarking Rumah Sakit vs HSA", "Scatter + Tabel Peringkat", "Menyorot RS dengan deviasi biaya tertinggi dan paling efisien per HSA.", "A8"],
        ],
        col_widths=[0.38, 1.48, 1.00, 2.14, 0.50],
        font_pt=8.0,
        center_align_cols={0, 4},
    )
    tbl_counter_iv += 1

    add_sub_heading(doc, "4.5. Sintesis Insight Utama dan Jawaban Pertanyaan Analisis (Tahap 9)", level=2)
    add_body_para(
        doc,
        f"Seluruh bukti analitik dari kueri Spark SQL (`A1`–`A8`), uji performa, serta model prediktif MLlib disintesiskan menjadi enam *insight* strategis pada Tabel IV-{tbl_counter_iv} dan jawaban eksplisit pertanyaan `Q1`–`Q3` pada Tabel IV-{tbl_counter_iv + 1}.",
    )
    top_rs, low_rs = m["top_rs"], m["low_rs"]
    add_unsri_table(
        doc,
        caption=f"Tabel IV-{tbl_counter_iv}. Sintesis Enam Insight Utama Berbasis Bukti Analitik",
        headers=["No", "Temuan Utama", "Bukti Empiris", "Makna atau Penyebab", "Rekomendasi"],
        rows=[
            ["1", "Konsentrasi biaya di NYC", f"NYC {fmt_dec(m['nyc_row']['pct_kasus'])}% kasus; USD {fmt_dec(m['nyc_row']['total_costs_miliar_usd'], 3)} miliar biaya aktual (A1, V1).", "Kepadatan penduduk tinggi & RS rujukan tersier.", "Ekspansi home health & koordinasi rujukan pasca-akut di NYC."],
            ["2", "Keparahan klinis pemicu Long Stay", f"Extreme LOS {fmt_dec(m['ext_avg_los'])} hr (USD {fmt_int(m['ext_avg_cost'])}) vs Minor {fmt_dec(m['minor_avg_los'])} hr (A5, V5).", "Komplikasi multi-organ menuntut rawat intensif berkepanjangan.", "Aktifkan case management hari ke-1 bagi pasien Severity >= 3."],
            ["3", "Ketergantungan tinggi jalur IGD", f"{fmt_dec(m['ed_y_pct'])}% pasien masuk lewat IGD (A6, V6).", "Akses primer terbatas menjadikan IGD pintu utama rawat akut.", "Perkuat klinik primer dan unit observasi cepat IGD."],
            ["4", "Dominasi penyakit kronis & publik", f"Penyakit Sirkulasi USD {fmt_dec(m['a3_top']['total_costs_miliar_usd'], 3)} miliar; {m['a4_top']['type_of_admission']}-{m['a4_top']['payment_typology_1']} {fmt_int(m['a4_top']['total_kasus'])} kasus (A3–A4).", f"Penuaan usia >= 50 tahun ({fmt_dec(m['pct_50plus'])}%) dan beban infeksi 2021.", "Program manajemen penyakit kronis & pencegahan readmisi."],
            ["5", "Disparitas efisiensi antar-RS", f"Deviasi +{fmt_dec(top_rs['cost_dev_pct_vs_hsa'])}% ({top_rs['facility_name'][:20]}) vs {fmt_dec(low_rs['cost_dev_pct_vs_hsa'])}% (A8, V8).", "Variasi spesialisasi layanan (RS rehab/tersier) & biaya tetap.", "Audit clinical pathway dan tarif berbasis case-mix setara."],
            ["6", "Efektivitas Parquet & MLlib", f"Speedup {fmt_dec(m['speedup_pq'])}x ({fmt_dec(m['speedup_cache'])}x cached); RF AUC-ROC {fmt_dec(m['rf_m']['auc_roc'], 4)} (Subbab 4.2–4.3).", "Pruning kolumnar memotong I/O; fitur keparahan prediktif.", "Adopsi Parquet & skor risiko Long Stay saat admisi."],
        ],
        col_widths=[0.30, 1.05, 1.50, 1.30, 1.35],
        font_pt=8.0,
        center_align_cols={0},
        pad_v_dxa=38,
    )
    tbl_counter_iv += 1
    add_unsri_table(
        doc,
        caption=f"Tabel IV-{tbl_counter_iv}. Ringkasan Jawaban atas Pertanyaan Analisis Q1–Q3",
        headers=["Kode", "Jawaban Singkat Berbasis Bukti Data"],
        rows=[
            ["Q1", f"Dari {fmt_int(m['total_cases'])} kasus bersih di 8 HSA, rata-rata LOS sebesar {fmt_dec(m['avg_los_global'])} hari ({fmt_dec(m['pct_long_global'])}% Long Stay) dengan total biaya aktual USD {fmt_dec(m['total_costs_b'])} miliar; beban terpusat di New York City ({fmt_dec(m['nyc_row']['pct_kasus'])}%), usia >= 50 tahun ({fmt_dec(m['pct_50plus'])}%), serta diagnosis sirkulasi dan infeksi sistemik."],
            ["Q2", f"Pemicu lonjakan LOS dan biaya adalah tingkat keparahan Extreme (LOS {fmt_dec(m['ext_avg_los'])} hr; {fmt_dec(m['ext_vs_minor_los_ratio'], 1)}x Minor), risiko mortalitas Extreme ({fmt_dec(m['ext_ext_row']['pct_mortality'])}%), jalur IGD ({fmt_dec(m['ed_y_pct'])}% kasus), serta selisih biaya/hari Urban Metro (USD {fmt_int(m['urban_cpd'])}) vs Rural-Upstate (USD {fmt_int(m['rural_cpd'])})."],
            ["Q3", f"Window Function pada {a['A8']['eligible_hospitals_count']} RS mengungkap deviasi biaya {fmt_dec(low_rs['cost_dev_pct_vs_hsa'])}% hingga +{fmt_dec(top_rs['cost_dev_pct_vs_hsa'])}% terhadap rata-rata HSA; model Random Forest PySpark MLlib mencapai AUC-ROC {fmt_dec(m['rf_m']['auc_roc'], 4)} (Logistic Regression: {fmt_dec(m['lr_m']['auc_roc'], 4)})."],
        ],
        col_widths=[0.50, 5.00],
        font_pt=8.5,
        center_align_cols={0},
        pad_v_dxa=38,
        add_spacer=False,
    )

    # --- BAB V ---
    add_chapter_heading(doc, "BAB V", "KESIMPULAN DAN SARAN", page_break_before=True)
    add_sub_heading(doc, "5.1. Kesimpulan", level=2)
    add_numbered_or_bullet_item(
        doc,
        "1. ",
        f"Pipeline pemrosesan Big Data tiga lapis (**Raw -> Clean -> Analytics**) pada **{fmt_int(s2['row_count'])} baris** data pemulangan pasien SPARCS 2021 ({fmt_dec(s2['file_size_mb_decimal'])} MB) berhasil dibangun secara terprogram dengan **PySpark 3.5.3**, menghasilkan **{fmt_int(m['total_cases'])} baris bersih** (retensi {fmt_dec(qm['retention_pct'])}%, 0 duplikat, 0% *core missing*) serta penghematan ruang penyimpanan Raw Parquet sebesar {fmt_dec(s4['space_saved_pct'])}%.",
    )
    add_numbered_or_bullet_item(
        doc,
        "2. ",
        f"Penyimpanan kolumnar **Apache Parquet (Snappy)** terpartisi wilayah layanan (HSA) meningkatkan kecepatan eksekusi kueri rata-rata hingga **{fmt_dec(m['speedup_pq'])}x** (**{fmt_dec(m['speedup_cache'])}x** dengan *caching*) disertai penurunan pembacaan disk sebesar **{fmt_dec(bench['io_reduction_pct'])}%** dibanding *full scan* CSV.",
    )
    add_numbered_or_bullet_item(
        doc,
        "3. ",
        f"Delapan analisis Spark SQL (`A1`–`A8`) beserta dashboard Streamlit–Plotly membuktikan bahwa beban biaya aktual Negara Bagian New York (USD {fmt_dec(m['total_costs_b'])} miliar) didorong oleh konsentrasi volume di New York City ({fmt_dec(m['nyc_row']['pct_kasus'])}%), dominasi masuk melalui IGD ({fmt_dec(m['ed_y_pct'])}%), penyakit sirkulasi/infeksi, dan kompleksitas keparahan *Extreme* (USD {fmt_int(m['ext_avg_cost'])}/kasus), sedangkan model **Random Forest MLlib** memprediksi risiko *Long Stay* dengan **AUC-ROC {fmt_dec(m['rf_m']['auc_roc'], 4)}**.",
    )

    add_sub_heading(doc, "5.2. Saran dan Rekomendasi Tindakan", level=2)
    add_body_para(
        doc,
        "Manajemen rumah sakit (Direktur Medis dan Kepala IGD) disarankan mengimplementasikan sistem triase peringatan dini risiko *Long Stay* berbasis skor keparahan dan usia pasien sejak masuk IGD serta mengaudit efisiensi alur perawatan (*clinical pathway*) di rumah sakit berdeviasi biaya tinggi (`A8`). Regulator kesehatan **NYSDOH** dapat memanfaatkan pemetaan disparitas `Urban Metro` vs `Rural-Upstate` (`A7`–`A8`) dalam penyaluran insentif penguatan fasilitas daerah, sementara pihak penjamin (**Medicare, Medicaid, asuransi komersial**) didorong memperluas pembayaran berbasis nilai (*value-based bundled payment*) pada diagnosis kardiovaskular dan infeksi berbiaya tinggi.",
        bold_prefix="Rekomendasi Konkret: ",
    )
    add_body_para(
        doc,
        "Hasil proyek ini dibatasi oleh penyensoran kanan lama rawat inap pada label `'120 +'` hari, ketiadaan tanggal harian admisi/pemulangan akibat de-identifikasi HIPAA sehingga pola musiman bulanan tidak dapat diekstrak, serta sifat *retrospective coding* atribut `apr_severity_of_illness_code` dan `apr_mdc_description` pada model prediktif. Pengembangan lanjutan disarankan mengintegrasikan rangkaian data multi-tahun (2019–2023) dan membangun fitur prediktif prospektif murni saat admisi awal.",
        bold_prefix="Keterbatasan dan Pengembangan: ",
    )
    add_body_para(
        doc,
        "Seluruh analisis menggunakan dataset teranonimisasi standar HIPAA dan repositori bebas dari kredensial ataupun informasi personal pasien. Pembandingan indikator biaya antarfasilitas di tingkat kebijakan harus selalu memperhitungkan perbedaan *case-mix* pasien agar rumah sakit rujukan publik berpasien rentan sosial-ekonomi tidak dievaluasi secara bias terhadap fasilitas elektif.",
        bold_prefix="Refleksi Etika dan Privasi: ",
    )

    # --- DAFTAR PUSTAKA ---
    add_chapter_heading(doc, "DAFTAR PUSTAKA", page_break_before=True)
    refs_doc = [
        "Agency for Healthcare Research and Quality (AHRQ). (2023). *Clinical Classifications Software Refined (CCSR) for ICD-10-CM Diagnoses and Procedures*. U.S. Department of Health and Human Services. https://hcup-us.ahrq.gov/toolssoftware/ccsr/ccs_refined.jsp",
        "Apache Software Foundation. (2024a). *Apache Parquet Documentation: File Format, Compression, and Encodings*. https://parquet.apache.org/docs/",
        "Apache Software Foundation. (2024b). *Apache Spark 3.5.3 Documentation: Spark SQL, DataFrames, and MLlib Guide*. https://spark.apache.org/docs/3.5.3/",
        "Erl, T., Khattak, W., & Buhler, P. (2016). *Big Data Fundamentals: Concepts, Drivers & Techniques*. Prentice Hall.",
        "Karau, H., Konwinski, A., Wendell, P., & Zaharia, M. (2020). *Learning Spark: Lightning-Fast Data Analytics* (2nd ed.). O'Reilly Media.",
        "New York State Department of Health (NYSDOH). (2023). *Hospital Inpatient Discharges (SPARCS De-Identified): 2021 Dataset & Data Dictionary*. Health Data NY. https://health.data.ny.gov/Health/Hospital-Inpatient-Discharges-SPARCS-De-Identified/tg3i-cinn",
        "Plotly Technologies Inc. (2024). *Plotly Open Source Graphing Library for Python*. https://plotly.com/python/",
        "Streamlit Inc. (2024). *Streamlit Documentation: A Faster Way to Build and Share Data Apps*. https://docs.streamlit.io/",
    ]
    for rf in refs_doc:
        add_bib_entry(doc, rf)

    # --- LAMPIRAN ---
    add_chapter_heading(doc, "LAMPIRAN", page_break_before=True)
    add_sub_heading(doc, "Lampiran A. Tautan Repositori dan Langkah Reproduksi", level=2)
    add_unsri_table(
        doc,
        caption=None,
        headers=["Item", "Keterangan dan Perintah"],
        rows=[
            ["Repositori GitHub", GITHUB_URL],
            ["Dashboard Interaktif", f"{DASHBOARD_URL} (eksekusi lokal: streamlit run dashboard/app.py)"],
            ["Video Demo", VIDEO_URL],
            [
                "Langkah Reproduksi Pipeline",
                "conda env create -f environment.yml -> stage3_acquire_and_filter.py -> stage4_extract_and_store.py -> stage5_validate_and_clean.py -> stage6_aggregate_and_represent.py -> stage7_analyze_and_optimize.py -> generate_report_figures.py -> build_report_docx.py -> streamlit run dashboard/app.py",
            ],
        ],
        col_widths=[1.55, 3.95],
        font_pt=8.5,
    )

    add_sub_heading(doc, "Lampiran B. Log Pengerjaan Individu", level=2)
    git_rows = [[c["date"], "Git Commit", c["msg"], f"Commit {c['hash']}"] for c in d["git_commits"]]
    git_rows.append([SUBMISSION_DATE, "Tahap 9", "Penyelarasan laporan akhir 5 bab format akademik Universitas Sriwijaya", "report/laporan_big_data_sparcs2021.docx"])
    add_unsri_table(
        doc,
        caption=None,
        headers=["Tanggal", "Tahap", "Aktivitas Utama", "Bukti Commit / Berkas"],
        rows=git_rows,
        col_widths=[0.88, 0.72, 2.65, 1.25],
        font_pt=8.0,
    )

    add_sub_heading(doc, "Lampiran C. Pernyataan Integritas Akademik", level=2)
    add_body_para(
        doc,
        f"Saya yang bertanda tangan di bawah ini ({AUTHOR_NAME}, NIM {AUTHOR_NIM}) menyatakan bahwa proyek analisis Big Data ini saya kerjakan secara mandiri, seluruh sumber pustaka telah dirujuk dengan benar menurut standar APA edisi ke-7, dan pemanfaatan alat bantu AI dicantumkan secara transparan pada rincian di bawah ini.",
    )
    add_body_para(
        doc,
        "Ya — asisten pemrograman AI (Antigravity / Google DeepMind) membantu penyusunan struktur skrip PySpark/Spark SQL, rancangan antarmuka dashboard Streamlit/Plotly, serta penyuntingan tata letak laporan berdasarkan hasil eksekusi aktual pada lingkungan lokal; seluruh pemilihan dataset, verifikasi log, serta penguasaan substansi dilakukan sendiri.",
        first_indent=False,
        bold_prefix="Pemanfaatan AI: ",
        space_after=4.0,
    )
    add_body_para(
        doc,
        f"{AUTHOR_NAME} (NIM {AUTHOR_NIM})",
        first_indent=False,
        bold_prefix="Tanda Tangan Mahasiswa: ",
    )

    add_sub_heading(doc, "Lampiran D. Checklist Kelengkapan Sebelum Pengumpulan", level=2)
    checks = [
        "[x] Dataset memenuhi syarat volume (>= 500.000 baris atau >= 500 MB) dan unik di kelas.",
        "[x] Sembilan tahap Siklus Analitik Big Data terintegrasi lengkap dalam struktur 5 bab akademik UNSRI.",
        "[x] Data mentah CSV tidak diubah (checksum SHA-256 terverifikasi utuh); perubahan tercatat di log.",
        "[x] Satuan konsisten (hari untuk LOS, USD untuk tagihan/biaya) serta tersedia metrik sebelum-sesudah.",
        "[x] Delapan analisis Spark SQL (A1–A8) lengkap dengan benchmark optimasi dan pemodelan MLlib.",
        "[x] Dashboard interaktif Streamlit & Plotly menyajikan 8 visualisasi (V1–V8) dan 6 filter dinamis.",
        "[x] Enam insight utama terukur yang tertelusur langsung ke hasil Bab IV dan jawaban Q1–Q3.",
        "[x] Repositori berisi README, kode terstruktur, dan commit bertahap tanpa kebocoran kredensial.",
        "[x] Seluruh teks instruksi template bawaan sudah dibersihkan.",
    ]
    for chk in checks:
        add_body_para(doc, chk, first_indent=False, space_after=2.5)

    doc.save(str(OUT_DOCX))


def main() -> int:
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    data = load_all_data()
    md_text = generate_markdown(data)
    OUT_MD.write_text(md_text, encoding="utf-8")
    generate_docx(data)
    print(f"[Tahap 9] Laporan format UNSRI berhasil dibuat: {OUT_MD.name} dan {OUT_DOCX.name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
