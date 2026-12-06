"""Konfigurasi terpusat untuk SparkSession lokal di Windows (Jalur B)."""

from __future__ import annotations

import os
import sys
from pathlib import Path
from pyspark.sql import SparkSession

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_HADOOP_HOME = PROJECT_ROOT / "tools" / "hadoop"


def _resolve_java_home() -> str:
    """Cari direktori JAVA_HOME di environment Conda aktif atau default."""
    candidates = [
        Path(sys.prefix) / "Library" / "lib" / "jvm",
        Path(r"D:\miniconda\envs\bigdata\Library\lib\jvm"),
        Path(sys.prefix) / "Library",
        Path(sys.prefix),
        Path(r"D:\miniconda\envs\bigdata\Library"),
        Path(r"D:\miniconda\envs\bigdata"),
    ]
    for candidate in candidates:
        if (candidate / "bin" / "java.exe").exists():
            return str(candidate)
    existing = os.environ.get("JAVA_HOME", "")
    if existing and (Path(existing) / "bin" / "java.exe").exists():
        return existing
    raise FileNotFoundError(
        "OpenJDK (java.exe) tidak ditemukan di environment Conda 'bigdata'."
    )


def _configure_environment() -> tuple[str, str]:
    """Atur JAVA_HOME, HADOOP_HOME, PATH, dan PYSPARK_PYTHON sebelum JVM dimulai."""
    java_home = _resolve_java_home()
    os.environ["JAVA_HOME"] = java_home

    hadoop_home = Path(os.environ.get("HADOOP_HOME", str(DEFAULT_HADOOP_HOME)))
    hadoop_bin = hadoop_home / "bin"
    if not (hadoop_bin / "winutils.exe").exists():
        raise FileNotFoundError(
            f"winutils.exe tidak ditemukan di {hadoop_bin}. Jalankan setup winutils terlebih dahulu."
        )
    os.environ["HADOOP_HOME"] = str(hadoop_home)

    path_entries = os.environ.get("PATH", "").split(os.pathsep)
    extra_bins = [str(Path(java_home) / "bin"), str(hadoop_bin)]
    for entry in reversed(extra_bins):
        if entry not in path_entries:
            path_entries.insert(0, entry)
    os.environ["PATH"] = os.pathsep.join(path_entries)

    os.environ["PYSPARK_PYTHON"] = sys.executable
    os.environ["PYSPARK_DRIVER_PYTHON"] = sys.executable
    return java_home, str(hadoop_bin)


def create_spark_session(
    app_name: str,
    driver_memory: str = "4g",
    shuffle_partitions: int = 16,
) -> SparkSession:
    """Bangun SparkSession lokal yang stabil untuk baca/tulis Parquet di Windows."""
    _, hadoop_bin = _configure_environment()
    hadoop_bin_slash = hadoop_bin.replace("\\", "/")
    spark_tmp = PROJECT_ROOT / "data" / ".spark_tmp"
    spark_tmp.mkdir(parents=True, exist_ok=True)
    spark_tmp_slash = str(spark_tmp).replace("\\", "/")

    spark = (
        SparkSession.builder.appName(app_name)
        .master("local[*]")
        .config("spark.driver.host", "127.0.0.1")
        .config("spark.driver.bindAddress", "127.0.0.1")
        .config("spark.local.dir", str(spark_tmp))
        .config("spark.driver.memory", driver_memory)
        .config("spark.sql.shuffle.partitions", str(shuffle_partitions))
        .config("spark.sql.parquet.compression.codec", "snappy")
        .config("spark.sql.adaptive.enabled", "true")
        .config("spark.ui.showConsoleProgress", "false")
        .config(
            "spark.driver.extraJavaOptions",
            f"-Djava.library.path={hadoop_bin_slash} -Djava.io.tmpdir={spark_tmp_slash}",
        )
        .getOrCreate()
    )
    spark.sparkContext.setLogLevel("ERROR")
    return spark
