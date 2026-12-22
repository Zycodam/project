-- ============================================================================
-- 02_load_data.sql (PORTABLE - menggunakan path relatif dari folder proyek)
-- Jalankan melalui load_to_postgres.bat atau dari root folder tubes-dwbi-hotel
-- ============================================================================

SET search_path TO dw_hotel;

TRUNCATE TABLE fact_booking, dim_room, dim_customer, dim_channel, dim_country, dim_hotel, dim_date RESTART IDENTITY CASCADE;

\copy dim_date     FROM 'data/processed/dim_date.csv'            WITH (FORMAT csv, HEADER true, ENCODING 'UTF8');
\copy dim_hotel    FROM 'data/processed/dim_hotel.csv'           WITH (FORMAT csv, HEADER true, ENCODING 'UTF8');
\copy dim_country  FROM 'data/processed/dim_country.csv'         WITH (FORMAT csv, HEADER true, ENCODING 'UTF8');
\copy dim_channel  FROM 'data/processed/dim_channel.csv'         WITH (FORMAT csv, HEADER true, ENCODING 'UTF8');
\copy dim_customer FROM 'data/processed/dim_customer.csv'        WITH (FORMAT csv, HEADER true, ENCODING 'UTF8');
\copy dim_room     FROM 'data/processed/dim_room.csv'            WITH (FORMAT csv, HEADER true, ENCODING 'UTF8');
\copy fact_booking FROM 'data/processed/fact_booking_scored.csv' WITH (FORMAT csv, HEADER true, ENCODING 'UTF8');

SELECT 'dim_date'     AS table_name, COUNT(*) AS row_count FROM dim_date
UNION ALL SELECT 'dim_hotel',    COUNT(*) FROM dim_hotel
UNION ALL SELECT 'dim_country',  COUNT(*) FROM dim_country
UNION ALL SELECT 'dim_channel',  COUNT(*) FROM dim_channel
UNION ALL SELECT 'dim_customer', COUNT(*) FROM dim_customer
UNION ALL SELECT 'dim_room',     COUNT(*) FROM dim_room
UNION ALL SELECT 'fact_booking', COUNT(*) FROM fact_booking;

SELECT * FROM vw_kpi_executive_summary;
