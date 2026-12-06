# Analisis Pola Lama Rawat Inap, Efisiensi Biaya Rumah Sakit, dan Faktor Risiko Klinis pada Data SPARCS New York (2021)

Proyek Individu Analisis Big Data mengikuti **9 tahap Siklus Analitik Big Data** pada **Jalur Teknologi B** (**Python 3.11 + OpenJDK 17 + PySpark 3.5.3 + Apache Parquet + Spark SQL + PySpark MLlib + Plotly & Streamlit**).

## 1. Ringkasan Dataset & Arsitektur
* **Sumber Resmi:** New York State Department of Health — *Hospital Inpatient Discharges (SPARCS De-Identified): 2021* ([Health Data NY `tg3i-cinn`](https://health.data.ny.gov/Health/Hospital-Inpatient-Discharges-SPARCS-De-Identified/tg3i-cinn)).
* **Skala Data Mentah:** `2.135.260` baris, `33` kolom, `831,14 MB` (`792,64 MiB`), SHA-256 terverifikasi utuh.
* **Arsitektur Tiga Lapis (*Medallion*) + Serving Layer:**
  1. **Raw (`data/raw/`):** CSV mentah tidak diubah -> diekstrak menjadi Raw Parquet Snappy (`64,92 MB`, hemat `92,19%`).
  2. **Clean (`data/clean/`):** `2.125.365` baris bersih setelah validasi 6 aturan PySpark (retensi `99,54%`, `0%` null, `0` duplikat, `61,61 MB`), dipartisi per 8 wilayah `hospital_service_area`.
  3. **Analytics (`data/analytics/`):** `2.125.365` baris × `49` kolom (`121,16 MB`) setelah `LEFT JOIN` dengan `data/reference/ny_hsa_region_ref.csv` (100% cocok) dan penambahan 9 fitur turunan; dipartisi `hospital_service_area` serta diurutkan lokal (`apr_severity_of_illness_code`, `type_of_admission`).
  4. **Serving (`data/serving/`):** 8 berkas kubus agregasi Parquet ringan (`2,531 MB` total) agar dashboard Streamlit Cloud berjalan responsif tanpa memuat ulang jutaan baris.

![Arsitektur Pipeline Big Data](docs/architecture_diagram.png)

## 2. Peta 9 Tahap & Lokasi Berkas

| Tahap | Nama Tahap | Skrip / Dokumen Utama | Output Utama |
| :---: | :--- | :--- | :--- |
| 1 | Evaluasi Kasus & Definisi Masalah | [docs/tahap1_evaluasi_kasus.md](docs/tahap1_evaluasi_kasus.md) | Q1–Q3, KPI, Justifikasi Big Data |
| 2 | Identifikasi Data | [docs/tahap2_identifikasi_data.md](docs/tahap2_identifikasi_data.md) | Bukti 5V, Data Dictionary 33 kolom, Etika HIPAA |
| 3 | Akuisisi & Penyaringan Awal | [scripts/stage3_acquire_and_filter.py](scripts/stage3_acquire_and_filter.py) | CSV mentah, checksum SHA-256, [stage3_acquisition_log.json](logs/stage3_acquisition_log.json) |
| 4 | Ekstraksi & Penyimpanan | [scripts/stage4_extract_and_store.py](scripts/stage4_extract_and_store.py) | Raw Parquet, diagram arsitektur, [stage4_storage_log.json](logs/stage4_storage_log.json) |
| 5 | Validasi & Pembersihan Data | [scripts/stage5_validate_and_clean.py](scripts/stage5_validate_and_clean.py) | Clean Parquet terpartisi, [stage5_cleaning_log.json](logs/stage5_cleaning_log.json) |
| 6 | Agregasi & Representasi Data | [scripts/stage6_aggregate_and_represent.py](scripts/stage6_aggregate_and_represent.py) | 9 fitur turunan, JOIN referensi HSA, Analytics + Serving Parquet |
| 7 | Analisis Data, Optimasi & MLlib | [scripts/stage7_analyze_and_optimize.py](scripts/stage7_analyze_and_optimize.py) | 8 analisis Spark SQL (A1–A8), benchmark optimasi, MLlib LogReg & RF |
| 8 | Visualisasi Dashboard | [dashboard/app.py](dashboard/app.py) | Dashboard interaktif Streamlit + Plotly (8 visual + 6 filter) |
| 9 | Pemanfaatan Hasil & Laporan | [scripts/build_report_docx.py](scripts/build_report_docx.py) | [laporan_big_data_sparcs2021.docx](report/laporan_big_data_sparcs2021.docx), [laporan_big_data_sparcs2021.md](report/laporan_big_data_sparcs2021.md) |

## 3. Temuan Utama Berbasis Bukti

* **Beban Biaya & Konsentrasi Wilayah (A1):** Total biaya aktual mencapai **USD 46,666 miliar** (dari total tagihan **USD 155,248 miliar**) pada `2.125.365` episode bersih dengan rata-rata LOS **5,76 hari** (`24,20%` *Long Stay* ≥ 7 hari). **New York City** menyumbang `44,51%` total kasus (`946.059` kasus; **USD 26,465 miliar**).
* **Keparahan Klinis & Jalur IGD (A5–A6):** Pasien tingkat keparahan *Extreme* mengalami rata-rata LOS **13,60 hari** (biaya rata-rata **USD 59.360**), **4,7x** lebih lama dan **5,5x** lebih mahal dibanding tingkat *Minor* (`2,87` hari; `USD 10.872`). Sebanyak **62,68%** seluruh episode rawat inap masuk melalui IGD.
* **Diagnosis & Pembayar Utama (A3–A4):** Kategori termahal adalah `DISEASES AND DISORDERS OF THE CIRCULATORY SYSTEM` (**USD 7,328 miliar**), disusul penyakit infeksi sistemik (`USD 5,508 miliar`) dan sistem pernapasan (`USD 5,386 miliar`), dengan segmen terbesar `Emergency - Medicare` (`678.119` kasus).
* **Benchmarking Rumah Sakit (A8):** Evaluasi *Window Function* terhadap `169` RS (`≥ 1.000` kasus) mencatat rentang deviasi biaya per kasus dari **-80,66%** (`SJRH - Park Care Pavilion`) hingga **+166,15%** (`Helen Hayes Hospital`) dibanding rata-rata wilayah HSA masing-masing.
* **Optimasi & MLlib (Bab 7.3–7.4):** Parquet terpartisi + *column pruning* mempercepat query **5,51x** (`5,950` dtk -> `1,079` dtk) dengan reduksi I/O disk **93,43%** (`831,14 MB` -> `54,62 MB` partisi NYC; proyeksi kolom `5,69 MB`), dan mencapai **10,76x** (`0,553` dtk) dengan `.cache()`. Model klasifikasi *Long Stay* **Random Forest MLlib** mencapai **AUC-ROC 0,8378** (`Accuracy 0,8051`).

## 4. Cara Instalasi & Menjalankan Ulang

### A. Menjalankan Pipeline Lengkap Lokal
1. Buat environment Conda (memasang Python 3.11, OpenJDK 17, PySpark 3.5.3, Streamlit, Plotly, dll.):
   ```powershell
   conda env create -f environment.yml
   conda activate bigdata
   ```
   *(Catatan Windows: siapkan `winutils.exe` & `hadoop.dll` Hadoop 3.3.6 di `tools/hadoop/bin` sebagaimana dikonfigurasi pada `config/spark_config.py`.)*
2. Jalankan pipeline berurutan dari Tahap 3 hingga Tahap 9:
   ```powershell
   python scripts/stage3_acquire_and_filter.py
   python scripts/stage4_extract_and_store.py
   python scripts/stage5_validate_and_clean.py
   python scripts/stage6_aggregate_and_represent.py
   python scripts/stage7_analyze_and_optimize.py
   python scripts/generate_report_figures.py
   python scripts/build_report_docx.py
   ```
3. Jalankan dashboard interaktif secara lokal:
   ```powershell
   streamlit run dashboard/app.py
   ```

### B. Deploy Dashboard Online (Gratis via Streamlit Community Cloud)
Repository ini sudah menyertakan `requirements.txt` ringan serta kubus agregasi `data/serving/*.parquet` (`2,531 MB`) sehingga dapat langsung di-deploy tanpa file mentah 831 MB:
1. Push repository ini ke GitHub pribadi (tanpa kredensial atau API key).
2. Buka [share.streamlit.io](https://share.streamlit.io), pilih repository Anda, branch `main`, dan main file path `dashboard/app.py`.
3. Klik **Deploy** — aplikasi otomatis membaca `requirements.txt` dan `data/serving/*.parquet`.

## 5. Lisensi & Privasi
Dataset SPARCS 2021 merupakan *De-Identified Public Use File* dari New York State Department of Health sesuai standar privasi HIPAA. Repository ini tidak menyimpan kredensial, kunci API, maupun data identitas pribadi pasien.
