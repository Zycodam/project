# LAPORAN TUGAS BESAR
## BBK3BAB3 – Data Warehouse dan Business Intelligence

---

## 1. Sampul (Cover)

- **Judul Proyek**: Perancangan Data Warehouse, Pipeline ETL Pentaho, Prediksi Pembatalan Reservasi, dan Dashboard KPI Eksekutif pada Domain Pariwisata & Perhotelan (Perspektif Keuangan)
- **Mata Kuliah**: BBK3BAB3 – Data Warehouse dan Business Intelligence
- **Domain Studi Kasus**: Pariwisata & Perhotelan (*Hotel Booking Demand*)
- **Kelas / Kelompok**: Kelas `[XX]` – Kelompok `[XX]` *(ubah sesuai kelas & kelompok Anda)*
- **Anggota Kelompok (4 Mahasiswa)**:
  1. `[Nama Mahasiswa 1]` – `[NIM 1]`
  2. `[Nama Mahasiswa 2]` – `[NIM 2]`
  3. `[Nama Mahasiswa 3]` – `[NIM 3]`
  4. `[Nama Mahasiswa 4]` – `[NIM 4]`
- **Tautan Dashboard Online**: `[Tempel tautan Looker Studio / Power BI setelah publish dari outputs/dashboard_data/]`
- **Tahun**: 2026

---

## 2. Perumusan Objective, Balanced Scorecard, dan KPI

### 2.1 Perspektif Balanced Scorecard & Objective
- **Perspektif Balanced Scorecard**: **Keuangan (*Financial Perspective*)**
- **Strategic Objective**: *Meningkatkan profitabilitas dan stabilitas pendapatan hotel melalui optimalisasi tarif kamar harian (ADR), peningkatan lama menginap tamu, serta mitigasi risiko pembatalan reservasi yang menyebabkan kehilangan pendapatan.*

### 2.2 Penurunan Menjadi 5 Key Performance Indicators (KPI)

| No | Nama KPI | Definisi & Formula | Target | Sumber |
| :-: | :--- | :--- | :---: | :--- |
| 1 | **Average Daily Rate (ADR) Terealisasi** | $\text{ADR} = \frac{\sum \text{adr}_{\text{check-out}}}{N_{\text{check-out}}}$ (EUR/malam) | **≥ €100,00** | Data Warehouse (`fact_booking`) |
| 2 | **Tingkat Pembatalan Reservasi (*Cancellation Rate*)** | $\frac{N_{\text{canceled}}}{N_{\text{total}}} \times 100\%$ | **≤ 25,00%** | Data Warehouse (`fact_booking`) |
| 3 | **Persentase Pendapatan Hilang (*Revenue Loss Rate*)** | $\frac{\sum \text{revenue\_loss}}{\sum \text{estimated\_revenue}} \times 100\%$ | **≤ 20,00%** | Data Warehouse (`fact_booking`) |
| 4 | **Rata-rata Lama Menginap (*ALOS Check-Out*)** | $\frac{\sum \text{total\_nights}_{\text{check-out}}}{N_{\text{check-out}}}$ (malam) | **≥ 3,00 malam** | Data Warehouse (`fact_booking`) |
| 5 | **Proporsi Reservasi Berisiko Tinggi Batal (*High-Risk Booking Rate*)** | $\frac{N_{P(\text{batal}) \ge 0{,}65}}{N_{\text{total}}} \times 100\%$ | **≤ 25,00%** | Data Mining Prediktif (GBDT) |

---

## 3. Analisis Sumber Data & Exploratory Data Analysis (EDA)

### 3.1 Deskripsi Sumber Data
1. **Data Utama (`data/raw/hotel_bookings.csv`)**:
   - *Hotel Booking Demand Dataset* (Antonio, Almeida, & Nunes; tersedia di Kaggle).
   - Berisi **119.390 baris** dan **32 kolom** data reservasi dari dua properti hotel di Portugal (*City Hotel* dan *Resort Hotel*) periode **2015–2017**.
2. **Data Pendukung 1 (`data/raw/dim_country_ref.csv`)**:
   - Master referensi **178 kode negara ISO-3** yang memetakan kode `country` menjadi nama negara lengkap (`country_name`), wilayah/benua (`region`), dan tipe pasar (`Domestic (Portugal)` vs `International`).
