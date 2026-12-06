# Bab 2. Identifikasi Data (Tahap 2)

## 2.1 Sumber Data

| Aspek | Keterangan |
| :--- | :--- |
| **Nama dataset** | Hospital Inpatient Discharges (SPARCS De-Identified): 2021 |
| **Penyedia dan tautan** | New York State Department of Health — Health Data NY (`https://health.data.ny.gov/Health/Hospital-Inpatient-Discharges-SPARCS-De-Identified/tg3i-cinn`) |
| **Lisensi dan ketentuan penggunaan** | Open Data Publik Pemerintah Negara Bagian New York (*De-Identified Public Use File*); bebas diunduh dan dianalisis untuk riset serta publikasi tanpa upaya re-identifikasi individu |
| **Rentang waktu dan cakupan** | Tahun kalender pemulangan 2021 (`Discharge Year = 2021`), mencakup seluruh rumah sakit rawat inap berlisensi pada 8 *Health Service Area* (`New York City`, `Long Island`, `Hudson Valley`, `Central NY`, `Capital/Adirond`, `Western NY`, `Finger Lakes`, dan `Southern Tier`) |
| **Format** | CSV (berkas teks datar standar RFC 4180) |
| **Struktur** | Terstruktur (tabular 33 kolom) |

### Sebaran Awal Catatan per Wilayah Layanan (`Hospital Service Area`)

| Wilayah (`Hospital Service Area`) | Jumlah Catatan Mentah | Persentase (%) |
| :--- | ---: | ---: |
| `New York City` | 948.517 | 44,42% |
| `Long Island` | 341.506 | 15,99% |
| `Hudson Valley` | 230.551 | 10,80% |
| `Central NY` | 147.567 | 6,91% |
| `Capital/Adirond` | 146.581 | 6,86% |
| `Western NY` | 144.114 | 6,75% |
| `Finger Lakes` | 143.503 | 6,72% |
| `Southern Tier` | 27.707 | 1,30% |
| Kosong / Teredaksi (`<EMPTY>`) | 5.214 | 0,24% |
| **Total Populasi Mentah** | **2.135.260** | **100,00%** |

## 2.2 Bukti Karakteristik 5V

| V | Bukti pada Dataset | Memenuhi |
| :--- | :--- | :--- |
| **Volume** | Jumlah baris: **2.135.260** baris; ukuran berkas CSV mentah: **831,14 MB** (`792,64 MiB` / `831.143.241 bytes`) — melampaui syarat minimum 500.000 baris atau 500 MB. | Ya |
| **Velocity** | Pembaruan *batch* tahunan dari sistem pelaporan klaim dan rekam administrasi rawat inap harian ratusan fasilitas kesehatan di Negara Bagian New York. | Ya |
| **Variety** | **33 atribut** campuran tipe data: pengenal fasilitas, demografi kategorikal, kelompok usia ordinal, kode klinis standar (AHRQ CCSR, APR-DRG, APR-MDC), skala keparahan dan risiko mortalitas ordinal, indikator biner IGD, nilai sensor teks `'120 +'`, serta angka biaya/tagihan desimal (USD). | Ya |
| **Veracity** | Ditemukan nilai kosong terstruktur (*Missing By Design* pada `Birth Weight` 90,17%, `Payment Typology 3` 84,44%, `Payment Typology 2` 51,38%, `CCSR Procedure` 27,31%), data wilayah teredaksi (`Hospital Service Area` 5.214 baris / 0,24%, `Zip Code - 3 digits` 40.246 baris / 1,88%), nilai sensor kanan `'120 +'` pada `Length of Stay` sebanyak **1.575 baris**, serta 589 baris kosong pada `APR Severity of Illness Description` dan `APR Risk of Mortality`. | Ya |
| **Value** | Mendukung pengambilan keputusan strategis rumah sakit dan regulator terkait pengendalian lama rawat inap, efisiensi biaya versus tarif tagihan, manajemen beban IGD, serta pemodelan risiko *Long Stay*. | Ya |

## 2.3 Data Dictionary Awal

