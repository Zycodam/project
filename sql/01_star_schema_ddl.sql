-- ============================================================================
-- TUGAS BESAR BBK3BAB3 - DATA WAREHOUSE DAN BUSINESS INTELLIGENCE
-- Domain         : Pariwisata & Perhotelan (Hotel Booking Demand)
-- Perspektif BSC : Keuangan
-- RDBMS Target   : PostgreSQL 14+
-- Skema          : Star Schema (1 Tabel Fakta + 6 Tabel Dimensi + Views KPI)
-- ============================================================================

-- Opsional: buat database & schema khusus
-- CREATE DATABASE dw_hotel_bi;
-- \c dw_hotel_bi;

CREATE SCHEMA IF NOT EXISTS dw_hotel;
SET search_path TO dw_hotel;

-- ============================================================================
-- 1. TABEL DIMENSI (6 Dimensi)
-- ============================================================================

-- Dimensi 1: Tanggal Kedatangan (diperkaya Data Pendukung Kalender Libur & Musim)
DROP TABLE IF EXISTS fact_booking CASCADE;
DROP TABLE IF EXISTS dim_date CASCADE;
DROP TABLE IF EXISTS dim_hotel CASCADE;
DROP TABLE IF EXISTS dim_country CASCADE;
DROP TABLE IF EXISTS dim_channel CASCADE;
DROP TABLE IF EXISTS dim_customer CASCADE;
DROP TABLE IF EXISTS dim_room CASCADE;

CREATE TABLE dim_date (
    date_key            INTEGER PRIMARY KEY,           -- Format YYYYMMDD
    full_date           DATE NOT NULL UNIQUE,
    year                SMALLINT NOT NULL,
    quarter             VARCHAR(2) NOT NULL,           -- Q1..Q4
    month_num           SMALLINT NOT NULL,
    month_name          VARCHAR(15) NOT NULL,
    day_of_month        SMALLINT NOT NULL,
    day_of_week         VARCHAR(15) NOT NULL,
    is_weekend          SMALLINT NOT NULL DEFAULT 0,   -- 1 = Sabtu/Minggu
    season              VARCHAR(20) NOT NULL,          -- Peak / Shoulder / Off-Peak Season
    is_portugal_holiday SMALLINT NOT NULL DEFAULT 0,
    holiday_name        VARCHAR(60)
);

-- Dimensi 2: Hotel
CREATE TABLE dim_hotel (
    hotel_key           SERIAL PRIMARY KEY,
    hotel_name          VARCHAR(50) NOT NULL UNIQUE    -- City Hotel / Resort Hotel
);

-- Dimensi 3: Negara Asal Tamu (diperkaya Data Pendukung Master ISO-3 Negara)
CREATE TABLE dim_country (
    country_key         SERIAL PRIMARY KEY,
    country_code        VARCHAR(10) NOT NULL UNIQUE,   -- ISO-3 (PRT, GBR, FRA, ..., UNK)
    country_name        VARCHAR(80) NOT NULL,
    region              VARCHAR(30) NOT NULL,          -- Europe, Asia, North America, dll.
    market_type         VARCHAR(30) NOT NULL           -- Domestic (Portugal) / International / Unknown
);

-- Dimensi 4: Saluran Pemasaran & Distribusi
CREATE TABLE dim_channel (
    channel_key          SERIAL PRIMARY KEY,
    market_segment       VARCHAR(40) NOT NULL,
    distribution_channel VARCHAR(40) NOT NULL,
    UNIQUE (market_segment, distribution_channel)
);

-- Dimensi 5: Profil Pelanggan & Kebijakan Deposit
CREATE TABLE dim_customer (
    customer_key        SERIAL PRIMARY KEY,
    customer_type       VARCHAR(30) NOT NULL,          -- Transient, Contract, Group, Transient-Party
    is_repeated_guest   SMALLINT NOT NULL,             -- 0 = Baru, 1 = Tamu Berulang
    deposit_type        VARCHAR(30) NOT NULL,          -- No Deposit, Non Refund, Refundable
    UNIQUE (customer_type, is_repeated_guest, deposit_type)
);

