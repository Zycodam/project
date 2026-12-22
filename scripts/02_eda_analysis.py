"""
02_eda_analysis.py
Exploratory Data Analysis (EDA) lengkap untuk Data Utama (hotel_bookings.csv)
yang diintegrasikan dengan Data Pendukung (dim_country_ref.csv & dim_holiday_season_ref.csv).
Menghasilkan:
  - outputs/eda_summary.json
  - outputs/charts/01_eda_cancellation_by_hotel_season.png
  - outputs/charts/02_eda_monthly_revenue_trend.png
  - outputs/charts/03_eda_cancellation_drivers.png
  - outputs/charts/04_eda_top_countries_region.png
"""

import json
import os
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW_DIR = os.path.join(BASE_DIR, "data", "raw")
CHART_DIR = os.path.join(BASE_DIR, "outputs", "charts")
os.makedirs(CHART_DIR, exist_ok=True)

plt.rcParams.update({
    "figure.facecolor": "white",
    "axes.facecolor": "#F8FAFC",
    "axes.grid": True,
    "grid.alpha": 0.35,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "font.size": 10,
})

MONTH_MAP = {
    "January": 1, "February": 2, "March": 3, "April": 4,
    "May": 5, "June": 6, "July": 7, "August": 8,
    "September": 9, "October": 10, "November": 11, "December": 12,
}


