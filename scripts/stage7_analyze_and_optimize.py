"""Tahap 7: Analisis Spark SQL (A1-A8), Benchmark Optimasi, dan Pemodelan PySpark MLlib.

Menjalankan:
1. Minimal 8 query analisis Spark SQL (4 deskriptif, 3 diagnostik, 1 lanjutan
   menggunakan Window Function + JOIN tabel referensi HSA).
2. Benchmark performa sebelum vs sesudah optimasi (CSV mentah full scan vs
   Parquet terpartisi + column pruning vs in-memory cache).
3. Pemodelan Machine Learning klasifikasi biner is_long_stay (LOS >= 7 hari)
   menggunakan PySpark MLlib (Logistic Regression dan Random Forest Classifier).
"""

from __future__ import annotations

from decimal import Decimal
import json
import statistics
import sys
import time
from pathlib import Path

import pandas as pd
from pyspark import StorageLevel
from pyspark.ml import Pipeline
from pyspark.ml.classification import LogisticRegression, RandomForestClassifier
from pyspark.ml.evaluation import BinaryClassificationEvaluator, MulticlassClassificationEvaluator
from pyspark.ml.feature import OneHotEncoder, StringIndexer, VectorAssembler
from pyspark.sql import DataFrame
from pyspark.sql import functions as F

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from config.spark_config import create_spark_session

RAW_CSV_PATH = PROJECT_ROOT / "data" / "raw" / "sparcs_2021_raw.csv"
ANALYTICS_PARQUET_PATH = PROJECT_ROOT / "data" / "analytics" / "sparcs_2021_analytics.parquet"
HSA_REF_CSV_PATH = PROJECT_ROOT / "data" / "reference" / "ny_hsa_region_ref.csv"
SERVING_DIR = PROJECT_ROOT / "data" / "serving"
STAGE7_ANALYSIS_LOG = PROJECT_ROOT / "logs" / "stage7_analysis_results.json"
STAGE7_BENCH_LOG = PROJECT_ROOT / "logs" / "stage7_optimization_benchmark.json"
STAGE7_ML_LOG = PROJECT_ROOT / "logs" / "stage7_ml_results.json"


def dir_size_bytes(path: Path) -> int:
    """Hitung ukuran direktori atau berkas secara rekursif."""
    if path.is_file():
        return path.stat().st_size
    return sum(p.stat().st_size for p in path.rglob("*") if p.is_file())


def _to_json_scalar(v):
    """Konversi nilai Pandas/Spark (termasuk Decimal dan numpy scalar) ke tipe JSON standar."""
    if pd.isna(v):
        return None
    if isinstance(v, Decimal):
        return float(v)
    if hasattr(v, "item"):
        return v.item()
    return v


def df_to_records(df: DataFrame, limit: int = 200) -> list[dict]:
    """Konversi hasil Spark DataFrame menjadi list of dicts dengan tipe Python standar."""
    pdf = df.limit(limit).toPandas()
    return [{k: _to_json_scalar(v) for k, v in rec.items()} for rec in pdf.to_dict(orient="records")]