-- Dimensi 6: Tipe Kamar & Paket Makanan
CREATE TABLE dim_room (
    room_key            SERIAL PRIMARY KEY,
    reserved_room_type  VARCHAR(5) NOT NULL,
    assigned_room_type  VARCHAR(5) NOT NULL,
    room_changed_flag   SMALLINT NOT NULL,             -- 1 jika kamar berubah dari reservasi awal
    meal_package        VARCHAR(15) NOT NULL,          -- BB, HB, FB, SC
    UNIQUE (reserved_room_type, assigned_room_type, room_changed_flag, meal_package)
);

-- ============================================================================
-- 2. TABEL FAKTA (1 Tabel Fakta)
-- ============================================================================

CREATE TABLE fact_booking (
    booking_id                  BIGSERIAL PRIMARY KEY,
    -- Foreign Keys ke Tabel Dimensi
    date_key                    INTEGER NOT NULL REFERENCES dim_date(date_key),
    hotel_key                   INTEGER NOT NULL REFERENCES dim_hotel(hotel_key),
    country_key                 INTEGER NOT NULL REFERENCES dim_country(country_key),
    channel_key                 INTEGER NOT NULL REFERENCES dim_channel(channel_key),
    customer_key                INTEGER NOT NULL REFERENCES dim_customer(customer_key),
    room_key                    INTEGER NOT NULL REFERENCES dim_room(room_key),

    -- Measures (Metrik Kuantitatif)
    is_canceled                 SMALLINT NOT NULL,         -- 0 = Tidak Batal, 1 = Batal
    lead_time                   INTEGER NOT NULL,          -- Hari antara booking & kedatangan
    stays_in_weekend_nights     SMALLINT NOT NULL,
    stays_in_week_nights        SMALLINT NOT NULL,
    total_nights                SMALLINT NOT NULL,         -- weekend + week nights
    adults                      SMALLINT NOT NULL,
    children                    SMALLINT NOT NULL,
    babies                      SMALLINT NOT NULL,
    total_guests                SMALLINT NOT NULL,         -- adults + children + babies
    adr                         NUMERIC(10, 2) NOT NULL,   -- Average Daily Rate (EUR)
    estimated_revenue           NUMERIC(12, 2) NOT NULL,   -- adr * total_nights
    realized_revenue            NUMERIC(12, 2) NOT NULL,   -- estimated_revenue jika is_canceled = 0
    revenue_loss                NUMERIC(12, 2) NOT NULL,   -- estimated_revenue jika is_canceled = 1
    booking_changes             SMALLINT NOT NULL DEFAULT 0,
    previous_cancellations      SMALLINT NOT NULL DEFAULT 0,
    days_in_waiting_list        SMALLINT NOT NULL DEFAULT 0,
    required_car_parking_spaces SMALLINT NOT NULL DEFAULT 0,
    total_of_special_requests   SMALLINT NOT NULL DEFAULT 0,

    -- Kolom Pengayaan Hasil Data Mining Prediktif (Opsional / Diisi pasca-scoring)
    cancel_risk_prob            NUMERIC(6, 4),             -- Probabilitas pembatalan (0.0000 - 1.0000)
    cancel_risk_tier            VARCHAR(15)                -- Low Risk / Medium Risk / High Risk
);

-- ============================================================================
-- 3. INDEX UNTUK PERFORMA QUERY ANALITIK & DASHBOARD
-- ============================================================================
CREATE INDEX idx_fact_date     ON fact_booking(date_key);
CREATE INDEX idx_fact_hotel    ON fact_booking(hotel_key);
CREATE INDEX idx_fact_country  ON fact_booking(country_key);
CREATE INDEX idx_fact_channel  ON fact_booking(channel_key);
CREATE INDEX idx_fact_customer ON fact_booking(customer_key);
CREATE INDEX idx_fact_canceled ON fact_booking(is_canceled);

