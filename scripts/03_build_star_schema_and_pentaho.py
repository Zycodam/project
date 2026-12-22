"""
03_build_star_schema_and_pentaho.py
1. Menghasilkan file transformasi Pentaho PDI 9.4 yang valid: pentaho/etl_hotel_dw.ktr
2. Membangun seluruh tabel Star Schema (6 dimensi + 1 fakta) sebagai CSV terstruktur di data/processed/
   dan file hotel_bookings_clean.csv untuk tahap Data Mining.
"""

import os
import numpy as np
import pandas as pd

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW_DIR = os.path.join(BASE_DIR, "data", "raw")
PROC_DIR = os.path.join(BASE_DIR, "data", "processed")
PENTAHO_DIR = os.path.join(BASE_DIR, "pentaho")
os.makedirs(PROC_DIR, exist_ok=True)
os.makedirs(PENTAHO_DIR, exist_ok=True)

MONTH_MAP = {
    "January": 1, "February": 2, "March": 3, "April": 4,
    "May": 5, "June": 6, "July": 7, "August": 8,
    "September": 9, "October": 10, "November": 11, "December": 12,
}


def build_star_schema_csvs():
    df = pd.read_csv(os.path.join(RAW_DIR, "hotel_bookings.csv"), na_values=["NULL", "NA", ""])
    df_country = pd.read_csv(os.path.join(RAW_DIR, "dim_country_ref.csv"))
    df_cal = pd.read_csv(os.path.join(RAW_DIR, "dim_holiday_season_ref.csv"))

    # Transform & Cleaning
    df["children"] = df["children"].fillna(0).astype(int)
    df["country"] = df["country"].fillna("UNK").str.strip().str.upper()
    df["meal"] = df["meal"].replace("Undefined", "SC")
    df["agent"] = df["agent"].fillna(0).astype(int)
    df["has_company"] = df["company"].notna().astype(int)

    df["total_guests"] = df["adults"] + df["children"] + df["babies"]
    df["total_nights"] = df["stays_in_weekend_nights"] + df["stays_in_week_nights"]
    df["room_changed_flag"] = (df["reserved_room_type"] != df["assigned_room_type"]).astype(int)

    mask_valid = (
        (df["total_guests"] > 0)
        & (df["total_nights"] > 0)
        & (df["adr"] > 0)
        & (df["adr"] <= 1000)
        & (df["market_segment"] != "Undefined")
        & (df["distribution_channel"] != "Undefined")
    )
    df = df[mask_valid].copy().reset_index(drop=True)

    df["month_num"] = df["arrival_date_month"].map(MONTH_MAP)
    df["date_key"] = (
        df["arrival_date_year"] * 10000
        + df["month_num"] * 100
        + df["arrival_date_day_of_month"]
    )
    df["estimated_revenue"] = (df["adr"] * df["total_nights"]).round(2)
    df["realized_revenue"] = np.where(df["is_canceled"] == 0, df["estimated_revenue"], 0.0).round(2)
    df["revenue_loss"] = np.where(df["is_canceled"] == 1, df["estimated_revenue"], 0.0).round(2)

    # Enrich dengan Data Pendukung
    df = df.merge(df_country, left_on="country", right_on="country_code", how="left")
    df = df.merge(
        df_cal[["date_key", "full_date", "quarter", "season", "is_weekend", "is_portugal_holiday", "holiday_name"]],
        on="date_key",
        how="left",
    )

    # Simpan dataset bersih untuk Data Mining
    df.to_csv(os.path.join(PROC_DIR, "hotel_bookings_clean.csv"), index=False)

    # --- 1. dim_date ---
    dim_date = df_cal.copy()
    dim_date.to_csv(os.path.join(PROC_DIR, "dim_date.csv"), index=False)

    # --- 2. dim_hotel ---
    dim_hotel = pd.DataFrame({"hotel_name": sorted(df["hotel"].unique())})
    dim_hotel.insert(0, "hotel_key", range(1, len(dim_hotel) + 1))
    dim_hotel.to_csv(os.path.join(PROC_DIR, "dim_hotel.csv"), index=False)

    # --- 3. dim_country ---
    dim_country = df_country.copy().reset_index(drop=True)
    dim_country.insert(0, "country_key", range(1, len(dim_country) + 1))
    dim_country.to_csv(os.path.join(PROC_DIR, "dim_country.csv"), index=False)

    # --- 4. dim_channel ---
    dim_channel = df[["market_segment", "distribution_channel"]].drop_duplicates().sort_values(
        ["market_segment", "distribution_channel"]
    ).reset_index(drop=True)
    dim_channel.insert(0, "channel_key", range(1, len(dim_channel) + 1))
    dim_channel.to_csv(os.path.join(PROC_DIR, "dim_channel.csv"), index=False)

    # --- 5. dim_customer ---
    dim_customer = df[["customer_type", "is_repeated_guest", "deposit_type"]].drop_duplicates().sort_values(
        ["customer_type", "is_repeated_guest", "deposit_type"]
    ).reset_index(drop=True)
    dim_customer.insert(0, "customer_key", range(1, len(dim_customer) + 1))
    dim_customer.to_csv(os.path.join(PROC_DIR, "dim_customer.csv"), index=False)

    # --- 6. dim_room ---
    dim_room = df[["reserved_room_type", "assigned_room_type", "room_changed_flag", "meal"]].drop_duplicates().rename(
        columns={"meal": "meal_package"}
    ).sort_values(["reserved_room_type", "assigned_room_type", "meal_package"]).reset_index(drop=True)
    dim_room.insert(0, "room_key", range(1, len(dim_room) + 1))
    dim_room.to_csv(os.path.join(PROC_DIR, "dim_room.csv"), index=False)

    # --- 7. fact_booking ---
    fact = df.merge(dim_hotel, left_on="hotel", right_on="hotel_name", how="left")
    fact = fact.merge(dim_country[["country_key", "country_code"]], on="country_code", how="left")
    fact = fact.merge(dim_channel, on=["market_segment", "distribution_channel"], how="left")
    fact = fact.merge(dim_customer, on=["customer_type", "is_repeated_guest", "deposit_type"], how="left")
    fact = fact.merge(
        dim_room,
        left_on=["reserved_room_type", "assigned_room_type", "room_changed_flag", "meal"],
        right_on=["reserved_room_type", "assigned_room_type", "room_changed_flag", "meal_package"],
        how="left",
    )
    fact.insert(0, "booking_id", range(1, len(fact) + 1))

    fact_cols = [
        "booking_id", "date_key", "hotel_key", "country_key", "channel_key", "customer_key", "room_key",
        "is_canceled", "lead_time", "stays_in_weekend_nights", "stays_in_week_nights", "total_nights",
        "adults", "children", "babies", "total_guests", "adr",
        "estimated_revenue", "realized_revenue", "revenue_loss",
        "booking_changes", "previous_cancellations", "days_in_waiting_list",
        "required_car_parking_spaces", "total_of_special_requests",
    ]
    fact[fact_cols].to_csv(os.path.join(PROC_DIR, "fact_booking.csv"), index=False)

    print(f"[OK] Star Schema CSVs built in {PROC_DIR}:")
    print(f"  dim_date     : {len(dim_date):,} rows")
    print(f"  dim_hotel    : {len(dim_hotel):,} rows")
    print(f"  dim_country  : {len(dim_country):,} rows")
    print(f"  dim_channel  : {len(dim_channel):,} rows")
    print(f"  dim_customer : {len(dim_customer):,} rows")
    print(f"  dim_room     : {len(dim_room):,} rows")
    print(f"  fact_booking : {len(fact):,} rows")


