"""
01_prepare_supporting_data.py
Membuat dua dataset pendukung untuk diintegrasikan dengan data utama (hotel_bookings.csv)
pada proses ETL Pentaho ke Data Warehouse Star Schema:
  1. data/raw/dim_country_ref.csv        (Master Negara ISO-3, Nama Negara, Region/Benua, Tipe Pasar)
  2. data/raw/dim_holiday_season_ref.csv (Kalender 2015-2017: Musim Pariwisata & Hari Libur Nasional Portugal)
"""

import csv
import os
from datetime import date, timedelta

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW_DIR = os.path.join(BASE_DIR, "data", "raw")
MAIN_CSV = os.path.join(RAW_DIR, "hotel_bookings.csv")

# Mapping ISO-3 (termasuk kode khusus yang muncul di dataset Hotel Booking Demand seperti CN, TMP)
ISO3_MAP = {
    "PRT": ("Portugal", "Europe"),
    "GBR": ("United Kingdom", "Europe"),
    "FRA": ("France", "Europe"),
    "ESP": ("Spain", "Europe"),
    "DEU": ("Germany", "Europe"),
    "ITA": ("Italy", "Europe"),
    "IRL": ("Ireland", "Europe"),
    "BEL": ("Belgium", "Europe"),
    "BRA": ("Brazil", "South America"),
    "NLD": ("Netherlands", "Europe"),
    "USA": ("United States", "North America"),
    "CHE": ("Switzerland", "Europe"),
    "CN": ("China", "Asia"),
    "CHN": ("China", "Asia"),
    "AUT": ("Austria", "Europe"),
    "SWE": ("Sweden", "Europe"),
    "POL": ("Poland", "Europe"),
    "RUS": ("Russia", "Europe"),
    "NOR": ("Norway", "Europe"),
    "ROU": ("Romania", "Europe"),
    "FIN": ("Finland", "Europe"),
    "DNK": ("Denmark", "Europe"),
    "AUS": ("Australia", "Oceania"),
    "AGO": ("Angola", "Africa"),
    "LUX": ("Luxembourg", "Europe"),
    "MAR": ("Morocco", "Africa"),
    "TUR": ("Turkey", "Europe"),
    "HUN": ("Hungary", "Europe"),
    "ARG": ("Argentina", "South America"),
    "JPN": ("Japan", "Asia"),
    "CZE": ("Czech Republic", "Europe"),
    "IND": ("India", "Asia"),
    "KOR": ("South Korea", "Asia"),
    "GRC": ("Greece", "Europe"),
    "DZA": ("Algeria", "Africa"),
    "SRB": ("Serbia", "Europe"),
    "HRV": ("Croatia", "Europe"),
    "MEX": ("Mexico", "North America"),
    "EST": ("Estonia", "Europe"),
    "IRN": ("Iran", "Middle East"),
    "LTU": ("Lithuania", "Europe"),
    "ZAF": ("South Africa", "Africa"),
    "BGR": ("Bulgaria", "Europe"),
    "NZL": ("New Zealand", "Oceania"),
    "COL": ("Colombia", "South America"),
    "UKR": ("Ukraine", "Europe"),
    "MOZ": ("Mozambique", "Africa"),
    "CHL": ("Chile", "South America"),
    "SVK": ("Slovakia", "Europe"),
    "THA": ("Thailand", "Asia"),
    "SVN": ("Slovenia", "Europe"),
    "ISL": ("Iceland", "Europe"),
    "LVA": ("Latvia", "Europe"),
    "ARE": ("United Arab Emirates", "Middle East"),
    "CYP": ("Cyprus", "Europe"),
    "TWN": ("Taiwan", "Asia"),
    "SAU": ("Saudi Arabia", "Middle East"),
    "PHL": ("Philippines", "Asia"),
    "TUN": ("Tunisia", "Africa"),
    "SGP": ("Singapore", "Asia"),
    "IDN": ("Indonesia", "Asia"),
    "NGA": ("Nigeria", "Africa"),
    "EGY": ("Egypt", "Africa"),
    "URY": ("Uruguay", "South America"),
    "LBN": ("Lebanon", "Middle East"),
    "PER": ("Peru", "South America"),
    "HKG": ("Hong Kong", "Asia"),
    "MYS": ("Malaysia", "Asia"),
    "ECU": ("Ecuador", "South America"),
    "VEN": ("Venezuela", "South America"),
    "BLR": ("Belarus", "Europe"),
    "CPV": ("Cape Verde", "Africa"),
    "GEO": ("Georgia", "Europe"),
    "JOR": ("Jordan", "Middle East"),
    "KAZ": ("Kazakhstan", "Asia"),
    "MLT": ("Malta", "Europe"),
    "OMN": ("Oman", "Middle East"),
    "CRI": ("Costa Rica", "North America"),
    "KWT": ("Kuwait", "Middle East"),
    "MAC": ("Macau", "Asia"),
    "QAT": ("Qatar", "Middle East"),
    "GIB": ("Gibraltar", "Europe"),
    "AZE": ("Azerbaijan", "Asia"),
    "PAK": ("Pakistan", "Asia"),
    "BIH": ("Bosnia and Herzegovina", "Europe"),
    "CMR": ("Cameroon", "Africa"),
    "GNB": ("Guinea-Bissau", "Africa"),
    "DOM": ("Dominican Republic", "North America"),
    "ALB": ("Albania", "Europe"),
    "BGD": ("Bangladesh", "Asia"),
    "BOL": ("Bolivia", "South America"),
    "CAN": ("Canada", "North America"),
    "ISR": ("Israel", "Middle East"),
    "IRQ": ("Iraq", "Middle East"),
    "JAM": ("Jamaica", "North America"),
    "KEN": ("Kenya", "Africa"),
    "LBY": ("Libya", "Africa"),
    "LKA": ("Sri Lanka", "Asia"),
    "MCO": ("Monaco", "Europe"),
    "MKD": ("North Macedonia", "Europe"),
    "MUS": ("Mauritius", "Africa"),
    "PAN": ("Panama", "North America"),
    "PRY": ("Paraguay", "South America"),
    "SEN": ("Senegal", "Africa"),
    "VNM": ("Vietnam", "Asia"),
    "AND": ("Andorra", "Europe"),
    "ARM": ("Armenia", "Asia"),
    "BHR": ("Bahrain", "Middle East"),
    "CIV": ("Ivory Coast", "Africa"),
    "CUB": ("Cuba", "North America"),
    "GHA": ("Ghana", "Africa"),
    "JEY": ("Jersey", "Europe"),
    "LIE": ("Liechtenstein", "Europe"),
    "MDV": ("Maldives", "Asia"),
    "MNE": ("Montenegro", "Europe"),
    "NPL": ("Nepal", "Asia"),
    "PRI": ("Puerto Rico", "North America"),
    "SLV": ("El Salvador", "North America"),
    "SYR": ("Syria", "Middle East"),
    "TZA": ("Tanzania", "Africa"),
    "UZB": ("Uzbekistan", "Asia"),
    "ZWE": ("Zimbabwe", "Africa"),
    "ABW": ("Aruba", "North America"),
    "AIA": ("Anguilla", "North America"),
    "ASM": ("American Samoa", "Oceania"),
    "ATA": ("Antarctica", "Other"),
    "ATF": ("French Southern Territories", "Other"),
    "BDI": ("Burundi", "Africa"),
    "BEN": ("Benin", "Africa"),
    "BFA": ("Burkina Faso", "Africa"),
    "BHS": ("Bahamas", "North America"),
    "BRB": ("Barbados", "North America"),
    "BWA": ("Botswana", "Africa"),
    "CAF": ("Central African Republic", "Africa"),
    "COM": ("Comoros", "Africa"),
    "CYM": ("Cayman Islands", "North America"),
    "DMA": ("Dominica", "North America"),
    "DJI": ("Djibouti", "Africa"),
    "ETH": ("Ethiopia", "Africa"),
    "FJI": ("Fiji", "Oceania"),
    "FRO": ("Faroe Islands", "Europe"),
    "GAB": ("Gabon", "Africa"),
    "GGY": ("Guernsey", "Europe"),
    "GLP": ("Guadeloupe", "North America"),
    "GTM": ("Guatemala", "North America"),
    "GUY": ("Guyana", "South America"),
    "HND": ("Honduras", "North America"),
    "IMN": ("Isle of Man", "Europe"),
    "KHM": ("Cambodia", "Asia"),
    "KIR": ("Kiribati", "Oceania"),
    "KNA": ("Saint Kitts and Nevis", "North America"),
    "LAO": ("Laos", "Asia"),
    "LCA": ("Saint Lucia", "North America"),
    "MDG": ("Madagascar", "Africa"),
    "MLI": ("Mali", "Africa"),
    "MMR": ("Myanmar", "Asia"),
    "MRT": ("Mauritania", "Africa"),
    "MWI": ("Malawi", "Africa"),
    "MYT": ("Mayotte", "Africa"),
    "NAM": ("Namibia", "Africa"),
    "NCL": ("New Caledonia", "Oceania"),
    "NIC": ("Nicaragua", "North America"),
    "PLW": ("Palau", "Oceania"),
    "PYF": ("French Polynesia", "Oceania"),
    "RWA": ("Rwanda", "Africa"),
    "SDN": ("Sudan", "Africa"),
    "SLE": ("Sierra Leone", "Africa"),
    "SMR": ("San Marino", "Europe"),
    "STP": ("Sao Tome and Principe", "Africa"),
    "SUR": ("Suriname", "South America"),
    "SYC": ("Seychelles", "Africa"),
    "TGO": ("Togo", "Africa"),
    "TJK": ("Tajikistan", "Asia"),
    "TMP": ("Timor-Leste", "Asia"),
    "UGA": ("Uganda", "Africa"),
    "UMI": ("US Minor Outlying Islands", "Oceania"),
    "VGB": ("British Virgin Islands", "North America"),
    "ZMB": ("Zambia", "Africa"),
    "UNK": ("Unknown", "Unknown"),
}

