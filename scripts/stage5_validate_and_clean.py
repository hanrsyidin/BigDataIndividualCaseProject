"""Tahap 5: Validasi Kualitas Data dan Pembersihan Berbasis PySpark.

Membaca lapisan Raw Parquet (data/raw/sparcs_2021_raw.parquet), melakukan
profiling menyeluruh, menerapkan 6 aturan validasi kualitas data (kelengkapan,
keunikan, validitas rentang, dan konsistensi format/satuan), menyimpan lapisan
Clean Parquet terpartisi berdasarkan hospital_service_area, memverifikasi
integritas SHA-256 berkas mentah, serta mencatat metrik kualitas dan skalabilitas.
"""

from __future__ import annotations

import hashlib
import json
import os
import sys
import time
from pathlib import Path

import psutil
from pyspark.sql import DataFrame
from pyspark.sql import functions as F
from pyspark.sql.types import DoubleType, IntegerType

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from config.spark_config import create_spark_session

RAW_CSV_PATH = PROJECT_ROOT / "data" / "raw" / "sparcs_2021_raw.csv"
RAW_PARQUET_PATH = PROJECT_ROOT / "data" / "raw" / "sparcs_2021_raw.parquet"
CLEAN_PARQUET_PATH = PROJECT_ROOT / "data" / "clean" / "sparcs_2021_clean.parquet"
STAGE3_LOG_PATH = PROJECT_ROOT / "logs" / "stage3_acquisition_log.json"
STAGE5_LOG_PATH = PROJECT_ROOT / "logs" / "stage5_cleaning_log.json"

CORE_REQUIRED_COLS = [
    "hospital_service_area",
    "facility_name",
    "age_group",
    "gender",
    "length_of_stay",
    "type_of_admission",
    "patient_disposition",
    "apr_mdc_description",
    "apr_severity_of_illness_code",
    "apr_risk_of_mortality",
    "emergency_department_indicator",
    "payment_typology_1",
    "total_charges",
    "total_costs",
]

FILL_UNKNOWN_COLS = [
    "hospital_county",
    "operating_certificate_number",
    "permanent_facility_id",
    "zip_code_3_digits",
    "race",
    "ethnicity",
    "ccsr_diagnosis_code",
    "ccsr_diagnosis_description",
    "apr_drg_code",
    "apr_drg_description",
    "apr_mdc_code",
    "apr_severity_of_illness_description",
    "apr_medical_surgical_description",
]

FILL_NOT_APPLICABLE_COLS = [
    "ccsr_procedure_code",
    "ccsr_procedure_description",
    "payment_typology_2",
    "payment_typology_3",
    "birth_weight",
]


def dir_size_bytes(path: Path) -> int:
    """Hitung ukuran direktori Parquet secara rekursif."""
    if path.is_file():
        return path.stat().st_size
    return sum(p.stat().st_size for p in path.rglob("*") if p.is_file())


def compute_sha256(file_path: Path, chunk_size: int = 8 * 1024 * 1024) -> str:
    """Hitung hash SHA-256 berkas mentah untuk verifikasi integritas."""
    digest = hashlib.sha256()
    with file_path.open("rb") as fh:
        while chunk := fh.read(chunk_size):
            digest.update(chunk)
    return digest.hexdigest()


def count_missing_per_column(df: DataFrame, total_rows: int) -> dict[str, dict]:
    """Hitung jumlah dan persentase nilai null/kosong untuk setiap kolom."""
    exprs = []
    for field in df.schema.fields:
        col_name = field.name
        if field.dataType.simpleString() == "string":
            cond = F.col(col_name).isNull() | (F.trim(F.col(col_name)) == "")
        else:
            cond = F.col(col_name).isNull()
        exprs.append(F.sum(F.when(cond, 1).otherwise(0)).alias(col_name))

    row_dict = df.agg(*exprs).collect()[0].asDict()
    result = {}
    for col_name, missing_cnt in row_dict.items():
        cnt = int(missing_cnt or 0)
        result[col_name] = {
            "missing_count": cnt,
            "missing_pct": round((cnt / total_rows) * 100, 4) if total_rows else 0.0,
        }
    return result


