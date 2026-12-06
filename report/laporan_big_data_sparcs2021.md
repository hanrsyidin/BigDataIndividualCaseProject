# LAPORAN PROYEK INDIVIDU ANALISIS BIG DATA

**ANALISIS POLA LAMA RAWAT INAP, EFISIENSI BIAYA RUMAH SAKIT, DAN FAKTOR RISIKO KLINIS PADA DATA PASIEN RAWAT INAP NEW YORK (SPARCS 2021) MENGGUNAKAN PYSPARK DAN STREAMLIT**

- **Disusun oleh:** Ahmad Farhan Rasyidin (09021282328084)
- **Program Studi:** S1 Teknik Informatika, Fakultas Ilmu Komputer, Universitas Sriwijaya
- **Tahun:** 2026 (7 Desember 2026)

## IDENTITAS PROYEK DAN RINGKASAN EKSEKUTIF

| Aspek | Keterangan |
| :--- | :--- |
| **Judul Project** | Analisis Pola Lama Rawat Inap, Efisiensi Biaya Rumah Sakit, dan Faktor Risiko Klinis pada Data Pasien Rawat Inap New York (SPARCS 2021) Menggunakan PySpark dan Streamlit |
| **Nama dan NIM** | Ahmad Farhan Rasyidin / 09021282328084 |
| **Program Studi / Fakultas** | S1 Teknik Informatika / Fakultas Ilmu Komputer |
| **Perguruan Tinggi** | Universitas Sriwijaya |
| **Dataset** | Hospital Inpatient Discharges (SPARCS De-Identified): 2021 — New York State Department of Health (Health Data NY) (`tg3i-cinn`) |
| **Jalur Teknologi** | B (Python 3.11 + OpenJDK 17 + PySpark 3.5.3 + Apache Parquet + Spark SQL + MLlib + Plotly & Streamlit) |
| **Tautan Repository GitHub** | https://github.com/hanrsyidin/BigDataIndividualCaseProject |
| **Tautan Dashboard** | [TAUTAN DASHBOARD STREAMLIT CLOUD] |
| **Tanggal Pengumpulan** | 7 Desember 2026 |

### Ringkasan Eksekutif

Pengendalian lama rawat inap (*Length of Stay* / LOS) dan efisiensi pembiayaan terhadap tagihan (*Cost-to-Charge Ratio* / CCR) merupakan tantangan strategis layanan rumah sakit modern. Proyek ini mengolah **2.135.260 baris** data pemulangan pasien rawat inap Negara Bagian New York tahun 2021 (**831,14 MB**, 33 atribut) dari portal resmi *Health Data NY* (`tg3i-cinn`) menggunakan Jalur B berbasis **PySpark 3.5.3**, arsitektur *medallion* tiga lapis **Apache Parquet (Snappy)** terpartisi wilayah layanan (*Hospital Service Area* / HSA), pengayaan tabel referensi populasi Sensus AS 2020, delapan kueri **Spark SQL**, pemodelan **PySpark MLlib**, dan dashboard interaktif **Streamlit–Plotly**.

Analisis terhadap **2.125.365 episode bersih** (retensi **99,54%**) menghasilkan tiga simpulan kunci: (1) total biaya aktual mencapai **USD 46,67 miliar** (tagihan kotor **USD 155,25 miliar**) dengan rata-rata LOS **5,76 hari** dan proporsi *Long Stay* (>= 7 hari) **24,20%**, di mana **New York City** menyumbang **44,51%** volume kasus; (2) tingkat keparahan *Extreme* memicu eskalasi LOS hingga **13,60 hari** dan biaya **USD 59.360** dibanding kategori *Minor* (**2,87 hari**, **USD 10.872**), sementara **62,68%** pasien masuk melalui IGD; serta (3) Parquet terpartisi mempercepat kueri **5,51x** (**10,76x** dengan *caching*) dengan reduksi I/O disk **93,43%**, dan model **Random Forest MLlib** memprediksi risiko *Long Stay* dengan **AUC-ROC 0,8378**.

## BAB I PENDAHULUAN

### 1.1. Latar Belakang

Layanan rawat inap rumah sakit merupakan komponen penyerap anggaran terbesar dalam ekosistem pelayanan kesehatan. Melalui program Statewide Planning and Research Cooperative System (SPARCS), New York State Department of Health (NYSDOH) mempublikasikan catatan episode pemulangan pasien yang melampaui dua juta baris per tahun. Peningkatan lama rawat inap (*Length of Stay* / LOS) mempersempit ketersediaan tempat tidur, memicu antrean pada Instalasi Gawat Darurat (IGD), dan mendorong eskalasi biaya operasional. Selain itu, kesenjangan antara tarif tagihan (*Total Charges*) dan biaya aktual (*Total Costs*) antarkelas wilayah urban–rural serta antarsumber pembayar memerlukan pemrosesan Big Data terdistribusi agar faktor pendorongnya dapat dipetakan secara presisi.

### 1.2. Rumusan Masalah dan Pertanyaan Analisis

Tabel I-1 merangkum pertanyaan analitik yang menjadi acuan perancangan kueri Spark SQL, model prediktif, dan visualisasi dashboard.

| Kode | Pertanyaan Analisis | KPI / Metrik Utama | Jenis Analisis |
| :--- | :--- | :--- | :--- |
| Q1 | Bagaimana sebaran volume kasus, lama rawat inap (LOS), total tagihan, dan biaya aktual menurut wilayah layanan (HSA), kelompok demografi, diagnosis utama (APR MDC), tipe admisi, serta pembayar utama? | Total Kasus, Kasus/100 ribu Penduduk, Avg & Median LOS, Total & Avg Charges/Costs (USD) | Deskriptif |
| Q2 | Faktor klinis dan operasional apa (APR Severity, risiko mortalitas, jalur IGD, sumber pembayar, kelas wilayah) yang memicu *Long Stay* (>= 7 hari) dan disparitas rasio efisiensi biaya (CCR)? | % *Long Stay*, *Cost-to-Charge Ratio* (CCR), *Markup Ratio*, Biaya/Hari (USD), % IGD, % Mortalitas | Diagnostik |
| Q3 | Rumah sakit mana yang memiliki deviasi biaya paling ekstrem dibanding rata-rata wilayahnya, serta seberapa akurat PySpark MLlib memprediksi risiko *Long Stay* (>= 7 hari)? | Deviasi Biaya % vs Rata-rata HSA (*Window Function*), AUC-ROC, AUC-PR, Accuracy, F1-Score | Diagnostik Lanjutan & Prediktif |

### 1.3. Tujuan dan Manfaat

Proyek ini bertujuan membangun pipeline analitik Big Data terpadu tiga lapis (*Raw -> Clean -> Analytics*) berbasis PySpark dan Apache Parquet, mengukur percepatan eksekusi hasil optimasi penyimpanan, mengeksekusi delapan analisis Spark SQL beserta pemodelan risiko *Long Stay* di MLlib, serta menyajikan dashboard interaktif Streamlit/Plotly. Manfaat strategisnya mencakup dukungan perencanaan kapasitas tempat tidur bagi manajemen rumah sakit, pemetaan ketimpangan efisiensi layanan urban–rural bagi regulator NYSDOH, dan penyusunan skema pembiayaan berbasis nilai bagi penjamin layanan kesehatan.

### 1.4. Justifikasi Pendekatan Big Data

| Pertimbangan | Penjelasan |
| :--- | :--- |
| Ukuran data dan laju pertumbuhan | Dataset SPARCS 2021 terdiri atas **2.135.260 baris** bervolume **831,14 MB** (33 kolom) pada satu tahun kalender; akumulasi multi-tahun melampaui puluhan juta catatan (> 5 GB). |
| Keterbatasan alat konvensional | Perangkat lunak spreadsheet seperti Excel dibatasi 1.048.576 baris sehingga gagal memuat separuh dataset, sementara Pandas *single-thread* berisiko membebani RAM saat parsing, `JOIN`, dan pelatihan model jutaan baris. |
| Manfaat platform yang dipilih | **PySpark 3.5.3** memproses data paralel multi-core melalui *Catalyst Optimizer*, **Apache Parquet (Snappy)** terpartisi mendukung *column & partition pruning*, dan **MLlib** melatih model klasifikasi langsung pada data terdistribusi. |
| Kelayakan biaya (zero-cost lokal & cloud) | Seluruh ekosistem Jalur B bersifat *open-source* dengan biaya komputasi **$0** tanpa batasan kuota harian, serta menghasilkan *serving layer* ringkas (**2,531 MB**) siap *deploy* pada Streamlit Community Cloud. |