-- ============================================================================
-- 4. VIEWS ANALITIK UNTUK MENJAWAB KPI DI DASHBOARD
-- ============================================================================

-- View 1: Ringkasan 5 KPI Utama Perspektif Keuangan + Status Pencapaian Target
CREATE OR REPLACE VIEW vw_kpi_executive_summary AS
SELECT
    COUNT(*) AS total_bookings,
    ROUND(AVG(CASE WHEN is_canceled = 0 THEN adr END), 2) AS kpi_1_adr_realized_eur,
    CASE WHEN AVG(CASE WHEN is_canceled = 0 THEN adr END) >= 100 THEN 'TERCAPAI' ELSE 'TIDAK TERCAPAI' END AS status_kpi_1_adr,

    ROUND(100.0 * SUM(is_canceled) / COUNT(*), 2) AS kpi_2_cancellation_rate_pct,
    CASE WHEN (100.0 * SUM(is_canceled) / COUNT(*)) <= 25 THEN 'TERCAPAI' ELSE 'TIDAK TERCAPAI' END AS status_kpi_2_cancel,

    ROUND(100.0 * SUM(revenue_loss) / NULLIF(SUM(estimated_revenue), 0), 2) AS kpi_3_revenue_loss_pct,
    CASE WHEN (100.0 * SUM(revenue_loss) / NULLIF(SUM(estimated_revenue), 0)) <= 20 THEN 'TERCAPAI' ELSE 'TIDAK TERCAPAI' END AS status_kpi_3_revloss,

    ROUND(AVG(CASE WHEN is_canceled = 0 THEN total_nights END), 2) AS kpi_4_alos_nights,
    CASE WHEN AVG(CASE WHEN is_canceled = 0 THEN total_nights END) >= 3.0 THEN 'TERCAPAI' ELSE 'TIDAK TERCAPAI' END AS status_kpi_4_alos,

    ROUND(100.0 * SUM(CASE WHEN cancel_risk_tier = 'High Risk' THEN 1 ELSE 0 END) / COUNT(*), 2) AS kpi_5_high_risk_rate_pct,
    CASE WHEN (100.0 * SUM(CASE WHEN cancel_risk_tier = 'High Risk' THEN 1 ELSE 0 END) / COUNT(*)) <= 25 THEN 'TERCAPAI' ELSE 'TIDAK TERCAPAI' END AS status_kpi_5_high_risk,

    ROUND(SUM(realized_revenue), 2) AS total_realized_revenue_eur,
    ROUND(SUM(revenue_loss), 2) AS total_revenue_loss_eur
FROM fact_booking;

-- View 2: Tren Bulanan & Musiman per Hotel
CREATE OR REPLACE VIEW vw_monthly_hotel_performance AS
SELECT
    d.year,
    d.month_num,
    d.month_name,
    d.season,
    h.hotel_name,
    COUNT(*) AS total_bookings,
    SUM(f.is_canceled) AS canceled_bookings,
    ROUND(100.0 * SUM(f.is_canceled) / COUNT(*), 2) AS cancellation_rate_pct,
    ROUND(AVG(CASE WHEN f.is_canceled = 0 THEN f.adr END), 2) AS avg_adr_realized,
    ROUND(SUM(f.realized_revenue), 2) AS realized_revenue_eur,
    ROUND(SUM(f.revenue_loss), 2) AS revenue_loss_eur
FROM fact_booking f
JOIN dim_date d ON f.date_key = d.date_key
JOIN dim_hotel h ON f.hotel_key = h.hotel_key
GROUP BY d.year, d.month_num, d.month_name, d.season, h.hotel_name
ORDER BY d.year, d.month_num, h.hotel_name;