def run_sql_analyses(spark, total_n: int) -> dict:
    """Jalankan 8 analisis wajib Spark SQL (A1-A8)."""
    queries = {
        "A1": {
            "id": "A1",
            "title": "Sebaran Volume Kasus, Rasio per 100 Ribu Penduduk, LOS, dan Biaya per Wilayah (HSA)",
            "question_ref": "Q1",
            "analysis_type": "Deskriptif",
            "technique": "Agregasi GROUP BY + PERCENTILE_APPROX + Metrik Per Kapita Hasil JOIN",
            "sql": """
SELECT
    hospital_service_area,
    MAX(region_class) AS region_class,
    MAX(population_2020) AS population_2020,
    COUNT(*) AS total_kasus,
    ROUND(COUNT(*) * 100.0 / SUM(COUNT(*)) OVER (), 2) AS pct_kasus,
    ROUND(COUNT(*) * 100000.0 / MAX(population_2020), 1) AS kasus_per_100k_penduduk,
    ROUND(AVG(length_of_stay), 2) AS avg_los,
    CAST(PERCENTILE_APPROX(length_of_stay, 0.5) AS INT) AS median_los,
    ROUND(AVG(is_long_stay) * 100, 2) AS pct_long_stay,
    ROUND(SUM(total_charges) / 1e9, 3) AS total_charges_miliar_usd,
    ROUND(SUM(total_costs) / 1e9, 3) AS total_costs_miliar_usd,
    ROUND(AVG(total_charges), 2) AS avg_charges_usd,
    ROUND(AVG(total_costs), 2) AS avg_costs_usd
FROM sparcs
GROUP BY hospital_service_area
ORDER BY total_kasus DESC
""".strip(),
        },
        "A2": {
            "id": "A2",
            "title": "Profil Demografi Pasien Rawat Inap Berdasarkan Kelompok Usia dan Jenis Kelamin",
            "question_ref": "Q1",
            "analysis_type": "Deskriptif",
            "technique": "Agregasi Multi-Dimensi (age_group x gender)",
            "sql": """
SELECT
    age_group_order,
    age_group,
    gender,
    COUNT(*) AS total_kasus,
    ROUND(COUNT(*) * 100.0 / SUM(COUNT(*)) OVER (), 2) AS pct_kasus,
    ROUND(AVG(length_of_stay), 2) AS avg_los,
    ROUND(AVG(is_long_stay) * 100, 2) AS pct_long_stay,
    ROUND(AVG(total_costs), 2) AS avg_costs_usd,
    ROUND(AVG(is_ed_visit) * 100, 2) AS pct_ed_visit
FROM sparcs
WHERE gender IN ('M', 'F')
GROUP BY age_group_order, age_group, gender
ORDER BY age_group_order, gender
""".strip(),
        },
        "A3": {
            "id": "A3",
            "title": "Top 15 Kategori Diagnosis Utama (APR MDC) Berdasarkan Total Biaya Aktual",
            "question_ref": "Q1",
            "analysis_type": "Deskriptif",
            "technique": "Top-N Ranking + Agregasi Biaya & Mortalitas per Kategori Diagnosis",
            "sql": """
SELECT
    apr_mdc_description,
    COUNT(*) AS total_kasus,
    ROUND(COUNT(*) * 100.0 / (SELECT COUNT(*) FROM sparcs), 2) AS pct_kasus,
    ROUND(SUM(total_costs) / 1e9, 3) AS total_costs_miliar_usd,
    ROUND(AVG(total_costs), 2) AS avg_costs_usd,
    ROUND(AVG(length_of_stay), 2) AS avg_los,
    ROUND(AVG(is_long_stay) * 100, 2) AS pct_long_stay,
    ROUND(AVG(is_expired) * 100, 2) AS pct_mortality
FROM sparcs
GROUP BY apr_mdc_description
ORDER BY total_costs_miliar_usd DESC
LIMIT 15
""".strip(),
        },
        "A4": {
            "id": "A4",
            "title": "Distribusi Tipe Admisi dan Sumber Pembayaran Utama (Payer Mix)",
            "question_ref": "Q1",
            "analysis_type": "Deskriptif",
            "technique": "Agregasi Kategorikal + Proporsi Beban Finansial",
            "sql": """
SELECT
    type_of_admission,
    payment_typology_1,
    COUNT(*) AS total_kasus,
    ROUND(COUNT(*) * 100.0 / SUM(COUNT(*)) OVER (), 2) AS pct_kasus,
    ROUND(AVG(length_of_stay), 2) AS avg_los,
    ROUND(SUM(total_costs) / 1e6, 2) AS total_costs_juta_usd,
    ROUND(AVG(total_costs), 2) AS avg_costs_usd,
    ROUND(AVG(is_ed_visit) * 100, 2) AS pct_ed_visit
FROM sparcs
GROUP BY type_of_admission, payment_typology_1
ORDER BY total_kasus DESC
LIMIT 20
""".strip(),
        },
        "A5": {
            "id": "A5",
            "title": "Dampak Matriks Tingkat Keparahan (APR Severity) x Risiko Mortalitas terhadap LOS dan Kematian",
            "question_ref": "Q2",
            "analysis_type": "Diagnostik",
            "technique": "Cross-Tabulasi Diagnostik Risiko Klinis x Keparahan",
            "sql": """
SELECT
    apr_severity_of_illness_code,
    apr_severity_of_illness_description,
    apr_risk_of_mortality,
    COUNT(*) AS total_kasus,
    ROUND(AVG(length_of_stay), 2) AS avg_los,
    ROUND(AVG(is_long_stay) * 100, 2) AS pct_long_stay,
    ROUND(AVG(total_costs), 2) AS avg_costs_usd,
    ROUND(AVG(cost_per_day), 2) AS avg_cost_per_day_usd,
    ROUND(AVG(is_expired) * 100, 2) AS pct_mortality
FROM sparcs
GROUP BY apr_severity_of_illness_code, apr_severity_of_illness_description, apr_risk_of_mortality
ORDER BY apr_severity_of_illness_code, avg_costs_usd
""".strip(),
        },
        "A6": {
            "id": "A6",
            "title": "Diagnostik Jalur Masuk IGD (Emergency Department) vs Non-IGD per Tingkat Keparahan",
            "question_ref": "Q2",
            "analysis_type": "Diagnostik",
            "technique": "Analisis Komparatif Segmen IGD vs Non-IGD + Window Proporsi",
            "sql": """
SELECT
    apr_severity_of_illness_code,
    apr_severity_of_illness_description,
    emergency_department_indicator,
    COUNT(*) AS total_kasus,
    ROUND(COUNT(*) * 100.0 / SUM(COUNT(*)) OVER (PARTITION BY apr_severity_of_illness_code), 2) AS pct_dalam_severity,
    ROUND(AVG(length_of_stay), 2) AS avg_los,
    ROUND(AVG(is_long_stay) * 100, 2) AS pct_long_stay,
    ROUND(AVG(total_costs), 2) AS avg_costs_usd,
    ROUND(AVG(cost_per_day), 2) AS avg_cost_per_day_usd,
    ROUND(AVG(is_expired) * 100, 2) AS pct_mortality
FROM sparcs
GROUP BY apr_severity_of_illness_code, apr_severity_of_illness_description, emergency_department_indicator
ORDER BY apr_severity_of_illness_code, emergency_department_indicator
""".strip(),
        },
        "A7": {
            "id": "A7",
            "title": "Disparitas Efisiensi Biaya (CCR, Markup Ratio, Biaya/Hari) Menurut Pembayar dan Kelas Wilayah",
            "question_ref": "Q2",
            "analysis_type": "Diagnostik",
            "technique": "Agregasi Rasio Finansial + Filter Outlier Akuntansi Ekstrem + Median CCR",
            "sql": """
SELECT
    region_class,
    payment_typology_1,
    COUNT(*) AS total_kasus,
    ROUND(AVG(cost_to_charge_ratio), 4) AS avg_ccr,
    ROUND(PERCENTILE_APPROX(cost_to_charge_ratio, 0.5), 4) AS median_ccr,
    ROUND(AVG(markup_ratio), 2) AS avg_markup_ratio,
    ROUND(AVG(cost_per_day), 2) AS avg_cost_per_day_usd,
    ROUND(AVG(charge_per_day), 2) AS avg_charge_per_day_usd
FROM sparcs
WHERE is_ccr_extreme_outlier = false
GROUP BY region_class, payment_typology_1
HAVING COUNT(*) >= 1000
ORDER BY region_class, total_kasus DESC
""".strip(),
        },
        "A8": {
            "id": "A8",
            "title": "Benchmarking Efisiensi Biaya dan LOS Antar Rumah Sakit per Wilayah (Window Function + JOIN)",
            "question_ref": "Q3",
            "analysis_type": "Lanjutan",
            "technique": "CTE + JOIN Referensi Wilayah HSA + Window Function (AVG OVER PARTITION & DENSE_RANK)",
            "sql": """
WITH hospital_stats AS (
    SELECT
        s.facility_name,
        s.hospital_service_area,
        r.region_class,
        r.population_2020,
        COUNT(*) AS total_kasus,
        ROUND(AVG(s.length_of_stay), 2) AS avg_los,
        ROUND(AVG(s.is_long_stay) * 100, 2) AS pct_long_stay,
        ROUND(AVG(s.total_costs), 2) AS avg_cost_usd,
        ROUND(AVG(s.cost_to_charge_ratio), 4) AS avg_ccr,
        ROUND(AVG(s.is_ed_visit) * 100, 2) AS pct_ed_visit
    FROM sparcs s
    INNER JOIN hsa_ref r ON s.hospital_service_area = r.hospital_service_area
    GROUP BY s.facility_name, s.hospital_service_area, r.region_class, r.population_2020
    HAVING COUNT(*) >= 1000
),
benchmarked AS (
    SELECT
        *,
        ROUND(AVG(avg_cost_usd) OVER (PARTITION BY hospital_service_area), 2) AS hsa_mean_cost_usd,
        ROUND(AVG(avg_los) OVER (PARTITION BY hospital_service_area), 2) AS hsa_mean_los,
        DENSE_RANK() OVER (PARTITION BY hospital_service_area ORDER BY avg_cost_usd DESC) AS rank_cost_in_hsa,
        DENSE_RANK() OVER (PARTITION BY hospital_service_area ORDER BY avg_cost_usd ASC) AS rank_efficient_in_hsa,
        ROUND((avg_cost_usd - AVG(avg_cost_usd) OVER (PARTITION BY hospital_service_area))
              / AVG(avg_cost_usd) OVER (PARTITION BY hospital_service_area) * 100, 2) AS cost_dev_pct_vs_hsa
    FROM hospital_stats
)
SELECT *
FROM benchmarked
ORDER BY cost_dev_pct_vs_hsa DESC
""".strip(),
        },
    }

    results = {}
    for qid, spec in queries.items():
        t0 = time.perf_counter()
        df_res = spark.sql(spec["sql"])
        if qid == "A8":
            full_pd = df_res.toPandas()
            for col in full_pd.columns:
                if full_pd[col].dtype == object and len(full_pd) > 0 and isinstance(full_pd[col].dropna().iloc[0], Decimal):
                    full_pd[col] = full_pd[col].astype(float)
            full_pd.to_parquet(SERVING_DIR / "facility_benchmark_a8.parquet", index=False)
            top_high = [{k: _to_json_scalar(v) for k, v in r.items()} for r in full_pd.head(10).to_dict(orient="records")]
            top_low = [{k: _to_json_scalar(v) for k, v in r.items()} for r in full_pd.tail(10).sort_values("cost_dev_pct_vs_hsa").to_dict(orient="records")]
            rows = top_high + top_low
            total_rs = len(full_pd)
            sample_n = int(full_pd["total_kasus"].sum())
        else:
            rows = df_to_records(df_res, limit=100)
            total_rs = None
            if qid == "A7":
                sample_n = int(sum(r["total_kasus"] for r in rows))
            else:
                sample_n = total_n

        elapsed = round(time.perf_counter() - t0, 3)
        results[qid] = {
            "id": qid,
            "title": spec["title"],
            "question_ref": spec["question_ref"],
            "analysis_type": spec["analysis_type"],
            "technique": spec["technique"],
            "sample_size_n": sample_n,
            "elapsed_sec": elapsed,
            "sql": spec["sql"],
            "rows": rows,
        }
        if total_rs is not None:
            results[qid]["eligible_hospitals_count"] = total_rs
        print(f"[Tahap 7] {qid} selesai ({elapsed}s, {len(rows)} baris hasil ditampilkan).")

    # Tambahan detail Top 10 CCSR Diagnosis Spesifik untuk melengkapi narasi A3
    df_ccsr = spark.sql(
        """
        SELECT
            ccsr_diagnosis_description,
            COUNT(*) AS total_kasus,
            ROUND(SUM(total_costs) / 1e9, 3) AS total_costs_miliar_usd,
            ROUND(AVG(total_costs), 2) AS avg_costs_usd,
            ROUND(AVG(length_of_stay), 2) AS avg_los,
            ROUND(AVG(is_long_stay) * 100, 2) AS pct_long_stay
        FROM sparcs
        GROUP BY ccsr_diagnosis_description
        ORDER BY total_costs_miliar_usd DESC
        LIMIT 10
        """
    )
    results["A3_ccsr_top10"] = df_to_records(df_ccsr, limit=10)

    # Tambahan ringkasan agregat per payment_typology_1 & per region_class untuk narasi A7
    results["A7_by_payer"] = df_to_records(
        spark.sql(
            """
            SELECT
                payment_typology_1,
                COUNT(*) AS total_kasus,
                ROUND(AVG(cost_to_charge_ratio), 4) AS avg_ccr,
                ROUND(PERCENTILE_APPROX(cost_to_charge_ratio, 0.5), 4) AS median_ccr,
                ROUND(AVG(markup_ratio), 2) AS avg_markup_ratio,
                ROUND(AVG(cost_per_day), 2) AS avg_cost_per_day_usd,
                ROUND(AVG(length_of_stay), 2) AS avg_los
            FROM sparcs
            WHERE is_ccr_extreme_outlier = false
            GROUP BY payment_typology_1
            ORDER BY total_kasus DESC
            """
        ),
        limit=20,
    )
    return results