def generate_pentaho_ktr():
    """Menghasilkan file transformasi Pentaho PDI 9.4 (.ktr) yang siap dibuka di Spoon & dijalankan di Pan."""
    raw_main = os.path.join(RAW_DIR, "hotel_bookings.csv").replace("\\", "/")
    raw_country = os.path.join(RAW_DIR, "dim_country_ref.csv").replace("\\", "/")
    raw_cal = os.path.join(RAW_DIR, "dim_holiday_season_ref.csv").replace("\\", "/")
    out_file = os.path.join(PROC_DIR, "pentaho_etl_output").replace("\\", "/")

    ktr_xml = """<?xml version="1.0" encoding="UTF-8"?>
<transformation>
  <info>
    <name>etl_hotel_dw</name>
    <description>ETL Data Utama (hotel_bookings.csv) + Data Pendukung (Negara &amp; Kalender Musim) ke Data Warehouse Hotel</description>
    <extended_description>Tugas Besar BBK3BAB3 - Data Warehouse dan Business Intelligence (Domain Perhotelan)</extended_description>
    <trans_version>1.0</trans_version>
    <trans_type>Normal</trans_type>
    <directory>/</directory>
    <parameters/>
    <log>
      <trans-log-table><connection/><schema/><table/></trans-log-table>
    </log>
    <maxdate><connection/><table/><field/><offset>0.0</offset><maxdiff>0.0</maxdiff></maxdate>
    <size_rowset>10000</size_rowset>
    <sleep_time_empty>50</sleep_time_empty>
    <sleep_time_full>50</sleep_time_full>
    <unique_connections>N</unique_connections>
    <feedback_shown>Y</feedback_shown>
    <feedback_size>50000</feedback_size>
    <using_thread_priorities>Y</using_thread_priorities>
    <shared_objects_file/>
    <capture_step_performance>N</capture_step_performance>
    <step_performance_capturing_delay>1000</step_performance_capturing_delay>
    <step_performance_capturing_size_limit>100</step_performance_capturing_size_limit>
    <dependencies/>
    <partitionschemas/>
    <slaveservers/>
    <clusterschemas/>
    <created_user>-</created_user>
    <created_date>2026/12/22 23:30:00.000</created_date>
    <modified_user>-</modified_user>
    <modified_date>2026/12/22 23:30:00.000</modified_date>
  </info>
  <order>
    <hop><from>Extract Hotel Bookings CSV</from><to>Clean and Enrich Measures</to><enabled>Y</enabled></hop>
    <hop><from>Clean and Enrich Measures</from><to>Filter Valid Bookings</to><enabled>Y</enabled></hop>
    <hop><from>Filter Valid Bookings</from><to>Lookup Master Country</to><enabled>Y</enabled></hop>
    <hop><from>Extract Master Country CSV</from><to>Lookup Master Country</to><enabled>Y</enabled></hop>
    <hop><from>Lookup Master Country</from><to>Lookup Calendar Season</to><enabled>Y</enabled></hop>
    <hop><from>Extract Calendar Season CSV</from><to>Lookup Calendar Season</to><enabled>Y</enabled></hop>
    <hop><from>Lookup Calendar Season</from><to>Load Staging DW CSV</to><enabled>Y</enabled></hop>
  </order>

  <step>
    <name>Extract Hotel Bookings CSV</name>
    <type>CsvInput</type>
    <description>Membaca data utama hotel_bookings.csv</description>
    <distribute>Y</distribute>
    <custom_distribution/>
    <copies>1</copies>
    <partitioning><method>none</method><schema_name/></partitioning>
    <filename>{raw_main}</filename>
    <filename_field/>
    <rownum_field/>
    <include_filename>N</include_filename>
    <separator>,</separator>
    <enclosure>"</enclosure>
    <header>Y</header>
    <buffer_size>50000</buffer_size>
    <lazy_conversion>N</lazy_conversion>
    <add_filename_result>N</add_filename_result>
    <parallel>N</parallel>
    <newline_possible>N</newline_possible>
    <format>mixed</format>
    <encoding>UTF-8</encoding>
    <fields>
      <field><name>hotel</name><type>String</type><format/><currency/><decimal/><group/><length>50</length><precision>-1</precision><trim_type>both</trim_type></field>
      <field><name>is_canceled</name><type>Integer</type><format>#</format><currency/><decimal>.</decimal><group>,</group><length>5</length><precision>0</precision><trim_type>both</trim_type></field>
      <field><name>lead_time</name><type>Integer</type><format>#</format><currency/><decimal>.</decimal><group>,</group><length>10</length><precision>0</precision><trim_type>both</trim_type></field>
      <field><name>arrival_date_year</name><type>Integer</type><format>#</format><currency/><decimal>.</decimal><group>,</group><length>4</length><precision>0</precision><trim_type>both</trim_type></field>
      <field><name>arrival_date_month</name><type>String</type><format/><currency/><decimal/><group/><length>20</length><precision>-1</precision><trim_type>both</trim_type></field>
      <field><name>arrival_date_week_number</name><type>Integer</type><format>#</format><currency/><decimal>.</decimal><group>,</group><length>5</length><precision>0</precision><trim_type>both</trim_type></field>
      <field><name>arrival_date_day_of_month</name><type>Integer</type><format>#</format><currency/><decimal>.</decimal><group>,</group><length>5</length><precision>0</precision><trim_type>both</trim_type></field>
      <field><name>stays_in_weekend_nights</name><type>Integer</type><format>#</format><currency/><decimal>.</decimal><group>,</group><length>5</length><precision>0</precision><trim_type>both</trim_type></field>
      <field><name>stays_in_week_nights</name><type>Integer</type><format>#</format><currency/><decimal>.</decimal><group>,</group><length>5</length><precision>0</precision><trim_type>both</trim_type></field>
      <field><name>adults</name><type>Integer</type><format>#</format><currency/><decimal>.</decimal><group>,</group><length>5</length><precision>0</precision><trim_type>both</trim_type></field>
      <field><name>children</name><type>String</type><format/><currency/><decimal/><group/><length>10</length><precision>-1</precision><trim_type>both</trim_type></field>
      <field><name>babies</name><type>Integer</type><format>#</format><currency/><decimal>.</decimal><group>,</group><length>5</length><precision>0</precision><trim_type>both</trim_type></field>
      <field><name>meal</name><type>String</type><format/><currency/><decimal/><group/><length>20</length><precision>-1</precision><trim_type>both</trim_type></field>
      <field><name>country</name><type>String</type><format/><currency/><decimal/><group/><length>10</length><precision>-1</precision><trim_type>both</trim_type></field>
      <field><name>market_segment</name><type>String</type><format/><currency/><decimal/><group/><length>40</length><precision>-1</precision><trim_type>both</trim_type></field>
      <field><name>distribution_channel</name><type>String</type><format/><currency/><decimal/><group/><length>40</length><precision>-1</precision><trim_type>both</trim_type></field>
      <field><name>is_repeated_guest</name><type>Integer</type><format>#</format><currency/><decimal>.</decimal><group>,</group><length>5</length><precision>0</precision><trim_type>both</trim_type></field>
      <field><name>previous_cancellations</name><type>Integer</type><format>#</format><currency/><decimal>.</decimal><group>,</group><length>5</length><precision>0</precision><trim_type>both</trim_type></field>
      <field><name>previous_bookings_not_canceled</name><type>Integer</type><format>#</format><currency/><decimal>.</decimal><group>,</group><length>5</length><precision>0</precision><trim_type>both</trim_type></field>
      <field><name>reserved_room_type</name><type>String</type><format/><currency/><decimal/><group/><length>5</length><precision>-1</precision><trim_type>both</trim_type></field>
      <field><name>assigned_room_type</name><type>String</type><format/><currency/><decimal/><group/><length>5</length><precision>-1</precision><trim_type>both</trim_type></field>
      <field><name>booking_changes</name><type>Integer</type><format>#</format><currency/><decimal>.</decimal><group>,</group><length>5</length><precision>0</precision><trim_type>both</trim_type></field>
      <field><name>deposit_type</name><type>String</type><format/><currency/><decimal/><group/><length>30</length><precision>-1</precision><trim_type>both</trim_type></field>
      <field><name>agent</name><type>String</type><format/><currency/><decimal/><group/><length>20</length><precision>-1</precision><trim_type>both</trim_type></field>
      <field><name>company</name><type>String</type><format/><currency/><decimal/><group/><length>20</length><precision>-1</precision><trim_type>both</trim_type></field>
      <field><name>days_in_waiting_list</name><type>Integer</type><format>#</format><currency/><decimal>.</decimal><group>,</group><length>5</length><precision>0</precision><trim_type>both</trim_type></field>
      <field><name>customer_type</name><type>String</type><format/><currency/><decimal/><group/><length>30</length><precision>-1</precision><trim_type>both</trim_type></field>
      <field><name>adr</name><type>Number</type><format>#.##</format><currency/><decimal>.</decimal><group>,</group><length>12</length><precision>2</precision><trim_type>both</trim_type></field>
      <field><name>required_car_parking_spaces</name><type>Integer</type><format>#</format><currency/><decimal>.</decimal><group>,</group><length>5</length><precision>0</precision><trim_type>both</trim_type></field>
      <field><name>total_of_special_requests</name><type>Integer</type><format>#</format><currency/><decimal>.</decimal><group>,</group><length>5</length><precision>0</precision><trim_type>both</trim_type></field>
      <field><name>reservation_status</name><type>String</type><format/><currency/><decimal/><group/><length>20</length><precision>-1</precision><trim_type>both</trim_type></field>
      <field><name>reservation_status_date</name><type>String</type><format/><currency/><decimal/><group/><length>20</length><precision>-1</precision><trim_type>both</trim_type></field>
    </fields>
    <GUI><xloc>100</xloc><yloc>120</yloc><draw>Y</draw></GUI>
  </step>

  <step>
    <name>Extract Master Country CSV</name>
    <type>CsvInput</type>
    <description>Membaca data pendukung Master Negara ISO-3</description>
    <distribute>Y</distribute>
    <custom_distribution/>
    <copies>1</copies>
    <partitioning><method>none</method><schema_name/></partitioning>
    <filename>{raw_country}</filename>
    <filename_field/>
    <rownum_field/>
    <include_filename>N</include_filename>
    <separator>,</separator>
    <enclosure>"</enclosure>
    <header>Y</header>
    <buffer_size>50000</buffer_size>
    <lazy_conversion>N</lazy_conversion>
    <add_filename_result>N</add_filename_result>
    <parallel>N</parallel>
    <newline_possible>N</newline_possible>
    <format>mixed</format>
    <encoding>UTF-8</encoding>
    <fields>
      <field><name>country_code</name><type>String</type><format/><currency/><decimal/><group/><length>10</length><precision>-1</precision><trim_type>both</trim_type></field>
      <field><name>country_name</name><type>String</type><format/><currency/><decimal/><group/><length>80</length><precision>-1</precision><trim_type>both</trim_type></field>
      <field><name>region</name><type>String</type><format/><currency/><decimal/><group/><length>30</length><precision>-1</precision><trim_type>both</trim_type></field>
      <field><name>market_type</name><type>String</type><format/><currency/><decimal/><group/><length>30</length><precision>-1</precision><trim_type>both</trim_type></field>
    </fields>
    <GUI><xloc>580</xloc><yloc>260</yloc><draw>Y</draw></GUI>
  </step>

  <step>
    <name>Extract Calendar Season CSV</name>
    <type>CsvInput</type>
    <description>Membaca data pendukung Kalender Musim &amp; Hari Libur Portugal</description>
    <distribute>Y</distribute>
    <custom_distribution/>
    <copies>1</copies>
    <partitioning><method>none</method><schema_name/></partitioning>
    <filename>{raw_cal}</filename>
    <filename_field/>
    <rownum_field/>
    <include_filename>N</include_filename>
    <separator>,</separator>
    <enclosure>"</enclosure>
    <header>Y</header>
    <buffer_size>50000</buffer_size>
    <lazy_conversion>N</lazy_conversion>
    <add_filename_result>N</add_filename_result>
    <parallel>N</parallel>
    <newline_possible>N</newline_possible>
    <format>mixed</format>
    <encoding>UTF-8</encoding>
    <fields>
      <field><name>date_key</name><type>Integer</type><format>#</format><currency/><decimal>.</decimal><group>,</group><length>10</length><precision>0</precision><trim_type>both</trim_type></field>
      <field><name>full_date</name><type>String</type><format/><currency/><decimal/><group/><length>15</length><precision>-1</precision><trim_type>both</trim_type></field>
      <field><name>year</name><type>Integer</type><format>#</format><currency/><decimal>.</decimal><group>,</group><length>4</length><precision>0</precision><trim_type>both</trim_type></field>
      <field><name>quarter</name><type>String</type><format/><currency/><decimal/><group/><length>5</length><precision>-1</precision><trim_type>both</trim_type></field>
      <field><name>month_num</name><type>Integer</type><format>#</format><currency/><decimal>.</decimal><group>,</group><length>2</length><precision>0</precision><trim_type>both</trim_type></field>
      <field><name>month_name</name><type>String</type><format/><currency/><decimal/><group/><length>20</length><precision>-1</precision><trim_type>both</trim_type></field>
      <field><name>day_of_month</name><type>Integer</type><format>#</format><currency/><decimal>.</decimal><group>,</group><length>2</length><precision>0</precision><trim_type>both</trim_type></field>
      <field><name>day_of_week</name><type>String</type><format/><currency/><decimal/><group/><length>15</length><precision>-1</precision><trim_type>both</trim_type></field>
      <field><name>is_weekend</name><type>Integer</type><format>#</format><currency/><decimal>.</decimal><group>,</group><length>2</length><precision>0</precision><trim_type>both</trim_type></field>
      <field><name>season</name><type>String</type><format/><currency/><decimal/><group/><length>20</length><precision>-1</precision><trim_type>both</trim_type></field>
      <field><name>is_portugal_holiday</name><type>Integer</type><format>#</format><currency/><decimal>.</decimal><group>,</group><length>2</length><precision>0</precision><trim_type>both</trim_type></field>
      <field><name>holiday_name</name><type>String</type><format/><currency/><decimal/><group/><length>60</length><precision>-1</precision><trim_type>both</trim_type></field>
    </fields>
    <GUI><xloc>780</xloc><yloc>260</yloc><draw>Y</draw></GUI>
  </step>

  <step>
    <name>Clean and Enrich Measures</name>
    <type>ScriptValueMod</type>
    <description>Cleaning missing values, standarisasi kategori, dan hitung measures DW</description>
    <distribute>Y</distribute>
    <custom_distribution/>
    <copies>1</copies>
    <partitioning><method>none</method><schema_name/></partitioning>
    <compatible>N</compatible>
    <optimizationLevel>9</optimizationLevel>
    <jsScripts>
      <jsScript>
        <jsScript_type>0</jsScript_type>
        <jsScript_name>TransformScript</jsScript_name>
        <jsScript_script>
var months = {
  "January":1, "February":2, "March":3, "April":4,
  "May":5, "June":6, "July":7, "August":8,
  "September":9, "October":10, "November":11, "December":12
};

var children_clean = 0;
if (children != null &amp;&amp; children != "" &amp;&amp; children != "NA" &amp;&amp; children != "NULL") {
  children_clean = parseInt(children, 10);
  if (isNaN(children_clean)) children_clean = 0;
}

var country_clean = (country == null || country == "" || country == "NULL" || country == "NA") ? "UNK" : country.toUpperCase();
var meal_clean = (meal == null || meal == "Undefined" || meal == "") ? "SC" : meal;

var total_guests = adults + children_clean + babies;
var total_nights = stays_in_weekend_nights + stays_in_week_nights;
var room_changed_flag = (reserved_room_type != assigned_room_type) ? 1 : 0;

var m_num = months[arrival_date_month] || 1;
var date_key = arrival_date_year * 10000 + m_num * 100 + arrival_date_day_of_month;

var estimated_revenue = Math.round((adr * total_nights) * 100) / 100;
var realized_revenue = (is_canceled == 0) ? estimated_revenue : 0.0;
var revenue_loss = (is_canceled == 1) ? estimated_revenue : 0.0;

var is_valid_row = (
  total_guests &gt; 0 &amp;&amp;
  total_nights &gt; 0 &amp;&amp;
  adr &gt; 0 &amp;&amp;
  adr &lt;= 1000 &amp;&amp;
  market_segment != "Undefined" &amp;&amp;
  distribution_channel != "Undefined"
) ? 1 : 0;
        </jsScript_script>
      </jsScript>
    </jsScripts>
    <fields>
      <field><name>children_clean</name><rename>children_clean</rename><type>Integer</type><length>5</length><precision>0</precision><replace>N</replace></field>
      <field><name>country_clean</name><rename>country_clean</rename><type>String</type><length>10</length><precision>-1</precision><replace>N</replace></field>
      <field><name>meal_clean</name><rename>meal_clean</rename><type>String</type><length>15</length><precision>-1</precision><replace>N</replace></field>
      <field><name>total_guests</name><rename>total_guests</rename><type>Integer</type><length>5</length><precision>0</precision><replace>N</replace></field>
      <field><name>total_nights</name><rename>total_nights</rename><type>Integer</type><length>5</length><precision>0</precision><replace>N</replace></field>
      <field><name>room_changed_flag</name><rename>room_changed_flag</rename><type>Integer</type><length>2</length><precision>0</precision><replace>N</replace></field>
      <field><name>date_key</name><rename>date_key</rename><type>Integer</type><length>10</length><precision>0</precision><replace>N</replace></field>
      <field><name>estimated_revenue</name><rename>estimated_revenue</rename><type>Number</type><length>12</length><precision>2</precision><replace>N</replace></field>
      <field><name>realized_revenue</name><rename>realized_revenue</rename><type>Number</type><length>12</length><precision>2</precision><replace>N</replace></field>
      <field><name>revenue_loss</name><rename>revenue_loss</rename><type>Number</type><length>12</length><precision>2</precision><replace>N</replace></field>
      <field><name>is_valid_row</name><rename>is_valid_row</rename><type>Integer</type><length>2</length><precision>0</precision><replace>N</replace></field>
    </fields>
    <GUI><xloc>280</xloc><yloc>120</yloc><draw>Y</draw></GUI>
  </step>

  <step>
    <name>Filter Valid Bookings</name>
    <type>FilterRows</type>
    <description>Membuang baris anomali (tamu=0, malam=0, ADR&lt;=0, ADR&gt;1000, Undefined)</description>
    <distribute>Y</distribute>
    <custom_distribution/>
    <copies>1</copies>
    <partitioning><method>none</method><schema_name/></partitioning>
    <send_true_to>Lookup Master Country</send_true_to>
    <send_false_to/>
    <compare>
      <condition>
        <negated>N</negated>
        <leftvalue>is_valid_row</leftvalue>
        <function>=</function>
        <rightvalue/>
        <value>
          <name>constant</name>
          <type>Integer</type>
          <text>1</text>
          <length>-1</length>
          <precision>0</precision>
          <isnull>N</isnull>
          <mask>#</mask>
        </value>
      </condition>
    </compare>
    <GUI><xloc>440</xloc><yloc>120</yloc><draw>Y</draw></GUI>
  </step>

  <step>
    <name>Lookup Master Country</name>
    <type>StreamLookup</type>
    <description>Integrasi data pendukung Master Negara (region &amp; market_type)</description>
    <distribute>Y</distribute>
    <custom_distribution/>
    <copies>1</copies>
    <partitioning><method>none</method><schema_name/></partitioning>
    <from>Extract Master Country CSV</from>
    <input_sorted>N</input_sorted>
    <preserve_memory>Y</preserve_memory>
    <sorted_list>N</sorted_list>
    <integer_pair>N</integer_pair>
    <lookup>
      <key><name>country_clean</name><field>country_code</field></key>
      <value><name>country_name</name><rename>country_name</rename><default>Unknown</default><type>String</type></value>
      <value><name>region</name><rename>region</rename><default>Unknown</default><type>String</type></value>
      <value><name>market_type</name><rename>market_type</rename><default>Unknown</default><type>String</type></value>
    </lookup>
    <GUI><xloc>580</xloc><yloc>120</yloc><draw>Y</draw></GUI>
  </step>

  <step>
    <name>Lookup Calendar Season</name>
    <type>StreamLookup</type>
    <description>Integrasi data pendukung Kalender Musim &amp; Hari Libur Portugal</description>
    <distribute>Y</distribute>
    <custom_distribution/>
    <copies>1</copies>
    <partitioning><method>none</method><schema_name/></partitioning>
    <from>Extract Calendar Season CSV</from>
    <input_sorted>N</input_sorted>
    <preserve_memory>Y</preserve_memory>
    <sorted_list>N</sorted_list>
    <integer_pair>N</integer_pair>
    <lookup>
      <key><name>date_key</name><field>date_key</field></key>
      <value><name>full_date</name><rename>full_date</rename><default/><type>String</type></value>
      <value><name>quarter</name><rename>quarter</rename><default/><type>String</type></value>
      <value><name>season</name><rename>season</rename><default>Off-Peak Season</default><type>String</type></value>
      <value><name>is_weekend</name><rename>is_weekend</rename><default>0</default><type>Integer</type></value>
      <value><name>is_portugal_holiday</name><rename>is_portugal_holiday</rename><default>0</default><type>Integer</type></value>
      <value><name>holiday_name</name><rename>holiday_name</rename><default/><type>String</type></value>
    </lookup>
    <GUI><xloc>780</xloc><yloc>120</yloc><draw>Y</draw></GUI>
  </step>

  <step>
    <name>Load Staging DW CSV</name>
    <type>TextFileOutput</type>
    <description>Menyimpan hasil ETL terintegrasi (siap dimuat ke PostgreSQL dw_hotel)</description>
    <distribute>Y</distribute>
    <custom_distribution/>
    <copies>1</copies>
    <partitioning><method>none</method><schema_name/></partitioning>
    <separator>,</separator>
    <enclosure>"</enclosure>
    <enclosure_forced>N</enclosure_forced>
    <enclosure_fix_disabled>N</enclosure_fix_disabled>
    <header>Y</header>
    <footer>N</footer>
    <format>DOS</format>
    <compression>None</compression>
    <encoding>UTF-8</encoding>
    <endedLine/>
    <fileNameInField>N</fileNameInField>
    <fileNameField/>
    <create_parent_folder>Y</create_parent_folder>
    <file>
      <name>{out_file}</name>
      <servlet_output>N</servlet_output>
      <do_not_open_new_file_init>N</do_not_open_new_file_init>
      <extention>csv</extention>
      <append>N</append>
      <split>N</split>
      <haspartno>N</haspartno>
      <add_date>N</add_date>
      <add_time>N</add_time>
      <SpecifyFormat>N</SpecifyFormat>
      <date_time_format/>
      <add_to_result_filenames>Y</add_to_result_filenames>
      <pad>N</pad>
      <fast_dump>N</fast_dump>
      <splitevery/>
    </file>
    <fields>
      <field><name>date_key</name><type>Integer</type><format>#</format></field>
      <field><name>full_date</name><type>String</type><format/></field>
      <field><name>season</name><type>String</type><format/></field>
      <field><name>is_portugal_holiday</name><type>Integer</type><format>#</format></field>
      <field><name>hotel</name><type>String</type><format/></field>
      <field><name>country_clean</name><type>String</type><format/></field>
      <field><name>country_name</name><type>String</type><format/></field>
      <field><name>region</name><type>String</type><format/></field>
      <field><name>market_type</name><type>String</type><format/></field>
      <field><name>market_segment</name><type>String</type><format/></field>
      <field><name>distribution_channel</name><type>String</type><format/></field>
      <field><name>customer_type</name><type>String</type><format/></field>
      <field><name>is_repeated_guest</name><type>Integer</type><format>#</format></field>
      <field><name>deposit_type</name><type>String</type><format/></field>
      <field><name>reserved_room_type</name><type>String</type><format/></field>
      <field><name>assigned_room_type</name><type>String</type><format/></field>
      <field><name>room_changed_flag</name><type>Integer</type><format>#</format></field>
      <field><name>meal_clean</name><type>String</type><format/></field>
      <field><name>is_canceled</name><type>Integer</type><format>#</format></field>
      <field><name>lead_time</name><type>Integer</type><format>#</format></field>
      <field><name>total_nights</name><type>Integer</type><format>#</format></field>
      <field><name>total_guests</name><type>Integer</type><format>#</format></field>
      <field><name>adr</name><type>Number</type><format>0.00</format></field>
      <field><name>estimated_revenue</name><type>Number</type><format>0.00</format></field>
      <field><name>realized_revenue</name><type>Number</type><format>0.00</format></field>
      <field><name>revenue_loss</name><type>Number</type><format>0.00</format></field>
    </fields>
    <GUI><xloc>960</xloc><yloc>120</yloc><draw>Y</draw></GUI>
  </step>
</transformation>
"""
    ktr_xml = (
        ktr_xml.replace("{raw_main}", raw_main)
        .replace("{raw_country}", raw_country)
        .replace("{raw_cal}", raw_cal)
        .replace("{out_file}", out_file)
    )
    ktr_path = os.path.join(PENTAHO_DIR, "etl_hotel_dw.ktr")
    with open(ktr_path, "w", encoding="utf-8") as f:
        f.write(ktr_xml)
    print(f"[OK] Pentaho transformation saved to {ktr_path}")


if __name__ == "__main__":
    build_star_schema_csvs()
    generate_pentaho_ktr()
