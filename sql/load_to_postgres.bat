@echo off
setlocal enabledelayedexpansion
echo ============================================================================
echo  LOADER PORTABLE STAR SCHEMA DATA WAREHOUSE HOTEL KE POSTGRESQL
echo ============================================================================

REM Pindah ke root folder proyek (1 level di atas folder sql)
cd /d "%~dp0.."

REM Deteksi otomatis psql.exe (PATH atau versi PostgreSQL 18..13)
set PSQL=
where psql >nul 2>nul
if %errorlevel%==0 (
    set PSQL=psql
) else (
    for %%V in (18 17 16 15 14 13) do (
        if exist "C:\Program Files\PostgreSQL\%%V\bin\psql.exe" (
            set "PSQL=C:\Program Files\PostgreSQL\%%V\bin\psql.exe"
            goto :found_psql
        )
    )
)
:found_psql
if "%PSQL%"=="" (
    echo [ERROR] psql.exe tidak ditemukan! Pastikan PostgreSQL sudah terpasang.
    pause
    exit /b 1
)
echo Menggunakan psql: "%PSQL%"

set /p PGUSER="Masukkan username PostgreSQL [default: postgres]: "
if "%PGUSER%"=="" set PGUSER=postgres

echo.
echo [1/3] Membuat database dw_hotel_bi (jika belum ada)...
"%PSQL%" -U %PGUSER% -h localhost -p 5432 -c "CREATE DATABASE dw_hotel_bi;" 2>nul

echo.
echo [2/3] Menjalankan DDL Star Schema (sql\01_star_schema_ddl.sql)...
"%PSQL%" -U %PGUSER% -h localhost -p 5432 -d dw_hotel_bi -f "sql\01_star_schema_ddl.sql"

echo.
echo [3/3] Memuat 6 tabel dimensi + 117.393 baris fact_booking + verifikasi KPI...
"%PSQL%" -U %PGUSER% -h localhost -p 5432 -d dw_hotel_bi -f "sql\02_load_data.sql"

echo.
echo SELESAI! Database dw_hotel_bi siap digunakan di pgAdmin dan Pentaho Spoon.
pause