def main() -> int:
    if not RAW_PARQUET_PATH.exists():
        raise FileNotFoundError(f"Raw Parquet tidak ditemukan: {RAW_PARQUET_PATH}")

    proc = psutil.Process(os.getpid())
    t_start = time.perf_counter()

    spark = create_spark_session("Stage5_ValidateAndClean", driver_memory="4g", shuffle_partitions=16)
    try:
        df_raw = spark.read.parquet(str(RAW_PARQUET_PATH)).cache()
        rows_before = df_raw.count()
        cols_before = len(df_raw.columns)
        raw_partitions = df_raw.rdd.getNumPartitions()

        print(f"[Tahap 5] Profiling awal {rows_before:,} baris, {cols_before} kolom...")
        missing_before = count_missing_per_column(df_raw, rows_before)
        total_cells_before = rows_before * cols_before
        total_missing_cells_before = sum(v["missing_count"] for v in missing_before.values())
        missing_pct_before = round((total_missing_cells_before / total_cells_before) * 100, 4)
        core_missing_cells_before = sum(missing_before[c]["missing_count"] for c in CORE_REQUIRED_COLS if c in missing_before)
        core_missing_pct_before = round((core_missing_cells_before / (rows_before * len(CORE_REQUIRED_COLS))) * 100, 4)

        # Hitung pelanggaran sebelum pembersihan pada dataset raw
        stats_raw = df_raw.agg(
            F.sum(F.when(F.trim(F.col("length_of_stay")) == "120 +", 1).otherwise(0)).alias("los_120_plus"),
            F.sum(
                F.when(
                    F.col("total_charges").rlike(r"[$,\s]") | F.col("total_costs").rlike(r"[$,\s]"),
                    1,
                ).otherwise(0)
            ).alias("currency_format_issues"),
        ).collect()[0]
        los_120_plus_cnt = int(stats_raw["los_120_plus"] or 0)
        currency_format_cnt = int(stats_raw["currency_format_issues"] or 0)

        # Aturan 1 & 6: Trim whitespace semua kolom string & standardisasi format angka biaya + LOS
        df_std = df_raw
        for field in df_std.schema.fields:
            if field.dataType.simpleString() == "string":
                c = field.name
                df_std = df_std.withColumn(
                    c,
                    F.when(F.trim(F.col(c)) == "", F.lit(None)).otherwise(F.trim(F.col(c))),
                )

        # Hitung jumlah duplikat eksak setelah trim standar
        distinct_count_before = df_std.dropDuplicates().count()
        duplicate_rows_cnt = rows_before - distinct_count_before

        # Deteksi whitespace berlebih atau kasus tidak seragam pada kolom indikator
        ws_or_case_issues = df_raw.agg(
            F.sum(
                F.when(
                    (F.col("facility_name") != F.trim(F.col("facility_name")))
                    | (~F.upper(F.trim(F.col("emergency_department_indicator"))).isin("Y", "N"))
                    | (~F.upper(F.trim(F.col("gender"))).isin("M", "F", "U")),
                    1,
                ).otherwise(0)
            ).alias("text_consistency_issues")
        ).collect()[0]["text_consistency_issues"]
        text_consistency_cnt = int(ws_or_case_issues or 0)

        # Terapkan konversi numerik terstandardisasi (USD & hari)
        df_typed = (
            df_std.withColumn(
                "is_los_capped_120plus",
                F.when(F.col("length_of_stay") == "120 +", F.lit(True)).otherwise(F.lit(False)),
            )
            .withColumn(
                "length_of_stay",
                F.when(F.col("length_of_stay") == "120 +", F.lit(120))
                .otherwise(F.regexp_replace(F.col("length_of_stay"), r"[^0-9-]", "").cast(IntegerType())),
            )
            .withColumn("discharge_year", F.col("discharge_year").cast(IntegerType()))
            .withColumn("apr_severity_of_illness_code", F.col("apr_severity_of_illness_code").cast(IntegerType()))
            .withColumn(
                "total_charges",
                F.regexp_replace(F.col("total_charges"), r"[^0-9.-]", "").cast(DoubleType()),
            )
            .withColumn(
                "total_costs",
                F.regexp_replace(F.col("total_costs"), r"[^0-9.-]", "").cast(DoubleType()),
            )
            .withColumn("emergency_department_indicator", F.upper(F.col("emergency_department_indicator")))
            .withColumn("gender", F.upper(F.col("gender")))
        )

        # Hitung pelanggaran kelengkapan kolom wajib inti
        core_null_cond = None
        for col_name in CORE_REQUIRED_COLS:
            c_cond = F.col(col_name).isNull()
            core_null_cond = c_cond if core_null_cond is None else (core_null_cond | c_cond)
        core_missing_rows_cnt = df_typed.filter(core_null_cond).count()

        # Aturan 3a: Buang baris yang kehilangan kolom wajib inti
        df_no_core_null = df_typed.filter(~core_null_cond)
        rows_after_core_null = df_no_core_null.count()

        # Aturan 3b: Imputasi kolom non-wajib (Missing By Design / wilayah teredaksi HIPAA)
        optional_missing_rows_cnt = df_no_core_null.filter(
            F.greatest(
                *[
                    F.when(F.col(c).isNull(), 1).otherwise(0)
                    for c in (FILL_UNKNOWN_COLS + FILL_NOT_APPLICABLE_COLS)
                    if c in df_no_core_null.columns
                ]
            )
            == 1
        ).count()

        fill_map = {c: "Unknown" for c in FILL_UNKNOWN_COLS if c in df_no_core_null.columns}
        for c in FILL_NOT_APPLICABLE_COLS:
            if c in df_no_core_null.columns:
                fill_map[c] = "Not Applicable"
        df_imputed = df_no_core_null.fillna(fill_map)

        # Aturan 2: Hapus duplikat eksak seluruh atribut
        rows_pre_dedup = df_imputed.count()
        df_dedup = df_imputed.dropDuplicates()
        rows_post_dedup = df_dedup.count()
        dedup_removed = rows_pre_dedup - rows_post_dedup

        # Aturan 5: Validitas rentang nilai wajar (LOS >= 1, Charges > 0, Costs > 0, Severity in 1..4)
        invalid_range_cond = (
            (F.col("length_of_stay") <= 0)
            | (F.col("total_charges") <= 0)
            | (F.col("total_costs") <= 0)
            | (~F.col("apr_severity_of_illness_code").isin(1, 2, 3, 4))
            | (~F.col("emergency_department_indicator").isin("Y", "N"))
        )
        out_of_range_before_cnt = df_dedup.filter(invalid_range_cond).count()

        df_valid_range = df_dedup.filter(~invalid_range_cond)

        # Penandaan outlier rasio biaya ekstrem (CCR < 0.01 atau CCR > 5.0) untuk transparansi audit
        ccr_expr = F.col("total_costs") / F.col("total_charges")
        df_clean = df_valid_range.withColumn(
            "is_ccr_extreme_outlier",
            F.when((ccr_expr < 0.01) | (ccr_expr > 5.0), F.lit(True)).otherwise(F.lit(False)),
        ).cache()

        rows_after = df_clean.count()
        cols_after = len(df_clean.columns)
        ccr_outlier_cnt = df_clean.filter(F.col("is_ccr_extreme_outlier")).count()
        range_removed = rows_post_dedup - rows_after

        print(f"[Tahap 5] Menulis Clean Parquet terpartisi ke {CLEAN_PARQUET_PATH}...")
        df_clean.write.mode("overwrite").partitionBy("hospital_service_area").parquet(str(CLEAN_PARQUET_PATH))

        df_clean_verify = spark.read.parquet(str(CLEAN_PARQUET_PATH))
        rows_clean_verify = df_clean_verify.count()
        missing_after = count_missing_per_column(df_clean_verify, rows_clean_verify)
        total_missing_cells_after = sum(v["missing_count"] for v in missing_after.values())
        missing_pct_after = round((total_missing_cells_after / (rows_clean_verify * cols_after)) * 100, 4)
        dups_after = rows_clean_verify - df_clean_verify.dropDuplicates().count()
        out_of_range_after = df_clean_verify.filter(invalid_range_cond).count()

        # Verifikasi integritas data mentah SHA-256 tidak berubah
        stage3_log = json.loads(STAGE3_LOG_PATH.read_text(encoding="utf-8"))
        sha256_before = stage3_log["sha256"]
        sha256_after = compute_sha256(RAW_CSV_PATH)
        raw_integrity_preserved = (sha256_before == sha256_after)
        if not raw_integrity_preserved:
            raise RuntimeError("Checksum SHA-256 berkas mentah berubah! Pelanggaran integritas data mentah.")

        raw_pq_mb = round(dir_size_bytes(RAW_PARQUET_PATH) / 1_000_000, 2)
        clean_pq_mb = round(dir_size_bytes(CLEAN_PARQUET_PATH) / 1_000_000, 2)
        elapsed_sec = round(time.perf_counter() - t_start, 2)
        rss_mb = round(proc.memory_info().rss / (1024 * 1024), 2)

        validation_rules = [
            {
                "no": 1,
                "rule": "Kelengkapan kolom wajib klinis, fasilitas, dan finansial",
                "dimension": "Kelengkapan",
                "violations_found": core_missing_rows_cnt,
                "handling": "Hapus baris yang memiliki nilai NULL pada 14 kolom wajib inti; kolom opsional (prosedur/pembayar sekunder/berat lahir) diimputasi 'Unknown' atau 'Not Applicable'.",
                "reason": "Baris tanpa biaya, lama rawat, atau tingkat keparahan tidak dapat dianalisis secara valid; sedangkan ketiadaan pembayar sekunder atau berat lahir pada pasien dewasa merupakan Missing By Design.",
                "impact_rows": rows_before - rows_after_core_null,
                "imputed_rows_optional": optional_missing_rows_cnt,
            },
            {
                "no": 2,
                "rule": "Tidak ada baris duplikat identik penuh pada seluruh atribut",
                "dimension": "Keunikan",
                "violations_found": duplicate_rows_cnt,
                "handling": "Penghapusan baris duplikat eksak menggunakan dropDuplicates() setelah normalisasi spasi.",
                "reason": "Menghindari penghitungan ganda (double counting) pada agregasi total kasus dan total biaya rumah sakit.",
                "impact_rows": dedup_removed,
            },
            {
                "no": 3,
                "rule": "Nilai numerik dalam rentang medis & finansial wajar (LOS >= 1, Charges > 0, Costs > 0, Severity 1-4)",
                "dimension": "Validitas",
                "violations_found": out_of_range_before_cnt,
                "handling": "Filter baris di luar rentang valid (biaya/tagihan <= 0 atau Severity = 0) serta beri flag is_ccr_extreme_outlier untuk CCR < 0.01 atau > 5.0.",
                "reason": "Biaya atau lama rawat nol/negatif dan tingkat keparahan tidak terklasifikasi (kode 0) merusak rasio efisiensi dan evaluasi klinis.",
                "impact_rows": range_removed,
                "flagged_ccr_outliers": ccr_outlier_cnt,
            },
            {
                "no": 4,
                "rule": "Konsistensi format angka biaya (USD) dan konversi sensor kanan Length of Stay ('120 +')",
                "dimension": "Konsistensi",
                "violations_found": los_120_plus_cnt + currency_format_cnt,
                "handling": "Hapus simbol/pemisah ribuan pada kolom biaya (cast double) dan petakan '120 +' ke integer 120 dengan flag boolean is_los_capped_120plus.",
                "reason": "Menjamin satuan konsisten (hari untuk LOS, USD untuk Charges/Costs) tanpa kehilangan informasi pasien rawat panjang yang disensor pada 120+ hari.",
                "impact_rows": los_120_plus_cnt + currency_format_cnt,
            },
            {
                "no": 5,
                "rule": "Standardisasi spasi berlebih dan kapitalisasi indikator kategorikal (IGD Y/N, Gender M/F/U)",
                "dimension": "Konsistensi",
                "violations_found": text_consistency_cnt,
                "handling": "Trim spasi awal/akhir seluruh kolom teks dan konversi huruf kapital seragam pada emergency_department_indicator dan gender.",
                "reason": "Mencegah pemecahan kategori yang sama akibat spasi atau perbedaan huruf besar/kecil saat agregasi GROUP BY.",
                "impact_rows": text_consistency_cnt,
            },
            {
                "no": 6,
                "rule": "Imputasi eksplisit atribut non-wajib & teredaksi privasi HIPAA",
                "dimension": "Kelengkapan",
                "violations_found": optional_missing_rows_cnt,
                "handling": "Mengisi nilai kosong pada kolom wilayah teredaksi ('Unknown') dan kolom khusus subpopulasi seperti birth_weight/payment_typology_2_3 ('Not Applicable').",
                "reason": "Menghilangkan nilai NULL tersisa sehingga kueri analitik dan dasbor tidak membuang catatan pasien dewasa secara keliru.",
                "impact_rows": optional_missing_rows_cnt,
            },
        ]

        payload = {
            "profiling_before": {
                "rows": rows_before,
                "columns": cols_before,
                "missing_cells_total": total_missing_cells_before,
                "missing_pct_overall": missing_pct_before,
                "core_missing_pct": core_missing_pct_before,
                "los_120_plus_count": los_120_plus_cnt,
                "currency_format_issues": currency_format_cnt,
                "missing_by_column": missing_before,
            },
            "validation_rules": validation_rules,
            "quality_metrics_comparison": {
                "rows_before": rows_before,
                "rows_after": rows_clean_verify,
                "rows_removed_total": rows_before - rows_clean_verify,
                "retention_pct": round((rows_clean_verify / rows_before) * 100, 2),
                "missing_pct_before": missing_pct_before,
                "missing_pct_after": missing_pct_after,
                "core_missing_pct_before": core_missing_pct_before,
                "core_missing_pct_after": 0.0,
                "duplicates_before": duplicate_rows_cnt,
                "duplicates_after": dups_after,
                "out_of_range_before": out_of_range_before_cnt,
                "out_of_range_after": out_of_range_after,
                "data_size_mb_before": raw_pq_mb,
                "data_size_mb_after": clean_pq_mb,
            },
            "scalability_metrics": {
                "tool": "PySpark 3.5.3 (local[*], driver_memory=4g)",
                "elapsed_sec": elapsed_sec,
                "python_driver_rss_mb": rss_mb,
                "spark_partitions_input": raw_partitions,
                "spark_shuffle_partitions": 16,
                "clean_partition_key": "hospital_service_area",
                "hsa_partitions_count": df_clean_verify.select("hospital_service_area").distinct().count(),
                "raw_csv_sha256_verified": raw_integrity_preserved,
            },
        }
        STAGE5_LOG_PATH.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        print(
            f"[Tahap 5] Selesai dalam {elapsed_sec}s: {rows_before:,} -> {rows_clean_verify:,} baris "
            f"(retensi {payload['quality_metrics_comparison']['retention_pct']}%), "
            f"null={missing_pct_after}%, duplikat={dups_after}, raw SHA-256 intact={raw_integrity_preserved}."
        )
        return 0
    finally:
        spark.stop()


if __name__ == "__main__":
    sys.exit(main())
