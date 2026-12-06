"""Tahap 4: Ekstraksi CSV Mentah ke Lapisan Raw Parquet & Pembuatan Diagram Arsitektur.

Membaca data/raw/sparcs_2021_raw.csv menggunakan PySpark, menormalkan nama kolom
ke snake_case agar kompatibel dengan Parquet dan Spark SQL, memverifikasi cakupan
tahun 2021, menyimpan lapisan Raw Parquet (kompresi Snappy), serta menghasilkan
diagram arsitektur penyimpanan dan bukti skema tabel menggunakan Pillow.
"""

from __future__ import annotations

import json
import math
import re
import sys
import time
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont
from pyspark.sql import functions as F

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from config.spark_config import create_spark_session

RAW_CSV_PATH = PROJECT_ROOT / "data" / "raw" / "sparcs_2021_raw.csv"
RAW_PARQUET_PATH = PROJECT_ROOT / "data" / "raw" / "sparcs_2021_raw.parquet"
STAGE4_LOG_PATH = PROJECT_ROOT / "logs" / "stage4_storage_log.json"
ARCH_DIAGRAM_PATH = PROJECT_ROOT / "docs" / "architecture_diagram.png"
SCHEMA_PROOF_PATH = PROJECT_ROOT / "docs" / "figures" / "stage4_schema_proof.png"