# Hari Libur Nasional Portugal (2015-2017) - termasuk hari libur bergerak (Paskah & Corpus Christi)
PORTUGAL_HOLIDAYS = {
    # 2015
    "2015-01-01": "New Year's Day",
    "2015-04-03": "Good Friday",
    "2015-04-05": "Easter Sunday",
    "2015-04-25": "Freedom Day",
    "2015-05-01": "Labour Day",
    "2015-06-10": "Portugal Day",
    "2015-08-15": "Assumption Day",
    "2015-12-08": "Immaculate Conception",
    "2015-12-25": "Christmas Day",
    # 2016
    "2016-01-01": "New Year's Day",
    "2016-03-25": "Good Friday",
    "2016-03-27": "Easter Sunday",
    "2016-04-25": "Freedom Day",
    "2016-05-01": "Labour Day",
    "2016-05-26": "Corpus Christi",
    "2016-06-10": "Portugal Day",
    "2016-08-15": "Assumption Day",
    "2016-10-05": "Republic Day",
    "2016-11-01": "All Saints' Day",
    "2016-12-01": "Restoration of Independence",
    "2016-12-08": "Immaculate Conception",
    "2016-12-25": "Christmas Day",
    # 2017
    "2017-01-01": "New Year's Day",
    "2017-04-14": "Good Friday",
    "2017-04-16": "Easter Sunday",
    "2017-04-25": "Freedom Day",
    "2017-05-01": "Labour Day",
    "2017-06-10": "Portugal Day",
    "2017-06-15": "Corpus Christi",
    "2017-08-15": "Assumption Day",
    "2017-10-05": "Republic Day",
    "2017-11-01": "All Saints' Day",
    "2017-12-01": "Restoration of Independence",
    "2017-12-08": "Immaculate Conception",
    "2017-12-25": "Christmas Day",
}


