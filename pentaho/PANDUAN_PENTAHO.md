# Panduan Menjalankan ETL Pentaho PDI 9.4 (Spoon & Pan)

## 1. Membuka Transformasi di Pentaho Spoon (GUI — untuk Screenshot Laporan & Demo)
1. Jalankan `C:\Pentaho\data-integration\Spoon.bat`.
2. Klik **File → Open**, lalu pilih file:
   `C:\Users\Elzam Adam\.gemini\antigravity\scratch\tubes-dwbi-hotel\pentaho\etl_hotel_dw.ktr`
3. Anda akan melihat 7 *step* ETL yang terhubung rapi:
   - **Extract Hotel Bookings CSV** (Data Utama: 119.390 baris)
   - **Clean and Enrich Measures** (Cleaning missing value, standarisasi kategori, hitung `total_nights`, `total_guests`, `date_key`, `estimated_revenue`, `realized_revenue`, `revenue_loss`)
   - **Filter Valid Bookings** (Menyaring anomali: 119.390 → 117.393 baris bersih)
   - **Extract Master Country CSV** + **Lookup Master Country** (Integrasi Data Pendukung 1: 178 negara → `country_name`, `region`, `market_type`)
   - **Extract Calendar Season CSV** + **Lookup Calendar Season** (Integrasi Data Pendukung 2: 1.096 hari → `season`, `is_weekend`, `is_portugal_holiday`)
   - **Load Staging DW CSV** (Output terintegrasi ke `data/processed/pentaho_etl_output.csv`)
4. Klik tombol **Run (▶)** di toolbar atas Spoon untuk menjalankan dan mengambil screenshot *Step Metrics* (0 error, ~58.000 baris/detik).

## 2. Menjalankan Lewat Command Line (`Pan.bat`)
```bat
C:\Pentaho\data-integration\Pan.bat -file="C:\Users\Elzam Adam\.gemini\antigravity\scratch\tubes-dwbi-hotel\pentaho\etl_hotel_dw.ktr" -level=Basic
```

## 3. Memuat ke Database PostgreSQL (`dw_hotel`)
1. Buat database `dw_hotel_bi` di pgAdmin / psql dan jalankan skrip DDL:
   `sql/01_star_schema_ddl.sql`
2. Di Pentaho Spoon, buka tab **View → Database connections → New**:
   - **Connection Type**: PostgreSQL *(driver `postgresql-42.2.23.jar` sudah terpasang di `C:\Pentaho\data-integration\lib\`)*
   - **Host**: `localhost` | **Port**: `5432` | **Database**: `dw_hotel_bi`
3. Untuk demo loading ke PostgreSQL, Anda bisa:
   - Menambahkan step **Table Output** di Spoon dari CSV dimensi (`dim_*.csv`) dan `fact_booking.csv`, **atau**
   - Menjalankan perintah `\copy` di `psql` langsung dari folder `data/processed/`:
     ```sql
     \copy dw_hotel.dim_date FROM 'C:/Users/Elzam Adam/.gemini/antigravity/scratch/tubes-dwbi-hotel/data/processed/dim_date.csv' CSV HEADER;
     \copy dw_hotel.dim_hotel FROM 'C:/Users/Elzam Adam/.gemini/antigravity/scratch/tubes-dwbi-hotel/data/processed/dim_hotel.csv' CSV HEADER;
     \copy dw_hotel.dim_country FROM 'C:/Users/Elzam Adam/.gemini/antigravity/scratch/tubes-dwbi-hotel/data/processed/dim_country.csv' CSV HEADER;
     \copy dw_hotel.dim_channel FROM 'C:/Users/Elzam Adam/.gemini/antigravity/scratch/tubes-dwbi-hotel/data/processed/dim_channel.csv' CSV HEADER;
     \copy dw_hotel.dim_customer FROM 'C:/Users/Elzam Adam/.gemini/antigravity/scratch/tubes-dwbi-hotel/data/processed/dim_customer.csv' CSV HEADER;
     \copy dw_hotel.dim_room FROM 'C:/Users/Elzam Adam/.gemini/antigravity/scratch/tubes-dwbi-hotel/data/processed/dim_room.csv' CSV HEADER;
     \copy dw_hotel.fact_booking(booking_id,date_key,hotel_key,country_key,channel_key,customer_key,room_key,is_canceled,lead_time,stays_in_weekend_nights,stays_in_week_nights,total_nights,adults,children,babies,total_guests,adr,estimated_revenue,realized_revenue,revenue_loss,booking_changes,previous_cancellations,days_in_waiting_list,required_car_parking_spaces,total_of_special_requests) FROM 'C:/Users/Elzam Adam/.gemini/antigravity/scratch/tubes-dwbi-hotel/data/processed/fact_booking.csv' CSV HEADER;
     ```
