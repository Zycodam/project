"""
05_build_dashboard_html.py
Membangun Dashboard Eksekutif Interaktif (HTML mandiri berbasis Chart.js)
dari hasil Data Warehouse & Data Mining untuk pratinjau langsung + panduan publish ke Looker Studio.
Output: outputs/dashboard_eksekutif_hotel.html
"""

import json
import os
import pandas as pd

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_DIR = os.path.join(BASE_DIR, "outputs")
DASH_DIR = os.path.join(OUT_DIR, "dashboard_data")


def main():
    with open(os.path.join(OUT_DIR, "kpi_summary.json"), "r", encoding="utf-8") as f:
        kpi_data = json.load(f)
    with open(os.path.join(OUT_DIR, "model_evaluation.json"), "r", encoding="utf-8") as f:
        ml_data = json.load(f)

    monthly_df = pd.read_csv(os.path.join(DASH_DIR, "02_monthly_hotel_performance.csv"))
    seg_df = pd.read_csv(os.path.join(DASH_DIR, "03_segment_deposit_risk.csv"))
    country_df = pd.read_csv(os.path.join(DASH_DIR, "04_country_region_summary.csv")).head(10)

    # Agregasi bulanan total untuk chart tren
    m_all = monthly_df.groupby("year_month").agg(
        realized=("realized_revenue", "sum"),
        loss=("revenue_loss", "sum"),
        cancel_rate=("canceled_bookings", "sum"),
        total=("total_bookings", "sum"),
    ).reset_index()
    m_all["cancel_pct"] = (m_all["cancel_rate"] / m_all["total"] * 100).round(2)

    # Agregasi per segment
    seg_agg = seg_df.groupby("market_segment").agg(
        bookings=("bookings", "sum"),
        canceled=("actual_canceled", "sum"),
        loss=("revenue_loss", "sum"),
    ).reset_index()
    seg_agg["cancel_pct"] = (seg_agg["canceled"] / seg_agg["bookings"] * 100).round(2)
    seg_agg = seg_agg.sort_values("loss", ascending=False)

    # Risk tier summary
    tier_order = ["Low Risk", "Medium Risk", "High Risk"]
    tier_counts = [kpi_data["risk_tier_distribution"].get(t, {}).get("bookings", 0) for t in tier_order]
    tier_actual_cancel = [kpi_data["risk_tier_distribution"].get(t, {}).get("actual_cancel_rate_pct", 0) for t in tier_order]

    kpi_cards_html = ""
    for k in kpi_data["kpis"]:
        ok = k["status"] == "TERCAPAI"
        badge_cls = "badge-ok" if ok else "badge-fail"
        val_fmt = f"€{k['actual']:,.2f}" if k["unit"] == "EUR" else f"{k['actual']:,.2f}{'%' if k['unit'] == '%' else ' ' + k['unit']}"
        kpi_cards_html += f"""
        <div class="kpi-card">
          <div class="kpi-top">
            <span class="kpi-num">KPI #{k['no']}</span>
            <span class="badge {badge_cls}">{k['status']}</span>
          </div>
          <div class="kpi-title">{k['kpi']}</div>
          <div class="kpi-val">{val_fmt}</div>
          <div class="kpi-target">Target: {k['target']}</div>
        </div>
        """

    html = f"""<!DOCTYPE html>
<html lang="id">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Executive BI Dashboard – Perhotelan (Perspektif Keuangan)</title>
  <script src="https://cdn.jsdelivr.net/npm/chart.js@4.4.1/dist/chart.umd.min.js"></script>
  <style>
    * {{ box-sizing: border-box; margin: 0; padding: 0; font-family: 'Segoe UI', system-ui, sans-serif; }}
    body {{ background: #F1F5F9; color: #0F172A; padding: 24px; }}
    .wrap {{ max-width: 1360px; margin: 0 auto; }}
    header {{
      background: linear-gradient(135deg, #0F172A 0%, #1E3A8A 100%);
      color: #fff; padding: 24px 28px; border-radius: 16px; margin-bottom: 20px;
      display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 12px;
    }}
    header h1 {{ font-size: 22px; font-weight: 700; }}
    header p {{ font-size: 13px; color: #CBD5E1; margin-top: 4px; }}
    .pill {{ background: rgba(255,255,255,0.14); padding: 8px 14px; border-radius: 999px; font-size: 12px; font-weight: 600; }}
    .kpi-grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(230px, 1fr)); gap: 14px; margin-bottom: 20px; }}
    .kpi-card {{ background: #fff; border-radius: 14px; padding: 18px; box-shadow: 0 2px 10px rgba(15,23,42,0.06); border: 1px solid #E2E8F0; }}
    .kpi-top {{ display: flex; justify-content: space-between; align-items: center; margin-bottom: 10px; }}
    .kpi-num {{ font-size: 11px; font-weight: 700; color: #64748B; letter-spacing: 0.05em; }}
    .badge {{ font-size: 11px; font-weight: 700; padding: 4px 10px; border-radius: 999px; }}
    .badge-ok {{ background: #DCFCE7; color: #166534; }}
    .badge-fail {{ background: #FEE2E2; color: #991B1B; }}
    .kpi-title {{ font-size: 13px; color: #334155; font-weight: 600; min-height: 36px; }}
    .kpi-val {{ font-size: 26px; font-weight: 800; color: #0F172A; margin: 8px 0 4px; }}
    .kpi-target {{ font-size: 12px; color: #64748B; }}
    .banner {{
      display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 14px; margin-bottom: 20px;
    }}
    .mini {{ background: #fff; border-left: 4px solid #2563EB; padding: 14px 16px; border-radius: 10px; box-shadow: 0 1px 6px rgba(15,23,42,0.05); }}
    .mini.red {{ border-left-color: #DC2626; }}
    .mini.green {{ border-left-color: #059669; }}
    .mini.amber {{ border-left-color: #D97706; }}
    .mini small {{ color: #64748B; font-size: 12px; font-weight: 600; }}
    .mini strong {{ display: block; font-size: 20px; margin-top: 4px; }}
    .grid-2 {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(460px, 1fr)); gap: 18px; margin-bottom: 20px; }}
    .card {{ background: #fff; border-radius: 14px; padding: 20px; box-shadow: 0 2px 10px rgba(15,23,42,0.06); border: 1px solid #E2E8F0; }}
    .card h2 {{ font-size: 15px; font-weight: 700; margin-bottom: 14px; color: #1E293B; }}
    .rec-grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(290px, 1fr)); gap: 14px; margin-top: 12px; }}
    .rec {{ background: #F8FAFC; border: 1px solid #E2E8F0; border-radius: 12px; padding: 16px; }}
    .rec h3 {{ font-size: 14px; color: #1E3A8A; margin-bottom: 6px; }}
    .rec p {{ font-size: 13px; color: #475569; line-height: 1.5; }}
    footer {{ text-align: center; color: #64748B; font-size: 12px; margin-top: 24px; }}
  </style>
</head>
<body>
  <div class="wrap">
    <header>
      <div>
        <h1>Dashboard Eksekutif Keuangan &amp; Prediksi Pembatalan Hotel</h1>
        <p>Tugas Besar BBK3BAB3 – Data Warehouse &amp; Business Intelligence | Perspektif Balanced Scorecard: Keuangan</p>
      </div>
      <div class="pill">Model Terbaik: {kpi_data['best_model']} (ROC-AUC {kpi_data['best_model_roc_auc']:.4f})</div>
    </header>

    <div class="kpi-grid">
      {kpi_cards_html}
    </div>

    <div class="banner">
      <div class="mini">
        <small>Total Reservasi Bersih (DW)</small>
        <strong>{kpi_data['total_clean_bookings']:,}</strong>
      </div>
      <div class="mini green">
        <small>Total Realized Revenue</small>
        <strong>€{kpi_data['total_realized_revenue_eur']/1e6:,.2f} Juta</strong>
      </div>
      <div class="mini red">
        <small>Total Revenue Loss (Pembatalan)</small>
        <strong>€{kpi_data['total_revenue_loss_eur']/1e6:,.2f} Juta</strong>
      </div>
      <div class="mini amber">
        <small>Revenue at Risk (Tier High Risk)</small>
        <strong>€{kpi_data['total_revenue_at_risk_high_tier_eur']/1e6:,.2f} Juta</strong>
      </div>
    </div>

    <div class="grid-2">
      <div class="card">
        <h2>Tren Bulanan Realized Revenue vs Revenue Loss (Juta EUR)</h2>
        <canvas id="trendChart" height="145"></canvas>
      </div>
      <div class="card">
        <h2>Segmentasi Risiko Pembatalan (Hasil Data Mining)</h2>
        <canvas id="riskChart" height="145"></canvas>
      </div>
      <div class="card">
        <h2>Revenue Loss (Juta EUR) &amp; Tingkat Pembatalan per Market Segment</h2>
        <canvas id="segChart" height="150"></canvas>
      </div>
      <div class="card">
        <h2>Top 10 Negara Asal Tamu – Realized Revenue (Juta EUR)</h2>
        <canvas id="countryChart" height="150"></canvas>
      </div>
    </div>

    <div class="card">
      <h2>Rekomendasi Strategis bagi Tim Eksekutif</h2>
      <div class="rec-grid">
        <div class="rec">
          <h3>1. Kebijakan Deposit Bertahap pada Segmen Risiko Tinggi</h3>
          <p>Model prediksi menunjukkan reservasi berisiko tinggi (lead time panjang &amp; Online TA) menyumbang sebagian besar kerugian €{kpi_data['total_revenue_loss_eur']/1e6:,.2f} juta. Terapkan DP 20–30% atau skema <em>free cancellation</em> terbatas (maks. H-14) khusus booking dengan probabilitas batal &ge; 65%.</p>
        </div>
        <div class="rec">
          <h3>2. Strategi Dynamic Pricing &amp; Overbooking Terukur</h3>
          <p>ADR terealisasi (€{kpi_data['kpis'][0]['actual']:.2f}) sudah melampaui target €100. Pertahankan strategi harga di <em>Peak Season</em> dan gunakan skor probabilitas model untuk menghitung kuota <em>smart overbooking</em> guna menekan kehilangan kamar kosong.</p>
        </div>
        <div class="rec">
          <h3>3. Konversi Tamu OTA ke Kanal Direct &amp; Loyalty</h3>
          <p>Segmen <em>Direct</em> dan <em>Repeated Guest</em> memiliki tingkat pembatalan jauh lebih rendah. Berikan insentif parkir gratis atau <em>room upgrade</em> untuk pemesanan langsung agar menurunkan ketergantungan pada OTA.</p>
        </div>
      </div>
    </div>

    <footer>
      Data Warehouse Star Schema (Pentaho PDI 9.4) + Data Mining Prediktif ({kpi_data['best_model']}) | 2015–2017 Hotel Booking Demand
    </footer>
  </div>

  <script>
    new Chart(document.getElementById('trendChart'), {{
      type: 'line',
      data: {{
        labels: {json.dumps(m_all['year_month'].tolist())},
        datasets: [
          {{ label: 'Realized Revenue (€M)', data: {json.dumps((m_all['realized']/1e6).round(2).tolist())}, borderColor: '#059669', backgroundColor: 'rgba(5,150,105,0.12)', fill: true, tension: 0.3 }},
          {{ label: 'Revenue Loss (€M)', data: {json.dumps((m_all['loss']/1e6).round(2).tolist())}, borderColor: '#DC2626', backgroundColor: 'rgba(220,38,38,0.08)', borderDash: [5,5], fill: true, tension: 0.3 }}
        ]
      }},
      options: {{ responsive: true, plugins: {{ legend: {{ position: 'bottom' }} }} }}
    }});

    new Chart(document.getElementById('riskChart'), {{
      type: 'bar',
      data: {{
        labels: {json.dumps(tier_order)},
        datasets: [
          {{ label: 'Jumlah Reservasi', data: {json.dumps(tier_counts)}, backgroundColor: ['#10B981', '#F59E0B', '#EF4444'], yAxisID: 'y' }},
          {{ label: 'Aktual Batal (%)', data: {json.dumps(tier_actual_cancel)}, type: 'line', borderColor: '#1E3A8A', backgroundColor: '#1E3A8A', yAxisID: 'y1', tension: 0.2 }}
        ]
      }},
      options: {{
        responsive: true,
        plugins: {{ legend: {{ position: 'bottom' }} }},
        scales: {{
          y: {{ position: 'left', title: {{ display: true, text: 'Reservasi' }} }},
          y1: {{ position: 'right', min: 0, max: 100, grid: {{ drawOnChartArea: false }}, title: {{ display: true, text: 'Aktual Batal (%)' }} }}
        }}
      }}
    }});

    new Chart(document.getElementById('segChart'), {{
      type: 'bar',
      data: {{
        labels: {json.dumps(seg_agg['market_segment'].tolist())},
        datasets: [
          {{ label: 'Revenue Loss (€M)', data: {json.dumps((seg_agg['loss']/1e6).round(2).tolist())}, backgroundColor: '#DC2626' }}
        ]
      }},
      options: {{ indexAxis: 'y', responsive: true, plugins: {{ legend: {{ position: 'bottom' }} }} }}
    }});

    new Chart(document.getElementById('countryChart'), {{
      type: 'bar',
      data: {{
        labels: {json.dumps(country_df['country_name'].tolist())},
        datasets: [
          {{ label: 'Realized Revenue (€M)', data: {json.dumps((country_df['realized_revenue']/1e6).round(2).tolist())}, backgroundColor: '#2563EB' }}
        ]
      }},
      options: {{ indexAxis: 'y', responsive: true, plugins: {{ legend: {{ position: 'bottom' }} }} }}
    }});
  </script>
</body>
</html>
"""
    out_path = os.path.join(OUT_DIR, "dashboard_eksekutif_hotel.html")
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(html)
    print(f"[OK] Executive dashboard saved to {out_path}")


if __name__ == "__main__":
    main()