def main():
    df_raw = pd.read_csv(os.path.join(RAW_DIR, "hotel_bookings.csv"), na_values=["NULL", "NA", ""])
    df_country = pd.read_csv(os.path.join(RAW_DIR, "dim_country_ref.csv"))
    df_cal = pd.read_csv(os.path.join(RAW_DIR, "dim_holiday_season_ref.csv"))

    # --- 1. Audit Kualitas Data Mentah ---
    n_raw = len(df_raw)
    missing = {k: int(v) for k, v in df_raw.isna().sum().items() if v > 0}
    total_guests_raw = df_raw["adults"].fillna(0) + df_raw["children"].fillna(0) + df_raw["babies"].fillna(0)
    total_nights_raw = df_raw["stays_in_weekend_nights"].fillna(0) + df_raw["stays_in_week_nights"].fillna(0)

    anomalies = {
        "total_guests_zero": int((total_guests_raw == 0).sum()),
        "total_nights_zero": int((total_nights_raw == 0).sum()),
        "adr_negative": int((df_raw["adr"] < 0).sum()),
        "adr_zero": int((df_raw["adr"] == 0).sum()),
        "adr_extreme_gt_1000": int((df_raw["adr"] > 1000).sum()),
        "meal_undefined": int((df_raw["meal"] == "Undefined").sum()),
        "market_segment_undefined": int((df_raw["market_segment"] == "Undefined").sum()),
        "distribution_channel_undefined": int((df_raw["distribution_channel"] == "Undefined").sum()),
        "exact_duplicate_rows": int(df_raw.duplicated().sum()),
    }

    # --- 2. Simulasi Cleaning & Integrasi untuk EDA Mendalam ---
    df = df_raw.copy()
    df["children"] = df["children"].fillna(0).astype(int)
    df["country"] = df["country"].fillna("UNK").str.strip().str.upper()
    df["meal"] = df["meal"].replace("Undefined", "SC")
    df["total_guests"] = df["adults"] + df["children"] + df["babies"]
    df["total_nights"] = df["stays_in_weekend_nights"] + df["stays_in_week_nights"]

    # Filter anomali keras: tamu = 0, malam = 0, adr <= 0, adr > 1000, segment/channel Undefined
    mask_valid = (
        (df["total_guests"] > 0)
        & (df["total_nights"] > 0)
        & (df["adr"] > 0)
        & (df["adr"] <= 1000)
        & (df["market_segment"] != "Undefined")
        & (df["distribution_channel"] != "Undefined")
    )
    df_clean = df[mask_valid].copy()

    # Buat tanggal & gabungkan data pendukung
    df_clean["month_num"] = df_clean["arrival_date_month"].map(MONTH_MAP)
    df_clean["date_key"] = (
        df_clean["arrival_date_year"] * 10000
        + df_clean["month_num"] * 100
        + df_clean["arrival_date_day_of_month"]
    )
    df_clean = df_clean.merge(df_country, left_on="country", right_on="country_code", how="left")
    df_clean = df_clean.merge(
        df_cal[["date_key", "full_date", "quarter", "season", "is_weekend", "is_portugal_holiday", "holiday_name"]],
        on="date_key",
        how="left",
    )

    df_clean["estimated_revenue"] = df_clean["adr"] * df_clean["total_nights"]
    df_clean["realized_revenue"] = np.where(df_clean["is_canceled"] == 0, df_clean["estimated_revenue"], 0.0)
    df_clean["revenue_loss"] = np.where(df_clean["is_canceled"] == 1, df_clean["estimated_revenue"], 0.0)

    # Ringkasan statistik
    realized = df_clean[df_clean["is_canceled"] == 0]
    summary = {
        "raw_rows": n_raw,
        "clean_rows": int(len(df_clean)),
        "rows_removed_cleaning": int(n_raw - len(df_clean)),
        "missing_values_raw": missing,
        "anomalies_raw": anomalies,
        "overall_metrics_clean": {
            "cancellation_rate_pct": round(float(df_clean["is_canceled"].mean() * 100), 2),
            "avg_adr_all_eur": round(float(df_clean["adr"].mean()), 2),
            "avg_adr_realized_eur": round(float(realized["adr"].mean()), 2),
            "avg_alos_realized_nights": round(float(realized["total_nights"].mean()), 2),
            "avg_lead_time_days": round(float(df_clean["lead_time"].mean()), 2),
            "total_estimated_revenue_eur": round(float(df_clean["estimated_revenue"].sum()), 2),
            "total_realized_revenue_eur": round(float(df_clean["realized_revenue"].sum()), 2),
            "total_revenue_loss_eur": round(float(df_clean["revenue_loss"].sum()), 2),
            "revenue_loss_rate_pct": round(
                float(df_clean["revenue_loss"].sum() / df_clean["estimated_revenue"].sum() * 100), 2
            ),
        },
        "by_hotel": {},
        "by_season": {},
        "by_deposit_type": {},
        "by_market_segment": {},
        "by_market_type": {},
    }

    for col, key in [
        ("hotel", "by_hotel"),
        ("season", "by_season"),
        ("deposit_type", "by_deposit_type"),
        ("market_segment", "by_market_segment"),
        ("market_type", "by_market_type"),
    ]:
        grp = df_clean.groupby(col).agg(
            bookings=("is_canceled", "count"),
            cancel_rate_pct=("is_canceled", lambda s: round(float(s.mean() * 100), 2)),
            avg_adr=("adr", lambda s: round(float(s.mean()), 2)),
            realized_revenue=("realized_revenue", lambda s: round(float(s.sum()), 2)),
            revenue_loss=("revenue_loss", lambda s: round(float(s.sum()), 2)),
        )
        summary[key] = grp.to_dict(orient="index")

    with open(os.path.join(BASE_DIR, "outputs", "eda_summary.json"), "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)

    # --- CHART 1: Cancellation Rate & ADR by Hotel and Season ---
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.8))
    season_order = ["Peak Season", "Shoulder Season", "Off-Peak Season"]
    piv_cancel = df_clean.pivot_table(index="season", columns="hotel", values="is_canceled", aggfunc="mean").reindex(season_order) * 100
    piv_adr = realized.pivot_table(index="season", columns="hotel", values="adr", aggfunc="mean").reindex(season_order)

    piv_cancel.plot(kind="bar", ax=axes[0], color=["#1E3A8A", "#0D9488"], width=0.65)
    axes[0].set_title("Tingkat Pembatalan per Musim & Tipe Hotel", fontweight="bold")
    axes[0].set_ylabel("Cancellation Rate (%)")
    axes[0].set_xlabel("")
    axes[0].axhline(25, color="#DC2626", linestyle="--", linewidth=1.3, label="Target <= 25%")
    axes[0].legend(frameon=False)
    axes[0].tick_params(axis="x", rotation=12)

    piv_adr.plot(kind="bar", ax=axes[1], color=["#2563EB", "#14B8A6"], width=0.65)
    axes[1].set_title("Rata-rata ADR Terealisasi per Musim & Hotel", fontweight="bold")
    axes[1].set_ylabel("ADR (EUR)")
    axes[1].set_xlabel("")
    axes[1].axhline(100, color="#16A34A", linestyle="--", linewidth=1.3, label="Target >= EUR 100")
    axes[1].legend(frameon=False)
    axes[1].tick_params(axis="x", rotation=12)

    plt.tight_layout()
    plt.savefig(os.path.join(CHART_DIR, "01_eda_cancellation_by_hotel_season.png"), dpi=150)
    plt.close()

    # --- CHART 2: Monthly Revenue Trend (Realized vs Loss) ---
    df_clean["ym"] = df_clean["arrival_date_year"].astype(str) + "-" + df_clean["month_num"].astype(str).str.zfill(2)
    monthly = df_clean.groupby("ym").agg(
        realized_m=("realized_revenue", lambda s: s.sum() / 1e6),
        loss_m=("revenue_loss", lambda s: s.sum() / 1e6),
    ).reset_index()

    fig, ax = plt.subplots(figsize=(12, 4.5))
    ax.plot(monthly["ym"], monthly["realized_m"], marker="o", linewidth=2.2, color="#0F766E", label="Realized Revenue (Juta EUR)")
    ax.plot(monthly["ym"], monthly["loss_m"], marker="s", linewidth=2.0, color="#DC2626", linestyle="--", label="Revenue Loss Pembatalan (Juta EUR)")
    ax.fill_between(monthly["ym"], monthly["loss_m"], alpha=0.12, color="#DC2626")
    ax.set_title("Tren Bulanan Realized Revenue vs Revenue Loss (2015–2017)", fontweight="bold")
    ax.set_ylabel("Juta EUR")
    ax.tick_params(axis="x", rotation=45)
    ax.legend(frameon=False)
    plt.tight_layout()
    plt.savefig(os.path.join(CHART_DIR, "02_eda_monthly_revenue_trend.png"), dpi=150)
    plt.close()

    # --- CHART 3: Key Cancellation Drivers ---
    fig, axes = plt.subplots(1, 3, figsize=(15, 4.6))

    dep = df_clean.groupby("deposit_type")["is_canceled"].mean().sort_values(ascending=False) * 100
    axes[0].bar(dep.index, dep.values, color=["#DC2626", "#F59E0B", "#0D9488"])
    axes[0].set_title("Pembatalan per Deposit Type", fontweight="bold")
    axes[0].set_ylabel("Cancellation Rate (%)")
    axes[0].tick_params(axis="x", rotation=15)

    seg = df_clean.groupby("market_segment")["is_canceled"].mean().sort_values(ascending=True) * 100
    axes[1].barh(seg.index, seg.values, color="#2563EB")
    axes[1].set_title("Pembatalan per Market Segment", fontweight="bold")
    axes[1].set_xlabel("Cancellation Rate (%)")

    df_clean["lead_bucket"] = pd.cut(
        df_clean["lead_time"],
        bins=[-1, 7, 30, 90, 180, 1000],
        labels=["0-7 hr", "8-30 hr", "31-90 hr", "91-180 hr", ">180 hr"],
    )
    lt = df_clean.groupby("lead_bucket", observed=False)["is_canceled"].mean() * 100
    axes[2].bar(lt.index.astype(str), lt.values, color="#7C3AED")
    axes[2].set_title("Pembatalan per Lead Time", fontweight="bold")
    axes[2].set_ylabel("Cancellation Rate (%)")
    axes[2].tick_params(axis="x", rotation=15)

    plt.tight_layout()
    plt.savefig(os.path.join(CHART_DIR, "03_eda_cancellation_drivers.png"), dpi=150)
    plt.close()

    # --- CHART 4: Top 10 Countries & Region Share ---
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.6))
    top_c = df_clean.groupby("country_name").size().sort_values(ascending=False).head(10).sort_values()
    axes[0].barh(top_c.index, top_c.values, color="#1D4ED8")
    axes[0].set_title("Top 10 Negara Asal Tamu (Integrasi Data Pendukung)", fontweight="bold")
    axes[0].set_xlabel("Jumlah Reservasi")

    reg = df_clean.groupby("region")["realized_revenue"].sum().sort_values(ascending=False).head(6) / 1e6
    axes[1].bar(reg.index, reg.values, color="#059669")
    axes[1].set_title("Realized Revenue per Region (Juta EUR)", fontweight="bold")
    axes[1].set_ylabel("Juta EUR")
    axes[1].tick_params(axis="x", rotation=20)

    plt.tight_layout()
    plt.savefig(os.path.join(CHART_DIR, "04_eda_top_countries_region.png"), dpi=150)
    plt.close()

    print("[OK] EDA complete! Summary saved to outputs/eda_summary.json")
    print(json.dumps(summary["overall_metrics_clean"], indent=2))


if __name__ == "__main__":
    main()
