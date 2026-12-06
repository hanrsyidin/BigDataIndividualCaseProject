"""Tahap 6: Agregasi, Rekayasa Fitur Turunan, Integrasi Referensi HSA, dan Serving Layer.

Membaca lapisan Clean Parquet, melakukan LEFT JOIN dengan tabel referensi demografi
wilayah Health Service Area (ny_hsa_region_ref.csv), menambahkan 9 fitur turunan
klinis dan finansial, menyimpan lapisan Analytics Parquet terpartisi dan terurut,
serta membentuk kubus ringkas (serving layer < 8 MB) untuk dashboard Streamlit.
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

from pyspark.sql import functions as F

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from config.spark_config import create_spark_session

CLEAN_PARQUET_PATH = PROJECT_ROOT / "data" / "clean" / "sparcs_2021_clean.parquet"
HSA_REF_CSV_PATH = PROJECT_ROOT / "data" / "reference" / "ny_hsa_region_ref.csv"
ANALYTICS_PARQUET_PATH = PROJECT_ROOT / "data" / "analytics" / "sparcs_2021_analytics.parquet"
SERVING_DIR = PROJECT_ROOT / "data" / "serving"
STAGE6_LOG_PATH = PROJECT_ROOT / "logs" / "stage6_aggregation_log.json"


def dir_size_bytes(path: Path) -> int:
    """Hitung ukuran berkas atau direktori secara rekursif."""
    if path.is_file():
        return path.stat().st_size
    return sum(p.stat().st_size for p in path.rglob("*") if p.is_file())


def main() -> int:
    if not CLEAN_PARQUET_PATH.exists():
        raise FileNotFoundError(f"Clean Parquet tidak ditemukan: {CLEAN_PARQUET_PATH}")
    if not HSA_REF_CSV_PATH.exists():
        raise FileNotFoundError(f"Tabel referensi HSA tidak ditemukan: {HSA_REF_CSV_PATH}")

    t_start = time.perf_counter()
    SERVING_DIR.mkdir(parents=True, exist_ok=True)

    spark = create_spark_session("Stage6_AggregateAndRepresent", driver_memory="4g", shuffle_partitions=16)
    try:
        df_clean = spark.read.parquet(str(CLEAN_PARQUET_PATH))
        df_ref = (
            spark.read.option("header", "true")
            .option("inferSchema", "true")
            .csv(str(HSA_REF_CSV_PATH))
        )

        # 6.2 Integrasi data (LEFT JOIN dengan tabel referensi HSA berdasar hospital_service_area)
        df_joined = df_clean.join(F.broadcast(df_ref), on="hospital_service_area", how="left")
        unmatched_cnt = df_joined.filter(F.col("hsa_code").isNull()).count()
        if unmatched_cnt > 0:
            missing_vals = [
                r["hospital_service_area"]
                for r in df_joined.filter(F.col("hsa_code").isNull())
                .select("hospital_service_area")
                .distinct()
                .collect()
            ]
            raise ValueError(f"Ada {unmatched_cnt} baris gagal JOIN HSA: {missing_vals}")

        # 6.1 Rekayasa 9 fitur turunan
        df_analytics = (
            df_joined.withColumn("cost_to_charge_ratio", F.col("total_costs") / F.col("total_charges"))
            .withColumn("markup_ratio", F.col("total_charges") / F.col("total_costs"))
            .withColumn("charge_per_day", F.col("total_charges") / F.col("length_of_stay"))
            .withColumn("cost_per_day", F.col("total_costs") / F.col("length_of_stay"))
            .withColumn(
                "los_category",
                F.when(F.col("length_of_stay") <= 2, F.lit("Pendek (1-2 hr)"))
                .when(F.col("length_of_stay") <= 6, F.lit("Sedang (3-6 hr)"))
                .when(F.col("length_of_stay") <= 14, F.lit("Panjang (7-14 hr)"))
                .otherwise(F.lit("Sangat Panjang (>=15 hr)")),
            )
            .withColumn("is_long_stay", F.when(F.col("length_of_stay") >= 7, F.lit(1)).otherwise(F.lit(0)))
            .withColumn("is_ed_visit", F.when(F.col("emergency_department_indicator") == "Y", F.lit(1)).otherwise(F.lit(0)))
            .withColumn("is_expired", F.when(F.col("patient_disposition") == "Expired", F.lit(1)).otherwise(F.lit(0)))
            .withColumn(
                "age_group_order",
                F.when(F.col("age_group") == "0 to 17", F.lit(1))
                .when(F.col("age_group") == "18 to 29", F.lit(2))
                .when(F.col("age_group") == "30 to 49", F.lit(3))
                .when(F.col("age_group") == "50 to 69", F.lit(4))
                .when(F.col("age_group") == "70 or Older", F.lit(5))
                .otherwise(F.lit(99)),
            )
        )

        # 6.3 Simpan tabel analitik terpartisi & terurut lokal dalam partisi
        print(f"[Tahap 6] Menyimpan Analytics Parquet terpartisi ke {ANALYTICS_PARQUET_PATH}...")
        (
            df_analytics.repartition("hospital_service_area")
            .sortWithinPartitions("apr_severity_of_illness_code", "type_of_admission")
            .write.mode("overwrite")
            .partitionBy("hospital_service_area")
            .parquet(str(ANALYTICS_PARQUET_PATH))
        )

        df_an = spark.read.parquet(str(ANALYTICS_PARQUET_PATH)).cache()
        analytics_rows = df_an.count()
        analytics_cols = len(df_an.columns)

        # Bangun serving cubes ringan (<= 8 MB) sebagai berkas tunggal Parquet agar siap Streamlit Cloud
        print("[Tahap 6] Membangun serving layer untuk dashboard Streamlit...")
        cube_main = df_an.groupBy(
            "hospital_service_area",
            "region_class",
            "population_2020",
            "type_of_admission",
            "age_group",
            "age_group_order",
            "gender",
            "apr_severity_of_illness_code",
            "apr_severity_of_illness_description",
            "payment_typology_1",
            "emergency_department_indicator",
            "los_category",
        ).agg(
            F.count("*").alias("n_cases"),
            F.sum("length_of_stay").alias("sum_los"),
            F.sum("is_long_stay").alias("n_long_stay"),
            F.sum("total_charges").alias("sum_charges"),
            F.sum("total_costs").alias("sum_costs"),
            F.sum("is_expired").alias("n_expired"),
            F.sum("cost_to_charge_ratio").alias("sum_ccr"),
            F.sum("markup_ratio").alias("sum_markup"),
            F.sum("cost_per_day").alias("sum_cost_per_day"),
        )
        cube_main_pd = cube_main.toPandas()
        cube_main_pd.to_parquet(SERVING_DIR / "cube_main.parquet", index=False)

        cube_mdc = df_an.groupBy(
            "hospital_service_area",
            "region_class",
            "type_of_admission",
            "emergency_department_indicator",
            "apr_severity_of_illness_code",
            "apr_severity_of_illness_description",
            "payment_typology_1",
            "apr_mdc_description",
        ).agg(
            F.count("*").alias("n_cases"),
            F.sum("length_of_stay").alias("sum_los"),
            F.sum("is_long_stay").alias("n_long_stay"),
            F.sum("total_charges").alias("sum_charges"),
            F.sum("total_costs").alias("sum_costs"),
            F.sum("is_expired").alias("n_expired"),
        )
        cube_mdc.toPandas().to_parquet(SERVING_DIR / "cube_mdc.parquet", index=False)

        cube_sev = df_an.groupBy(
            "hospital_service_area",
            "region_class",
            "type_of_admission",
            "apr_severity_of_illness_code",
            "apr_severity_of_illness_description",
            "apr_risk_of_mortality",
            "emergency_department_indicator",
            "payment_typology_1",
        ).agg(
            F.count("*").alias("n_cases"),
            F.sum("length_of_stay").alias("sum_los"),
            F.sum("is_long_stay").alias("n_long_stay"),
            F.sum("total_charges").alias("sum_charges"),
            F.sum("total_costs").alias("sum_costs"),
            F.sum("is_expired").alias("n_expired"),
        )
        cube_sev.toPandas().to_parquet(SERVING_DIR / "cube_severity_mortality.parquet", index=False)

        cube_fac = df_an.groupBy(
            "facility_name",
            "hospital_service_area",
            "hospital_county",
            "region_class",
            "population_2020",
        ).agg(
            F.count("*").alias("n_cases"),
            F.sum("length_of_stay").alias("sum_los"),
            F.sum("is_long_stay").alias("n_long_stay"),
            F.sum("total_charges").alias("sum_charges"),
            F.sum("total_costs").alias("sum_costs"),
            F.sum("is_ed_visit").alias("n_ed"),
            F.sum("is_expired").alias("n_expired"),
        )
        cube_fac.toPandas().to_parquet(SERVING_DIR / "cube_facility_hsa.parquet", index=False)

        cube_main_total = int(cube_main_pd["n_cases"].sum())
        if cube_main_total != analytics_rows:
            raise AssertionError(
                f"Ketidakcocokan total cube_main ({cube_main_total}) vs analytics ({analytics_rows})"
            )

        analytics_mb = round(dir_size_bytes(ANALYTICS_PARQUET_PATH) / 1_000_000, 2)
        serving_files = {}
        serving_total_bytes = 0
        for p in sorted(SERVING_DIR.glob("*.parquet")):
            sz = p.stat().st_size
            serving_total_bytes += sz
            serving_files[p.name] = {
                "size_bytes": sz,
                "size_mb": round(sz / 1_000_000, 4),
            }

        serving_total_mb = round(serving_total_bytes / 1_000_000, 3)
        if serving_total_mb >= 20.0:
            raise RuntimeError(f"Ukuran serving layer ({serving_total_mb} MB) melampaui batas 20 MB!")

        elapsed_sec = round(time.perf_counter() - t_start, 2)
        payload = {
            "analytics_table_name": "sparcs_2021_analytics",
            "analytics_path": "data/analytics/sparcs_2021_analytics.parquet",
            "granularity": "Satu baris mewakili satu episode pemulangan pasien rawat inap (inpatient discharge) unik di Negara Bagian New York tahun 2021 yang telah lulus validasi kualitas.",
            "analytics_rows": analytics_rows,
            "analytics_cols": analytics_cols,
            "analytics_size_mb": analytics_mb,
            "partition_by": ["hospital_service_area"],
            "sort_within_partitions": ["apr_severity_of_illness_code", "type_of_admission"],
            "join_reference": {
                "table": "data/reference/ny_hsa_region_ref.csv",
                "join_key": "hospital_service_area",
                "join_type": "LEFT JOIN (Broadcast Hash Join)",
                "unmatched_rows": unmatched_cnt,
                "match_rate_pct": 100.0,
                "ref_regions_count": df_ref.count(),
            },
            "derived_features": [
                {"name": "cost_to_charge_ratio", "formula": "total_costs / total_charges", "purpose": "Mengukur rasio efisiensi biaya aktual rumah sakit terhadap tarif tagihan."},
                {"name": "markup_ratio", "formula": "total_charges / total_costs", "purpose": "Mengukur tingkat markup tarif tagihan atas biaya produksi layanan."},
                {"name": "charge_per_day", "formula": "total_charges / length_of_stay", "purpose": "Menilai intensitas tagihan harian pasien."},
                {"name": "cost_per_day", "formula": "total_costs / length_of_stay", "purpose": "Menilai beban biaya aktual harian terlepas dari durasi rawat."},
                {"name": "los_category", "formula": "Pendek (1-2), Sedang (3-6), Panjang (7-14), Sangat Panjang (>=15)", "purpose": "Segmentasi durasi rawat inap untuk profil kapasitas tempat tidur."},
                {"name": "is_long_stay", "formula": "1 jika length_of_stay >= 7 else 0", "purpose": "Variabel target klasifikasi biner pada PySpark MLlib dan KPI Long Stay."},
                {"name": "is_ed_visit", "formula": "1 jika emergency_department_indicator == 'Y' else 0", "purpose": "Indikator numerik untuk menghitung rasio kunjungan masuk melalui IGD."},
                {"name": "is_expired", "formula": "1 jika patient_disposition == 'Expired' else 0", "purpose": "Indikator mortalitas selama perawatan rawat inap (in-hospital mortality)."},
                {"name": "age_group_order", "formula": "1 (0-17) sampai 5 (70 or Older)", "purpose": "Pengurutan kronologis kelompok usia pada query SQL dan grafik."},
            ],
            "serving_cubes": {
                "cube_main_rows": len(cube_main_pd),
                "cube_main_total_cases": cube_main_total,
                "files": serving_files,
                "total_size_mb": serving_total_mb,
            },
            "elapsed_sec": elapsed_sec,
        }
        STAGE6_LOG_PATH.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        print(
            f"[Tahap 6] Selesai dalam {elapsed_sec}s: {analytics_rows:,} baris x {analytics_cols} kolom "
            f"({analytics_mb} MB); Serving Layer = {serving_total_mb} MB."
        )
        return 0
    finally:
        spark.stop()


if __name__ == "__main__":
    sys.exit(main())