def load_font(name: str, size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    """Muat font TTF Windows dengan fallback default."""
    font_path = Path("C:/Windows/Fonts") / name
    if font_path.exists():
        return ImageFont.truetype(str(font_path), size=size)
    return ImageFont.load_default()


def to_snake_case(name: str) -> str:
    """Ubah nama kolom CSV menjadi snake_case yang aman untuk Parquet dan Spark SQL."""
    return re.sub(r"[^a-zA-Z0-9]+", "_", name.strip().lower()).strip("_")


def dir_size_bytes(path: Path) -> int:
    """Hitung total ukuran berkas di dalam direktori secara rekursif."""
    if path.is_file():
        return path.stat().st_size
    return sum(p.stat().st_size for p in path.rglob("*") if p.is_file())


def draw_arrow(draw: ImageDraw.ImageDraw, start: tuple[int, int], end: tuple[int, int], color: str = "#334155") -> None:
    """Gambar garis panah bersih antar kotak arsitektur."""
    draw.line([start, end], fill=color, width=5)
    angle = math.atan2(end[1] - start[1], end[0] - start[0])
    head_len = 18
    left = (
        end[0] - head_len * math.cos(angle - math.pi / 6),
        end[1] - head_len * math.sin(angle - math.pi / 6),
    )
    right = (
        end[0] - head_len * math.cos(angle + math.pi / 6),
        end[1] - head_len * math.sin(angle + math.pi / 6),
    )
    draw.polygon([end, left, right], fill=color)


def draw_architecture_diagram(out_path: Path, raw_csv_mb: float, raw_pq_mb: float, row_count: int) -> None:
    """Buat diagram alur arsitektur Big Data 3 lapis (Raw -> Clean -> Analytics/Serving)."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    width, height = 2400, 1140
    img = Image.new("RGB", (width, height), "#F8FAFC")
    draw = ImageDraw.Draw(img)

    f_title = load_font("segoeuib.ttf", 40)
    f_box_title = load_font("segoeuib.ttf", 28)
    f_box_body = load_font("segoeui.ttf", 24)

    title_text = "Arsitektur Pipeline & Penyimpanan Big Data SPARCS 2021 (Jalur B: PySpark + Parquet + Streamlit)"
    tb = draw.textbbox((0, 0), title_text, font=f_title)
    draw.text(((width - (tb[2] - tb[0])) / 2, 34), title_text, fill="#0F172A", font=f_title)

    boxes = [
        (55, 145, 435, 515, "#E2E8F0", "#475569", "1. Sumber Publik",
         ["Health Data NY", "(NYSDOH SPARCS)", "Dataset ID: tg3i-cinn", "Tahun Kal. 2021"]),
        (515, 145, 915, 515, "#DBEAFE", "#1D4ED8", "2. Akuisisi (Tahap 3)",
         ["Python Streaming", "CSV Mentah Utuh", f"{row_count:,} baris", f"{raw_csv_mb:.1f} MB + SHA-256"]),
        (995, 145, 1405, 515, "#CCFBF1", "#0F766E", "3. Lapisan Raw (Tahap 4)",
         ["PySpark Reader", "Raw Parquet (Snappy)", "33 Kolom snake_case", f"{raw_pq_mb:.1f} MB"]),
        (1485, 145, 1895, 515, "#FEF3C7", "#B45309", "4. Lapisan Clean (Tahap 5)",
         ["PySpark Validation", "& Cleansing (6 Aturan)", "Clean Parquet", "Partisi: HSA (8 Wilayah)"]),
        (1975, 145, 2345, 515, "#DCFCE7", "#15803D", "5. Lapisan Analytics",
         ["JOIN Referensi HSA", "+ 9 Fitur Turunan", "Partisi + Sort Lokal", "(Tahap 6)"]),
        (330, 680, 1110, 1055, "#EDE9FE", "#6D28D9", "6. Analisis & MLlib (Tahap 7)",
         ["Spark SQL (8 Query A1-A8) + Window Function & JOIN", "Benchmark CSV Full Scan vs Parquet Terpartisi vs Cache", "PySpark MLlib: Logistic Regression & Random Forest"]),
        (1270, 680, 2110, 1055, "#FFE4E6", "#BE123C", "7. Serving & Dashboard (Tahap 8-9)",
         ["Serving Cubes (< 8 MB Parquet siap Cloud)", "Dashboard Interaktif Streamlit + Plotly (8 Grafik + 6 Filter)", "Insight Berbasis Bukti & Rekomendasi Kebijakan"]),
    ]

    for x1, y1, x2, y2, fc, ec, b_title, b_lines in boxes:
        draw.rounded_rectangle([x1, y1, x2, y2], radius=22, fill=fc, outline=ec, width=4)
        btb = draw.textbbox((0, 0), b_title, font=f_box_title)
        draw.text((x1 + (x2 - x1 - (btb[2] - btb[0])) / 2, y1 + 26), b_title, fill=ec, font=f_box_title)
        draw.line([(x1 + 24, y1 + 76), (x2 - 24, y1 + 76)], fill=ec, width=2)
        cur_y = y1 + 106
        for ln in b_lines:
            lb = draw.textbbox((0, 0), ln, font=f_box_body)
            draw.text((x1 + (x2 - x1 - (lb[2] - lb[0])) / 2, cur_y), ln, fill="#1E293B", font=f_box_body)
            cur_y += 56

    arrows = [
        ((438, 330), (512, 330)),
        ((918, 330), (992, 330)),
        ((1408, 330), (1482, 330)),
        ((1898, 330), (1972, 330)),
        ((2060, 518), (940, 676)),
        ((2160, 518), (1750, 676)),
        ((1113, 868), (1267, 868)),
    ]
    for s, e in arrows:
        draw_arrow(draw, s, e)

    img.save(out_path, format="PNG", dpi=(300, 300))


def draw_schema_proof(
    out_path: Path,
    row_count: int,
    col_count: int,
    raw_csv_mb: float,
    raw_pq_mb: float,
    compression_pct: float,
    schema_fields: list[dict],
) -> None:
    """Buat ringkasan visual bukti skema PySpark dan jumlah baris untuk Bab 4.3."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    width, height = 2200, 1220
    img = Image.new("RGB", (width, height), "#0F172A")
    draw = ImageDraw.Draw(img)

    f_hdr = load_font("consolab.ttf", 30)
    f_sub = load_font("consolab.ttf", 25)
    f_body = load_font("consola.ttf", 22)

    draw.rounded_rectangle([30, 28, width - 30, 165], radius=14, fill="#1E293B", outline="#38BDF8", width=3)
    draw.text((58, 48), "BUKTI EKSTRAKSI PYSPARK & LAPISAN RAW PARQUET (TAHAP 4)", fill="#38BDF8", font=f_hdr)
    summary_line = (
        f"df.count() = {row_count:,} baris  |  Kolom = {col_count}  |  "
        f"CSV = {raw_csv_mb:.2f} MB -> Parquet (Snappy) = {raw_pq_mb:.2f} MB (Hemat {compression_pct:.1f}%)"
    )
    draw.text((58, 102), summary_line, fill="#F8FAFC", font=f_sub)

    draw.text((55, 200), "root (Kolom 01 - 17):", fill="#34D399", font=f_sub)
    draw.text((1120, 200), "root (Kolom 18 - 33):", fill="#34D399", font=f_sub)

    y_left = 248
    y_right = 248
    for idx, field in enumerate(schema_fields, start=1):
        line = f"{idx:02d}. |-- {field['name']}: {field['type']} (nullable={field['nullable']})"
        if idx <= 17:
            draw.text((55, y_left), line, fill="#E2E8F0", font=f_body)
            y_left += 54
        else:
            draw.text((1120, y_right), line, fill="#E2E8F0", font=f_body)
            y_right += 54

    img.save(out_path, format="PNG", dpi=(300, 300))


def main() -> int:
    if not RAW_CSV_PATH.exists():
        raise FileNotFoundError(f"Berkas mentah tidak ditemukan: {RAW_CSV_PATH}")

    spark = create_spark_session("Stage4_ExtractAndStore", driver_memory="4g", shuffle_partitions=16)
    try:
        t_read_start = time.perf_counter()
        df_raw = (
            spark.read.option("header", "true")
            .option("inferSchema", "false")
            .option("quote", '"')
            .option("escape", '"')
            .option("multiLine", "false")
            .csv(str(RAW_CSV_PATH))
        )
        raw_cols = df_raw.columns
        col_mapping = {orig: to_snake_case(orig) for orig in raw_cols}
        df_renamed = df_raw.toDF(*[col_mapping[c] for c in raw_cols])
        raw_count = df_renamed.count()
        t_read_elapsed = round(time.perf_counter() - t_read_start, 2)

        df_scoped = df_renamed.filter(F.trim(F.col("discharge_year")) == "2021")

        t_write_start = time.perf_counter()
        df_scoped.write.mode("overwrite").parquet(str(RAW_PARQUET_PATH))
        t_write_elapsed = round(time.perf_counter() - t_write_start, 2)

        df_verify = spark.read.parquet(str(RAW_PARQUET_PATH))
        pq_count = df_verify.count()
        schema_fields = [
            {"name": f.name, "type": f.dataType.simpleString(), "nullable": f.nullable}
            for f in df_verify.schema.fields
        ]
        parquet_files_count = len(list(RAW_PARQUET_PATH.glob("*.parquet")))

        raw_csv_bytes = RAW_CSV_PATH.stat().st_size
        raw_pq_bytes = dir_size_bytes(RAW_PARQUET_PATH)
        raw_csv_mb = round(raw_csv_bytes / 1_000_000, 2)
        raw_pq_mb = round(raw_pq_bytes / 1_000_000, 2)
        compression_pct = round((1.0 - (raw_pq_bytes / raw_csv_bytes)) * 100, 2)

        draw_architecture_diagram(ARCH_DIAGRAM_PATH, raw_csv_mb, raw_pq_mb, pq_count)
        draw_schema_proof(
            SCHEMA_PROOF_PATH,
            pq_count,
            len(schema_fields),
            raw_csv_mb,
            raw_pq_mb,
            compression_pct,
            schema_fields,
        )

        payload = {
            "raw_csv_path": "data/raw/sparcs_2021_raw.csv",
            "raw_parquet_path": "data/raw/sparcs_2021_raw.parquet",
            "row_count_csv": raw_count,
            "row_count_parquet": pq_count,
            "column_count": len(schema_fields),
            "parquet_part_files": parquet_files_count,
            "raw_csv_bytes": raw_csv_bytes,
            "raw_csv_mb_decimal": raw_csv_mb,
            "raw_parquet_bytes": raw_pq_bytes,
            "raw_parquet_mb_decimal": raw_pq_mb,
            "space_saved_pct": compression_pct,
            "csv_read_count_sec": t_read_elapsed,
            "parquet_write_sec": t_write_elapsed,
            "column_mapping": col_mapping,
            "schema_fields": schema_fields,
        }
        STAGE4_LOG_PATH.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        print(
            f"[Tahap 4] Selesai: {pq_count:,} baris disimpan ke Raw Parquet "
            f"({raw_pq_mb} MB vs CSV {raw_csv_mb} MB, hemat {compression_pct}%)."
        )
        return 0
    finally:
        spark.stop()


if __name__ == "__main__":
    sys.exit(main())