def build_country_ref():
    codes = set()
    with open(MAIN_CSV, "r", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        for row in reader:
            c = (row.get("country") or "").strip().upper()
            if not c or c in ("NULL", "NA", "NAN"):
                c = "UNK"
            codes.add(c)
    codes.add("UNK")

    out_path = os.path.join(RAW_DIR, "dim_country_ref.csv")
    unmapped = []
    with open(out_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["country_code", "country_name", "region", "market_type"])
        for code in sorted(codes):
            if code in ISO3_MAP:
                name, region = ISO3_MAP[code]
            else:
                name, region = (code, "Other")
                unmapped.append(code)
            if code == "PRT":
                mtype = "Domestic (Portugal)"
            elif code == "UNK":
                mtype = "Unknown"
            else:
                mtype = "International"
            writer.writerow([code, name, region, mtype])
    print(f"[OK] dim_country_ref.csv created: {len(codes)} countries (unmapped: {unmapped})")


def build_holiday_season_ref():
    out_path = os.path.join(RAW_DIR, "dim_holiday_season_ref.csv")
    start = date(2015, 1, 1)
    end = date(2017, 12, 31)
    curr = start
    rows = 0
    with open(out_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow([
            "date_key", "full_date", "year", "quarter", "month_num", "month_name",
            "day_of_month", "day_of_week", "is_weekend", "season",
            "is_portugal_holiday", "holiday_name"
        ])
        while curr <= end:
            iso = curr.isoformat()
            dkey = int(curr.strftime("%Y%m%d"))
            q = (curr.month - 1) // 3 + 1
            is_wknd = 1 if curr.weekday() >= 5 else 0
            if curr.month in (6, 7, 8):
                season = "Peak Season"
            elif curr.month in (4, 5, 9, 10):
                season = "Shoulder Season"
            else:
                season = "Off-Peak Season"
            hname = PORTUGAL_HOLIDAYS.get(iso, "")
            is_hol = 1 if hname else 0
            writer.writerow([
                dkey, iso, curr.year, f"Q{q}", curr.month, curr.strftime("%B"),
                curr.day, curr.strftime("%A"), is_wknd, season, is_hol, hname
            ])
            curr += timedelta(days=1)
            rows += 1
    print(f"[OK] dim_holiday_season_ref.csv created: {rows} dates (2015-2017)")


if __name__ == "__main__":
    build_country_ref()
    build_holiday_season_ref()