def run_optimization_benchmark(spark) -> dict:
    """Bab 7.3 Benchmark Performa: CSV Full Scan vs Parquet Pruned vs Parquet Cached."""
    print("[Tahap 7] Menjalankan benchmark optimasi query (CSV vs Parquet Terpartisi vs Cache)...")

    def bench_csv() -> tuple[float, int]:
        t0 = time.perf_counter()
        df_csv = (
            spark.read.option("header", "true")
            .option("quote", '"')
            .option("escape", '"')
            .csv(str(RAW_CSV_PATH))
        )
        res = (
            df_csv.filter(
                (F.trim(F.col("Hospital Service Area")) == "New York City")
                & (F.col("APR Severity of Illness Code").cast("int") >= 3)
            )
            .withColumn(
                "los_num",
                F.when(F.trim(F.col("Length of Stay")) == "120 +", 120)
                .otherwise(F.col("Length of Stay").cast("int")),
            )
            .withColumn("cost_num", F.regexp_replace(F.col("Total Costs"), r"[^0-9.-]", "").cast("double"))
            .groupBy("APR MDC Description", "Type of Admission")
            .agg(
                F.count("*").alias("n_cases"),
                F.avg("los_num").alias("avg_los"),
                F.sum("cost_num").alias("sum_costs"),
            )
            .collect()
        )
        return round(time.perf_counter() - t0, 3), len(res)

    def bench_parquet_pruned() -> tuple[float, int]:
        t0 = time.perf_counter()
        df_pq = spark.read.parquet(str(ANALYTICS_PARQUET_PATH)).select(
            "hospital_service_area",
            "apr_severity_of_illness_code",
            "apr_mdc_description",
            "type_of_admission",
            "length_of_stay",
            "total_costs",
        )
        res = (
            df_pq.filter(
                (F.col("hospital_service_area") == "New York City")
                & (F.col("apr_severity_of_illness_code") >= 3)
            )
            .groupBy("apr_mdc_description", "type_of_admission")
            .agg(
                F.count("*").alias("n_cases"),
                F.avg("length_of_stay").alias("avg_los"),
                F.sum("total_costs").alias("sum_costs"),
            )
            .collect()
        )
        return round(time.perf_counter() - t0, 3), len(res)

    csv_times = []
    pq_times = []
    for _ in range(3):
        t_csv, _ = bench_csv()
        csv_times.append(t_csv)
    for _ in range(3):
        t_pq, _ = bench_parquet_pruned()
        pq_times.append(t_pq)

    # Skenario 3: Cache partisi NYC pada kolom terseleksi
    df_cached = (
        spark.read.parquet(str(ANALYTICS_PARQUET_PATH))
        .select(
            "hospital_service_area",
            "apr_severity_of_illness_code",
            "apr_mdc_description",
            "type_of_admission",
            "length_of_stay",
            "total_costs",
        )
        .filter(F.col("hospital_service_area") == "New York City")
        .cache()
    )
    df_cached.count()  # warmup cache

    cached_times = []
    for _ in range(3):
        t0 = time.perf_counter()
        _ = (
            df_cached.filter(F.col("apr_severity_of_illness_code") >= 3)
            .groupBy("apr_mdc_description", "type_of_admission")
            .agg(
                F.count("*").alias("n_cases"),
                F.avg("length_of_stay").alias("avg_los"),
                F.sum("total_costs").alias("sum_costs"),
            )
            .collect()
        )
        cached_times.append(round(time.perf_counter() - t0, 3))
    df_cached.unpersist()

    csv_mb = round(RAW_CSV_PATH.stat().st_size / 1_000_000, 2)
    nyc_partition_dir = next(
        (
            p
            for p in ANALYTICS_PARQUET_PATH.iterdir()
            if p.is_dir() and "New" in p.name and "York" in p.name
        ),
        ANALYTICS_PARQUET_PATH / "hospital_service_area=New%20York%20City",
    )
    nyc_part_mb = round(dir_size_bytes(nyc_partition_dir) / 1_000_000, 2) if nyc_partition_dir.exists() else 0.0
    total_stored_cols = max(len(spark.read.parquet(str(ANALYTICS_PARQUET_PATH)).columns) - 1, 1)
    # Porsi proporsional kolom yang dipindai (5 kolom fisik dari kolom tersimpan pada partisi NYC)
    pruned_est_mb = round(nyc_part_mb * (5.0 / total_stored_cols), 2)

    avg_csv = round(statistics.mean(csv_times), 3)
    avg_pq = round(statistics.mean(pq_times), 3)
    avg_cache = round(statistics.mean(cached_times), 3)

    bench_records = [
        {
            "scenario": "Sebelum Optimasi (CSV Full Scan 33 Kolom)",
            "technique": "CSV mentah tanpa partisi, tanpa column pruning, parsing string on-the-fly",
            "data_scanned_mb": csv_mb,
            "avg_exec_sec": avg_csv,
            "min_exec_sec": min(csv_times),
            "max_exec_sec": max(csv_times),
            "runs_sec": csv_times,
            "speedup_vs_csv": 1.0,
        },
        {
            "scenario": "Sesudah Optimasi (Parquet + Partition & Column Pruning)",
            "technique": "Parquet Snappy + partisi hospital_service_area + sort + pilih 6 kolom",
            "data_scanned_mb": nyc_part_mb,
            "projected_col_io_mb": pruned_est_mb,
            "avg_exec_sec": avg_pq,
            "min_exec_sec": min(pq_times),
            "max_exec_sec": max(pq_times),
            "runs_sec": pq_times,
            "speedup_vs_csv": round(avg_csv / avg_pq, 2) if avg_pq > 0 else 0.0,
        },
        {
            "scenario": "Sesudah Optimasi + In-Memory Cache (Query Iteratif)",
            "technique": "Parquet terpartisi + column pruning + Spark DataFrame .cache()",
            "data_scanned_mb": 0.0,
            "avg_exec_sec": avg_cache,
            "min_exec_sec": min(cached_times),
            "max_exec_sec": max(cached_times),
            "runs_sec": cached_times,
            "speedup_vs_csv": round(avg_csv / avg_cache, 2) if avg_cache > 0 else 0.0,
        },
    ]

    pd.DataFrame(
        [
            {
                "scenario": r["scenario"],
                "data_scanned_mb": r["data_scanned_mb"],
                "avg_exec_sec": r["avg_exec_sec"],
                "speedup_vs_csv": r["speedup_vs_csv"],
            }
            for r in bench_records
        ]
    ).to_parquet(SERVING_DIR / "optimization_benchmark.parquet", index=False)

    return {
        "benchmark_query_desc": "Agregasi kasus keparahan tinggi (Severity >= 3) di New York City per APR MDC dan Type of Admission (3x repetisi per skenario).",
        "nyc_partition_disk_mb": nyc_part_mb,
        "csv_full_disk_mb": csv_mb,
        "io_reduction_pct": round((1.0 - (nyc_part_mb / csv_mb)) * 100, 2) if csv_mb > 0 else 0.0,
        "scenarios": bench_records,
    }