3. **Data Pendukung 2 (`data/raw/dim_holiday_season_ref.csv`)**:
   - Kalender harian periode **2015–2017 (1.096 hari)** yang menambahkan atribut musim pariwisata Eropa/Portugal (*Peak Season* Jun–Agu, *Shoulder Season* Apr–Mei & Sep–Okt, *Off-Peak Season* Nov–Mar), indikator akhir pekan (`is_weekend`), dan hari libur nasional Portugal (`is_portugal_holiday`).

### 3.2 Audit Kualitas Data & Masalah yang Ditemukan
Dari pemeriksaan awal pada 119.390 baris mentah ditemukan beberapa masalah kualitas data:
- **Missing Values**: `company` (112.593 baris / 94,3%), `agent` (16.340 baris / 13,7%), `country` (488 baris / 0,4%), `children` (4 baris).
- **Anomali Bisnis**:
  - `total_guests == 0`: **180 baris** (reservasi tanpa tamu dewasa/anak/bayi).
  - `total_nights == 0`: **715 baris** (durasi menginap 0 malam).
  - `adr <= 0`: **1.960 baris** (1 baris negatif dan 1.959 baris bernilai 0).
  - `adr > 1000`: **1 baris** outlier ekstrem (€5.400/malam).
  - Kategori `'Undefined'`: `meal` (1.169 baris, distandarisasi ke `'SC'` / *Self Catering*), `market_segment` (2 baris), `distribution_channel` (5 baris).
- **Aturan Pembersihan (Cleaning)**: Menghapus **1.997 baris anomali** sehingga tersisa **117.393 baris bersih** yang valid untuk dimuat ke Data Warehouse.

### 3.3 Temuan Utama EDA
- **Perbandingan Hotel**: *City Hotel* (78.087 reservasi) memiliki tingkat pembatalan jauh lebih tinggi (**42,22%**, kerugian €10,88 juta) dibandingkan *Resort Hotel* (39.306 reservasi, pembatalan **28,08%**, kerugian €5,84 juta).
- **Pola Musiman (Data Pendukung Kalender)**: *Peak Season* mencatat ADR tertinggi (**€130,38**) namun juga menyumbang kerugian pembatalan terbesar (**€7,43 juta**), sedangkan *Off-Peak Season* memiliki ADR terendah (**€77,87**) dan pembatalan lebih rendah (**33,03%**).
- **Pasar Domestik vs Internasional (Data Pendukung Negara)**: Tamu domestik Portugal (`Domestic`) mencatat tingkat pembatalan sangat tinggi (**58,12%**, kerugian €8,58 juta), jauh di atas tamu `International` (**23,78%**, realized revenue €20,36 juta).
- **Segmen Pasar & Deposit**: `Online TA` adalah penyumbang volume (56.088) sekaligus kerugian pembatalan terbesar (**€10,23 juta**). Segmen `Groups` memiliki pembatalan **61,73%**, sementara `Direct` hanya **15,39%**. Menariknya, kategori `Non Refund` mencatat pembatalan **99,36%**, mencerminkan pola pemesanan blok/agen jangka panjang yang dibatalkan sebelum pelunasan pada hotel Portugal tersebut.

*(Lampirkan grafik EDA dari folder `outputs/charts/`: `01_eda_cancellation_by_hotel_season.png`, `02_eda_monthly_revenue_trend.png`, `03_eda_cancellation_drivers.png`, dan `04_eda_top_countries_region.png`.)*

---

## 4. Star Schema & Implementasi RDBMS

### 4.1 Desain Star Schema
Skema terdiri dari **1 Tabel Fakta (`fact_booking`)** dan **6 Tabel Dimensi**:

```mermaid
erDiagram
    fact_booking }o--|| dim_date : "date_key"
    fact_booking }o--|| dim_hotel : "hotel_key"
    fact_booking }o--|| dim_country : "country_key"
    fact_booking }o--|| dim_channel : "channel_key"
    fact_booking }o--|| dim_customer : "customer_key"
    fact_booking }o--|| dim_room : "room_key"

    fact_booking {
        bigint booking_id PK
        int date_key FK
        int hotel_key FK
        int country_key FK
        int channel_key FK
        int customer_key FK
        int room_key FK
        smallint is_canceled
        int lead_time
        smallint total_nights
        smallint total_guests
        numeric adr
        numeric estimated_revenue
        numeric realized_revenue
        numeric revenue_loss
        numeric cancel_risk_prob
        varchar cancel_risk_tier
    }
    dim_date {
        int date_key PK
        date full_date
        smallint year
        varchar quarter
        varchar season
        smallint is_weekend
        smallint is_portugal_holiday
    }
    dim_hotel {
        int hotel_key PK
        varchar hotel_name
    }
    dim_country {
        int country_key PK
        varchar country_code
        varchar country_name
        varchar region
        varchar market_type
    }
    dim_channel {
        int channel_key PK
        varchar market_segment
        varchar distribution_channel
    }
    dim_customer {
        int customer_key PK
        varchar customer_type
        smallint is_repeated_guest
        varchar deposit_type
    }
    dim_room {
        int room_key PK
        varchar reserved_room_type
        varchar assigned_room_type
        smallint room_changed_flag
        varchar meal_package
    }
```

### 4.2 Ringkasan Populasi Tabel Star Schema
| Tabel | Jenis | Jumlah Baris | Sumber |
| :--- | :--- | ---: | :--- |
| `dim_date` | Dimensi | 1.096 | Data Pendukung Kalender (2015–2017) |
| `dim_hotel` | Dimensi | 2 | Data Utama (`City Hotel`, `Resort Hotel`) |
| `dim_country` | Dimensi | 178 | Data Pendukung Master Negara ISO-3 |
| `dim_channel` | Dimensi | 23 | Kombinasi `market_segment` × `distribution_channel` |
| `dim_customer` | Dimensi | 19 | Kombinasi `customer_type` × `is_repeated_guest` × `deposit_type` |
| `dim_room` | Dimensi | 160 | Kombinasi kamar reservasi, kamar aktual, & paket makanan |
| `fact_booking` | **Fakta** | **117.393** | Transaksi reservasi bersih + measures finansial |

### 4.3 Implementasi DDL di PostgreSQL
Skrip DDL lengkap (pembuatan schema `dw_hotel`, 7 tabel, *foreign keys*, 6 *indexes*, serta 2 *views* analitik `vw_kpi_executive_summary` dan `vw_monthly_hotel_performance`) tersedia pada file `sql/01_star_schema_ddl.sql`.

---

## 5. Implementasi ETL (Pentaho Data Integration 9.4)

Pipeline ETL diimplementasikan pada file transformasi **`pentaho/etl_hotel_dw.ktr`** (Pentaho PDI 9.4 CE / Kettle) yang terdiri dari 7 *step*:
1. **Extract Hotel Bookings CSV**: membaca 119.390 baris data utama.
2. **Extract Master Country CSV**: membaca 178 baris data pendukung negara.
3. **Extract Calendar Season CSV**: membaca 1.096 baris data pendukung kalender musim & libur.
4. **Clean and Enrich Measures (*Modified Java Script Value*)**: mengisi missing value (`children → 0`, `country → UNK`, `meal Undefined → SC`), membentuk `date_key`, `total_nights`, `total_guests`, `room_changed_flag`, `estimated_revenue`, `realized_revenue`, dan `revenue_loss`.
5. **Filter Valid Bookings (*Filter Rows*)**: menyaring baris anomali sehingga 119.390 baris menjadi **117.393 baris bersih**.
6. **Lookup Master Country & Lookup Calendar Season (*Stream Lookup*)**: menggabungkan atribut `country_name`, `region`, `market_type`, `season`, `is_weekend`, dan `is_portugal_holiday`.
7. **Load Staging DW CSV (*Text File Output* / *Table Output PostgreSQL*)**: menyimpan 117.393 baris terintegrasi siap muat ke `dw_hotel`.

### Hasil Verifikasi Eksekusi Pentaho (`Pan.bat`)
- **Waktu Proses**: 2 detik (~58.696 baris/detik)
- **Status Error**: **0 Error (`E=0`)**
- **Baris Input → Output**: 119.390 → **117.393 baris valid**

*(Lampirkan screenshot canvas transformasi & Step Metrics dari Pentaho Spoon saat demo/laporan.)*

---

## 6. Implementasi Data Mining Prediktif