### 1.5. Batasan Masalah dan Sistematika Penulisan

Ruang lingkup analisis dibatasi pada data pemulangan rawat inap tahun kalender **2021** di seluruh rumah sakit berlisensi Negara Bagian New York (`tg3i-cinn`) tanpa penarikan data eksternal yang berpotensi melanggar de-identifikasi HIPAA. Sistematika laporan disusun mengikuti format lima bab akademik Universitas Sriwijaya yang mengintegrasikan seluruh sembilan tahap Siklus Analitik Big Data: **Bab I Pendahuluan** (Tahap 1 Evaluasi Kasus), **Bab II Kajian Literatur** (landasan teori dan teknologi), **Bab III Metodologi Analisis Big Data** (Tahap 2 Identifikasi, Tahap 3 Akuisisi, Tahap 4 Ekstraksi/Penyimpanan, Tahap 5 Pembersihan, dan Tahap 6 Integrasi/Representasi), **Bab IV Hasil dan Analisis** (Tahap 7 Spark SQL, Optimasi & MLlib, Tahap 8 Dashboard Visual, serta Tahap 9.1–9.2 Sintesis Insight), dan **Bab V Kesimpulan dan Saran** (Tahap 9.3–9.5 Rekomendasi, Keterbatasan, & Etika).

## BAB II KAJIAN LITERATUR

### 2.1. Siklus Analitik Big Data dan Karakteristik 5V

Analisis Big Data dalam konteks perusahaan maupun layanan publik menuntut tahapan terstruktur mulai dari evaluasi kebutuhan bisnis, identifikasi sumber data, akuisisi dan penyaringan, ekstraksi ke penyimpanan kolumnar, validasi serta pembersihan, agregasi dan pengayaan fitur, analisis statistik/prediktif, visualisasi, hingga pemanfaatan hasil keputusan (Erl et al., 2016). Secara konseptual, kompleksitas Big Data diukur melalui lima dimensi utama (*5V*): *Volume* (skala baris dan ukuran berkas melampaui batas perangkat konvensional), *Velocity* (laju pembentukan atau pembaruan berkala), *Variety* (keragaman tipe pengenal, teks klinis terstandar, ordinal, biner, dan finansial), *Veracity* (kehadiran duplikat, nilai kosong bersyarat, dan anomali sensor), serta *Value* (kemampuan mengonversi rekaman mentah menjadi wawasan operasional).

### 2.2. Pemrosesan Terdistribusi Apache Spark, PySpark, dan MLlib

**Apache Spark** merupakan mesin komputasi terdistribusi berbasis memori yang dirancang untuk memproses beban kerja analitik skala besar secara paralel (Karau et al., 2020). Antarmuka Python **PySpark** menggabungkan kemudahan ekspresi sintaks Python dengan eksekusi terkompilasi pada Java Virtual Machine (JVM) melalui mekanisme *Catalyst Optimizer* dan *Tungsten Execution Engine* pada Spark SQL (Apache Software Foundation, 2024b). Selain agregasi relasional dan *Window Function*, modul **PySpark MLlib** menyediakan *pipeline* pemelajaran mesin terdistribusi seperti `StringIndexer`, `OneHotEncoder`, `VectorAssembler`, `LogisticRegression`, dan `RandomForestClassifier` yang mampu berlatih langsung di atas jutaan baris tanpa memerlukan ekspor ulang ke pustaka *single-node*.

### 2.3. Format Penyimpanan Kolumnar Apache Parquet dan Arsitektur Medallion

Pemisahan lapisan penyimpanan menggunakan pendekatan *medallion* (**Raw → Clean → Analytics** beserta **Serving Layer**) menjamin garis keturunan data (*data lineage*) tetap terjaga dan audit kualitas data dapat direproduksi ulang. **Apache Parquet** menyimpan data berorientasi kolom (*columnar storage*) lengkap dengan metadata statistik nilai minimum, maksimum, dan kamus encoding di setiap blok baris (Apache Software Foundation, 2024a). Ketika dipadukan dengan kompresi **Snappy** dan strategi partisi direktori (*partitioning*) pada atribut selektivitas tinggi seperti wilayah layanan rumah sakit, mesin kueri dapat melakukan *partition pruning* dan *column pruning* sehingga volume pembacaan disk menurun drastis.

### 2.4. Analitik Data Layanan Kesehatan (SPARCS, CCSR, APR-DRG) dan Visualisasi Interaktif

Dataset **SPARCS** yang dikelola NYSDOH merekam pemulangan rawat inap rumah sakit dengan standar klasifikasi diagnosis dan prosedur **Clinical Classifications Software Refined (CCSR)** yang dikembangkan oleh Agency for Healthcare Research and Quality (AHRQ, 2023) serta pengelompokan **All Patient Refined Diagnosis Related Groups (APR-DRG)** untuk mengukur tingkat keparahan penyakit dan risiko kematian pasien secara klinis (NYSDOH, 2023). Untuk memenuhi regulasi privasi **HIPAA**, publikasi data mengalami de-identifikasi melalui penghapusan tanggal harian, penyensoran kode pos 3 digit, dan pembatasan lama rawat maksimal pada label `'120 +'`. Di lapisan presentasi akhir, kubus agregasi berukuran ringkas dihubungkan dengan **Plotly** (Plotly Technologies Inc., 2024) dan kerangka kerja web **Streamlit** (Streamlit Inc., 2024) guna menyediakan eksplorasi interaktif berlatensi rendah.

## BAB III METODOLOGI ANALISIS BIG DATA

### 3.1. Identifikasi Sumber Data dan Bukti 5V (Tahap 2)

Identifikasi awal memastikan keabsahan sumber data, kelayakan skala Big Data, pemetaan kamus atribut, serta kepatuhan privasi sebelum proses ekstraksi dijalankan.