def evaluate_predictions(pred_df: DataFrame) -> dict:
    """Hitung metrik klasifikasi biner lengkap dan confusion matrix."""
    eval_roc = BinaryClassificationEvaluator(labelCol="label", metricName="areaUnderROC")
    eval_pr = BinaryClassificationEvaluator(labelCol="label", metricName="areaUnderPR")
    eval_acc = MulticlassClassificationEvaluator(labelCol="label", predictionCol="prediction", metricName="accuracy")
    eval_f1 = MulticlassClassificationEvaluator(labelCol="label", predictionCol="prediction", metricName="f1")

    auc_roc = float(eval_roc.evaluate(pred_df))
    auc_pr = float(eval_pr.evaluate(pred_df))
    accuracy = float(eval_acc.evaluate(pred_df))
    f1_weighted = float(eval_f1.evaluate(pred_df))

    cm_rows = pred_df.groupBy("label", "prediction").count().collect()
    cm = {(int(r["label"]), int(r["prediction"])): int(r["count"]) for r in cm_rows}
    tp = cm.get((1, 1), 0)
    fp = cm.get((0, 1), 0)
    tn = cm.get((0, 0), 0)
    fn = cm.get((1, 0), 0)

    precision_pos = tp / (tp + fp) if (tp + fp) > 0 else 0.0
    recall_pos = tp / (tp + fn) if (tp + fn) > 0 else 0.0
    f1_pos = (2 * precision_pos * recall_pos) / (precision_pos + recall_pos) if (precision_pos + recall_pos) > 0 else 0.0

    return {
        "auc_roc": round(auc_roc, 4),
        "auc_pr": round(auc_pr, 4),
        "accuracy": round(accuracy, 4),
        "f1_weighted": round(f1_weighted, 4),
        "precision_pos": round(precision_pos, 4),
        "recall_pos": round(recall_pos, 4),
        "f1_pos": round(f1_pos, 4),
        "confusion_matrix": {"tp": tp, "fp": fp, "tn": tn, "fn": fn},
    }


