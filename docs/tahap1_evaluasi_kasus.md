# Bab 1. Evaluasi Kasus dan Definisi Masalah (Tahap 1)

## 1.1 Latar Belakang

Layanan rawat inap rumah sakit merupakan komponen penyerap anggaran terbesar dalam sistem pelayanan kesehatan di Amerika Serikat, termasuk di Negara Bagian New York. Data administrasi dan klaim rumah sakit yang dihimpun oleh New York State Department of Health (NYSDOH) melalui sistem **Statewide Planning and Research Cooperative System (SPARCS)** mencatat jutaan episode rawat inap setiap tahun dari ratusan rumah sakit di seluruh wilayah negara bagian. Dalam pengelolaan rumah sakit modern, dua indikator utama yang saling berkaitan erat menentukan keberlanjutan finansial dan mutu layanan klinis, yaitu **lama rawat inap (*Length of Stay* / LOS)** serta **rasio efisiensi biaya terhadap tagihan (*Cost-to-Charge Ratio* / CCR)**.

Peningkatan lama rawat inap yang tidak terkendali berimplikasi langsung pada lonjakan biaya operasional rumah sakit, kepadatan kapasitas tempat tidur (*bed occupancy*), penundaan penanganan pasien baru dari Instalasi Gawat Darurat (IGD), serta risiko komplikasi klinis lanjutan seperti infeksi nosokomial. Di sisi lain, selisih antara tagihan (*Total Charges*) yang diajukan rumah sakit dengan estimasi biaya aktual (*Total Costs*) bervariasi sangat tajam antarwilayah layanan kesehatan, kelas rumah sakit, jenis admisi, dan sumber pembayar (*payer* seperti Medicare, Medicaid, maupun asuransi komersial). Tanpa pemetaan berbasis bukti terhadap jutaan catatan pasien, manajemen rumah sakit dan regulator kesehatan mengalami kesulitan untuk mengidentifikasi diagnosis pemicu biaya tertinggi, mengevaluasi beban kasus darurat yang masuk melalui IGD, serta membandingkan efisiensi antarfasilitas secara objektif.

Oleh karena itu, proyek ini mengimplementasikan siklus analitik Big Data end-to-end menggunakan arsitektur **PySpark, format kolumnar Parquet, Spark SQL, PySpark MLlib, dan dashboard interaktif Plotly/Streamlit** pada dataset **Hospital Inpatient Discharges (SPARCS De-Identified) Tahun 2021** yang memuat lebih dari dua juta catatan pemulangan pasien rawat inap di Negara Bagian New York.

## 1.2 Pertanyaan Analisis dan Indikator

Untuk mengarahkan proses pengolahan, pemodelan, hingga pemanfaatan hasil, dirumuskan tiga pertanyaan analisis utama beserta Key Performance Indicator (KPI) terukur sebagai berikut:

| No | Pertanyaan Analisis | KPI / Metrik | Jenis Analisis |
| :--- | :--- | :--- | :--- |
| **Q1** | Bagaimana sebaran volume pasien rawat inap, lama rawat inap (LOS), total tagihan (*Total Charges*), dan estimasi biaya aktual (*Total Costs*) berdasarkan wilayah layanan kesehatan (*Health Service Area*), kelompok usia, jenis kelamin, serta kelompok diagnosis utama (*APR MDC / CCSR*) di Negara Bagian New York pada tahun 2021? | Total Kasus Rawat Inap (`n`), Kasus per 100.000 Penduduk, Rata-rata & Median LOS (hari), Total & Rata-rata Charges (USD), Total & Rata-rata Costs (USD) | Deskriptif |
| **Q2** | Faktor klinis dan operasional apa (tingkat keparahan penyakit/*APR Severity*, risiko mortalitas, jalur masuk IGD, tipe admisi, sumber pembayaran utama, dan klasifikasi wilayah urban–rural) yang paling memengaruhi lonjakan lama rawat inap (*Long Stay* ≥ 7 hari) dan disparitas rasio efisiensi biaya (*Cost-to-Charge Ratio* & biaya per hari)? | Persentase *Long Stay* (≥ 7 hari), *Cost-to-Charge Ratio* (CCR), *Markup Ratio*, Biaya per Hari (USD/hari), Proporsi Kunjungan IGD (%), Tingkat Mortalitas In-Hospital (%) | Diagnostik |
| **Q3** | Fasilitas rumah sakit mana yang menunjukkan deviasi biaya dan lama rawat inap paling ekstrem dibandingkan rata-rata wilayah layanannya, serta seberapa akurat model pembelajaran mesin terdistribusi (*PySpark MLlib*) dapat memprediksi risiko pasien mengalami rawat inap panjang (*Long Stay* ≥ 7 hari) dari karakteristik klinis dan demografis? | Peringkat Efisiensi Fasilitas & % Deviasi Biaya Wilayah (*Window Function*), AUC-ROC, AUC-PR, Accuracy, Precision, Recall, F1-Score | Diagnostik Lanjutan & Prediktif |

## 1.3 Tujuan dan Manfaat

**Tujuan Proyek:**
1. Membangun pipeline pemrosesan data terdistribusi tiga lapis (*Raw → Clean → Analytics*) berbasis **PySpark** dan **Apache Parquet** untuk memvalidasi, membersihkan, dan mengintegrasikan > 2 juta baris data pasien rawat inap SPARCS 2021 dengan tabel referensi demografi wilayah Negara Bagian New York.
2. Mengevaluasi performa pemrosesan dan query analitik sebelum dan sesudah optimasi penyimpanan (CSV penuh vs Parquet terpartisi dan *column pruning* serta *caching*).
3. Menjawab pertanyaan analisis `Q1–Q3` melalui minimal delapan analisis Spark SQL (deskriptif, diagnostik, *window function* dengan *JOIN*) serta membangun model prediktif klasifikasi *Long Stay* menggunakan **PySpark MLlib**.
4. Menyajikan hasil analisis dalam bentuk **dashboard interaktif Streamlit & Plotly** dengan filter dinamis untuk mendukung eksplorasi keputusan berbasis data.

**Manfaat Proyek:**
* **Bagi Manajemen Rumah Sakit:** Memetakan diagnosis dan segmen pasien dengan beban biaya per hari dan risiko *Long Stay* tertinggi guna mendukung perencanaan kapasitas tempat tidur, alur triase IGD, dan pengendalian biaya perawatan.
* **Bagi Regulator Kesehatan & Pembuat Kebijakan (NYSDOH):** Mengidentifikasi ketimpangan kapasitas, utilisasi per 100.000 penduduk, serta disparitas *Cost-to-Charge Ratio* antarwilayah urban dan rural di Negara Bagian New York.
* **Bagi Penjamin / Asuransi (Medicare, Medicaid, Swasta):** Menyediakan tolok ukur (*benchmark*) efisiensi antarfasilitas rumah sakit pada tingkat keparahan klinis yang sebanding.

## 1.4 Justifikasi Pendekatan Big Data

Dataset SPARCS 2021 memiliki volume lebih dari 2,1 juta baris dan 33 atribut dengan ukuran berkas CSV ratusan megabyte. Pemrosesan dengan perangkat konvensional pada satu mesin memiliki keterbatasan struktural sehingga pendekatan Big Data diperlukan:

| Pertimbangan | Penjelasan |
| :--- | :--- |
| **Ukuran data dan laju pertumbuhan** | Dataset satu tahun kalender (2021) melampaui 2,1 juta baris (lebih dari dua kali lipat batas baris perangkat spreadsheet standar) dengan ukuran CSV melebihi 500 MB. Data SPARCS juga diproduksi secara berkelanjutan dari ratusan fasilitas rumah sakit di New York dan dirilis rutin dalam skala ~2+ juta baris per tahun, sehingga akumulasi multi-tahun dengan mudah mencapai puluhan juta baris (> 5 GB). |
| **Keterbatasan alat konvensional** | Microsoft Excel memiliki batas keras 1.048.576 baris sehingga lebih dari separuh data akan terpotong dan gagal dimuat utuh. Pemrosesan menggunakan Pandas pada satu inti CPU (*single-thread*) memuat seluruh berkas teks ke RAM sekaligus (*eager in-memory loading*), menyebabkan lonjakan konsumsi memori saat parsing tipe data, operasi *JOIN*, *group-by* multi-dimensi, dan pelatihan model *machine learning* pada jutaan baris. |
| **Manfaat platform yang dipilih** | **PySpark** menyediakan eksekusi paralel multi-core lokal maupun klaster terdistribusi dengan *lazy evaluation*, *Catalyst query optimizer*, dan **Spark SQL** yang efisien. Penyimpanan **Apache Parquet** berbasis kolumnar dengan kompresi *Snappy*, *partitioning* berdasarkan wilayah layanan (`health_service_area`), dan pengurutan lokal (*sorting*) memungkinkan *partition pruning* dan *column pruning* sehingga volume I/O disk dan waktu eksekusi query turun drastis. Ekosistem **PySpark MLlib** memungkinkan pelatihan model pada jutaan baris tanpa memindahkan data keluar dari JVM Spark, sementara **Streamlit + Plotly** menyajikan *serving layer* yang ringan dan interaktif. |
| **Biaya dan kelayakan (free tier, kuota)** | Seluruh komponen pada Jalur B (**Python 3.11, OpenJDK 17, PySpark 3.5.3, Apache Parquet, Plotly, dan Streamlit**) bersifat *open-source* dengan biaya lisensi dan komputasi **\$0** (dijalankan lokal tanpa batas kuota cloud maupun risiko kebocoran kredensial), serta *serving cube* berukuran di bawah 10 MB sangat layak di-hosting gratis melalui **Streamlit Community Cloud**. |
