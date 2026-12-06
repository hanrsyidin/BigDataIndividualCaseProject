# Laporan Individu Analisis Big Data

## Mengikuti Siklus Analitik Big Data: dari Identifikasi Data hingga Pemanfaatan Hasil

| Aspek | Keterangan |
| :--- | :--- |
| **Judul Project** | Analisis Pola Lama Rawat Inap, Efisiensi Biaya Rumah Sakit, dan Faktor Risiko Klinis pada Data Pasien Rawat Inap New York (SPARCS 2021) Menggunakan PySpark dan Streamlit |
| **Nama dan NIM** | [NAMA LENGKAP MAHASISWA] / [NIM] |
| **Program Studi / Kelas** | [PROGRAM STUDI / KELAS] |
| **Dosen Pengampu** | [NAMA DOSEN PENGAMPU] |
| **Dataset** | Hospital Inpatient Discharges (SPARCS De-Identified): 2021 — New York State Department of Health (`tg3i-cinn`) |
| **Jalur Teknologi** | B (Python 3.11 + OpenJDK 17 + PySpark 3.5.3 + Apache Parquet + Spark SQL + MLlib + Plotly & Streamlit) |
| **Tautan GitHub** | [TAUTAN REPOSITORY GITHUB PRIBADI] |
| **Tautan Dashboard** | [TAUTAN DASHBOARD STREAMLIT CLOUD] |
| **Tanggal Pengumpulan** | 6 Desember 2026 |

## Ringkasan Eksekutif

Sistem layanan kesehatan rumah sakit menuntut pengendalian dua indikator kritis: lama rawat inap (*Length of Stay* / LOS) dan rasio biaya aktual terhadap tagihan (*Cost-to-Charge Ratio* / CCR). Proyek ini menganalisis **2.135.260 baris** data pemulangan pasien rawat inap (*inpatient discharges*) Negara Bagian New York tahun 2021 (**831,14 MB**, 33 atribut) dari portal resmi *Health Data NY* (`tg3i-cinn`). Seluruh pemrosesan dilakukan secara terdistribusi pada Jalur B menggunakan **PySpark 3.5.3**, arsitektur tiga lapis berbasis **Apache Parquet (Snappy)** terpartisi per wilayah layanan (*Hospital Service Area*), integrasi tabel referensi populasi Sensus AS 2020, delapan kueri **Spark SQL** (termasuk *Window Function* dan `JOIN`), pemodelan klasifikasi **PySpark MLlib**, serta dashboard interaktif **Streamlit dan Plotly**.

Tiga temuan utama berbasis bukti dari **2.125.365 episode rawat inap bersih** (retensi **99,54%**): (1) total biaya aktual rumah sakit mencapai **USD 46,67 miliar** (dari total tagihan **USD 155,25 miliar**) dengan rata-rata LOS **5,76 hari** dan proporsi *Long Stay* (>= 7 hari) sebesar **24,20%**, di mana wilayah **New York City** menyerap **44,51%** kasus nasional negara bagian dengan biaya tertinggi (**USD 26,465 miliar**); (2) tingkat keparahan klinis menjadi penggerak utama eskalasi sumber daya—pasien tingkat keparahan *Extreme* mengalami rata-rata LOS **13,60 hari** dan biaya rata-rata **USD 59.360** dibandingkan tingkat *Minor* (**2,87 hari**, **USD 10.872**), sementara **62,68%** seluruh admisi berasal dari IGD; dan (3) optimasi penyimpanan Parquet terpartisi mempercepat eksekusi query hingga **5,51x** (dan **10,76x** dengan *caching*) dibanding CSV mentah dengan reduksi pembacaan disk sebesar **93,43%**, sedangkan model **Random Forest MLlib** memprediksi risiko *Long Stay* dengan **AUC-ROC 0,8378**. Rekomendasi utama mencakup penerapan *fast-track discharge planning* pada kasus IGD berisiko tinggi dan audit varians biaya di rumah sakit dengan deviasi biaya tertinggi terhadap rata-rata wilayahnya.

## Bab 1. Evaluasi Kasus dan Definisi Masalah (Tahap 1)

### 1.1 Latar Belakang

Rawat inap rumah sakit merupakan komponen biaya terbesar dalam belanja kesehatan modern. Data Statewide Planning and Research Cooperative System (SPARCS) yang dikelola oleh New York State Department of Health (NYSDOH) merekam lebih dari dua juta episode pemulangan pasien setiap tahunnya. Peningkatan lama rawat inap (*Length of Stay* / LOS) berdampak langsung pada kemacetan kapasitas tempat tidur, penumpukan pasien Instalasi Gawat Darurat (IGD), dan eskalasi biaya operasional. Selain itu, disparitas antara tarif tagihan (*Total Charges*) dan biaya aktual (*Total Costs*) antarwilayah urban maupun rural serta antarsumber pembayar memerlukan analisis Big Data yang sistematis agar rumah sakit dan regulator dapat merumuskan intervensi berbasis bukti.

### 1.2 Pertanyaan Analisis dan Indikator

| No | Pertanyaan Analisis | KPI / Metrik | Jenis Analisis |
| :--- | :--- | :--- | :--- |
| Q1 | Bagaimana sebaran volume pasien, lama rawat inap (LOS), total tagihan, dan estimasi biaya aktual menurut wilayah layanan (HSA), demografi, diagnosis utama (APR MDC/CCSR), tipe admisi, dan pembayar utama? | Total Kasus, Kasus per 100 ribu Penduduk, Rata-rata & Median LOS, Total & Rata-rata Charges/Costs (USD) | Deskriptif |
| Q2 | Faktor klinis dan operasional apa (tingkat keparahan APR Severity, risiko mortalitas, jalur IGD, sumber pembayaran, dan kelas wilayah urban-rural) yang memicu *Long Stay* (>= 7 hari) dan disparitas rasio efisiensi biaya (CCR)? | % *Long Stay* (>= 7 hari), *Cost-to-Charge Ratio* (CCR), *Markup Ratio*, Biaya/Hari (USD), % IGD, % Mortalitas | Diagnostik |
| Q3 | Rumah sakit mana yang memiliki deviasi biaya dan LOS paling ekstrem dibanding rata-rata wilayahnya, serta seberapa akurat PySpark MLlib memprediksi risiko *Long Stay* (>= 7 hari)? | Deviasi Biaya % vs Rata-rata HSA (*Window Function*), AUC-ROC, AUC-PR, Accuracy, F1-Score | Diagnostik Lanjutan & Prediktif |

### 1.3 Tujuan dan Manfaat

Proyek ini bertujuan membangun pipeline Big Data tiga lapis (*Raw -> Clean -> Analytics*) berbasis PySpark dan Parquet, mengukur dampak optimasi penyimpanan terhadap kecepatan kueri, mengeksekusi minimal delapan analisis Spark SQL plus pemodelan MLlib, serta menyajikan dashboard interaktif Streamlit/Plotly. Hasilnya bermanfaat bagi manajemen rumah sakit untuk perencanaan kapasitas tempat tidur dan kendali biaya, bagi regulator NYSDOH untuk pemetaan ketimpangan layanan urban–rural, serta bagi pihak penjamin (Medicare, Medicaid, swasta) sebagai *benchmark* efisiensi fasilitas.

### 1.4 Justifikasi Pendekatan Big Data

| Pertimbangan | Penjelasan |
| :--- | :--- |
| Ukuran data dan laju pertumbuhan | Dataset SPARCS 2021 berjumlah **2.135.260 baris** dengan ukuran CSV **831,14 MB** (33 kolom) dan bertambah ~2 juta baris per tahun, sehingga akumulasi multi-tahun mencapai puluhan juta catatan (> 5 GB). |
| Keterbatasan alat konvensional | Microsoft Excel dibatasi 1.048.576 baris sehingga gagal memuat separuh data; Pandas *single-thread* memuat seluruh CSV ke RAM sekaligus sehingga rentan kelebihan memori saat agregasi multi-dimensi dan pemodelan. |
| Manfaat platform yang dipilih | **PySpark** memproses data secara paralel multi-core dengan *Catalyst Optimizer*, **Apache Parquet (Snappy)** terpartisi memangkas I/O disk secara drastis melalui *partition & column pruning*, dan **MLlib** melatih model pada jutaan baris secara efisien. |
| Biaya dan kelayakan (free tier, kuota) | Seluruh komponen Jalur B (*open-source*) berjalan lokal tanpa biaya komputasi cloud (**$0**), bebas kuota harian, dan *serving layer* (< 1 MB) siap di-hosting gratis di Streamlit Community Cloud. |

## Bab 2. Identifikasi Data (Tahap 2)

### 2.1 Sumber Data