def run_mllib_modeling(spark) -> dict:
    """Bab 7.4 (Nilai Tambah) Pemodelan Machine Learning Prediksi Long Stay (LOS >= 7 hari)."""
    print("[Tahap 7] Melatih model PySpark MLlib (Logistic Regression & Random Forest)...")
    cat_cols = [
        "age_group",
        "gender",
        "type_of_admission",
        "emergency_department_indicator",
        "apr_risk_of_mortality",
        "apr_medical_surgical_description",
        "apr_mdc_description",
        "payment_typology_1",
        "region_class",
    ]
    num_cols = ["apr_severity_of_illness_code"]

    df_ml = (
        spark.read.parquet(str(ANALYTICS_PARQUET_PATH))
        .select(*(cat_cols + num_cols + ["is_long_stay"]))
        .withColumnRenamed("is_long_stay", "label")
    )

    train_raw, test_raw = df_ml.randomSplit([0.8, 0.2], seed=42)

    indexers = [
        StringIndexer(inputCol=c, outputCol=f"{c}_idx", handleInvalid="keep")
        for c in cat_cols
    ]
    encoders = [
        OneHotEncoder(inputCol=f"{c}_idx", outputCol=f"{c}_vec", dropLast=False)
        for c in cat_cols
    ]
    assembler = VectorAssembler(
        inputCols=[f"{c}_vec" for c in cat_cols] + num_cols,
        outputCol="features",
    )

    feat_pipeline = Pipeline(stages=indexers + encoders + [assembler])
    t_feat = time.perf_counter()
    feat_model = feat_pipeline.fit(train_raw)
    train_vec = feat_model.transform(train_raw).select("label", "features").persist(StorageLevel.MEMORY_AND_DISK)
    test_vec = feat_model.transform(test_raw).select("label", "features").persist(StorageLevel.MEMORY_AND_DISK)

    train_n = train_vec.count()
    test_n = test_vec.count()
    positive_rate_test = round(
        test_vec.filter(F.col("label") == 1).count() / test_n * 100, 2
    )
    feat_sec = round(time.perf_counter() - t_feat, 2)

    # Ekstrak peta nama fitur dari metadata VectorAssembler
    attrs_meta = train_vec.schema["features"].metadata.get("ml_attr", {}).get("attrs", {})
    idx_to_name = {}
    for attr_group in attrs_meta.values():
        for item in attr_group:
            idx_to_name[item["idx"]] = item["name"]

    # Model 1: Logistic Regression
    t_lr = time.perf_counter()
    lr = LogisticRegression(featuresCol="features", labelCol="label", maxIter=20, regParam=0.01)
    lr_model = lr.fit(train_vec)
    lr_pred = lr_model.transform(test_vec).select("label", "prediction", "rawPrediction", "probability")
    lr_metrics = evaluate_predictions(lr_pred)
    lr_metrics["model_name"] = "Logistic Regression (MLlib)"
    lr_metrics["train_time_sec"] = round(time.perf_counter() - t_lr, 2)

    # Model 2: Random Forest Classifier
    t_rf = time.perf_counter()
    rf = RandomForestClassifier(
        featuresCol="features",
        labelCol="label",
        numTrees=30,
        maxDepth=8,
        seed=42,
    )
    rf_model = rf.fit(train_vec)
    rf_pred = rf_model.transform(test_vec).select("label", "prediction", "rawPrediction", "probability")
    rf_metrics = evaluate_predictions(rf_pred)
    rf_metrics["model_name"] = "Random Forest Classifier (MLlib)"
    rf_metrics["train_time_sec"] = round(time.perf_counter() - t_rf, 2)

    # Feature Importances dari Random Forest
    importances = rf_model.featureImportances.toArray()
    feat_imp_rows = []
    for idx, score in enumerate(importances):
        raw_name = idx_to_name.get(idx, f"feature_{idx}")
        clean_name = raw_name.replace("_vec_", " = ").replace("_vec", "")
        feat_imp_rows.append({"feature": clean_name, "importance": round(float(score), 5)})
    feat_imp_rows.sort(key=lambda x: x["importance"], reverse=True)
    top_features = feat_imp_rows[:15]

    train_vec.unpersist()
    test_vec.unpersist()

    # Simpan ke serving parquet
    models_summary = [lr_metrics, rf_metrics]
    pd.DataFrame(
        [
            {
                "model_name": m["model_name"],
                "auc_roc": m["auc_roc"],
                "auc_pr": m["auc_pr"],
                "accuracy": m["accuracy"],
                "precision_pos": m["precision_pos"],
                "recall_pos": m["recall_pos"],
                "f1_pos": m["f1_pos"],
                "train_time_sec": m["train_time_sec"],
            }
            for m in models_summary
        ]
    ).to_parquet(SERVING_DIR / "ml_results.parquet", index=False)
    pd.DataFrame(top_features).to_parquet(SERVING_DIR / "ml_feature_importance.parquet", index=False)

    return {
        "target_variable": "is_long_stay (length_of_stay >= 7 hari)",
        "features_used": cat_cols + num_cols,
        "num_encoded_features": len(importances),
        "split_ratio": "80% Train / 20% Test (seed=42)",
        "train_rows": train_n,
        "test_rows": test_n,
        "positive_rate_test_pct": positive_rate_test,
        "feature_prep_sec": feat_sec,
        "models": models_summary,
        "top_15_feature_importances_rf": top_features,
    }