### 6.1 Metodologi Pemodelan
- **Tugas**: Klasifikasi Biner – memprediksi pembatalan reservasi (`is_canceled`: `0` = Tidak Batal, `1` = Batal).
- **Pencegahan *Data Leakage***: Kolom `reservation_status` dan `reservation_status_date` dibuang sebelum pemodelan karena merekam hasil akhir reservasi.
- **Pembagian Data**: *Stratified Train-Test Split* **80% Latih (93.915 baris)** dan **20% Uji (23.478 baris)**.
- **Algoritma yang Dibandingkan**: *Logistic Regression*, *Decision Tree (CART)*, *Random Forest*, dan *Gradient Boosted Decision Trees (GBDT)*.

### 6.2 Perbandingan Performa Model (Data Uji)
| Model Klasifikasi | Accuracy | Precision | Recall | F1-Score | ROC-AUC |
| :--- | :---: | :---: | :---: | :---: | :---: |
| Logistic Regression | 81,53% | 81,18% | 66,04% | 72,83% | 0,8950 |
| Decision Tree (CART) | 83,74% | 79,13% | 76,90% | 78,00% | 0,9150 |
| Random Forest | **85,24%** | **84,61%** | 74,09% | 79,00% | 0,9282 |
| **Gradient Boosting (GBDT) *(Terpilih)*** | 85,04% | 82,42% | **76,39%** | **79,29%** | **0,9299** |

**Model Terpilih**: **Gradient Boosting (GBDT)** karena meraih **ROC-AUC tertinggi (0,9299)** dan **F1-Score tertinggi (79,29%)**, dengan *Confusion Matrix* data uji: `TN = 13.243`, `FP = 1.434`, `FN = 2.078`, `TP = 6.723`.

### 6.3 Faktor Utama Penyebab Pembatalan (*Feature Importance*)
1. `deposit_type_Non Refund` (38,12%)
2. `market_segment_Online TA` (8,18%)
3. `lead_time` (7,91%)
4. `market_type_Domestic (Portugal)` (7,50%) *(fitur hasil integrasi data pendukung!)*
5. `total_of_special_requests` (6,45%)
6. `room_changed_flag` (6,08%)
7. `required_car_parking_spaces` (5,73%)

### 6.4 Segmentasi Risiko & Validasi Bisnis
Skor probabilitas GBDT dikelompokkan menjadi 3 tier risiko untuk mendukung KPI #5:
- **Low Risk** ($P < 0{,}35$): 68.088 reservasi (58,00%) → aktual batal hanya **9,69%**.
- **Medium Risk** ($0{,}35 \le P < 0{,}65$): 18.426 reservasi (15,70%) → aktual batal **51,43%**.
- **High Risk** ($P \ge 0{,}65$): **30.879 reservasi (26,30%)** → aktual batal mencapai **90,46%**, dengan potensi **Revenue at Risk sebesar €12,02 juta**.

*(Lampirkan grafik dari `outputs/charts/`: `05_dm_model_comparison.png`, `06_dm_confusion_matrix_roc.png`, dan `07_dm_feature_importance.png`.)*

---

## 7. Perancangan Dashboard KPI & Rekomendasi Eksekutif

### 7.1 Evaluasi Pencapaian 5 KPI (Status Tercapai / Tidak Tercapai)
| No | KPI | Nilai Aktual | Target | Status |
| :-: | :--- | :---: | :---: | :---: |
| 1 | Average Daily Rate (ADR) Terealisasi | **€102,38** | ≥ €100,00 | **TERCAPAI** |
| 2 | Tingkat Pembatalan Reservasi (*Cancellation Rate*) | **37,49%** | ≤ 25,00% | **TIDAK TERCAPAI** |
| 3 | Persentase Pendapatan Hilang (*Revenue Loss Rate*) | **39,15%** (€16,72 jt) | ≤ 20,00% | **TIDAK TERCAPAI** |
| 4 | Rata-rata Lama Menginap (*ALOS Check-Out*) | **3,43 malam** | ≥ 3,00 malam | **TERCAPAI** |
| 5 | Proporsi Reservasi Berisiko Tinggi Batal (*Data Mining*) | **26,30%** (€12,02 jt *at risk*) | ≤ 25,00% | **TIDAK TERCAPAI** |

**Ringkasan Eksekutif**: Hotel sudah berhasil menjaga daya tarik harga (**ADR €102,38**) dan durasi menginap (**3,43 malam**), namun **profitabilitas tergerus berat oleh tingginya pembatalan (37,49%)** yang menyebabkan hilangnya **39,15% potensi pendapatan (€16,72 juta dari €42,71 juta)**.