| No | Nama Kolom | Tipe Data (Raw -> Target) | Deskripsi | Contoh Nilai |
| :--- | :--- | :--- | :--- | :--- |
| 1 | `Hospital Service Area` | String -> String | Wilayah layanan kesehatan Negara Bagian New York (8 HSA) | `New York City`, `Hudson Valley` |
| 2 | `Hospital County` | String -> String | Kabupaten lokasi fasilitas rumah sakit | `Bronx`, `Manhattan` |
| 3 | `Operating Certificate Number` | String -> String | Nomor sertifikat operasional fasilitas dari NYSDOH | `7000006`, `7002001` |
| 4 | `Permanent Facility Id` | String -> String | Pengenal permanen fasilitas rumah sakit | `001169`, `001168` |
| 5 | `Facility Name` | String -> String | Nama lengkap rumah sakit tempat perawatan | `Montefiore Medical Center - Henry & Lucy Moses Div` |
| 6 | `Age Group` | String -> String (Ordinal) | Kelompok usia pasien pada saat pemulangan | `70 or Older`, `50 to 69` |
| 7 | `Zip Code - 3 digits` | String -> String | Tiga digit awal kode pos domisili pasien (anonimisasi HIPAA) | `104`, `105` |
| 8 | `Gender` | String -> String | Jenis kelamin pasien (`M`, `F`, `U`) | `M`, `F` |
| 9 | `Race` | String -> String | Kategori ras pasien | `Other Race`, `White` |
| 10 | `Ethnicity` | String -> String | Status etnis Hispanik / Non-Hispanik | `Spanish/Hispanic`, `Not Span/Hispanic` |
| 11 | `Length of Stay` | String -> Integer | Lama rawat inap (hari); nilai `>= 120` disensor menjadi `'120 +'` | `27`, `4` |
| 12 | `Type of Admission` | String -> String | Jenis pintu admisi pasien masuk rumah sakit | `Emergency`, `Newborn` |
| 13 | `Patient Disposition` | String -> String | Status akhir atau tujuan pemulangan pasien | `Home w/ Home Health Services`, `Home or Self Care` |
| 14 | `Discharge Year` | String -> Integer | Tahun kalender pemulangan pasien (`2021`) | `2021` |
| 15 | `CCSR Diagnosis Code` | String -> String | Kode kategori diagnosis utama standar AHRQ CCSR | `INF012`, `NVS005` |
| 16 | `CCSR Diagnosis Description` | String -> String | Deskripsi diagnosis utama AHRQ CCSR | `COVID-19`, `Multiple sclerosis` |
| 17 | `CCSR Procedure Code` | String -> String | Kode prosedur tindakan medis utama AHRQ CCSR | `OTR004`, `PGN003` |
| 18 | `CCSR Procedure Description` | String -> String | Deskripsi prosedur medis utama AHRQ CCSR | `ISOLATION PROCEDURES`, `CESAREAN SECTION` |
| 19 | `APR DRG Code` | String -> String | Kode kelompok diagnosis terkait (3M APR-DRG) | `137`, `043` |
| 20 | `APR DRG Description` | String -> String | Deskripsi kelompok klinis APR-DRG | `MAJOR RESPIRATORY INFECTIONS AND INFLAMMATIONS` |
| 21 | `APR MDC Code` | String -> String | Kode Major Diagnostic Category (sistem organ utama) | `04`, `01` |
| 22 | `APR MDC Description` | String -> String | Deskripsi Major Diagnostic Category | `DISEASES AND DISORDERS OF THE RESPIRATORY SYSTEM` |
| 23 | `APR Severity of Illness Code` | String -> Integer | Skor tingkat keparahan penyakit (`1` Minor s.d. `4` Extreme) | `3`, `2` |
| 24 | `APR Severity of Illness Description` | String -> String (Ordinal) | Label tingkat keparahan klinis | `Major`, `Moderate` |
| 25 | `APR Risk of Mortality` | String -> String (Ordinal) | Kategori risiko mortalitas klinis | `Extreme`, `Minor` |
| 26 | `APR Medical Surgical Description` | String -> String | Klasifikasi perawatan medis non-bedah vs bedah | `Medical`, `Surgical` |
| 27 | `Payment Typology 1` | String -> String | Sumber pembayaran utama biaya rawat inap | `Medicare`, `Private Health Insurance` |
| 28 | `Payment Typology 2` | String -> String | Sumber pembayaran sekunder (bila ada) | `Medicaid`, `Private Health Insurance` |
| 29 | `Payment Typology 3` | String -> String | Sumber pembayaran tersier (bila ada) | `Self-Pay`, `Medicaid` |
| 30 | `Birth Weight` | String -> String | Berat lahir dalam gram khusus pasien bayi baru lahir | `03100`, `03500` |
| 31 | `Emergency Department Indicator` | String -> String (Biner) | Penanda masuk melalui Instalasi Gawat Darurat (`Y` / `N`) | `Y`, `N` |
| 32 | `Total Charges` | String -> Double | Total tagihan kotor rumah sakit (satuan USD) | `320922.43`, `61665.22` |
| 33 | `Total Costs` | String -> Double | Estimasi biaya aktual pelayanan rumah sakit (satuan USD) | `60241.34`, `9180.69` |

## 2.4 Aspek Legal dan Etika

Dataset SPARCS 2021 merupakan *De-Identified Public Use File* yang dipublikasikan oleh New York State Department of Health sesuai regulasi privasi kesehatan Amerika Serikat (**HIPAA**). Untuk melindungi kerahasiaan pasien, seluruh pengenal langsung seperti nama pasien, nomor rekam medis, nomor asuransi, serta tanggal masuk dan tanggal keluar harian telah dihapus; kode pos domisili dipotong menjadi 3 digit (atau dikosongkan pada wilayah berpenduduk < 20.000 jiwa), sedangkan usia dikelompokkan dalam interval kategori. Pada fasilitas atau kasus sensitif tertentu, identitas rumah sakit dan wilayah layanan ikut disamarkan (*redacted*, terlihat pada 5.214 baris tanpa `Hospital Service Area`). Dalam proyek ini, seluruh analisis disajikan secara agregat tanpa berupaya melakukan re-identifikasi individu maupun pengaitan terhadap sumber data eksternal yang memuat identitas pribadi.
