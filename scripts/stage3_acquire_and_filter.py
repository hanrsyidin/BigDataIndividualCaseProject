"""Tahap 3: Akuisisi Data Mentah SPARCS 2021 dan Penyaringan Awal Cakupan.

Menjalankan unduhan streaming dari portal resmi Health Data NY (tg3i-cinn),
menghitung checksum SHA-256 tanpa memodifikasi data mentah, memprofil struktur
awal CSV untuk dokumentasi Tahap 2, serta mencatat log penyaringan awal cakupan.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sys
import time
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

import requests

PROJECT_ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = PROJECT_ROOT / "data" / "raw"
LOGS_DIR = PROJECT_ROOT / "logs"

DATASET_URL = "https://health.data.ny.gov/api/views/tg3i-cinn/rows.csv?accessType=DOWNLOAD"
LANDING_PAGE_URL = "https://health.data.ny.gov/Health/Hospital-Inpatient-Discharges-SPARCS-De-Identified/tg3i-cinn"
RAW_CSV_PATH = RAW_DIR / "sparcs_2021_raw.csv"
ACQUISITION_LOG_PATH = LOGS_DIR / "stage3_acquisition_log.json"
RAW_PROFILE_PATH = LOGS_DIR / "stage2_raw_profile.json"


def compute_sha256(file_path: Path, chunk_size: int = 8 * 1024 * 1024) -> str:
    """Hitung hash SHA-256 secara streaming tanpa memuat seluruh berkas ke RAM."""
    digest = hashlib.sha256()
    with file_path.open("rb") as fh:
        while chunk := fh.read(chunk_size):
            digest.update(chunk)
    return digest.hexdigest()


def download_dataset(url: str, dest_path: Path, force: bool = False) -> dict:
    """Unduh dataset CSV mentah secara streaming dari sumber resmi."""
    dest_path.parent.mkdir(parents=True, exist_ok=True)
    if dest_path.exists() and dest_path.stat().st_size > 100_000_000 and not force:
        size_bytes = dest_path.stat().st_size
        return {
            "status": "skipped_existing",
            "elapsed_sec": 0.0,
            "size_bytes": size_bytes,
            "content_type": "text/csv (cached)",
        }

    tmp_path = dest_path.with_suffix(".csv.part")
    t0 = time.perf_counter()
    bytes_written = 0
    next_report = 100 * 1024 * 1024

    with requests.get(url, stream=True, timeout=120) as resp:
        resp.raise_for_status()
        content_type = resp.headers.get("Content-Type", "")
        if "text/html" in content_type.lower():
            raise ValueError(f"Respons tak terduga bertipe HTML: {content_type}")

        with tmp_path.open("wb") as fh:
            for chunk in resp.iter_content(chunk_size=1024 * 1024):
                if not chunk:
                    continue
                fh.write(chunk)
                bytes_written += len(chunk)
                if bytes_written >= next_report:
                    print(f"[Tahap 3] Terunduh {bytes_written / (1024**2):.1f} MB...")
                    next_report += 100 * 1024 * 1024

    if tmp_path.exists():
        tmp_path.replace(dest_path)

    elapsed = round(time.perf_counter() - t0, 2)
    return {
        "status": "downloaded",
        "elapsed_sec": elapsed,
        "size_bytes": dest_path.stat().st_size,
        "content_type": content_type,
    }


def profile_raw_csv(csv_path: Path) -> dict:
    """Pindai berkas CSV mentah satu kali untuk profil kolom, nilai contoh, dan audit cakupan."""
    t0 = time.perf_counter()
    with csv_path.open("r", encoding="utf-8-sig", newline="") as fh:
        reader = csv.reader(fh)
        headers = next(reader)
        num_cols = len(headers)

        null_counts = [0] * num_cols
        sample_values: list[list[str]] = [[] for _ in range(num_cols)]
        year_counter: Counter[str] = Counter()
        hsa_counter: Counter[str] = Counter()
        los_120_plus_count = 0
        row_count = 0

        year_idx = headers.index("Discharge Year") if "Discharge Year" in headers else -1
        if "Hospital Service Area" in headers:
            hsa_idx = headers.index("Hospital Service Area")
        elif "Health Service Area" in headers:
            hsa_idx = headers.index("Health Service Area")
        else:
            hsa_idx = -1
        los_idx = headers.index("Length of Stay") if "Length of Stay" in headers else -1

        for row in reader:
            row_count += 1
            if len(row) < num_cols:
                row = row + [""] * (num_cols - len(row))
            for idx in range(num_cols):
                val = row[idx].strip()
                if val == "":
                    null_counts[idx] += 1
                elif len(sample_values[idx]) < 3 and val not in sample_values[idx]:
                    sample_values[idx].append(val)

            if year_idx >= 0:
                year_counter[row[year_idx].strip() or "<EMPTY>"] += 1
            if hsa_idx >= 0:
                hsa_counter[row[hsa_idx].strip() or "<EMPTY>"] += 1
            if los_idx >= 0 and row[los_idx].strip() == "120 +":
                los_120_plus_count += 1

    elapsed = round(time.perf_counter() - t0, 2)
    columns_profile = []
    for idx, name in enumerate(headers):
        empty_cnt = null_counts[idx]
        columns_profile.append(
            {
                "index": idx + 1,
                "name": name,
                "empty_count": empty_cnt,
                "empty_pct": round((empty_cnt / row_count) * 100, 4) if row_count else 0.0,
                "sample_values": sample_values[idx],
            }
        )

    non_2021_rows = sum(cnt for yr, cnt in year_counter.items() if yr != "2021")
    return {
        "scan_elapsed_sec": elapsed,
        "row_count": row_count,
        "column_count": num_cols,
        "headers": headers,
        "columns_profile": columns_profile,
        "discharge_year_counts": dict(year_counter),
        "non_2021_row_count": non_2021_rows,
        "health_service_area_counts": dict(hsa_counter),
        "los_120_plus_count": los_120_plus_count,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Tahap 3: Akuisisi SPARCS 2021")
    parser.add_argument("--force", action="store_true", help="Unduh ulang berkas mentah")
    args = parser.parse_args()

    LOGS_DIR.mkdir(parents=True, exist_ok=True)
    print(f"[Tahap 3] Memulai akuisisi dari: {DATASET_URL}")
    dl_info = download_dataset(DATASET_URL, RAW_CSV_PATH, force=args.force)
    size_bytes = RAW_CSV_PATH.stat().st_size
    size_mb_decimal = round(size_bytes / 1_000_000, 2)
    size_mib = round(size_bytes / (1024 * 1024), 2)

    print(f"[Tahap 3] Menghitung SHA-256 ({size_mib} MiB)...")
    sha256_hash = compute_sha256(RAW_CSV_PATH)

    print("[Tahap 3] Memindai profil CSV mentah untuk Tahap 2 dan audit cakupan...")
    profile = profile_raw_csv(RAW_CSV_PATH)

    if profile["row_count"] < 500_000 or profile["column_count"] < 8:
        raise RuntimeError(
            f"Syarat dataset tidak terpenuhi: rows={profile['row_count']}, cols={profile['column_count']}"
        )

    acquired_at = datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")

    stage2_payload = {
        "dataset_name": "Hospital Inpatient Discharges (SPARCS De-Identified): 2021",
        "provider": "New York State Department of Health (Health Data NY)",
        "landing_page_url": LANDING_PAGE_URL,
        "download_url": DATASET_URL,
        "dataset_id": "tg3i-cinn",
        "acquired_at": acquired_at,
        "file_size_bytes": size_bytes,
        "file_size_mb_decimal": size_mb_decimal,
        "file_size_mib": size_mib,
        "row_count": profile["row_count"],
        "column_count": profile["column_count"],
        "discharge_year_counts": profile["discharge_year_counts"],
        "health_service_area_counts": profile["health_service_area_counts"],
        "los_120_plus_count": profile["los_120_plus_count"],
        "columns_profile": profile["columns_profile"],
    }
    RAW_PROFILE_PATH.write_text(json.dumps(stage2_payload, indent=2), encoding="utf-8")

    rows_after_scope = profile["row_count"] - profile["non_2021_row_count"]
    stage3_payload = {
        "acquired_at": acquired_at,
        "source_url": DATASET_URL,
        "landing_page_url": LANDING_PAGE_URL,
        "raw_file_path": "data/raw/sparcs_2021_raw.csv",
        "sha256": sha256_hash,
        "download_info": dl_info,
        "file_size_bytes": size_bytes,
        "file_size_mb_decimal": size_mb_decimal,
        "file_size_mib": size_mib,
        "row_count_raw": profile["row_count"],
        "column_count_raw": profile["column_count"],
        "scan_elapsed_sec": profile["scan_elapsed_sec"],
        "initial_scope_filters": [
            {
                "filter": "Filter tahun pemulangan (Discharge Year == 2021)",
                "reason": "Memastikan seluruh catatan berada dalam cakupan tahun kalender 2021; data mentah asli tetap tidak diubah.",
                "rows_before": profile["row_count"],
                "rows_removed": profile["non_2021_row_count"],
                "rows_after": rows_after_scope,
                "size_mb_before": size_mb_decimal,
            },
            {
                "filter": "Retensi seluruh 33 kolom pada lapisan Raw",
                "reason": "Seluruh 33 atribut dipertahankan utuh pada lapisan Raw agar audit kualitas dan garis keturunan data (data lineage) tetap lengkap sebelum tahap pembersihan.",
                "cols_before": profile["column_count"],
                "cols_after": profile["column_count"],
            },
        ],
    }
    ACQUISITION_LOG_PATH.write_text(json.dumps(stage3_payload, indent=2), encoding="utf-8")

    print(
        f"[Tahap 3] Selesai: {profile['row_count']:,} baris, {profile['column_count']} kolom, "
        f"{size_mb_decimal} MB ({size_mib} MiB), SHA-256={sha256_hash[:16]}..."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