### 7.2 Implementasi Dashboard
- **Pratinjau Interaktif Lokal**: `outputs/dashboard_eksekutif_hotel.html` (menampilkan 5 kartu KPI berstatus Tercapai/Tidak Tercapai, tren bulanan Realized Revenue vs Loss, segmentasi risiko Data Mining, kerugian per Market Segment, Top 10 negara, dan panel rekomendasi).
- **Dataset Siap Publish ke Looker Studio / Power BI** (agar memperoleh tautan online gratis untuk laporan):
  - `outputs/dashboard_data/01_kpi_cards.csv`
  - `outputs/dashboard_data/02_monthly_hotel_performance.csv`
  - `outputs/dashboard_data/03_segment_deposit_risk.csv`
  - `outputs/dashboard_data/04_country_region_summary.csv`

### 7.3 Rekomendasi Strategis bagi Tim Eksekutif
1. **Terapkan Kebijakan Deposit Bertahap pada Reservasi *High Risk***: Fokus pada segmen `Online TA` (kerugian €10,23 juta), `Groups` (batal 61,73%), dan pasar domestik Portugal (batal 58,12%). Reservasi dengan probabilitas batal $\ge 65\%$ (umumnya *lead time* panjang) diwajibkan membayar DP 20–30% dengan batas *free cancellation* maksimal H-14.
2. **Audit Kontrak *Non Refund* & *Smart Overbooking***: Evaluasi ulang mekanisme penagihan reservasi `Non Refund` yang tercatat batal 99,36% agar tidak menjadi blok kamar fiktif, serta manfaatkan probabilitas model GBDT (AUC 0,9299) untuk menghitung kuota *overbooking* aman di *Peak Season*.
3. **Konversi Tamu ke Kanal *Direct* & Program Loyalitas**: Kanal `Direct` hanya memiliki pembatalan 15,39% dengan ADR tinggi (€117,71). Berikan insentif parkir gratis atau prioritas *room request* untuk pemesanan langsung melalui situs hotel.

---

## 8. Pembagian Tugas Anggota Tim

| No | Nama & NIM | Peran Utama | Tanggung Jawab Detail |
| :-: | :--- | :--- | :--- |
| 1 | `[Anggota 1]` | Business Analyst & Dashboard | Perumusan BSC, Objective, 5 KPI, desain dashboard Looker Studio/Power BI, dan penyusunan rekomendasi eksekutif |
| 2 | `[Anggota 2]` | Data Engineer (DW & SQL) | Analisis sumber data utama & pendukung, perancangan Star Schema, implementasi DDL & Views di PostgreSQL |
| 3 | `[Anggota 3]` | ETL Engineer (Pentaho) | Perancangan, eksekusi, pengujian, dan dokumentasi transformasi ETL di Pentaho PDI 9.4 (`etl_hotel_dw.ktr`) |
| 4 | `[Anggota 4]` | Data Scientist (EDA & ML) | Pelaksanaan EDA, pemodelan klasifikasi prediksi pembatalan (4 model), evaluasi ROC-AUC/Confusion Matrix, & scoring risiko |

---

## 9. Lampiran Bukti Penggunaan AI

Sesuai ketentuan tugas besar, berikut dokumentasi pemanfaatan AI selama pengerjaan proyek:
- **Alat AI yang Digunakan**: Antigravity AI Assistant
- **Tahap Pengerjaan yang Dibantu AI**:
  1. Perumusan Objective, Perspektif Balanced Scorecard (Keuangan), dan 5 KPI terukur beserta target.
  2. Pembuatan skrip pengayaan data pendukung (Master Negara ISO-3 & Kalender Musim/Libur Portugal 2015–2017) serta skrip EDA & visualisasi grafik.
  3. Perancangan Star Schema, penulisan skrip DDL & Views PostgreSQL (`sql/01_star_schema_ddl.sql`), serta pembuatan & verifikasi file transformasi Pentaho PDI 9.4 (`pentaho/etl_hotel_dw.ktr`).
  4. Pemodelan Data Mining prediktif (perbandingan 4 algoritma klasifikasi, pencegahan *data leakage*, evaluasi metrik, dan scoring risiko).
  5. Pembuatan purwarupa Dashboard Eksekutif Interaktif (`outputs/dashboard_eksekutif_hotel.html`) dan penyusunan draft laporan.
- **Bukti Percakapan**: `[Lampirkan link ekspor percakapan atau file HTML hasil ekspor percakapan ini]`