def main() -> int:
    if not ANALYTICS_PARQUET_PATH.exists():
        raise FileNotFoundError(f"Analytics Parquet tidak ditemukan: {ANALYTICS_PARQUET_PATH}")

    SERVING_DIR.mkdir(parents=True, exist_ok=True)
    spark = create_spark_session("Stage7_AnalyzeAndOptimize", driver_memory="5g", shuffle_partitions=16)
    try:
        df_an = spark.read.parquet(str(ANALYTICS_PARQUET_PATH))
        df_an.createOrReplaceTempView("sparcs")
        df_ref = (
            spark.read.option("header", "true")
            .option("inferSchema", "true")
            .csv(str(HSA_REF_CSV_PATH))
        )
        df_ref.createOrReplaceTempView("hsa_ref")

        total_n = df_an.count()
        print(f"[Tahap 7] Memulai 8 analisis Spark SQL pada {total_n:,} baris...")
        analysis_results = run_sql_analyses(spark, total_n)
        STAGE7_ANALYSIS_LOG.write_text(
            json.dumps(analysis_results, indent=2, default=lambda o: float(o) if isinstance(o, Decimal) else str(o)),
            encoding="utf-8",
        )

        bench_results = run_optimization_benchmark(spark)
        STAGE7_BENCH_LOG.write_text(json.dumps(bench_results, indent=2), encoding="utf-8")

        ml_results = run_mllib_modeling(spark)
        STAGE7_ML_LOG.write_text(json.dumps(ml_results, indent=2), encoding="utf-8")

        print(
            f"[Tahap 7] Selesai: 8 analisis SQL sukses, speedup Parquet={bench_results['scenarios'][1]['speedup_vs_csv']}x, "
            f"LR AUC-ROC={ml_results['models'][0]['auc_roc']}, RF AUC-ROC={ml_results['models'][1]['auc_roc']}."
        )
        return 0
    finally:
        spark.stop()


if __name__ == "__main__":
    sys.exit(main())