| Aspek | Keterangan |
| :--- | :--- |
| Nama dataset | Hospital Inpatient Discharges (SPARCS De-Identified): 2021 |
| Penyedia dan tautan resmi | New York State Department of Health (Health Data NY) (https://health.data.ny.gov/Health/Hospital-Inpatient-Discharges-SPARCS-De-Identified/tg3i-cinn) |
| Lisensi dan ketentuan | Open Data Publik Pemerintah Negara Bagian New York (De-Identified Public Use File; bebas riset tanpa upaya re-identifikasi) |
| Rentang waktu & cakupan | Tahun kalender pemulangan 2021; seluruh rumah sakit berlisensi di 8 Health Service Area (HSA) New York |
| Format & struktur | Berkas datar CSV standar RFC 4180; tabular terstruktur **33 kolom** |

| Dimensi 5V | Bukti Empiris pada Dataset SPARCS 2021 | Status |
| :--- | :--- | :--- |
| Volume | **2.135.260 baris** dengan ukuran berkas mentah **831,14 MB** (792,64 MiB) — melampaui ambang minimal 500.000 baris atau 500 MB. | Memenuhi |
| Velocity | Pemutakhiran *batch* tahunan hasil agregasi pelaporan pemulangan pasien harian ratusan rumah sakit berlisensi NYSDOH. | Memenuhi |
| Variety | **33 atribut** heterogen: pengenal fasilitas, kategorikal demografi, kode standar klinis (CCSR, APR-DRG, APR-MDC), skor ordinal, penanda biner IGD, sensor teks `'120 +'`, serta nilai finansial USD. | Memenuhi |
| Veracity | Ditemukan tingkat kekosongan sel keseluruhan awal **8,59%** (atribut bersyarat & redaksi privasi), **1.575 baris** berformat `'120 +'`, duplikat eksak, serta anomali keparahan/biaya. | Memenuhi |
| Value | Menyediakan dasar empiris pengendalian *Length of Stay*, alokasi sumber daya IGD, *benchmarking* efisiensi biaya RS, serta model prediksi *Long Stay*. | Memenuhi |

Tabel III-3 memetakan profil skema lengkap 33 atribut sumber beserta tipe data target pada pipeline PySpark:

| No | Nama Kolom | Tipe Data (Raw -> Target) | Deskripsi | Contoh Nilai |
| :--- | :--- | :--- | :--- | :--- |
| 1 | `Hospital Service Area` | String / Kategorikal | Wilayah layanan kesehatan Negara Bagian New York (8 HSA). | `New York City, Hudson Valley` |
| 2 | `Hospital County` | String / Kategorikal | Kabupaten/county lokasi rumah sakit. | `Bronx, Manhattan` |
| 3 | `Operating Certificate Number` | String / ID | Nomor sertifikat operasional fasilitas dari NYSDOH. | `7000006, 7002001` |
| 4 | `Permanent Facility Id` | String / ID | Kode pengenal permanen fasilitas rumah sakit. | `001169, 001168` |
| 5 | `Facility Name` | String / Kategorikal | Nama lengkap rumah sakit tempat pasien dirawat. | `Montefiore Medical Center - Henry & ` |
| 6 | `Age Group` | String / Ordinal | Kelompok usia pasien (0 to 17 s.d. 70 or Older). | `70 or Older, 50 to 69` |
| 7 | `Zip Code - 3 digits` | String / Geografis | Tiga digit awal kode pos domisili pasien (anonimisasi HIPAA). | `104, 105` |
| 8 | `Gender` | String / Kategorikal | Jenis kelamin pasien (M, F, atau U). | `M, F` |
| 9 | `Race` | String / Kategorikal | Kategori ras pasien yang dilaporkan. | `Other Race, White` |
| 10 | `Ethnicity` | String / Kategorikal | Status etnis Hispanik / Non-Hispanik pasien. | `Spanish/Hispanic, Not Span/Hispanic` |
| 11 | `Length of Stay` | String -> Integer | Lama rawat inap dalam hari (nilai >= 120 disensor menjadi '120 +'). | `27, 4` |
| 12 | `Type of Admission` | String / Kategorikal | Jenis admisi masuk (Emergency, Urgent, Elective, Newborn, Trauma). | `Emergency, Newborn` |
| 13 | `Patient Disposition` | String / Kategorikal | Status pemulangan pasien (mis. Home, Transfer, Expired). | `Home w/ Home Health Services, Home o` |
| 14 | `Discharge Year` | String -> Integer | Tahun kalender pemulangan pasien (2021). | `2021` |
| 15 | `CCSR Diagnosis Code` | String / Kode Klinis | Kode kategori diagnosis utama standar AHRQ CCSR. | `INF012, NVS005` |
| 16 | `CCSR Diagnosis Description` | String / Klinis | Deskripsi diagnosis utama menurut klasifikasi AHRQ CCSR. | `COVID-19, Multiple sclerosis` |
| 17 | `CCSR Procedure Code` | String / Kode Klinis | Kode prosedur tindakan medis utama standar AHRQ CCSR. | `OTR004, PGN003` |
| 18 | `CCSR Procedure Description` | String / Klinis | Deskripsi prosedur medis utama menurut AHRQ CCSR. | `ISOLATION PROCEDURES, CESAREAN SECTI` |
| 19 | `APR DRG Code` | String / Kode DRG | Kode All Patient Refined Diagnosis Related Group (3M). | `137, 043` |
| 20 | `APR DRG Description` | String / Klinis | Deskripsi kelompok diagnosis dan prosedur APR-DRG. | `MAJOR RESPIRATORY INFECTIONS AND INF` |
| 21 | `APR MDC Code` | String / Kode MDC | Kode Major Diagnostic Category (kategori sistem organ utama). | `04, 01` |
| 22 | `APR MDC Description` | String / Klinis | Deskripsi kelompok diagnosis utama (APR MDC). | `DISEASES AND DISORDERS OF THE RESPIR` |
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

**Aspek Legal dan Etika:** Seluruh catatan SPARCS telah mengalami de-identifikasi oleh NYSDOH sesuai standar **HIPAA** (tanpa nama pasien, nomor rekam medis, tanggal admisi/pemulangan eksak, serta pembatasan kode pos menjadi 3 digit). Proyek ini menjaga kepatuhan etika dengan tidak melakukan upaya re-identifikasi individu.

### 3.2. Akuisisi dan Penyaringan Awal Data (Tahap 3)

| Langkah / Aspek | Rincian Eksekusi & Hasil Terverifikasi |
| :--- | :--- |
| Metode akuisisi | Unduhan terprogram (*streaming HTTP GET*) via `scripts/stage3_acquire_and_filter.py` langsung dari endpoint export resmi Socrata (`tg3i-cinn`) |
| Tanggal akuisisi & ukuran | `2026-12-06T17:51:44+07:00` — 1 berkas CSV (`sparcs_2021_raw.csv`) sebesar **831,14 MB** (831.143.241 bytes) |
| Integritas SHA-256 | `795b18fb2c91d43637214a754acd15a4ebdcda370558581676e08c809f517ff8` |
| Verifikasi awal cakupan (`Discharge Year == 2021`) | Sebelum: **2.135.260 baris** -> Sesudah: **2.135.260 baris** (0 baris dibuang; retensi 33 kolom utuh untuk audit) |

### 3.3. Ekstraksi dan Arsitektur Penyimpanan Tiga Lapis (Tahap 4)

Seluruh pemrosesan dirancang mengikuti arsitektur *medallion* tiga lapis (**Raw → Clean → Analytics**) ditambah **Serving Layer** ringkas untuk dashboard interaktif (`scripts/stage4_extract_and_store.py`).

![Arsitektur Pipeline Big Data Tiga Lapis SPARCS 2021](../docs/architecture_diagram.png)

| Lapisan | Lokasi Direktori | Format | Ukuran | Partisi / Clustering |
| :--- | :--- | :--- | ---: | :--- |
| Raw (CSV sumber) | `data/raw/sparcs_2021_raw.csv` | CSV | 831,14 MB | Berkas tunggal utuh tidak diubah |
| Raw (Parquet ekstrak) | `data/raw/sparcs_2021_raw.parquet` | Parquet (Snappy) | 64,92 MB | 12 partisi internal Spark (hemat **92,19%**) |
| Clean (bersih) | `data/clean/sparcs_2021_clean.parquet` | Parquet (Snappy) | 61,61 MB | Partisi `hospital_service_area` (8 partisi) |
| Analytics (analitik) | `data/analytics/sparcs_2021_analytics.parquet` | Parquet (Snappy) | 121,16 MB | Partisi HSA + *Sort* (`apr_severity_of_illness_code`, `type_of_admission`) |
| Serving (dashboard) | `data/serving/*.parquet` | Parquet | 2,531 MB | 8 berkas (4 kubus Stage 6 + 4 tabel ringkas Stage 7) |

![Bukti Skema PySpark dan Verifikasi Baris Raw Parquet](../docs/figures/stage4_schema_proof.png)

**Alasan Pemilihan Format dan Platform:** Format kolumnar **Apache Parquet (Snappy)** memangkas ukuran penyimpanan hingga **92,19%** dibanding CSV mentah sekaligus mengaktifkan *column pruning* serta *predicate pushdown* melalui statistik min/max tiap blok data. Pemrosesan memakai **PySpark lokal** di atas Parquet terpartisi memberi eksekusi paralel multi-core tanpa kerumitan operasional klaster HDFS terpisah, namun tetap portabel 100% ke klaster Spark terdistribusi.

### 3.4. Validasi Kualitas dan Pembersihan Data (Tahap 5)

Pemindaian awal pada **2.135.260 baris** oleh `scripts/stage5_validate_and_clean.py` mendeteksi tingkat sel kosong keseluruhan **8,59%** (kolom wajib inti **0,02%**), **1.575 baris** berformat teks sensor `'120 +'` pada lama rawat inap, **4.097 baris** duplikat eksak, serta pelanggaran validitas/redaksi pada kolom wilayah layanan dan keparahan klinis.

| No | Aturan Validasi | Dimensi | Pelanggaran | Penanganan | Dampak (baris) |
| :--- | :--- | :--- | ---: | :--- | ---: |
| 1 | Kelengkapan kolom wajib klinis, fasilitas, dan finansial | Kelengkapan | 5.798 | Hapus baris yang memiliki nilai NULL pada 14 kolom wajib inti; kolom opsional (prosedur/pembayar sekunder/berat lahir) diimputasi 'Unknown' atau 'Not Applicable'. | 5.798 |
| 2 | Tidak ada baris duplikat identik penuh pada seluruh atribut | Keunikan | 4.097 | Penghapusan baris duplikat eksak menggunakan dropDuplicates() setelah normalisasi spasi. | 4.097 |
| 3 | Nilai numerik dalam rentang medis & finansial wajar (LOS >= 1, Charges > 0, Costs > 0, Severity 1-4) | Validitas | 0 | Filter baris di luar rentang valid (biaya/tagihan <= 0 atau Severity = 0) serta beri flag is_ccr_extreme_outlier untuk CCR < 0.01 atau > 5.0. | 0 |
| 4 | Konsistensi format angka biaya (USD) dan konversi sensor kanan Length of Stay ('120 +') | Konsistensi | 1.575 | Hapus simbol/pemisah ribuan pada kolom biaya (cast double) dan petakan '120 +' ke integer 120 dengan flag boolean is_los_capped_120plus. | 1.575 |
| 5 | Standardisasi spasi berlebih dan kapitalisasi indikator kategorikal (IGD Y/N, Gender M/F/U) | Konsistensi | 0 | Trim spasi awal/akhir seluruh kolom teks dan konversi huruf kapital seragam pada emergency_department_indicator dan gender. | 0 |
| 6 | Imputasi eksplisit atribut non-wajib & teredaksi privasi HIPAA | Kelengkapan | 2.113.439 | Mengisi nilai kosong pada kolom wilayah teredaksi ('Unknown') dan kolom khusus subpopulasi seperti birth_weight/payment_typology_2_3 ('Not Applicable'). | 2.113.439 |

| Indikator Kualitas | Sebelum Cleaning | Sesudah Cleaning |
| :--- | ---: | ---: |
| Jumlah baris | 2.135.260 | 2.125.365 (retensi **99,54%**) |
| Persentase data kosong (total / wajib inti) | 8,59% / 0,02% | 0,00% / 0,00% |
| Jumlah duplikat eksak | 4.097 | 0 |
| Nilai di luar rentang valid | 0 | 0 |
| Ukuran data Parquet | 64,92 MB | 61,61 MB (terpartisi HSA) |

![Perbandingan Metrik Kualitas Data Sebelum dan Sesudah Pembersihan](../docs/figures/fig5_quality_before_after.png)

Cuplikan implementasi PySpark pada `scripts/stage5_validate_and_clean.py`:

```python
df_typed = (
    df_std.withColumn("is_los_capped_120plus", F.col("length_of_stay") ==
        "120 +")
    .withColumn("length_of_stay",
        F.when(F.col("length_of_stay") == "120 +", F.lit(120))
        .otherwise(F.regexp_replace(F.col("length_of_stay"), r"[^0-9-]",
            "").cast("int")))
    .withColumn("total_charges", F.regexp_replace(F.col("total_charges"),
        r"[^0-9.-]", "").cast("double"))
    .withColumn("total_costs", F.regexp_replace(F.col("total_costs"),
        r"[^0-9.-]", "").cast("double"))
)
df_clean =
    df_typed.filter(~core_null_cond).fillna(fill_map).dropDuplicates().filter(~invalid_range_cond)
df_clean.write.mode("overwrite").partitionBy("hospital_service_area").parquet(str(CLEAN_PARQUET_PATH))
```

**Skalabilitas Cleaning:** Proses pembersihan menggunakan `PySpark 3.5.3 (local[*], driver_memory=4g)` selesai dalam **124,24 detik** (RSS driver Python 49,50 MB; partisi input 12 -> shuffle 16 -> output 8 partisi HSA). Kendala *shuffle* deduplikasi global pada > 2 juta baris diatasi dengan pengaturan `spark.driver.memory=4g` dan format Raw Parquet Snappy; integritas SHA-256 berkas mentah tetap utuh (`raw_csv_sha256_verified=True`).

### 3.5. Agregasi, Integrasi Data, dan Representasi Analitik (Tahap 6)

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

**Integrasi Data Eksternal & Desain Tabel Analitik:** Tabel bersih diperkaya melalui **Broadcast LEFT JOIN** dengan `data/reference/ny_hsa_region_ref.csv` menggunakan kunci `hospital_service_area` yang memuat populasi Sensus AS 2020 (`20.201.249` jiwa), klasifikasi wilayah (`Urban Metro`, `Suburban-Mixed`, `Rural-Upstate`), serta luas dan kepadatan wilayah di ke-8 HSA dengan tingkat kecocokan **100,0%** (*unmatched* = 0). Tabel akhir `sparcs_2021_analytics` berjumlah **2.125.365 baris x 49 kolom** (**121,16 MB**) terpartisi `hospital_service_area` dan terurut lokal (`sortWithinPartitions`) menurut `apr_severity_of_illness_code` dan `type_of_admission`, serta diringkas ke dalam *8 berkas serving layer* berukuran total **2,531 MB**.

## BAB IV HASIL DAN ANALISIS

### 4.1. Hasil Analisis Data Menggunakan Spark SQL (Tahap 7)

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

#### 4.1.1. A1: Sebaran Volume Kasus, Rasio per 100 Ribu Penduduk, LOS, dan Biaya per Wilayah (HSA)

*Sampel: `n = 2.125.365` baris | Waktu eksekusi Spark SQL: 4,219 detik*

```sql
SELECT
    hospital_service_area,
    MAX(region_class) AS region_class,
    MAX(population_2020) AS population_2020,
    COUNT(*) AS total_kasus,
    ROUND(COUNT(*) * 100.0 / SUM(COUNT(*)) OVER (), 2) AS pct_kasus,
    ROUND(COUNT(*) * 100000.0 / MAX(population_2020), 1) AS
        kasus_per_100k_penduduk,
    ROUND(AVG(length_of_stay), 2) AS avg_los,
    CAST(PERCENTILE_APPROX(length_of_stay, 0.5) AS INT) AS median_los,
    ROUND(AVG(is_long_stay) * 100, 2) AS pct_long_stay,
    ROUND(SUM(total_charges) / 1e9, 3) AS total_charges_miliar_usd,
    ROUND(SUM(total_costs) / 1e9, 3) AS total_costs_miliar_usd,
    ROUND(AVG(total_charges), 2) AS avg_charges_usd,
-- ... (kueri lengkap pada scripts/stage7_analyze_and_optimize.py)
```

| Wilayah HSA | Kelas | Populasi 2020 | Total Kasus | Porsi (%) | Avg LOS (hr) | Long Stay (%) | Biaya ($ Miliar) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| New York City | Urban Metro | 8.804.190 | 946.059 | 44,51 | 5,91 | 24,63 | 26,465 |
| Long Island | Suburban-Mixed | 2.921.694 | 340.856 | 16,04 | 5,30 | 22,46 | 6,949 |
| Hudson Valley | Suburban-Mixed | 2.380.829 | 229.715 | 10,81 | 6,01 | 26,14 | 4,457 |
| Central NY | Rural-Upstate | 1.375.355 | 147.290 | 6,93 | 5,25 | 21,49 | 2,159 |
| Capital/Adirond | Rural-Upstate | 1.465.671 | 146.439 | 6,89 | 5,54 | 24,06 | 2,085 |
| Western NY | Suburban-Mixed | 1.526.184 | 144.046 | 6,78 | 5,87 | 23,99 | 2,180 |
| Finger Lakes | Suburban-Mixed | 1.247.472 | 143.264 | 6,74 | 6,09 | 25,28 | 1,994 |
| Southern Tier | Rural-Upstate | 479.854 | 27.696 | 1,30 | 5,70 | 25,51 | 0,377 |

**Interpretasi:** Dari populasi bersih *n* = 2.125.365 episode rawat inap pada `A1`, wilayah New York City mendominasi dengan 946.059 kasus (44,51%) serta menyerap total biaya aktual USD 26,465 miliar dari tagihan USD 84,056 miliar. Rata-rata biaya per episode di New York City mencapai USD 27.974 (LOS rata-rata 5,91 hari; *Long Stay* 24,63%), mencerminkan konsentrasi rumah sakit rujukan tersier dan kompleksitas kasus metropolitan.

#### 4.1.2. A2: Profil Demografi Pasien Rawat Inap Berdasarkan Kelompok Usia dan Jenis Kelamin

*Sampel: `n = 2.125.365` baris | Waktu eksekusi Spark SQL: 2,075 detik*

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

| Kelompok Usia | Gender | Total Kasus | Porsi (%) | Avg LOS (hr) | Long Stay (%) | Avg Biaya ($) | IGD (%) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 0 to 17 | F | 140.274 | 6,60 | 4,04 | 10,36 | 12.866 | 20,39 |
| 0 to 17 | M | 148.306 | 6,98 | 4,06 | 9,57 | 14.021 | 21,60 |
| 18 to 29 | F | 138.557 | 6,52 | 3,69 | 9,69 | 13.271 | 42,84 |
| 18 to 29 | M | 54.567 | 2,57 | 6,90 | 30,45 | 22.691 | 75,23 |
| 30 to 49 | F | 266.921 | 12,56 | 4,08 | 12,17 | 15.919 | 46,91 |
| 30 to 49 | M | 152.926 | 7,20 | 6,35 | 26,85 | 23.387 | 76,64 |
| 50 to 69 | F | 265.500 | 12,49 | 6,36 | 28,02 | 25.936 | 70,84 |
| 50 to 69 | M | 328.359 | 15,45 | 6,72 | 29,88 | 28.299 | 73,16 |
| 70 or Older | F | 345.388 | 16,25 | 6,59 | 32,68 | 23.548 | 80,71 |
| 70 or Older | M | 284.509 | 13,39 | 6,87 | 34,00 | 26.593 | 77,90 |

**Interpretasi:** Evaluasi demografis pada *n* = 2.125.365 episode (`Gender` M/F) menunjukkan pasien usia >= 50 tahun menyumbang 57,58% total rawat inap. Kelompok usia 70 tahun ke atas mencatat rata-rata LOS tertinggi yakni 6,72 hari dengan 33,28% tergolong *Long Stay*, berbanding terbalik dengan pasien perempuan usia 18–29 tahun (3,69 hari) yang didominasi admisi kebidanan/persalinan singkat.

#### 4.1.3. A3: Top 15 Kategori Diagnosis Utama (APR MDC) Berdasarkan Total Biaya Aktual

*Sampel: `n = 2.125.365` baris | Waktu eksekusi Spark SQL: 1,612 detik*

```sql
SELECT
    apr_mdc_description,
    COUNT(*) AS total_kasus,
    ROUND(COUNT(*) * 100.0 / (SELECT COUNT(*) FROM sparcs), 2) AS
        pct_kasus,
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

| Kategori Diagnosis (APR MDC) | Total Kasus | Porsi (%) | Biaya ($ Miliar) | Avg Biaya ($) | Avg LOS (hr) | Mortalitas (%) |
| --- | --- | --- | --- | --- | --- | --- |
| DISEASES AND DISORDERS OF THE CIRCULATORY ... | 263.816 | 12,41 | 7,328 | 27.776 | 5,23 | 2,78 |
| INFECTIOUS AND PARASITIC DISEASES (SYSTEMI... | 159.602 | 7,51 | 5,508 | 34.508 | 9,30 | 13,19 |
| DISEASES AND DISORDERS OF THE RESPIRATORY ... | 214.921 | 10,11 | 5,386 | 25.061 | 6,87 | 6,88 |
| DISEASES AND DISORDERS OF THE MUSCULOSKELE... | 162.121 | 7,63 | 4,512 | 27.832 | 5,01 | 0,84 |
| DISEASES AND DISORDERS OF THE NERVOUS SYST... | 143.647 | 6,76 | 3,876 | 26.986 | 6,80 | 3,96 |
| DISEASES AND DISORDERS OF THE DIGESTIVE SY... | 163.270 | 7,68 | 3,219 | 19.718 | 5,13 | 1,79 |
| PREGNANCY, CHILDBIRTH AND THE PUERPERIUM | 220.437 | 10,37 | 2,304 | 10.453 | 2,70 | 0,02 |
| MENTAL DISEASES AND DISORDERS | 93.035 | 4,38 | 2,177 | 23.395 | 12,44 | 0,02 |

**Interpretasi:** Tiga kategori diagnosis utama (*APR MDC*) berbiaya agregat tertinggi menyumbang USD 18,222 miliar secara kolektif, dipimpin oleh *DISEASES AND DISORDERS OF THE CIRCULATORY SYSTEM* sebesar USD 7,328 miliar (263.816 kasus; rata-rata USD 27.776/kasus), diikuti oleh *INFECTIOUS AND PARASITIC DISEASES (SYSTEMIC OR UNSPECIFIED SITES)* (USD 5,508 miliar; mortalitas 13,19%) serta *DISEASES AND DISORDERS OF THE RESPIRATORY SYSTEM* (USD 5,386 miliar).

#### 4.1.4. A4: Distribusi Tipe Admisi dan Sumber Pembayaran Utama (Payer Mix)

*Sampel: `n = 2.125.365` baris | Waktu eksekusi Spark SQL: 1,435 detik*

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

| Tipe Admisi | Pembayar Utama | Total Kasus | Porsi (%) | Avg LOS (hr) | Biaya ($ Juta) | Avg Biaya ($) | IGD (%) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Emergency | Medicare | 678.119 | 31,91 | 6,94 | 15.959,6 | 23.535 | 95,24 |
| Emergency | Medicaid | 403.719 | 19,00 | 6,01 | 8.854,9 | 21.933 | 88,08 |
| Emergency | Private Health Insurance | 156.747 | 7,38 | 5,22 | 3.296,5 | 21.031 | 91,09 |
| Elective | Medicare | 113.252 | 5,33 | 5,85 | 3.813,6 | 33.674 | 1,49 |
| Emergency | Blue Cross/Blue Shield | 106.430 | 5,01 | 4,98 | 1.939,7 | 18.225 | 91,41 |
| Newborn | Medicaid | 97.066 | 4,57 | 3,87 | 1.046,8 | 10.785 | 0,10 |
| Elective | Medicaid | 93.760 | 4,41 | 4,76 | 1.966,4 | 20.973 | 3,07 |
| Elective | Private Health Insurance | 77.542 | 3,65 | 3,63 | 1.820,2 | 23.474 | 1,73 |

**Interpretasi:** Segmen terbesar menurut interaksi cara masuk dan pembayar utama adalah admisi *Emergency* dengan penjamin *Medicare* sebanyak 678.119 kasus (31,91% total pasien; total biaya USD 15,96 miliar; rata-rata LOS 6,94 hari dan keterlibatan IGD 95,24%). Secara keseluruhan, skema penjamin publik Medicare dan Medicaid mendominasi pembiayaan rawat inap darurat.

#### 4.1.5. A5: Dampak Matriks Tingkat Keparahan (APR Severity) x Risiko Mortalitas terhadap LOS dan Kematian

*Sampel: `n = 2.125.365` baris | Waktu eksekusi Spark SQL: 1,393 detik*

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
GROUP BY apr_severity_of_illness_code,
    apr_severity_of_illness_description, apr_risk_of_mortality
ORDER BY apr_severity_of_illness_code, avg_costs_usd
```

| Keparahan | Risiko Mortalitas | Total Kasus | Avg LOS (hr) | Long Stay (%) | Avg Biaya ($) | Biaya/Hr ($) | Mortalitas (%) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Minor | Minor | 594.116 | 2,83 | 6,23 | 10.567 | 5.107 | 0,04 |
| Minor | Moderate | 44.643 | 3,35 | 9,66 | 14.542 | 6.234 | 0,54 |
| Minor | Extreme | 21 | 4,38 | 23,81 | 15.138 | 6.303 | 19,05 |
| Minor | Major | 3.341 | 4,15 | 16,10 | 16.170 | 4.638 | 1,29 |
| Moderate | Minor | 427.203 | 4,90 | 17,79 | 15.807 | 4.549 | 0,07 |
| Moderate | Moderate | 266.221 | 4,61 | 18,42 | 17.246 | 4.963 | 0,56 |
| Moderate | Major | 75.572 | 5,16 | 23,88 | 18.479 | 4.351 | 1,68 |
| Moderate | Extreme | 875 | 5,45 | 27,43 | 21.311 | 4.620 | 6,97 |
| Major | Minor | 55.656 | 6,10 | 23,76 | 22.055 | 4.201 | 0,07 |
| Major | Moderate | 119.261 | 6,97 | 34,46 | 26.592 | 4.539 | 0,54 |
| Major | Major | 260.760 | 7,53 | 40,88 | 27.647 | 4.107 | 2,82 |
| Major | Extreme | 41.285 | 7,96 | 45,75 | 31.086 | 4.279 | 10,12 |
| Extreme | Major | 40.313 | 13,70 | 64,33 | 56.229 | 4.141 | 6,42 |
| Extreme | Extreme | 191.707 | 13,46 | 62,94 | 59.884 | 4.452 | 24,13 |
| Extreme | Moderate | 3.426 | 16,82 | 61,21 | 64.280 | 4.932 | 0,79 |
| Extreme | Minor | 965 | 25,05 | 70,98 | 68.426 | 3.728 | 0,10 |

**Interpretasi:** Matriks diagnostik *APR Severity* x *Risk of Mortality* memperlihatkan lonjakan konsumsi sumber daya secara eksponensial: pasien kategori *Extreme* memiliki rata-rata LOS 13,60 hari (4,7x lebih lama) dan rata-rata biaya USD 59.360 (5,5x lebih mahal) dibandingkan kategori *Minor* (2,87 hari; USD 10.872). Pada irisan *Extreme* / *Extreme*, tingkat mortalitas di rumah sakit mencapai 24,13%.

#### 4.1.6. A6: Diagnostik Jalur Masuk IGD (Emergency Department) vs Non-IGD per Tingkat Keparahan

*Sampel: `n = 2.125.365` baris | Waktu eksekusi Spark SQL: 0,999 detik*

```sql
SELECT
    apr_severity_of_illness_code,
    apr_severity_of_illness_description,
    emergency_department_indicator,
    COUNT(*) AS total_kasus,
    ROUND(COUNT(*) * 100.0 / SUM(COUNT(*)) OVER (PARTITION BY
        apr_severity_of_illness_code), 2) AS pct_dalam_severity,
    ROUND(AVG(length_of_stay), 2) AS avg_los,
    ROUND(AVG(is_long_stay) * 100, 2) AS pct_long_stay,
    ROUND(AVG(total_costs), 2) AS avg_costs_usd,
    ROUND(AVG(cost_per_day), 2) AS avg_cost_per_day_usd,
    ROUND(AVG(is_expired) * 100, 2) AS pct_mortality
FROM sparcs
GROUP BY apr_severity_of_illness_code,
-- ... (kueri lengkap pada scripts/stage7_analyze_and_optimize.py)
```

| Keparahan | Jalur IGD | Total Kasus | Porsi Sev (%) | Avg LOS (hr) | Long Stay (%) | Avg Biaya ($) | Mortalitas (%) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Minor | N | 376.172 | 58,58 | 2,69 | 5,21 | 11.194 | 0,09 |
| Minor | Y | 265.949 | 41,42 | 3,14 | 8,38 | 10.418 | 0,07 |
| Moderate | N | 276.066 | 35,86 | 4,86 | 17,20 | 19.066 | 0,56 |
| Moderate | Y | 493.805 | 64,14 | 4,81 | 19,41 | 15.179 | 0,31 |
| Major | N | 105.379 | 22,09 | 8,49 | 38,81 | 37.862 | 2,38 |
| Major | Y | 371.583 | 77,91 | 6,92 | 37,38 | 23.957 | 2,61 |
| Extreme | N | 35.573 | 15,05 | 19,15 | 70,92 | 102.528 | 20,52 |
| Extreme | Y | 200.838 | 84,95 | 12,61 | 61,81 | 51.713 | 20,70 |

**Interpretasi:** Sebanyak 62,68% dari seluruh pemulangan rawat inap masuk melalui Instalasi Gawat Darurat (`Y`). Pada mayoritas tingkat keparahan klinis, pasien jalur IGD secara konsisten memperlihatkan proporsi *Long Stay* dan tingkat kegawatan akut lebih tinggi dibanding admisi terjadwal non-IGD, menegaskan IGD sebagai simpul utama kepadatan tempat tidur rumah sakit.

#### 4.1.7. A7: Disparitas Efisiensi Biaya (CCR, Markup Ratio, Biaya/Hari) Menurut Pembayar dan Kelas Wilayah

*Sampel: `n = 2.124.042` baris | Waktu eksekusi Spark SQL: 2,318 detik*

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

| Kelas Wilayah | Pembayar Utama | Total Kasus | Avg CCR | Median CCR | Markup Ratio | Biaya/Hr ($) | Tagihan/Hr ($) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Rural-Upstate | Medicare | 143.926 | 0,3671 | 0,3322 | 3,17 | 3.527 | 10.799 |
| Rural-Upstate | Medicaid | 70.126 | 0,4139 | 0,3631 | 2,95 | 2.717 | 7.818 |
| Rural-Upstate | Blue Cross/Blue Shield | 40.411 | 0,4244 | 0,3801 | 2,87 | 3.469 | 9.610 |
| Rural-Upstate | Private Health Insurance | 35.464 | 0,3950 | 0,3352 | 3,05 | 3.409 | 10.206 |
| Rural-Upstate | Managed Care, Unspecified | 13.256 | 0,3092 | 0,2923 | 3,53 | 3.108 | 10.297 |
| Rural-Upstate | Federal/State/Local/VA | 7.355 | 0,4922 | 0,3608 | 2,98 | 3.516 | 9.109 |
| Rural-Upstate | Miscellaneous/Other | 5.280 | 0,3784 | 0,3390 | 3,21 | 4.383 | 13.906 |
| Rural-Upstate | Self-Pay | 5.055 | 0,4008 | 0,3307 | 3,09 | 2.462 | 7.559 |
| Suburban-Mixed | Medicare | 371.638 | 0,3064 | 0,2780 | 3,92 | 4.228 | 17.025 |

**Interpretasi:** Evaluasi rasio efisiensi pada *n* = 2.124.042 episode (bebas *outlier* ekstrem CCR) menunjukkan disparitas struktural antarkelas wilayah: wilayah `Urban Metro` mencatat rata-rata biaya/hari USD 5.740 (rata-rata CCR 0,3569), sedangkan wilayah `Rural-Upstate` beroperasi pada rata-rata biaya/hari USD 3.309 (rata-rata CCR 0,3888), mengindikasikan perbedaan struktur biaya tetap serta pola *markup* tarif rumah sakit kota besar terhadap wilayah rural.

#### 4.1.8. A8: Benchmarking Efisiensi Biaya dan LOS Antar Rumah Sakit per Wilayah (Window Function + JOIN)

*Sampel: `n = 2.112.741` baris | Waktu eksekusi Spark SQL: 2,711 detik*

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
    INNER JOIN hsa_ref r ON s.hospital_service_area =
-- ... (kueri lengkap pada scripts/stage7_analyze_and_optimize.py)
```

| Nama Rumah Sakit | Wilayah HSA | Kasus | Avg LOS | Avg Biaya ($) | Rata HSA ($) | Deviasi (%) |
| --- | --- | --- | --- | --- | --- | --- |
| Helen Hayes Hospital | Hudson Valley | 1.527 | 16,84 | 51.648 | 19.405 | +166,15% |
| University Hospital SUNY Health Sc... | Central NY | 22.962 | 6,34 | 25.692 | 12.018 | +113,78% |
| Westchester Medical Center | Hudson Valley | 22.728 | 8,37 | 40.034 | 19.405 | +106,30% |
| Strong Memorial Hospital | Finger Lakes | 41.545 | 6,98 | 20.674 | 10.212 | +102,45% |
| Roswell Park Cancer Institute | Western NY | 5.003 | 8,31 | 26.553 | 13.407 | +98,05% |
| Kings County Hospital Center | New York City | 18.379 | 8,14 | 51.389 | 26.592 | +93,25% |
| Stony Brook University Hospital | Long Island | 35.746 | 6,14 | 34.230 | 18.135 | +88,75% |
| New York-Presbyterian Hospital - C... | New York City | 41.892 | 6,66 | 49.201 | 26.592 | +85,02% |
| Memorial Hospital for Cancer and A... | New York City | 23.171 | 7,23 | 46.918 | 26.592 | +76,43% |
| Metropolitan Hospital Center | New York City | 7.658 | 6,38 | 45.249 | 26.592 | +70,16% |

**Interpretasi:** Evaluasi *Window Function* terhadap 169 rumah sakit bervolume >= 1.000 kasus (*n* = 2.112.741) menempatkan **Helen Hayes Hospital** (Hudson Valley) pada deviasi biaya positif tertinggi sebesar **+166,15%** di atas rata-rata wilayahnya (rata-rata biaya USD 51.648 dan LOS 16,84 hari — fasilitas khusus rehabilitasi medis intensif), sementara pada 20 fasilitas teratas yang terekam deviasi terendah tercatat pada **SJRH - Park Care Pavilion** (-80,66%).

### 4.2. Evaluasi Performa dan Optimasi Kueri

| Aspek | Sebelum (CSV Full Scan) | Sesudah (Parquet + Pruning) | Sesudah + Spark Cache |
| :--- | :--- | :--- | :--- |
| Teknik | CSV mentah tanpa partisi, tanpa column pruning, parsing string on-the-fly | Parquet Snappy + partisi hospital_service_area + sort + pilih 6 kolom | Parquet terpartisi + column pruning + Spark DataFrame .cache() |
| Data dipindai di disk | 831,14 MB | 54,62 MB (proyeksi ~5,69 MB) | 0,00 MB (*in-memory*) |
| Rata-rata waktu (3x run) | 5,950 dtk | 1,079 dtk (**5,51x**) | 0,553 dtk (**10,76x**) |
| Pengurangan I/O / Kuota | Baseline (0%) | Hemat disk **93,43%** ($0) | Instan iteratif ($0) |

![Perbandingan Waktu Eksekusi dan Reduksi I/O Disk (CSV vs Parquet vs Cache)](../docs/figures/fig7_optimization_benchmark.png)

### 4.3. Pemodelan Machine Learning Prediksi Long Stay (PySpark MLlib)

Pemodelan klasifikasi biner target `is_long_stay` (>= 7 hari) dibangun menggunakan **PySpark MLlib** pada **1.700.884 data latih** (80%) dan dievaluasi pada **424.481 data uji** (20%; tingkat positif *24,26%*) dengan **69 dimensi fitur** hasil pengkodean 10 atribut klinis-operasional. Tiga prediktor terpenting pada Random Forest berturut-turut adalah `apr_severity_of_illness_code` (0,27055), `apr_mdc_description = MENTAL DISEASES AND DISORDERS` (0,15176), dan `apr_risk_of_mortality = Extreme` (0,11844).

| Model (Train 80% / Test 20%) | AUC-ROC | AUC-PR | Accuracy | Precision (+) | Recall (+) | F1 (+) | Waktu |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Logistic Regression (MLlib) | 0,8355 | 0,6017 | 0,8061 | 0,6524 | 0,4300 | 0,5183 | 18,28 dtk |
| Random Forest Classifier (MLlib) | 0,8378 | 0,6200 | 0,8051 | 0,6931 | 0,3528 | 0,4676 | 54,85 dtk |

![Evaluasi Model Klasifikasi Long Stay (PySpark MLlib) dan Top 10 Fitur Penting](../docs/figures/fig7_ml_performance.png)

### 4.4. Implementasi Visualisasi Dashboard Interaktif (Tahap 8)

Dashboard dibangun pada `dashboard/app.py` menggunakan **Streamlit dan Plotly** dengan membaca kubus agregasi dari *serving layer* (**2,531 MB**) dan menyediakan **enam filter sidebar dinamis** (*Wilayah Layanan HSA*, *Kelas Wilayah*, *Tipe Admisi*, *Kelompok Usia*, *Tingkat Keparahan*, *Pembayar Utama*), indikator sampel aktif, serta empat tab terstruktur untuk V1–V8 (tautan publik: `[TAUTAN DASHBOARD STREAMLIT CLOUD]`).

![Pratinjau Dashboard Interaktif Bagian 1 (KPI Global serta Visualisasi V1–V4)](../docs/figures/fig8_dashboard_preview_overview.png)

![Pratinjau Dashboard Interaktif Bagian 2 (Visualisasi Diagnostik V5–V8)](../docs/figures/fig8_dashboard_preview_diagnostic.png)

| No | Visual | Jenis Grafik | Alasan Pemilihan | Sumber |
| :--- | :--- | :--- | :--- | :--- |
| V1 | Beban Biaya & Volume Kasus per Wilayah HSA | Horizontal Bar Chart | Membandingkan peringkat 8 nama wilayah HSA yang panjang secara jelas. | A1 |
| V2 | Rata-rata LOS Menurut Kelompok Usia & Gender | Grouped Bar Chart | Menonjolkan perbedaan pola rawat pria dan wanita di lima rentang usia. | A2 |
| V3 | Top 15 Kategori Diagnosis Utama (APR MDC) | Horizontal Bar + Skala Warna | Menggabungkan total beban biaya dan intensitas rata-rata biaya per kasus. | A3 |
| V4 | Komposisi Tipe Admisi & Pembayar Utama | Donut Chart & Bar Chart | Memperlihatkan porsi jalur masuk pasien dan sumber penjamin biaya terbesar. | A4 |
| V5 | Matriks Keparahan Klinis x Risiko Mortalitas | Heatmap Interaktif | Memvisualisasikan eskalasi LOS dan % mortalitas dua skala ordinal. | A5 |
| V6 | Dampak Jalur Masuk IGD vs Non-IGD | Grouped Bar Chart | Mengukur selisih proporsi Long Stay jalur IGD pada tiap tingkat keparahan. | A6 |
| V7 | Disparitas Efisiensi Biaya (CCR vs Biaya/Hari) | Bubble Scatter Plot | Memetakan CCR, biaya harian, kelas wilayah, dan volume kasus sekaligus. | A7 |
| V8 | Benchmarking Rumah Sakit vs Rata-rata Wilayah | Scatter Plot + Tabel Ranking | Menyoroti fasilitas berdeviasi biaya tertinggi dan paling efisien per HSA. | A8 |

### 4.5. Sintesis Insight Utama dan Jawaban Pertanyaan Analisis (Tahap 9)

| No | Temuan Utama | Bukti Empiris (Angka / Visual) | Makna atau Penyebab | Rekomendasi Konkret |
| :--- | :--- | :--- | :--- | :--- |
| 1 | Konsentrasi beban di New York City | NYC mencakup 44,51% kasus (946.059) dan biaya USD 26,465 miliar (A1, V1). | Kepadatan populasi tinggi & pusat RS tersier kompleks menaikkan tarif episode. | Ekspansi jejaring rujukan pasca-akut dan *home health care* di wilayah NYC. |
| 2 | Keparahan klinis pemicu utama Long Stay | Kategori *Extreme* mencatat LOS 13,60 hr (USD 59.360) vs *Minor* 2,87 hr (A5, V5). | Komplikasi multi-organ membutuhkan perawatan intensif & prosedur bedah panjang. | Aktifkan *case management* sejak hari ke-1 bagi pasien APR Severity >= 3. |
| 3 | Ketergantungan tinggi pada jalur IGD | Sebanyak 62,68% episode masuk melalui IGD (A6, V6). | Akses primer terbatas membuat IGD menjadi gerbang utama rawat inap akut. | Perkuat klinik layanan primer dan unit observasi cepat IGD. |
| 4 | Dominasi penyakit kronis & publik | Top diagnosis DISEASES AND DISORDERS OF THE CIRCULATORY SYSTEM menyerap USD 7,328 miliar; Emergency-Medicare sebanyak 678.119 kasus (A3–A4). | Penuaan demografis (>= 50 tahun 57,58%) dan beban infeksi menekan Medicare/Medicaid. | Program pencegahan readmisi dan pemantauan penyakit kronis peserta lansia. |
| 5 | Disparitas ekstrem antar-rumah sakit | Helen Hayes Hospital berdeviasi +166,15% biaya di atas rata-rata HSA, berbanding SJRH - Park Care Pavilion (-80,66%) (A8, V8). | Variasi tipe layanan khusus (mis. rehabilitasi medis) dan struktur biaya tetap fasilitas. | Audit *clinical pathway* dan perbandingan biaya per *case-mix* sejenis. |
| 6 | Efektivitas arsitektur Parquet & MLlib | Speedup 5,51x (10,76x cached), hemat I/O 93,43%; RF AUC-ROC 0,8378 (Subbab 4.2–4.3). | Pruning kolumnar memotong I/O disk; fitur keparahan/diagnosis prediktif terhadap LOS. | Integrasikan skor risiko MLlib pada admisi & standarkan analitik berbasis Parquet. |

| Pertanyaan | Jawaban Singkat Berbasis Bukti Data |
| :--- | :--- |
| Q1 | Dari 2.125.365 kasus bersih di 8 HSA, rata-rata LOS adalah **5,76 hari** (**24,20%** *Long Stay*) dengan total biaya aktual **USD 46,67 miliar**; beban tertinggi terpusat di New York City (**44,51%**), usia >= 50 tahun (**57,58%**), serta diagnosis sirkulasi dan infeksi sistemik. |
| Q2 | Pemicu lonjakan LOS dan biaya meliputi tingkat keparahan *Extreme* (LOS **13,60 hari**, 4,7x *Minor*), risiko kematian *Extreme* (mortalitas **24,13%**), jalur masuk IGD (**62,68%**), serta selisih biaya harian *Urban Metro* (**USD 5.740/hr**) vs *Rural-Upstate* (**USD 3.309/hr**). |
| Q3 | Evaluasi *Window Function* terhadap 169 RS mengungkap rentang deviasi biaya **-80,66%** hingga **+166,15%** dibanding rata-rata HSA; model **Random Forest MLlib** memprediksi risiko *Long Stay* dengan **AUC-ROC 0,8378** (Logistic Regression: 0,8355). |

## BAB V KESIMPULAN DAN SARAN

### 5.1. Kesimpulan

1. Pipeline Big Data tiga lapis (**Raw -> Clean -> Analytics**) di atas **2.135.260 baris** data SPARCS 2021 (**831,14 MB**) berhasil dibangun secara reproduksibel menggunakan PySpark 3.5.3 dengan retensi **99,54%** (**2.125.365 baris bersih**, 0% duplikat, 0% *core missing*), sekaligus memangkas ukuran data awal ke Raw Parquet sebesar **92,19%**.
2. Penyimpanan kolumnar **Apache Parquet (Snappy)** terpartisi wilayah HSA mempercepat eksekusi kueri rata-rata hingga **5,51x** (**10,76x** dengan *in-memory caching*) dengan reduksi I/O disk **93,43%** dibanding *full scan* CSV.
3. Delapan analisis Spark SQL (`A1`–`A8`) serta dashboard Streamlit–Plotly membuktikan bahwa beban pembiayaan Negara Bagian New York (**USD 46,67 miliar**) didorong oleh konsentrasi kasus urban di New York City (**44,51%**), tingginya proporsi admisi IGD (**62,68%**), dominasi penyakit sirkulasi dan infeksi/respirasi, serta eskalasi biaya pada pasien *Extreme* (**USD 59.360/kasus**), sementara **Random Forest MLlib** memprediksi risiko *Long Stay* dengan **AUC-ROC 0,8378**.

### 5.2. Saran dan Rekomendasi Tindakan

**Rekomendasi Operasional dan Kebijakan:** (1) **Manajemen Rumah Sakit** (Direktur Medis dan Kepala IGD) disarankan mengintegrasikan sistem peringatan dini *Long Stay* berbasis skor keparahan dan usia saat pasien tiba di IGD serta mengaudit alur klinis fasilitas dengan deviasi biaya tinggi (`A8`); (2) **Regulator Kesehatan (NYSDOH)** dapat memanfaatkan *benchmarking* efisiensi berbasis HSA dan disparitas *Urban Metro* vs *Rural-Upstate* (`A7`–`A8`) untuk mengarahkan insentif mutu dan subsidi rumah sakit daerah; dan (3) **Penjamin / Asuransi** (Medicare, Medicaid, serta swasta) perlu memperluas skema *value-based bundled payment* guna meredam kesenjangan *markup* pada segmen penyakit kronis berbiaya tertinggi.

**Keterbatasan Metodologis dan Saran Pengembangan:** Analisis ini memiliki tiga keterbatasan utama: (a) penyensoran kanan `length_of_stay` pada `'120 +'` hari sehingga episode rawat sangat panjang terpotong di angka 120 hari; (b) ketiadaan tanggal harian akibat de-identifikasi HIPAA yang membatasi analisis musiman bulanan; dan (c) keberadaan unsur *retrospective coding* pada `apr_severity_of_illness_code` dan `apr_mdc_description` yang umumnya difinalisasi saat pasien pulang. Penelitian selanjutnya disarankan menggabungkan data SPARCS multi-tahun (2019–2023) untuk menangkap dinamika lintas pandemi serta mengembangkan model prediktif prospektif berbasis variabel awal saat admisi.

**Refleksi Etika dan Privasi:** Meskipun data telah memenuhi anonimisasi HIPAA, pembandingan biaya dan rasio demografi antarfasilitas wajib mempertimbangkan variasi *case-mix* agar rumah sakit rujukan publik berpasien rentan sosial-ekonomi tidak dinilai secara bias terhadap fasilitas elektif swasta. Seluruh repositori dikelola tanpa kebocoran kredensial maupun atribut identitas personal.

## DAFTAR PUSTAKA

Agency for Healthcare Research and Quality (AHRQ). (2023). *Clinical Classifications Software Refined (CCSR) for ICD-10-CM Diagnoses and Procedures*. U.S. Department of Health and Human Services. https://hcup-us.ahrq.gov/toolssoftware/ccsr/ccs_refined.jsp

Apache Software Foundation. (2024a). *Apache Parquet Documentation: File Format, Compression, and Encodings*. https://parquet.apache.org/docs/

Apache Software Foundation. (2024b). *Apache Spark 3.5.3 Documentation: Spark SQL, DataFrames, and MLlib Guide*. https://spark.apache.org/docs/3.5.3/

Erl, T., Khattak, W., & Buhler, P. (2016). *Big Data Fundamentals: Concepts, Drivers & Techniques*. Prentice Hall.

Karau, H., Konwinski, A., Wendell, P., & Zaharia, M. (2020). *Learning Spark: Lightning-Fast Data Analytics* (2nd ed.). O'Reilly Media.

New York State Department of Health (NYSDOH). (2023). *Hospital Inpatient Discharges (SPARCS De-Identified): 2021 Dataset & Data Dictionary*. Health Data NY. https://health.data.ny.gov/Health/Hospital-Inpatient-Discharges-SPARCS-De-Identified/tg3i-cinn

Plotly Technologies Inc. (2024). *Plotly Open Source Graphing Library for Python*. https://plotly.com/python/

Streamlit Inc. (2024). *Streamlit Documentation: A Faster Way to Build and Share Data Apps*. https://docs.streamlit.io/

## LAMPIRAN

### Lampiran A. Tautan Repositori dan Langkah Reproduksi

| Item | Keterangan |
| :--- | :--- |
| Repositori GitHub | https://github.com/hanrsyidin/BigDataIndividualCaseProject |
| Dashboard Interaktif | [TAUTAN DASHBOARD STREAMLIT CLOUD] (lokal: `streamlit run dashboard/app.py`) |
| Video Demo | [TAUTAN VIDEO DEMO 3 MENIT] |
| Urutan Reproduksi Lengkap | `conda env create -f environment.yml` -> `stage3_acquire_and_filter.py` -> `stage4_extract_and_store.py` -> `stage5_validate_and_clean.py` -> `stage6_aggregate_and_represent.py` -> `stage7_analyze_and_optimize.py` -> `generate_report_figures.py` -> `build_report_docx.py` -> `streamlit run dashboard/app.py` |

### Lampiran B. Log Pengerjaan Individu

| Tanggal | Tahap | Aktivitas | Bukti Commit / Berkas |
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
| 2026-12-06 | Git Log | docs(tahap-9): laporan akhir lengkap (Bab 1-9, Lampiran A-D) dan README | Commit `ee6f2ca` |
| 2026-12-06 | Git Log | refactor: remove empty file list from context | Commit `7b316d6` |
| 7 Desember 2026 | Tahap 9 | Penyusunan laporan akhir 5 bab format akademik Universitas Sriwijaya | `report/laporan_big_data_sparcs2021.docx` |

### Lampiran C. Pernyataan Integritas Akademik

Saya yang bertanda tangan di bawah ini (**Ahmad Farhan Rasyidin**, NIM **09021282328084**) menyatakan bahwa proyek analisis Big Data ini dikerjakan secara mandiri, seluruh sumber rujukan telah dicantumkan sesuai kaidah APA edisi ke-7, dan pemanfaatan alat bantu kecerdasan buatan diungkapkan secara jujur sebagai berikut:

- **Pemanfaatan Alat Bantu AI:** Ya — asisten pemrograman AI digunakan terbatas pada perancangan kerangka skrip PySpark/Spark SQL, pemformatan kode dashboard Streamlit/Plotly, serta penyelarasan tata letak laporan berdasarkan keluaran angka eksekusi nyata pada komputer lokal; seluruh pemilihan dataset, verifikasi log eksekusi, serta penguasaan substansi dilakukan sendiri.
- **Tanda Tangan Mahasiswa:** Ahmad Farhan Rasyidin (09021282328084)

### Lampiran D. Checklist Kelengkapan Sebelum Pengumpulan

- [x] Dataset memenuhi syarat volume (>= 500.000 baris atau >= 500 MB) dan unik pada kelas.
- [x] Seluruh 9 tahapan Siklus Analitik Big Data terintegrasi lengkap dalam struktur 5 bab akademik UNSRI.
- [x] Data mentah CSV tidak dimodifikasi (checksum SHA-256 terverifikasi utuh).
- [x] Satuan konsisten (hari untuk LOS, USD untuk tagihan/biaya) serta tersedia metrik sebelum vs sesudah pembersihan.
- [x] Minimal 8 analisis Spark SQL (A1–A8) lengkap dengan *benchmark* optimasi dan pemodelan PySpark MLlib.
- [x] Dashboard interaktif Streamlit & Plotly menyediakan 8 visualisasi (V1–V8) dan 6 filter dinamis.
- [x] Minimal 5 *insight* utama terukur yang tertelusur langsung ke hasil Bab IV dan jawaban Q1–Q3.
- [x] Repositori berisi dokumentasi README, skrip terstruktur, dan riwayat commit bertahap tanpa kredensial.
- [x] Seluruh teks instruksi template bawaan sudah dihapus bersih.