| Aspek | Keterangan |
| :--- | :--- |
| Nama dataset | Hospital Inpatient Discharges (SPARCS De-Identified): 2021 |
| Penyedia dan tautan | New York State Department of Health (Health Data NY) (https://health.data.ny.gov/Health/Hospital-Inpatient-Discharges-SPARCS-De-Identified/tg3i-cinn) |
| Lisensi dan ketentuan penggunaan | Open Data Publik Pemerintah Negara Bagian New York (De-Identified Public Use File; bebas digunakan untuk riset & analisis tanpa upaya re-identifikasi) |
| Rentang waktu dan cakupan | Tahun kalender pemulangan 2021, mencakup seluruh rumah sakit berlisensi di 8 Health Service Area Negara Bagian New York |
| Format | CSV (berkas datar standar RFC 4180) |
| Struktur | Terstruktur (tabular 33 kolom) |

### 2.2 Bukti Karakteristik 5V

| V | Bukti pada Dataset | Memenuhi |
| :--- | :--- | :--- |
| Volume | Jumlah baris: **2.135.260**; ukuran CSV: **831,14 MB** (792,64 MiB) — melampaui syarat >= 500.000 baris atau 500 MB. | Ya |
| Velocity | Pembaruan *batch* tahunan dari kompilasi pelaporan episode rawat inap harian ratusan fasilitas kesehatan di New York. | Ya |
| Variety | **33 atribut** campuran: ID fasilitas, kategorikal demografis, kode klinis standar medis (CCSR, APR-DRG, APR-MDC), ordinal keparahan, indikator biner, teks sensor `'120 +'`, serta numerik desimal biaya USD. | Ya |
| Veracity | Ditemukan nilai kosong pada kolom non-wajib & teredaksi privasi (total sel kosong awal **8,59%**), nilai tersensor `'120 +'` sebanyak **1.575 baris**, serta anomali kode keparahan 0 dan biaya tidak valid. | Ya |
| Value | Mendukung keputusan strategis pengendalian lama rawat inap, efisiensi pembiayaan rumah sakit, alokasi sumber daya IGD, serta prediksi risiko *Long Stay*. | Ya |

### 2.3 Data Dictionary Awal

| No | Nama Kolom | Tipe Data (Raw -> Target) | Deskripsi | Contoh Nilai |
| :--- | :--- | :--- | :--- | :--- |
| 1 | `Hospital Service Area` | String / Kategorikal | Wilayah layanan kesehatan Negara Bagian New York (8 HSA). | `New York City, Hudson Valley` |
| 2 | `Hospital County` | String / Kategorikal | Kabupaten/county lokasi rumah sakit. | `Bronx, Manhattan` |
| 3 | `Operating Certificate Number` | String / ID | Nomor sertifikat operasional fasilitas dari NYSDOH. | `7000006, 7002001` |
| 4 | `Permanent Facility Id` | String / ID | Kode pengenal permanen fasilitas rumah sakit. | `001169, 001168` |
| 5 | `Facility Name` | String / Kategorikal | Nama lengkap rumah sakit tempat pasien dirawat. | `Montefiore Medical Center - Henry & Lucy Moses Div, Montefiore Medical Center-Wakefield Hospital` |
| 6 | `Age Group` | String / Ordinal | Kelompok usia pasien (0 to 17 s.d. 70 or Older). | `70 or Older, 50 to 69` |
| 7 | `Zip Code - 3 digits` | String / Geografis | Tiga digit awal kode pos domisili pasien (anonimisasi HIPAA). | `104, 105` |
| 8 | `Gender` | String / Kategorikal | Jenis kelamin pasien (M, F, atau U). | `M, F` |
| 9 | `Race` | String / Kategorikal | Kategori ras pasien yang dilaporkan. | `Other Race, White` |
| 10 | `Ethnicity` | String / Kategorikal | Status etnis Hispanik / Non-Hispanik pasien. | `Spanish/Hispanic, Not Span/Hispanic` |
| 11 | `Length of Stay` | String -> Integer | Lama rawat inap dalam hari (nilai >=120 disensor menjadi '120 +'). | `27, 4` |
| 12 | `Type of Admission` | String / Kategorikal | Jenis admisi masuk (Emergency, Urgent, Elective, Newborn, Trauma). | `Emergency, Newborn` |
| 13 | `Patient Disposition` | String / Kategorikal | Status pemulangan pasien (mis. Home, Transfer, Expired). | `Home w/ Home Health Services, Home or Self Care` |
| 14 | `Discharge Year` | String -> Integer | Tahun kalender pemulangan pasien (2021). | `2021` |
| 15 | `CCSR Diagnosis Code` | String / Kode Klinis | Kode kategori diagnosis utama standar AHRQ CCSR. | `INF012, NVS005` |
| 16 | `CCSR Diagnosis Description` | String / Klinis | Deskripsi diagnosis utama menurut klasifikasi AHRQ CCSR. | `COVID-19, Multiple sclerosis` |
| 17 | `CCSR Procedure Code` | String / Kode Klinis | Kode prosedur tindakan medis utama standar AHRQ CCSR. | `OTR004, PGN003` |
| 18 | `CCSR Procedure Description` | String / Klinis | Deskripsi prosedur medis utama menurut AHRQ CCSR. | `ISOLATION PROCEDURES, CESAREAN SECTION` |
| 19 | `APR DRG Code` | String / Kode DRG | Kode All Patient Refined Diagnosis Related Group (3M). | `137, 043` |
| 20 | `APR DRG Description` | String / Klinis | Deskripsi kelompok diagnosis dan prosedur APR-DRG. | `MAJOR RESPIRATORY INFECTIONS AND INFLAMMATIONS, MULTIPLE SCLEROSIS, OTHER DEMYELINATING DISEASE AND INFLAMMATORY NEUROPATHIES` |
| 21 | `APR MDC Code` | String / Kode MDC | Kode Major Diagnostic Category (kategori sistem organ utama). | `04, 01` |
| 22 | `APR MDC Description` | String / Klinis | Deskripsi kelompok diagnosis utama (APR MDC). | `DISEASES AND DISORDERS OF THE RESPIRATORY SYSTEM, DISEASES AND DISORDERS OF THE NERVOUS SYSTEM` |
| 23 | `APR Severity of Illness Code` | String -> Integer | Skor tingkat keparahan klinis (1=Minor s.d. 4=Extreme). | `3, 2` |
| 24 | `APR Severity of Illness Description` | String / Ordinal | Label tingkat keparahan klinis (Minor, Moderate, Major, Extreme). | `Major, Moderate` |
| 25 | `APR Risk of Mortality` | String / Ordinal | Kategori risiko kematian klinis (Minor, Moderate, Major, Extreme). | `Extreme, Minor` |
| 26 | `APR Medical Surgical Description` | String / Kategorikal | Klasifikasi jenis perawatan medis non-bedah atau bedah. | `Medical, Surgical` |
| 27 | `Payment Typology 1` | String / Finansial | Sumber pembayar utama biaya rawat inap (Medicare, Medicaid, dll.). | `Medicare, Private Health Insurance` |
| 28 | `Payment Typology 2` | String / Finansial | Sumber pembayar sekunder bila ada asuransi tambahan. | `Medicaid, Private Health Insurance` |
| 29 | `Payment Typology 3` | String / Finansial | Sumber pembayar tersier bila ada. | `Self-Pay, Medicaid` |
| 30 | `Birth Weight` | String / Numerik Teks | Berat lahir (gram) khusus episode bayi baru lahir. | `03100, 03500` |
| 31 | `Emergency Department Indicator` | String / Biner | Penanda apakah pasien masuk melalui IGD ('Y' atau 'N'). | `Y, N` |
| 32 | `Total Charges` | String -> Double | Total tagihan kotor rumah sakit dalam mata uang USD. | `320922.43, 61665.22` |
| 33 | `Total Costs` | String -> Double | Estimasi biaya aktual pelayanan rumah sakit dalam mata uang USD. | `60241.34, 9180.69` |

### 2.4 Aspek Legal dan Etika

Dataset SPARCS telah melalui proses de-identifikasi oleh NYSDOH sesuai standar privasi kesehatan Amerika Serikat (**HIPAA**). Seluruh pengenal langsung (nama, nomor rekam medis, tanggal masuk/keluar harian, serta dua digit terakhir kode pos wilayah berpopulasi rendah) telah dihapus atau disensor (`Zip Code - 3 digits`, `Age Group`). Penggunaan data dalam proyek ini mematuhi ketentuan lisensi publik dengan tidak melakukan upaya re-identifikasi individu maupun pengaitan ke basis data identitas eksternal.

## Bab 3. Akuisisi dan Penyaringan Data (Tahap 3)

### 3.1 Cara Akuisisi

| Aspek | Keterangan |
| :--- | :--- |
| Metode | Unduhan terprogram (*streaming HTTP GET*) menggunakan skrip Python (`scripts/stage3_acquire_and_filter.py`) langsung dari API export resmi Socrata NYSDOH |
| Tanggal akuisisi | 2026-12-06T17:51:44+07:00 |
| Jumlah dan ukuran berkas | 1 berkas CSV (`sparcs_2021_raw.csv`), **831,14 MB** (831.143.241 bytes) |
| Lokasi data mentah | `data/raw/sparcs_2021_raw.csv` (lokal, tidak diubah; SHA-256: `795b18fb2c91d43637214a75...`) |

### 3.2 Log Akuisisi

| No | Langkah | Perintah atau Skrip | Hasil |
| :--- | :--- | :--- | :--- |
| 1 | Unduh streaming CSV resmi dari `tg3i-cinn` | `python scripts/stage3_acquire_and_filter.py` | Tersimpan `data/raw/sparcs_2021_raw.csv` (831,14 MB) |
| 2 | Hitung checksum SHA-256 & profil awal CSV | `compute_sha256()` & `profile_raw_csv()` | 2.135.260 baris, 33 kolom; SHA-256 terverifikasi utuh |

### 3.3 Penyaringan Awal

| Filter | Alasan | Baris / Ukuran Sebelum | Baris / Ukuran Sesudah |
| :--- | :--- | :--- | :--- |
| Filter tahun pemulangan (Discharge Year == 2021) | Memastikan seluruh catatan berada dalam cakupan tahun kalender 2021; data mentah asli tetap tidak diubah. | 2.135.260 baris / 831,14 MB | 2.135.260 baris (0 baris dibuang) |
| Retensi 33 kolom pada lapisan Raw | Menjaga kelengkapan audit kualitas data sebelum pembersihan | 33 kolom | 33 kolom |

## Bab 4. Ekstraksi dan Penyimpanan Data (Tahap 4)

### 4.1 Arsitektur Penyimpanan

Pipeline dirancang mengikuti arsitektur *medallion* tiga lapis (**Raw → Clean → Analytics**) ditambah *Serving Layer* ringan untuk visualisasi. Data mentah CSV dibaca oleh PySpark, dinormalisasi nama kolomnya ke `snake_case`, disimpan ke **Raw Parquet (Snappy)**, divalidasi menjadi **Clean Parquet** terpartisi `hospital_service_area`, lalu diintegrasikan dengan tabel referensi populasi menjadi **Analytics Parquet** terpartisi dan terurut lokal.

![Arsitektur Pipeline Big Data SPARCS 2021](../docs/architecture_diagram.png)

### 4.2 Lapisan Penyimpanan

| Lapisan | Lokasi | Format | Ukuran | Partisi / Cluster |
| :--- | :--- | :--- | :--- | :--- |
| Raw (mentah CSV) | `data/raw/sparcs_2021_raw.csv` | CSV | 831,14 MB | Tidak dipartisi (berkas tunggal utuh) |
| Raw (ekstrak Parquet) | `data/raw/sparcs_2021_raw.parquet` | Parquet (Snappy) | 64,92 MB | 12 file partisi internal Spark |
| Clean (bersih) | `data/clean/sparcs_2021_clean.parquet` | Parquet (Snappy) | 61,61 MB | Partisi berdasarkan `hospital_service_area` (8 partisi) |
| Analytics (analitik) | `data/analytics/sparcs_2021_analytics.parquet` | Parquet (Snappy) | 121,16 MB | Partisi `hospital_service_area` + Sort (`apr_severity_of_illness_code`, `type_of_admission`) |
| Serving (dashboard) | `data/serving/*.parquet` | Parquet | 2,498 MB | 8 berkas kubus agregasi siap Streamlit Cloud |

### 4.3 Skema dan Bukti Penyimpanan

Ekstraksi PySpark berhasil memuat tepat **2.135.260 baris** dan **33 kolom** ke dalam lapisan Raw Parquet dengan tingkat penghematan ruang penyimpanan sebesar **92,19%** dibanding berkas CSV sumber.

![Bukti Skema dan Jumlah Baris PySpark](../docs/figures/stage4_schema_proof.png)

### 4.4 Alasan Pemilihan Format dan Platform

Format **Apache Parquet dengan kompresi Snappy** dipilih dibanding CSV atau JSON karena bersifat kolumnar (*columnar storage*), sehingga Spark SQL hanya membaca kolom yang relevan (*column pruning*) dan langsung memanfaatkan metadata statistik min/max tiap blok data (*predicate pushdown*). Dibanding klaster HDFS terpisah, **PySpark lokal terintegrasi dengan Parquet terpartisi** memberikan efisiensi I/O tinggi tanpa overhead administrasi NameNode/DataNode sambil tetap kompatibel penuh bila dipindahkan ke klaster Spark atau Cloud Storage.

## Bab 5. Validasi dan Pembersihan Data (Tahap 5)

### 5.1 Profiling Data

Hasil pemindaian awal pada **2.135.260 baris** menunjukkan tingkat kekosongan sel keseluruhan sebesar **8,59%** (dan kolom wajib inti **0,02%**). Kolom dengan kekosongan tertinggi berasal dari atribut bersyarat (*Missing By Design*) maupun anonimisasi, yakni: `birth_weight` (90,17%), `payment_typology_3` (84,44%), `payment_typology_2` (51,38%), `ccsr_procedure_code` (27,31%), `ccsr_procedure_description` (27,31%), `zip_code_3_digits` (1,88%). Selain itu ditemukan **1.575 baris** berformat teks `'120 +'` pada `length_of_stay`, **4.097 baris** duplikat eksak, serta **0 baris** di luar rentang valid klinis/finansial.

### 5.2 Aturan Validasi dan Penanganan

| No | Aturan Validasi | Dimensi Kualitas | Pelanggaran Ditemukan | Penanganan | Alasan | Dampak (baris) |
| :--- | :--- | :--- | ---: | :--- | :--- | ---: |
| 1 | Kelengkapan kolom wajib klinis, fasilitas, dan finansial | Kelengkapan | 5.798 | Hapus baris yang memiliki nilai NULL pada 14 kolom wajib inti; kolom opsional (prosedur/pembayar sekunder/berat lahir) diimputasi 'Unknown' atau 'Not Applicable'. | Baris tanpa biaya, lama rawat, atau tingkat keparahan tidak dapat dianalisis secara valid; sedangkan ketiadaan pembayar sekunder atau berat lahir pada pasien dewasa merupakan Missing By Design. | 5.798 |
| 2 | Tidak ada baris duplikat identik penuh pada seluruh atribut | Keunikan | 4.097 | Penghapusan baris duplikat eksak menggunakan dropDuplicates() setelah normalisasi spasi. | Menghindari penghitungan ganda (double counting) pada agregasi total kasus dan total biaya rumah sakit. | 4.097 |
| 3 | Nilai numerik dalam rentang medis & finansial wajar (LOS >= 1, Charges > 0, Costs > 0, Severity 1-4) | Validitas | 0 | Filter baris di luar rentang valid (biaya/tagihan <= 0 atau Severity = 0) serta beri flag is_ccr_extreme_outlier untuk CCR < 0.01 atau > 5.0. | Biaya atau lama rawat nol/negatif dan tingkat keparahan tidak terklasifikasi (kode 0) merusak rasio efisiensi dan evaluasi klinis. | 0 |
| 4 | Konsistensi format angka biaya (USD) dan konversi sensor kanan Length of Stay ('120 +') | Konsistensi | 1.575 | Hapus simbol/pemisah ribuan pada kolom biaya (cast double) dan petakan '120 +' ke integer 120 dengan flag boolean is_los_capped_120plus. | Menjamin satuan konsisten (hari untuk LOS, USD untuk Charges/Costs) tanpa kehilangan informasi pasien rawat panjang yang disensor pada 120+ hari. | 1.575 |
| 5 | Standardisasi spasi berlebih dan kapitalisasi indikator kategorikal (IGD Y/N, Gender M/F/U) | Konsistensi | 0 | Trim spasi awal/akhir seluruh kolom teks dan konversi huruf kapital seragam pada emergency_department_indicator dan gender. | Mencegah pemecahan kategori yang sama akibat spasi atau perbedaan huruf besar/kecil saat agregasi GROUP BY. | 0 |
| 6 | Imputasi eksplisit atribut non-wajib & teredaksi privasi HIPAA | Kelengkapan | 2.113.439 | Mengisi nilai kosong pada kolom wilayah teredaksi ('Unknown') dan kolom khusus subpopulasi seperti birth_weight/payment_typology_2_3 ('Not Applicable'). | Menghilangkan nilai NULL tersisa sehingga kueri analitik dan dasbor tidak membuang catatan pasien dewasa secara keliru. | 2.113.439 |

### 5.3 Metrik Kualitas Data

| Indikator | Sebelum | Sesudah |
| :--- | ---: | ---: |
| Jumlah baris | 2.135.260 | 2.125.365 (retensi 99,54%) |
| Persentase data kosong (keseluruhan / wajib inti) | 8,59% / 0,02% | 0,00% / 0,00% |
| Jumlah duplikat eksak | 4.097 | 0 |
| Jumlah nilai di luar rentang valid | 0 | 0 |
| Ukuran data Parquet | 64,92 MB | 61,61 MB |

![Metrik Kualitas Data Sebelum vs Sesudah Cleaning](../docs/figures/fig5_quality_before_after.png)

### 5.4 Kode Pembersihan

Potongan kode PySpark utama pada `scripts/stage5_validate_and_clean.py` (kode lengkap tersedia pada repository GitHub):

```python
df_typed = (df_std.withColumn("is_los_capped_120plus", F.col("length_of_stay") == "120 +")
    .withColumn("length_of_stay", F.when(F.col("length_of_stay") == "120 +", F.lit(120))
        .otherwise(F.regexp_replace(F.col("length_of_stay"), r"[^0-9-]", "").cast(IntegerType())))
    .withColumn("total_charges", F.regexp_replace(F.col("total_charges"), r"[^0-9.-]", "").cast(DoubleType()))
    .withColumn("total_costs", F.regexp_replace(F.col("total_costs"), r"[^0-9.-]", "").cast(DoubleType())))
df_clean = df_typed.filter(~core_null_cond).fillna(fill_map).dropDuplicates().filter(~invalid_range_cond)
df_clean.write.mode('overwrite').partitionBy('hospital_service_area').parquet(str(CLEAN_PARQUET_PATH))
```

### 5.5 Skalabilitas Proses Cleaning

| Aspek | Hasil |
| :--- | :--- |
| Alat yang dipakai | PySpark 3.5.3 (local[*], driver_memory=4g) |
| Waktu proses total | 124,24 detik |
| Penggunaan memori driver & partisi | RSS Python driver: 49,50 MB; partisi input: 12; shuffle partitions: 16; partisi output HSA: 8 |
| Kendala pada data besar dan solusinya | Operasi `dropDuplicates()` global pada > 2 juta baris memerlukan *shuffle* mahal dan rawan OOM pada heap JVM standar; diatasi dengan alokasi `spark.driver.memory=4g`, penyetelan `shuffle.partitions=16`, dan format Raw Parquet terkompresi Snappy. |

## Bab 6. Agregasi dan Representasi Data (Tahap 6)

### 6.1 Fitur Turunan

| Fitur Baru | Rumus atau Aturan | Tujuan Analisis |
| :--- | :--- | :--- |
| `cost_to_charge_ratio` | `total_costs / total_charges` | Mengukur rasio efisiensi biaya aktual rumah sakit terhadap tarif tagihan. |
| `markup_ratio` | `total_charges / total_costs` | Mengukur tingkat markup tarif tagihan atas biaya produksi layanan. |
| `charge_per_day` | `total_charges / length_of_stay` | Menilai intensitas tagihan harian pasien. |
| `cost_per_day` | `total_costs / length_of_stay` | Menilai beban biaya aktual harian terlepas dari durasi rawat. |
| `los_category` | `Pendek (1-2), Sedang (3-6), Panjang (7-14), Sangat Panjang (>=15)` | Segmentasi durasi rawat inap untuk profil kapasitas tempat tidur. |
| `is_long_stay` | `1 jika length_of_stay >= 7 else 0` | Variabel target klasifikasi biner pada PySpark MLlib dan KPI Long Stay. |
| `is_ed_visit` | `1 jika emergency_department_indicator == 'Y' else 0` | Indikator numerik untuk menghitung rasio kunjungan masuk melalui IGD. |
| `is_expired` | `1 jika patient_disposition == 'Expired' else 0` | Indikator mortalitas selama perawatan rawat inap (in-hospital mortality). |
| `age_group_order` | `1 (0-17) sampai 5 (70 or Older)` | Pengurutan kronologis kelompok usia pada query SQL dan grafik. |

### 6.2 Integrasi Data

Tabel bersih diintegrasikan melalui operasi **Broadcast LEFT JOIN** dengan tabel referensi eksternal `data/reference/ny_hsa_region_ref.csv` menggunakan kunci penghubung `hospital_service_area`. Tabel referensi tersebut memuat profil resmi ke-8 wilayah *Health Service Area* (kode HSA, klasifikasi `Urban Metro` / `Suburban-Mixed` / `Rural-Upstate`, populasi Sensus AS 2020, luas wilayah, serta kepadatan penduduk), sehingga memungkinkan normalisasi volume pasien per 100.000 penduduk dan analisis disparitas urban–rural dengan tingkat kecocokan **100,0%** (*unmatched rows* = 0).

### 6.3 Desain Tabel Analitik

| Aspek | Keterangan |
| :--- | :--- |
| Nama tabel analitik | `sparcs_2021_analytics` (`data/analytics/sparcs_2021_analytics.parquet`) |
| Granularitas | Satu baris mewakili satu episode pemulangan pasien rawat inap (inpatient discharge) unik di Negara Bagian New York tahun 2021 yang telah lulus validasi kualitas. |
| Partisi dan clustering | Partisi berdasarkan `hospital_service_area` dan pengurutan lokal (`sortWithinPartitions`) berdasarkan `apr_severity_of_illness_code`, `type_of_admission` untuk mempercepat filter klinis dan *predicate pushdown*. |
| Jumlah baris dan kolom akhir | **2.125.365 baris**, **49 kolom** (121,16 MB); diringkas menjadi serving cubes **2,498 MB**. |

## Bab 7. Analisis Data (Tahap 7)

### 7.1 Daftar Analisis

| No | Pertanyaan yang Dijawab | Jenis | Teknik | Lokasi Kode |
| :--- | :--- | :--- | :--- | :--- |
| A1 | Q1: Sebaran Volume Kasus, Rasio per 100 Ribu Penduduk, LOS, dan Biaya per Wilayah (HSA) | Deskriptif | Agregasi GROUP BY + PERCENTILE_APPROX + Metrik Per Kapita Hasil JOIN | `scripts/stage7_analyze_and_optimize.py` |
| A2 | Q1: Profil Demografi Pasien Rawat Inap Berdasarkan Kelompok Usia dan Jenis Kelamin | Deskriptif | Agregasi Multi-Dimensi (age_group x gender) | `scripts/stage7_analyze_and_optimize.py` |
| A3 | Q1: Top 15 Kategori Diagnosis Utama (APR MDC) Berdasarkan Total Biaya Aktual | Deskriptif | Top-N Ranking + Agregasi Biaya & Mortalitas per Kategori Diagnosis | `scripts/stage7_analyze_and_optimize.py` |
| A4 | Q1: Distribusi Tipe Admisi dan Sumber Pembayaran Utama (Payer Mix) | Deskriptif | Agregasi Kategorikal + Proporsi Beban Finansial | `scripts/stage7_analyze_and_optimize.py` |
| A5 | Q2: Dampak Matriks Tingkat Keparahan (APR Severity) x Risiko Mortalitas terhadap LOS dan Kematian | Diagnostik | Cross-Tabulasi Diagnostik Risiko Klinis x Keparahan | `scripts/stage7_analyze_and_optimize.py` |
| A6 | Q2: Diagnostik Jalur Masuk IGD (Emergency Department) vs Non-IGD per Tingkat Keparahan | Diagnostik | Analisis Komparatif Segmen IGD vs Non-IGD + Window Proporsi | `scripts/stage7_analyze_and_optimize.py` |
| A7 | Q2: Disparitas Efisiensi Biaya (CCR, Markup Ratio, Biaya/Hari) Menurut Pembayar dan Kelas Wilayah | Diagnostik | Agregasi Rasio Finansial + Filter Outlier Akuntansi Ekstrem + Median CCR | `scripts/stage7_analyze_and_optimize.py` |
| A8 | Q3: Benchmarking Efisiensi Biaya dan LOS Antar Rumah Sakit per Wilayah (Window Function + JOIN) | Lanjutan | CTE + JOIN Referensi Wilayah HSA + Window Function (AVG OVER PARTITION & DENSE_RANK) | `scripts/stage7_analyze_and_optimize.py` |

### 7.2 Hasil dan Interpretasi

#### A1. Sebaran Volume Kasus, Rasio per 100 Ribu Penduduk, LOS, dan Biaya per Wilayah (HSA)

*Sampel: `n = 2.125.365` baris | Waktu Spark SQL: 4,219 detik*

```sql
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
```

| hospital_service_area | region_class | population_2020 | total_kasus | pct_kasus | kasus_per_100k_penduduk | avg_los | median_los | pct_long_stay | total_charges_miliar_usd | total_costs_miliar_usd | avg_charges_usd | avg_costs_usd |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| New York City | Urban Metro | 8.804.190 | 946.059 | 44,51 | 10.745,60 | 5,91 | 3 | 24,63 | 84,06 | 26,46 | 88.848,76 | 27.974,22 |
| Long Island | Suburban-Mixed | 2.921.694 | 340.856 | 16,04 | 11.666,40 | 5,30 | 3 | 22,46 | 30,16 | 6,95 | 88.495,95 | 20.385,65 |
| Hudson Valley | Suburban-Mixed | 2.380.829 | 229.715 | 10,81 | 9.648,50 | 6,01 | 3 | 26,14 | 17,85 | 4,46 | 77.689,55 | 19.400,78 |
| Central NY | Rural-Upstate | 1.375.355 | 147.290 | 6,93 | 10.709,20 | 5,25 | 3 | 21,49 | 6,15 | 2,16 | 41.730,53 | 14.657,72 |
| Capital/Adirond | Rural-Upstate | 1.465.671 | 146.439 | 6,89 | 9.991,30 | 5,54 | 3 | 24,06 | 6,16 | 2,08 | 42.044,37 | 14.237,58 |
| Western NY | Suburban-Mixed | 1.526.184 | 144.046 | 6,78 | 9.438,30 | 5,87 | 3 | 23,99 | 5,18 | 2,18 | 35.964,59 | 15.134,98 |
| Finger Lakes | Suburban-Mixed | 1.247.472 | 143.264 | 6,74 | 11.484,30 | 6,09 | 3 | 25,28 | 4,78 | 1,99 | 33.376,14 | 13.919,45 |
| Southern Tier | Rural-Upstate | 479.854 | 27.696 | 1,30 | 5.771,80 | 5,70 | 3 | 25,51 | 0,92 | 0,38 | 33.088,09 | 13.600,07 |

**Interpretasi:** Dari populasi bersih `n = 2.125.365` kasus, **New York City** mendominasi dengan **946.059 kasus** (44,51%) dan total biaya **USD 84,06 miliar tagihan / USD 26,46 miliar biaya aktual**. Wilayah urban metro mencatat rata-rata biaya per kasus tertinggi (USD 27.974) dibanding wilayah *rural-upstate* akibat kompleksitas rujukan rumah sakit tersier.

#### A2. Profil Demografi Pasien Rawat Inap Berdasarkan Kelompok Usia dan Jenis Kelamin

*Sampel: `n = 2.125.365` baris | Waktu Spark SQL: 2,075 detik*

```sql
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
```

| age_group_order | age_group | gender | total_kasus | pct_kasus | avg_los | pct_long_stay | avg_costs_usd | pct_ed_visit |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | 0 to 17 | F | 140.274 | 6,60 | 4,04 | 10,36 | 12.865,82 | 20,39 |
| 1 | 0 to 17 | M | 148.306 | 6,98 | 4,06 | 9,57 | 14.020,53 | 21,60 |
| 2 | 18 to 29 | F | 138.557 | 6,52 | 3,69 | 9,69 | 13.271,12 | 42,84 |
| 2 | 18 to 29 | M | 54.567 | 2,57 | 6,90 | 30,45 | 22.690,88 | 75,23 |
| 3 | 30 to 49 | F | 266.921 | 12,56 | 4,08 | 12,17 | 15.919,42 | 46,91 |
| 3 | 30 to 49 | M | 152.926 | 7,20 | 6,35 | 26,85 | 23.387,07 | 76,64 |
| 4 | 50 to 69 | F | 265.500 | 12,49 | 6,36 | 28,02 | 25.936,42 | 70,84 |
| 4 | 50 to 69 | M | 328.359 | 15,45 | 6,72 | 29,88 | 28.299,00 | 73,16 |

**Interpretasi:** Pada `n = 2.125.365` kasus (gender teridentifikasi M/F), kelompok usia >= 50 tahun menyumbang **57,58%** total kasus, dengan kelompok **70 or Older** mencatat rata-rata LOS **6,72 hari** dan proporsi *Long Stay* **33,28%**. Sebaliknya, kelompok dewasa muda perempuan (`18 to 29`, `F`) mencatat rata-rata LOS jauh lebih singkat (**3,69 hari**) karena dominasi admisi persalinan.

#### A3. Top 15 Kategori Diagnosis Utama (APR MDC) Berdasarkan Total Biaya Aktual

*Sampel: `n = 2.125.365` baris | Waktu Spark SQL: 1,612 detik*

```sql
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
```

| apr_mdc_description | total_kasus | pct_kasus | total_costs_miliar_usd | avg_costs_usd | avg_los | pct_long_stay | pct_mortality |
| --- | --- | --- | --- | --- | --- | --- | --- |
| DISEASES AND DISORDERS OF THE CIRCULATORY  | 263.816 | 12,41 | 7,33 | 27.775,56 | 5,23 | 23,48 | 2,78 |
| INFECTIOUS AND PARASITIC DISEASES (SYSTEMI | 159.602 | 7,51 | 5,51 | 34.508,21 | 9,30 | 46,59 | 13,19 |
| DISEASES AND DISORDERS OF THE RESPIRATORY  | 214.921 | 10,11 | 5,39 | 25.061,19 | 6,87 | 31,20 | 6,88 |
| DISEASES AND DISORDERS OF THE MUSCULOSKELE | 162.121 | 7,63 | 4,51 | 27.832,24 | 5,01 | 22,48 | 0,84 |
| DISEASES AND DISORDERS OF THE NERVOUS SYST | 143.647 | 6,76 | 3,88 | 26.986,29 | 6,80 | 30,81 | 3,96 |
| DISEASES AND DISORDERS OF THE DIGESTIVE SY | 163.270 | 7,68 | 3,22 | 19.717,82 | 5,13 | 21,68 | 1,79 |
| PREGNANCY, CHILDBIRTH AND THE PUERPERIUM | 220.437 | 10,37 | 2,30 | 10.453,06 | 2,70 | 2,14 | 0,02 |
| MENTAL DISEASES AND DISORDERS | 93.035 | 4,38 | 2,18 | 23.394,63 | 12,44 | 63,08 | 0,02 |

**Interpretasi:** Kategori diagnosis termahal adalah **DISEASES AND DISORDERS OF THE CIRCULATORY SYSTEM** dengan total biaya **USD 7,328 miliar** dari **263.816 kasus** (rata-rata USD 27.776/kasus). Kelompok penyakit sirkulasi, infeksi sistemik (termasuk COVID-19/sepsis), dan gangguan respirasi bersama-sama menyerap porsi utama pembiayaan rawat inap di seluruh Negara Bagian New York.

#### A4. Distribusi Tipe Admisi dan Sumber Pembayaran Utama (Payer Mix)

*Sampel: `n = 2.125.365` baris | Waktu Spark SQL: 1,435 detik*

```sql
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
```

| type_of_admission | payment_typology_1 | total_kasus | pct_kasus | avg_los | total_costs_juta_usd | avg_costs_usd | pct_ed_visit |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Emergency | Medicare | 678.119 | 31,91 | 6,94 | 15.959,58 | 23.535,07 | 95,24 |
| Emergency | Medicaid | 403.719 | 19,00 | 6,01 | 8.854,85 | 21.933,19 | 88,08 |
| Emergency | Private Health Insurance | 156.747 | 7,38 | 5,22 | 3.296,48 | 21.030,57 | 91,09 |
| Elective | Medicare | 113.252 | 5,33 | 5,85 | 3.813,61 | 33.673,69 | 1,49 |
| Emergency | Blue Cross/Blue Shield | 106.430 | 5,01 | 4,98 | 1.939,73 | 18.225,37 | 91,41 |
| Newborn | Medicaid | 97.066 | 4,57 | 3,87 | 1.046,84 | 10.784,83 | 0,10 |
| Elective | Medicaid | 93.760 | 4,41 | 4,76 | 1.966,41 | 20.972,82 | 3,07 |
| Elective | Private Health Insurance | 77.542 | 3,65 | 3,63 | 1.820,20 | 23.473,68 | 1,73 |

**Interpretasi:** Pasangan segmen terbesar adalah admisi **Emergency** dengan pembayar **Medicare** sebanyak **678.119 kasus** (31,91% dari total kasus; rata-rata LOS **6,94 hari** dan biaya rata-rata USD 23.535). Admisi darurat memiliki rata-rata LOS dan proporsi keterlibatan IGD jauh lebih tinggi dibanding admisi *Elective* maupun *Newborn*.

#### A5. Dampak Matriks Tingkat Keparahan (APR Severity) x Risiko Mortalitas terhadap LOS dan Kematian

*Sampel: `n = 2.125.365` baris | Waktu Spark SQL: 1,393 detik*

```sql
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
```

| apr_severity_of_illness_code | apr_severity_of_illness_description | apr_risk_of_mortality | total_kasus | avg_los | pct_long_stay | avg_costs_usd | avg_cost_per_day_usd | pct_mortality |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | Minor | Minor | 594.116 | 2,83 | 6,23 | 10.566,74 | 5.106,53 | 0,04 |
| 1 | Minor | Moderate | 44.643 | 3,35 | 9,66 | 14.542,24 | 6.233,93 | 0,54 |
| 1 | Minor | Extreme | 21 | 4,38 | 23,81 | 15.138,16 | 6.302,81 | 19,05 |
| 1 | Minor | Major | 3.341 | 4,15 | 16,10 | 16.170,39 | 4.637,96 | 1,29 |
| 2 | Moderate | Minor | 427.203 | 4,90 | 17,79 | 15.806,58 | 4.548,98 | 0,07 |
| 2 | Moderate | Moderate | 266.221 | 4,61 | 18,42 | 17.246,00 | 4.962,71 | 0,56 |
| 2 | Moderate | Major | 75.572 | 5,16 | 23,88 | 18.478,92 | 4.350,73 | 1,68 |
| 2 | Moderate | Extreme | 875 | 5,45 | 27,43 | 21.311,32 | 4.619,93 | 6,97 |

**Interpretasi:** Matriks diagnostik memperlihatkan eskalasi tajam: pasien tingkat keparahan **Extreme** mengalami rata-rata LOS **13,60 hari** (4,7x lebih lama) dan biaya rata-rata **USD 59.360** (5,5x lebih mahal) dibanding tingkat **Minor** (2,87 hari; USD 10.872). Pada irisan keparahan *Extreme* dan risiko mortalitas *Extreme*, tingkat mortalitas *in-hospital* mencapai **24,13%**.

#### A6. Diagnostik Jalur Masuk IGD (Emergency Department) vs Non-IGD per Tingkat Keparahan

*Sampel: `n = 2.125.365` baris | Waktu Spark SQL: 0,999 detik*

```sql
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
```

| apr_severity_of_illness_code | apr_severity_of_illness_description | emergency_department_indicator | total_kasus | pct_dalam_severity | avg_los | pct_long_stay | avg_costs_usd | avg_cost_per_day_usd | pct_mortality |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | Minor | N | 376.172 | 58,58 | 2,69 | 5,21 | 11.193,61 | 5.900,76 | 0,09 |
| 1 | Minor | Y | 265.949 | 41,42 | 3,14 | 8,38 | 10.418,15 | 4.166,58 | 0,07 |
| 2 | Moderate | N | 276.066 | 35,86 | 4,86 | 17,20 | 19.065,74 | 6.194,44 | 0,56 |
| 2 | Moderate | Y | 493.805 | 64,14 | 4,81 | 19,41 | 15.179,27 | 3.821,91 | 0,31 |
| 3 | Major | N | 105.379 | 22,09 | 8,49 | 38,81 | 37.861,51 | 5.758,78 | 2,38 |
| 3 | Major | Y | 371.583 | 77,91 | 6,92 | 37,38 | 23.956,51 | 3.810,08 | 2,61 |
| 4 | Extreme | N | 35.573 | 15,05 | 19,15 | 70,92 | 102.527,71 | 5.471,30 | 20,52 |
| 4 | Extreme | Y | 200.838 | 84,95 | 12,61 | 61,81 | 51.713,49 | 4.213,49 | 20,70 |

**Interpretasi:** Sebanyak **62,68%** kasus rawat inap masuk melalui jalur IGD (`Y`). Pada tingkat keparahan yang setara, jalur IGD secara konsisten menunjukkan proporsi *Long Stay* dan beban admisi akut yang menuntut kesiapan transisi pasien ke ruang rawat inap.

#### A7. Disparitas Efisiensi Biaya (CCR, Markup Ratio, Biaya/Hari) Menurut Pembayar dan Kelas Wilayah

*Sampel: `n = 2.124.042` baris | Waktu Spark SQL: 2,318 detik*

```sql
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
```

| region_class | payment_typology_1 | total_kasus | avg_ccr | median_ccr | avg_markup_ratio | avg_cost_per_day_usd | avg_charge_per_day_usd |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Rural-Upstate | Medicare | 143.926 | 0,37 | 0,33 | 3,17 | 3.527,07 | 10.799,03 |
| Rural-Upstate | Medicaid | 70.126 | 0,41 | 0,36 | 2,95 | 2.717,07 | 7.818,49 |
| Rural-Upstate | Blue Cross/Blue Shield | 40.411 | 0,42 | 0,38 | 2,87 | 3.469,39 | 9.609,57 |
| Rural-Upstate | Private Health Insurance | 35.464 | 0,40 | 0,34 | 3,05 | 3.408,56 | 10.205,67 |
| Rural-Upstate | Managed Care, Unspecified | 13.256 | 0,31 | 0,29 | 3,53 | 3.107,72 | 10.296,58 |
| Rural-Upstate | Federal/State/Local/VA | 7.355 | 0,49 | 0,36 | 2,98 | 3.516,40 | 9.108,73 |
| Rural-Upstate | Miscellaneous/Other | 5.280 | 0,38 | 0,34 | 3,21 | 4.382,61 | 13.906,15 |
| Rural-Upstate | Self-Pay | 5.055 | 0,40 | 0,33 | 3,09 | 2.462,09 | 7.558,85 |

**Interpretasi:** Evaluasi pada `n = 2.124.042` kasus bebas outlier ekstrem CCR mengungkap disparitas efisiensi: wilayah `Urban Metro` mencatat rata-rata biaya/hari **USD 5.740** dengan rata-rata CCR **0,3569**, dibandingkan wilayah `Rural-Upstate` dengan biaya/hari **USD 3.309** dan CCR **0,3888**.

#### A8. Benchmarking Efisiensi Biaya dan LOS Antar Rumah Sakit per Wilayah (Window Function + JOIN)

*Sampel: `n = 2.112.741` baris | Waktu Spark SQL: 2,711 detik*

```sql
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
```

| facility_name | hospital_service_area | region_class | population_2020 | total_kasus | avg_los | pct_long_stay | avg_cost_usd | avg_ccr | pct_ed_visit | hsa_mean_cost_usd | hsa_mean_los | rank_cost_in_hsa | rank_efficient_in_hsa | cost_dev_pct_vs_hsa |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Helen Hayes Hospital | Hudson Valley | Suburban-Mixed | 2.380.829 | 1.527 | 16,84 | 89,52 | 51.647,69 | 0,70 | 0,00 | 19.405,37 | 7,03 | 1 | 27 | 166,15 |
| University Hospital SUNY Health Science Ce | Central NY | Rural-Upstate | 1.375.355 | 22.962 | 6,34 | 29,03 | 25.692,34 | 0,26 | 68,94 | 12.017,98 | 4,80 | 1 | 19 | 113,78 |
| Westchester Medical Center | Hudson Valley | Suburban-Mixed | 2.380.829 | 22.728 | 8,37 | 37,65 | 40.033,54 | 0,18 | 68,94 | 19.405,37 | 7,03 | 2 | 26 | 106,30 |
| Strong Memorial Hospital | Finger Lakes | Suburban-Mixed | 1.247.472 | 41.545 | 6,98 | 28,48 | 20.674,49 | 0,43 | 63,56 | 10.212,07 | 5,78 | 1 | 12 | 102,45 |
| Roswell Park Cancer Institute | Western NY | Suburban-Mixed | 1.526.184 | 5.003 | 8,31 | 33,46 | 26.552,90 | 0,29 | 0,00 | 13.406,87 | 5,64 | 1 | 17 | 98,05 |
| Kings County Hospital Center | New York City | Urban Metro | 8.804.190 | 18.379 | 8,14 | 34,62 | 51.388,88 | 0,72 | 78,23 | 26.592,42 | 6,29 | 1 | 52 | 93,25 |
| Stony Brook University Hospital | Long Island | Suburban-Mixed | 2.921.694 | 35.746 | 6,14 | 25,26 | 34.229,72 | 0,32 | 72,20 | 18.135,16 | 5,41 | 1 | 22 | 88,75 |
| New York-Presbyterian Hospital - Columbia  | New York City | Urban Metro | 8.804.190 | 41.892 | 6,66 | 25,96 | 49.201,36 | 0,27 | 62,67 | 26.592,42 | 6,29 | 2 | 51 | 85,02 |

**Interpretasi:** Benchmarking *Window Function* terhadap **169 rumah sakit** bervolume >= 1.000 kasus (`n = 2.112.741`) mengidentifikasi **Helen Hayes Hospital** (Hudson Valley) memiliki deviasi biaya tertinggi (**+166,15%** di atas rata-rata wilayahnya, rata-rata USD 51.648), sedangkan **SJRH - Park Care Pavilion** mencatat efisiensi biaya tertinggi (**-80,66%**).

### 7.3 Performa dan Optimasi

| Aspek | Sebelum Optimasi (CSV Full Scan) | Sesudah Optimasi (Parquet + Pruning) | Sesudah Optimasi + Cache |
| :--- | :--- | :--- | :--- |
| Teknik | CSV mentah tanpa partisi, tanpa column pruning, parsing string on-the-fly | Parquet Snappy + partisi hospital_service_area + sort + pilih 6 kolom | Parquet terpartisi + column pruning + Spark DataFrame .cache() |
| Data diproses di disk | 831,14 MB | 54,62 MB (proyeksi kolom ~5,69 MB) | 0,00 MB (in-memory) |
| Waktu eksekusi rata-rata (3x run) | 5,950 detik | 1,079 detik (**5,51x lebih cepat**) | 0,553 detik (**10,76x lebih cepat**) |
| Perkiraan biaya / kuota | $0 (CPU lokal penuh) | $0 (pengurangan I/O disk 93,43%) | $0 (instan untuk kueri berulang) |

![Benchmark Optimasi Query Spark](../docs/figures/fig7_optimization_benchmark.png)

### 7.4 (Nilai Tambah) Pemodelan Machine Learning (PySpark MLlib)

Model klasifikasi biner dibangun menggunakan **PySpark MLlib** pada **1.700.884 baris latih** (80%) dan diuji pada **424.481 baris uji** (20%, proporsi kelas positif *Long Stay* = **24,26%**) dengan 10 fitur klinis-operasional (*69 dimensi one-hot*).

| Model | AUC-ROC | AUC-PR | Accuracy | Precision (+) | Recall (+) | F1-Score (+) | Waktu Latih |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Logistic Regression (MLlib) | 0,8355 | 0,6017 | 0,8061 | 0,6524 | 0,4300 | 0,5183 | 18,28 dtk |
| Random Forest Classifier (MLlib) | 0,8378 | 0,6200 | 0,8051 | 0,6931 | 0,3528 | 0,4676 | 54,85 dtk |

![Evaluasi Model MLlib dan Feature Importance](../docs/figures/fig7_ml_performance.png)

## Bab 8. Visualisasi (Tahap 8)

### 8.1 Rancangan Dashboard

Dashboard interaktif dibangun menggunakan **Streamlit dan Plotly** (`dashboard/app.py`) dengan membaca *serving layer* berukuran ringkas (< 1 MB) agar responsif secara lokal maupun melalui Streamlit Community Cloud (tautan: `[TAUTAN DASHBOARD STREAMLIT CLOUD]`).

![Pratinjau Dashboard Bagian 1](../docs/figures/fig8_dashboard_preview_overview.png)

![Pratinjau Dashboard Bagian 2](../docs/figures/fig8_dashboard_preview_diagnostic.png)

| No | Visual | Jenis Grafik | Alasan Pemilihan | Sumber Analisis |
| :--- | :--- | :--- | :--- | :--- |
| V1 | Beban Biaya & Volume Kasus per Wilayah | Horizontal Bar Chart | Memudahkan perbandingan peringkat 8 wilayah HSA yang namanya panjang secara jelas. | A1 |
| V2 | Rata-rata LOS Menurut Kelompok Usia & Gender | Grouped Bar Chart | Membandingkan pola durasi rawat pria vs wanita lintas lima kelompok usia. | A2 |
| V3 | Top 15 Kategori Diagnosis Utama (APR MDC) | Horizontal Bar + Skala Warna | Menampilkan peringkat beban biaya diagnosis terbesar sekaligus intensitas biaya per kasus. | A3 |
| V4 | Komposisi Tipe Admisi & Pembayar Utama | Donut Chart & Bar Chart | Menunjukkan porsi kategori admisi dan sumber pembiayaan paling dominan. | A4 |
| V5 | Matriks Keparahan x Risiko Mortalitas | Heatmap Interaktif | Memvisualisasikan eskalasi LOS dan % kematian pada kombinasi dua skala ordinal. | A5 |
| V6 | Dampak Jalur Masuk IGD vs Non-IGD | Grouped Bar Chart | Menonjolkan selisih proporsi Long Stay pasien IGD pada tiap tingkat keparahan. | A6 |
| V7 | Disparitas Efisiensi Biaya (CCR vs Biaya/Hari) | Bubble Scatter Plot | Memetakan hubungan CCR, biaya harian, kelas wilayah, dan volume kasus sekaligus. | A7 |
| V8 | Benchmarking Rumah Sakit vs Rata-rata Wilayah | Scatter Plot + Tabel Peringkat | Menyorot rumah sakit berdeviasi biaya tinggi/rendah dibandingkan rata-rata HSA-nya. | A8 |

### 8.2 Filter dan Interaktivitas

Dashboard dilengkapi **enam filter sidebar multi-pilih** (`Wilayah Layanan HSA`, `Kelas Wilayah`, `Tipe Admisi`, `Kelompok Usia`, `Tingkat Keparahan`, dan `Sumber Pembayaran Utama`) serta indikator sampel aktif dinamis (`n` dari total populasi) dan tombol pilihan metrik heatmap (`LOS` vs `% Mortalitas`), sehingga pengambil keputusan dapat melakukan *drill-down* ke subpopulasi spesifik secara langsung.

## Bab 9. Pemanfaatan Hasil (Tahap 9)

### 9.1 Insight Utama

| No | Temuan | Bukti (angka / visual) | Makna atau Penyebab | Rekomendasi |
| :--- | :--- | :--- | :--- | :--- |
| 1 | 1. Konsentrasi beban biaya di New York City | NYC mencakup 44,51% volume kasus (946.059) dan USD 26,465 miliar biaya aktual (A1, V1). | Kepadatan penduduk tinggi dan konsentrasi pusat rujukan spesialistik tersier menaikkan volume dan biaya per episode. | Terapkan koordinasi rujukan regional dan ekspansi layanan rawat jalan/perawatan rumah (home health) pasca-stabilisasi di NYC. |
| 2 | 2. Tingkat keparahan klinis adalah pendorong utama Long Stay | Kasus Extreme mencatat rata-rata LOS 13,60 hari (biaya USD 59.360) vs Minor 2,87 hari (A5, V5). | Komplikasi multi-organ dan risiko mortalitas tinggi membutuhkan perawatan intensif serta prosedur bedah kompleks berkepanjangan. | Aktifkan tim *case management* sejak hari ke-1 bagi pasien APR Severity >= 3 untuk menyiapkan rencana pemulangan dini. |
| 3 | 3. Beban tinggi jalur masuk IGD terhadap kapasitas rawat inap | Sebanyak 62,68% seluruh rawat inap masuk melalui IGD (A6, V6). | Ketergantungan pasien pada IGD sebagai pintu masuk utama memperberat kepadatan ruang perawatan akut. | Perkuat akses klinik layanan primer dan unit observasi cepat IGD untuk mencegah admisi rawat inap yang tidak perlu. |
| 4 | 4. Dominasi penyakit sirkulasi, infeksi & pembiayaan publik | Top diagnosis DISEASES AND DISORDERS OF THE CIRCULATORY SYSTEM menyerap USD 7,328 miliar; Emergency (Medicare) menjadi segmen terbesar sebanyak 678.119 kasus (A3–A4, V3–V4). | Penuaan demografis (70+ tahun), penyakit kardiovaskular, dan gelombang infeksi sistemik/respirasi menekan anggaran Medicare & Medicaid. | Fokuskan program manajemen penyakit kronis dan pencegahan readmisi bagi peserta Medicare/Medicaid. |
| 5 | 5. Disparitas tajam antar-rumah sakit dalam satu wilayah | Helen Hayes Hospital berdeviasi +166,15% biaya di atas rata-rata HSA-nya, berbanding terbalik dengan SJRH - Park Care Pavilion (-80,66%) (A8, V8). | Perbedaan tipe layanan (misalnya RS rehabilitasi khusus seperti Helen Hayes Hospital dan RS rujukan akademik tersier) serta variasi struktur biaya tetap dibanding RS komunitas. | Lakukan audit jalur klinis (*clinical pathway*) dan perbandingan tarif antarfasilitas dengan case-mix sebanding. |
| 6 | 6. Efektivitas arsitektur Parquet terpartisi & prediksi MLlib | Parquet terpartisi mempercepat query 5,51x (10,76x cached) dengan hemat I/O 93,43%; Random Forest mencapai AUC-ROC 0,8378 (Bab 7.3–7.4). | Penyimpanan kolumnar terpartisi memangkas pembacaan blok tidak relevan, sementara fitur klinis-admisi prediktif terhadap durasi rawat. | Integrasikan model skor risiko Long Stay ke sistem informasi admisi RS serta gunakan standar Parquet untuk analitik rutin. |

### 9.2 Jawaban atas Pertanyaan Analisis

| Pertanyaan | Jawaban Singkat Berbasis Data |
| :--- | :--- |
| Q1 | Dari 2.125.365 kasus bersih di 8 HSA, rata-rata LOS adalah 5,76 hari (24,20% Long Stay) dengan total biaya aktual USD 46,67 miliar; beban tertinggi terpusat di New York City (44,51%), kelompok usia >= 50 tahun, serta diagnosis sirkulasi dan infeksi/respirasi. |
| Q2 | Pemicu utama lonjakan LOS dan biaya adalah tingkat keparahan APR Severity Extreme (LOS 13,60 hari) dan risiko mortalitas tinggi, jalur masuk IGD (62,68% kasus), serta disparitas markup/CCR antara wilayah Urban Metro dan Rural-Upstate. |
| Q3 | Analisis *Window Function* terhadap 169 RS mengidentifikasi deviasi biaya ekstrem mulai -80,66% hingga +166,15% dibanding rata-rata HSA; model Random Forest PySpark MLlib mampu memprediksi risiko *Long Stay* dengan AUC-ROC 0,8378 (Logistic Regression: 0,8355). |

### 9.3 Rekomendasi Tindakan

1. **Manajemen Rumah Sakit (Direktur Medis & Kepala IGD):** Menerapkan sistem peringatan dini *Long Stay* berbasis skor keparahan dan usia saat admisi serta mengoptimalkan protokol *step-down care* untuk pasien IGD agar mempercepat perputaran tempat tidur.
2. **Regulator Kesehatan (NYSDOH):** Memanfaatkan *benchmarking* deviasi biaya antarfasilitas berstandar wilayah (A8) untuk menyusun insentif efisiensi dan mengarahkan subsidi penguatan fasilitas *Rural-Upstate*.
3. **Penjamin / Asuransi (Medicare, Medicaid, Komersial):** Mendorong skema pembayaran berbasis nilai (*value-based bundled payment*) dan evaluasi struktur markup tagihan pada segmen diagnosis berbiaya tertinggi.

### 9.4 Keterbatasan dan Pengembangan

Keterbatasan utama proyek ini meliputi: (a) sensor kanan nilai `length_of_stay` pada `'120 +'` hari sehingga episode rawat sangat panjang terpotong pada 120 hari; (b) tidak tersedianya tanggal admisi/pemulangan harian akibat de-identifikasi HIPAA sehingga analisis musiman bulanan tidak dapat dilakukan; dan (c) penggunaan atribut `apr_severity_of_illness_code` dan `apr_mdc_description` pada model MLlib mengandung unsur *retrospective coding* yang umumnya ditetapkan lengkap saat pemulangan pasien. Pengembangan selanjutnya disarankan menggabungkan data multi-tahun (2019–2023) untuk analisis tren longitudinal lintas pandemi serta melatih model prospektif khusus fitur saat admisi awal.

### 9.5 Refleksi Etika

Meskipun data SPARCS sudah teranonimisasi HIPAA, penggabungan metrik biaya dan rasio demografis berisiko menimbulkan bias interpretasi apabila rumah sakit rujukan publik berpasien rentan sosial-ekonomi disamakan begitu saja dengan rumah sakit elektif swasta tanpa penyesuaian *case-mix*. Seluruh kode di repository disimpan tanpa kredensial apa pun dan tidak menyertakan informasi pribadi pasien.

## Daftar Pustaka

1. Agency for Healthcare Research and Quality (AHRQ). (2023). *Clinical Classifications Software Refined (CCSR) for ICD-10-CM Diagnoses and Procedures*. U.S. Department of Health and Human Services. https://hcup-us.ahrq.gov/toolssoftware/ccsr/ccs_refined.jsp
2. Apache Software Foundation. (2024). *Apache Parquet Documentation: File Format and Compression*. https://parquet.apache.org/docs/
3. Apache Software Foundation. (2024). *Apache Spark 3.5.3 Documentation: Spark SQL, DataFrames, and MLlib Guide*. https://spark.apache.org/docs/3.5.3/
4. Erl, T., Khattak, W., & Buhler, P. (2016). *Big Data Fundamentals: Concepts, Drivers & Techniques*. Prentice Hall.
5. Karau, H., Konwinski, A., Wendell, P., & Zaharia, M. (2020). *Learning Spark: Lightning-Fast Data Analytics* (2nd ed.). O'Reilly Media.
6. New York State Department of Health (NYSDOH). (2023). *Hospital Inpatient Discharges (SPARCS De-Identified): 2021 Dataset & Data Dictionary*. Health Data NY. https://health.data.ny.gov/Health/Hospital-Inpatient-Discharges-SPARCS-De-Identified/tg3i-cinn

## Lampiran

### Lampiran A. Tautan dan Langkah Reproduksi

| Item | Isi |
| :--- | :--- |
| Repository GitHub | [TAUTAN REPOSITORY GITHUB PRIBADI] |
| Dashboard | [TAUTAN DASHBOARD STREAMLIT CLOUD] (lokal: `streamlit run dashboard/app.py`) |
| Video demo | [TAUTAN VIDEO DEMO 3 MENIT] |
| Langkah menjalankan ulang | `conda env create -f environment.yml` → `python scripts/stage3_acquire_and_filter.py` → `python scripts/stage4_extract_and_store.py` → `python scripts/stage5_validate_and_clean.py` → `python scripts/stage6_aggregate_and_represent.py` → `python scripts/stage7_analyze_and_optimize.py` → `python scripts/generate_report_figures.py` → `streamlit run dashboard/app.py` |

### Lampiran B. Log Pengerjaan Individu

| Tanggal | Tahap | Aktivitas | Bukti (Commit / Output) |
| :--- | :--- | :--- | :--- |
| 2026-12-06 | Git Log | chore: inisialisasi struktur proyek dan konfigurasi PySpark lokal | Commit `d1c35b9` |
| 2026-12-06 | Git Log | docs(tahap-1): evaluasi kasus, pertanyaan analisis, KPI, dan justifikasi Big Data | Commit `59ab324` |
| 2026-12-06 | Git Log | docs(tahap-2): identifikasi sumber data, bukti 5V, data dictionary 33 kolom, dan aspek legal | Commit `728214e` |
| 2026-12-06 | Git Log | feat(tahap-3): skrip akuisisi otomatis SPARCS 2021, checksum SHA-256, dan log akuisisi | Commit `2d45665` |
| 2026-12-06 | Git Log | feat(tahap-4): ekstraksi Raw Parquet, skema PySpark, dan diagram arsitektur 3 lapis | Commit `2b550ca` |
| 2026-12-06 | Git Log | feat(tahap-5): validasi kualitas data, pembersihan PySpark, dan log metrik sebelum-sesudah | Commit `b9c0273` |
| 2026-12-06 | Git Log | feat(tahap-6): fitur turunan, integrasi tabel referensi HSA, tabel analitik terpartisi, dan serving layer | Commit `d3ffc20` |
| 2026-12-06 | Git Log | feat(tahap-7): 8 analisis Spark SQL, benchmark optimasi CSV vs Parquet, dan model PySpark MLlib | Commit `d950588` |
| 2026-12-06 | Git Log | feat(tahap-8): dashboard interaktif Streamlit dan Plotly (8 visualisasi + 6 filter) | Commit `6138b58` |
| 2026-12-06 | Tahap 9 | Penyusunan laporan akhir (Bab 1-9, Lampiran A-D) dan README | `report/laporan_big_data_sparcs2021.docx` |

### Lampiran C. Pernyataan Integritas Akademik

Saya menyatakan project ini saya kerjakan sendiri, seluruh sumber dirujuk dengan benar, dan penggunaan alat bantu AI (jika ada) saya cantumkan di bawah ini beserta bagian yang dibantu.

- **Penggunaan AI:** Ada — menggunakan asisten AI (Antigravity / Google DeepMind) sebagai alat bantu teknis dalam penyusunan struktur skrip PySpark/SQL, perancangan antarmuka dashboard Streamlit/Plotly, serta penyuntingan bahasa laporan berdasarkan hasil eksekusi aktual pada lingkungan lokal; seluruh pemilihan dataset, validasi hasil, dan verifikasi pemahaman untuk presentasi dilakukan secara mandiri.
- **Tanda tangan:** `[NAMA LENGKAP & TANDA TANGAN]`

### Lampiran D. Checklist Sebelum Pengumpulan

- [x] Dataset memenuhi syarat volume (>= 500.000 baris atau 500 MB) dan siap/terdaftar di dosen
- [x] Bab 1 sampai 9 lengkap sesuai urutan tahap
- [x] Data mentah tidak diubah (terverifikasi SHA-256); seluruh perubahan ada di log cleaning
- [x] Satuan konsisten (hari & USD) dan metrik kualitas data sebelum-sesudah tersedia
- [x] Minimal 8 analisis (A1–A8) dengan metrik performa + nilai tambah MLlib
- [x] Dashboard interaktif memiliki 8 visual dan 6 filter dinamis
- [x] Minimal 5 insight dengan angka yang dapat ditelusuri ke Bab 7
- [x] Repository berisi README, kode, dan commit bertahap; tanpa kredensial
- [x] Semua teks petunjuk template sudah dihapus
