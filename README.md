# Tugas Besar BBK3BAB3 – Data Warehouse & Business Intelligence
**Domain:** Pariwisata & Perhotelan (*Hotel Booking Demand 2015–2017*)  
**Perspektif Balanced Scorecard:** Keuangan (*Financial Perspective*)

## Struktur Proyek
- `data/raw/` — Data utama (`hotel_bookings.csv`) + 2 data pendukung (`dim_country_ref.csv`, `dim_holiday_season_ref.csv`)
- `data/processed/` — Tabel Star Schema siap muat (`dim_*.csv`, `fact_booking.csv`, `fact_booking_scored.csv`), hasil ETL Pentaho, dan hasil scoring Data Mining (`booking_predictions.csv`)
- `sql/` — DDL Star Schema & Views PostgreSQL (`01_star_schema_ddl.sql`), skrip loader (`02_load_data.sql`), dan installer 1-klik (`load_to_postgres.bat`)
- `pentaho/` — Transformasi ETL Pentaho PDI 9.4 portable (`etl_hotel_dw.ktr`) + panduan (`PANDUAN_PENTAHO.md`)
- `scripts/` — Pipeline Python lengkap (`01` s.d. `06`) untuk data pendukung, EDA, Star Schema, Data Mining (4 model klasifikasi), Dashboard HTML, dan Laporan Word
- `outputs/` — 7 grafik PNG (`charts/`), CSV agregat Looker Studio/Power BI (`dashboard_data/`), dan Dashboard Eksekutif Interaktif (`dashboard_eksekutif_hotel.html`)
- `laporan/` — Draft Markdown (`Draft_Laporan_Tubes_DWBI_Hotel.md`) dan Laporan Word lengkap (`TugasBesar-DWBI-Perhotelan.docx`)

## Ringkasan Hasil 5 KPI
| No | KPI | Aktual | Target | Status |
| :-: | :--- | :---: | :---: | :---: |
| 1 | Average Daily Rate (ADR) Terealisasi | €102,38 | ≥ €100,00 | **TERCAPAI** |
| 2 | Tingkat Pembatalan Reservasi | 37,49% | ≤ 25,00% | **TIDAK TERCAPAI** |
| 3 | Persentase Pendapatan Hilang | 39,15% | ≤ 20,00% | **TIDAK TERCAPAI** |
| 4 | Rata-rata Lama Menginap (ALOS) | 3,43 malam | ≥ 3,00 malam | **TERCAPAI** |
| 5 | Proporsi Reservasi Risiko Tinggi Batal (GBDT, ROC-AUC 0,9299) | 26,30% | ≤ 25,00% | **TIDAK TERCAPAI** |

## Cara Menjalankan di Laptop Lain
1. **Dashboard HTML**: buka langsung `outputs/dashboard_eksekutif_hotel.html` di browser.
2. **PostgreSQL**: klik dua kali `sql/load_to_postgres.bat` (otomatis deteksi PostgreSQL 13–18).
3. **Pentaho Spoon (PDI 9.4 + Java JDK 8)**: buka `pentaho/etl_hotel_dw.ktr` di Spoon lalu klik **Run**.
4. **Python (opsional)**: `pip install pandas numpy matplotlib python-docx` lalu jalankan `scripts/01` s.d. `06`.
