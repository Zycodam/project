"""
06_build_report_docx.py
1. Membuat data/processed/fact_booking_scored.csv (gabungan fact_booking + skor Data Mining) untuk loader PostgreSQL.
2. Membangun dokumen Word (.docx) laporan Tugas Besar DWBI yang lengkap (Bab 1-9), rapi,
   berisi seluruh tabel metrik & 7 grafik resolusi tinggi tertanam:
   laporan/TugasBesar-DWBI-Perhotelan.docx
"""

import json
import os
import pandas as pd
from docx import Document
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROC_DIR = os.path.join(BASE_DIR, "data", "processed")
OUT_DIR = os.path.join(BASE_DIR, "outputs")
CHART_DIR = os.path.join(OUT_DIR, "charts")
LAP_DIR = os.path.join(BASE_DIR, "laporan")

NAVY = RGBColor(0x1E, 0x3A, 0x8A)
DARK = RGBColor(0x0F, 0x17, 0x2A)
MUTED = RGBColor(0x47, 0x55, 0x69)
GREEN = RGBColor(0x16, 0x65, 0x34)
RED = RGBColor(0x99, 0x1B, 0x1B)


def build_scored_fact():
    fact = pd.read_csv(os.path.join(PROC_DIR, "fact_booking.csv"))
    pred = pd.read_csv(os.path.join(PROC_DIR, "booking_predictions.csv"), usecols=["cancel_risk_prob", "cancel_risk_tier"])
    fact["cancel_risk_prob"] = pred["cancel_risk_prob"].values
    fact["cancel_risk_tier"] = pred["cancel_risk_tier"].values
    out = os.path.join(PROC_DIR, "fact_booking_scored.csv")
    fact.to_csv(out, index=False)
    print(f"[OK] fact_booking_scored.csv created: {len(fact):,} rows x {len(fact.columns)} cols")


def shade_cell(cell, hex_color):
    shading = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{hex_color}"/>')
    cell._tc.get_or_add_tcPr().append(shading)


def set_cell_margins(cell, top=80, bottom=80, left=110, right=110):
    tcPr = cell._tc.get_or_add_tcPr()
    tcMar = OxmlElement("w:tcMar")
    for m, val in [("top", top), ("bottom", bottom), ("left", left), ("right", right)]:
        node = OxmlElement(f"w:{m}")
        node.set(qn("w:w"), str(val))
        node.set(qn("w:type"), "dxa")
        tcMar.append(node)
    tcPr.append(tcMar)


def add_styled_table(doc, headers, rows, status_col=None):
    tbl = doc.add_table(rows=1 + len(rows), cols=len(headers))
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl.style = "Table Grid"

    # Header row
    hdr_cells = tbl.rows[0].cells
    for j, h in enumerate(headers):
        hdr_cells[j].text = ""
        p = hdr_cells[j].paragraphs[0]
        run = p.add_run(str(h))
        run.bold = True
        run.font.size = Pt(9.5)
        run.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
        shade_cell(hdr_cells[j], "1E3A8A")
        set_cell_margins(hdr_cells[j])

    # Data rows
    for i, r in enumerate(rows):
        row_cells = tbl.rows[i + 1].cells
        bg = "F8FAFC" if i % 2 == 1 else "FFFFFF"
        for j, val in enumerate(r):
            row_cells[j].text = ""
            p = row_cells[j].paragraphs[0]
            run = p.add_run(str(val))
            run.font.size = Pt(9.5)
            if status_col is not None and j == status_col:
                run.bold = True
                if "TIDAK" in str(val).upper():
                    run.font.color.rgb = RED
                    shade_cell(row_cells[j], "FEE2E2")
                else:
                    run.font.color.rgb = GREEN
                    shade_cell(row_cells[j], "DCFCE7")
            else:
                run.font.color.rgb = DARK
                shade_cell(row_cells[j], bg)
            set_cell_margins(row_cells[j])
    doc.add_paragraph("")


def add_heading_1(doc, text):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(14)
    p.paragraph_format.space_after = Pt(6)
    run = p.add_run(text)
    run.bold = True
    run.font.size = Pt(14)
    run.font.color.rgb = NAVY
    return p


def add_heading_2(doc, text):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(10)
    p.paragraph_format.space_after = Pt(4)
    run = p.add_run(text)
    run.bold = True
    run.font.size = Pt(11.5)
    run.font.color.rgb = DARK
    return p


def add_body(doc, text):
    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(5)
    p.paragraph_format.line_spacing = 1.15
    run = p.add_run(text)
    run.font.size = Pt(10.5)
    run.font.color.rgb = DARK
    return p


def add_bullet(doc, bold_prefix, text):
    p = doc.add_paragraph(style="List Bullet")
    p.paragraph_format.space_after = Pt(3)
    r1 = p.add_run(bold_prefix)
    r1.bold = True
    r1.font.size = Pt(10)
    r2 = p.add_run(text)
    r2.font.size = Pt(10)
    return p


def add_chart(doc, filename, caption, width_in=6.2):
    path = os.path.join(CHART_DIR, filename)
    if os.path.exists(path):
        p_img = doc.add_paragraph()
        p_img.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p_img.add_run().add_picture(path, width=Inches(width_in))
        p_cap = doc.add_paragraph()
        p_cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p_cap.paragraph_format.space_after = Pt(8)
        r = p_cap.add_run(caption)
        r.italic = True
        r.font.size = Pt(9)
        r.font.color.rgb = MUTED


def build_docx():
    with open(os.path.join(OUT_DIR, "eda_summary.json"), "r", encoding="utf-8") as f:
        eda = json.load(f)
    with open(os.path.join(OUT_DIR, "model_evaluation.json"), "r", encoding="utf-8") as f:
        ml = json.load(f)
    with open(os.path.join(OUT_DIR, "kpi_summary.json"), "r", encoding="utf-8") as f:
        kpi = json.load(f)

    doc = Document()
    for sec in doc.sections:
        sec.top_margin = Inches(0.85)
        sec.bottom_margin = Inches(0.85)
        sec.left_margin = Inches(0.95)
        sec.right_margin = Inches(0.95)
    doc.styles["Normal"].font.name = "Calibri"

    # ===================== 1. SAMPUL (COVER) =====================
    for _ in range(3):
        doc.add_paragraph("")
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run("TUGAS BESAR\n")
    r.bold = True
    r.font.size = Pt(24)
    r.font.color.rgb = NAVY
    r2 = p.add_run("BBK3BAB3 – Data Warehouse dan Business Intelligence")
    r2.bold = True
    r2.font.size = Pt(14)
    r2.font.color.rgb = MUTED

    doc.add_paragraph("")
    p_title = doc.add_paragraph()
    p_title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    rt = p_title.add_run(
        "Perancangan Data Warehouse Star Schema, Pipeline ETL Pentaho,\n"
        "Prediksi Pembatalan Reservasi, dan Dashboard KPI Eksekutif\n"
        "pada Domain Pariwisata & Perhotelan (Perspektif Keuangan)"
    )
    rt.bold = True
    rt.font.size = Pt(15)
    rt.font.color.rgb = DARK

    doc.add_paragraph("")
    add_styled_table(
        doc,
        ["Atribut", "Keterangan"],
        [
            ["Domain Studi Kasus", "Pariwisata & Perhotelan (Hotel Booking Demand 2015–2017)"],
            ["Perspektif Balanced Scorecard", "Keuangan (Financial Perspective)"],
            ["Kelas / Kelompok", "Kelas [XX] – Kelompok [XX]  (lengkapi sebelum kumpul)"],
            ["Anggota 1", "[Nama Mahasiswa 1] – [NIM 1]"],
            ["Anggota 2", "[Nama Mahasiswa 2] – [NIM 2]"],
            ["Anggota 3", "[Nama Mahasiswa 3] – [NIM 3]"],
            ["Anggota 4", "[Nama Mahasiswa 4] – [NIM 4]"],
            ["Tautan Dashboard Online", "[Tempel link Looker Studio / Power BI di sini]"],
            ["Tahun Akademik", "2026"],
        ],
    )
    doc.add_page_break()

    # ===================== 2. OBJECTIVE, BSC, & KPI =====================
    add_heading_1(doc, "2. Perumusan Objective, Balanced Scorecard, dan KPI")
    add_body(
        doc,
        "Berdasarkan karakteristik industri perhotelan yang sangat sensitif terhadap tingkat pembatalan reservasi "
        "dan fluktuasi tarif harian, analisis ini menggunakan Perspektif Keuangan (Financial Perspective) dari "
        "kerangka Balanced Scorecard."
    )
    add_bullet(
        doc,
        "Strategic Objective: ",
        "Meningkatkan profitabilitas dan stabilitas pendapatan hotel melalui optimalisasi tarif kamar harian (ADR), "
        "peningkatan lama menginap tamu, serta mitigasi risiko pembatalan reservasi yang menyebabkan kehilangan pendapatan."
    )
    add_styled_table(
        doc,
        ["No", "Nama KPI", "Definisi & Formula", "Target", "Sumber"],
        [
            ["1", "Average Daily Rate (ADR) Terealisasi", "Rata-rata tarif harian reservasi tidak batal (Check-Out)", ">= EUR 100,00", "Data Warehouse"],
            ["2", "Tingkat Pembatalan Reservasi", "(Jumlah Batal / Total Reservasi) x 100%", "<= 25,00%", "Data Warehouse"],
            ["3", "Persentase Pendapatan Hilang", "(Revenue Loss / Estimated Revenue) x 100%", "<= 20,00%", "Data Warehouse"],
            ["4", "Rata-rata Lama Menginap (ALOS)", "Rata-rata total malam tamu Check-Out", ">= 3,00 Malam", "Data Warehouse"],
            ["5", "Proporsi Reservasi Risiko Tinggi Batal", "% reservasi dengan P(batal) >= 0,65 (Model GBDT)", "<= 25,00%", "Data Mining"],
        ],
    )

    # ===================== 3. ANALISIS SUMBER DATA & EDA =====================
    add_heading_1(doc, "3. Analisis Sumber Data & Exploratory Data Analysis (EDA)")
    add_heading_2(doc, "3.1 Sumber Data Utama dan Pendukung")
    add_bullet(doc, "Data Utama (hotel_bookings.csv): ", "Dataset Hotel Booking Demand (Antonio et al., Kaggle) berisi 119.390 baris dan 32 kolom reservasi City Hotel & Resort Hotel di Portugal (2015–2017).")
    add_bullet(doc, "Data Pendukung 1 (dim_country_ref.csv): ", "Master referensi 178 kode negara ISO-3 yang memetakan kode negara ke Nama Negara, Benua/Region, dan Tipe Pasar (Domestic Portugal vs International).")
    add_bullet(doc, "Data Pendukung 2 (dim_holiday_season_ref.csv): ", "Kalender harian 2015–2017 (1.096 hari) berisi Musim Pariwisata (Peak, Shoulder, Off-Peak), indikator akhir pekan, dan Hari Libur Nasional Portugal.")

    add_heading_2(doc, "3.2 Audit Kualitas Data & Pembersihan")
    m_raw = eda["missing_values_raw"]
    an = eda["anomalies_raw"]
    add_styled_table(
        doc,
        ["Temuan Kualitas Data", "Jumlah Baris", "Tindakan Cleaning di ETL Pentaho"],
        [
            ["Missing value pada company", f"{m_raw['company']:,} (94,3%)", "Dikonversi menjadi flag biner has_company"],
            ["Missing value pada agent", f"{m_raw['agent']:,} (13,7%)", "Diisi nilai default 0 (Direct / No Agent)"],
            ["Missing value pada country", f"{m_raw['country']:,} (0,4%)", "Diisi kode 'UNK' (Unknown)"],
            ["Missing value pada children", f"{m_raw['children']:,}", "Diisi nilai 0"],
            ["Kategori 'Undefined' pada meal", f"{an['meal_undefined']:,}", "Distandarisasi menjadi 'SC' (Self Catering)"],
            ["Anomali total tamu = 0", f"{an['total_guests_zero']:,}", "Dihapus pada step Filter Valid Bookings"],
            ["Anomali lama menginap = 0 malam", f"{an['total_nights_zero']:,}", "Dihapus pada step Filter Valid Bookings"],
            ["Anomali ADR <= 0 atau ADR > 1000", f"{an['adr_negative'] + an['adr_zero'] + an['adr_extreme_gt_1000']:,}", "Dihapus pada step Filter Valid Bookings"],
            ["Total Akhir Data Bersih", f"{eda['clean_rows']:,} dari {eda['raw_rows']:,}", f"{eda['rows_removed_cleaning']:,} baris anomali dihapus"],
        ],
    )

    add_heading_2(doc, "3.3 Temuan Utama EDA")
    add_bullet(doc, "Tipe Hotel: ", "City Hotel (78.087 reservasi) memiliki pembatalan 42,22% (kerugian EUR 10,88 juta), jauh lebih tinggi dari Resort Hotel (39.306 reservasi, batal 28,08%, kerugian EUR 5,84 juta).")
    add_bullet(doc, "Efek Musiman (Data Pendukung Kalender): ", "Peak Season mencatat ADR tertinggi (EUR 130,38) tetapi juga kerugian pembatalan terbesar (EUR 7,43 juta).")
    add_bullet(doc, "Domestik vs Internasional (Data Pendukung Negara): ", "Tamu domestik Portugal mencatat pembatalan 58,12% (kerugian EUR 8,58 juta), sedangkan tamu internasional hanya 23,78% (realized revenue EUR 20,36 juta).")
    add_bullet(doc, "Segmen & Deposit: ", "Online TA menyumbang kerugian terbesar (EUR 10,23 juta). Segmen Groups batal 61,73%, Direct hanya 15,39%. Kategori Non Refund batal 99,36% karena pola blok kamar agen jangka panjang.")

    add_chart(doc, "01_eda_cancellation_by_hotel_season.png", "Gambar 3.1 – Tingkat Pembatalan dan ADR Terealisasi per Musim & Tipe Hotel")
    add_chart(doc, "02_eda_monthly_revenue_trend.png", "Gambar 3.2 – Tren Bulanan Realized Revenue vs Revenue Loss (2015–2017)")
    add_chart(doc, "03_eda_cancellation_drivers.png", "Gambar 3.3 – Faktor Pendorong Pembatalan: Deposit Type, Market Segment, dan Lead Time")
    add_chart(doc, "04_eda_top_countries_region.png", "Gambar 3.4 – Top 10 Negara Asal Tamu & Realized Revenue per Region (Hasil Integrasi Data Pendukung)")

    # ===================== 4. STAR SCHEMA =====================
    add_heading_1(doc, "4. Perancangan Star Schema & Implementasi RDBMS")
    add_body(
        doc,
        "Data Warehouse dirancang menggunakan arsitektur Star Schema pada RDBMS PostgreSQL (schema dw_hotel) "
        "yang terdiri atas 1 Tabel Fakta (fact_booking) dan 6 Tabel Dimensi (dim_date, dim_hotel, dim_country, "
        "dim_channel, dim_customer, dim_room). Skrip DDL lengkap tersedia pada sql/01_star_schema_ddl.sql."
    )
    add_styled_table(
        doc,
        ["Nama Tabel", "Peran", "Jumlah Baris", "Atribut / Measures Utama"],
        [
            ["dim_date", "Dimensi", "1.096", "date_key (PK), full_date, year, quarter, season, is_weekend, is_portugal_holiday"],
            ["dim_hotel", "Dimensi", "2", "hotel_key (PK), hotel_name (City Hotel / Resort Hotel)"],
            ["dim_country", "Dimensi", "178", "country_key (PK), country_code, country_name, region, market_type"],
            ["dim_channel", "Dimensi", "23", "channel_key (PK), market_segment, distribution_channel"],
            ["dim_customer", "Dimensi", "19", "customer_key (PK), customer_type, is_repeated_guest, deposit_type"],
            ["dim_room", "Dimensi", "160", "room_key (PK), reserved_room_type, assigned_room_type, room_changed_flag, meal_package"],
            ["fact_booking", "Fakta", "117.393", "6 FK + is_canceled, lead_time, total_nights, adr, estimated_revenue, realized_revenue, revenue_loss, cancel_risk_prob, cancel_risk_tier"],
        ],
    )

    # ===================== 5. IMPLEMENTASI ETL (PENTAHO) =====================
    add_heading_1(doc, "5. Implementasi ETL (Pentaho Data Integration 9.4)")
    add_body(
        doc,
        "Proses Extract, Transform, dan Load (ETL) diimplementasikan menggunakan Pentaho Data Integration (PDI) 9.4 CE "
        "melalui file transformasi pentaho/etl_hotel_dw.ktr yang menggabungkan data utama dan dua data pendukung."
    )
    add_styled_table(
        doc,
        ["Tahap", "Nama Step di Pentaho", "Baris Diproses", "Fungsi"],
        [
            ["Extract", "Extract Hotel Bookings CSV", "119.390", "Membaca data utama reservasi hotel"],
            ["Extract", "Extract Master Country CSV", "178", "Membaca data pendukung Master Negara ISO-3"],
            ["Extract", "Extract Calendar Season CSV", "1.096", "Membaca data pendukung Kalender Musim & Libur"],
            ["Transform", "Clean and Enrich Measures", "119.390", "Cleaning NULL/Undefined & hitung measures finansial"],
            ["Transform", "Filter Valid Bookings", "117.393", "Membuang 1.997 baris anomali"],
            ["Transform", "Lookup Master Country & Calendar", "117.393", "Stream Lookup integrasi region, market_type, & season"],
            ["Load", "Load Staging DW CSV / PostgreSQL", "117.393", "Output siap muat ke PostgreSQL (0 error, durasi 2 detik)"],
        ],
    )
    add_body(doc, "[Catatan: Tempelkan screenshot canvas transformasi etl_hotel_dw.ktr dan tab Step Metrics dari Pentaho Spoon di sini.]")

    # ===================== 6. IMPLEMENTASI DATA MINING =====================
    add_heading_1(doc, "6. Implementasi Data Mining Prediktif")
    add_body(
        doc,
        "Untuk menjawab KPI #5 dan memprediksi risiko pembatalan reservasi (is_canceled), dibangun pipeline klasifikasi "
        "biner dengan Stratified 80/20 Train-Test Split (93.915 data latih / 23.478 data uji). Kolom reservation_status "
        "dan reservation_status_date dibuang sebelum pelatihan untuk mencegah data leakage."
    )
    model_rows = []
    for mname, mv in ml["models"].items():
        tag = f"{mname} (Terpilih)" if mname == ml["best_model"] else mname
        model_rows.append([
            tag,
            f"{mv['accuracy']*100:.2f}%",
            f"{mv['precision']*100:.2f}%",
            f"{mv['recall']*100:.2f}%",
            f"{mv['f1_score']*100:.2f}%",
            f"{mv['roc_auc']:.4f}",
        ])
    add_styled_table(doc, ["Algoritma Klasifikasi", "Accuracy", "Precision", "Recall", "F1-Score", "ROC-AUC"], model_rows)

    add_body(
        doc,
        f"Model terbaik adalah {ml['best_model']} dengan ROC-AUC {ml['models'][ml['best_model']]['roc_auc']:.4f} dan "
        f"F1-Score {ml['models'][ml['best_model']]['f1_score']*100:.2f}%. Validasi segmentasi risiko menunjukkan reservasi "
        "Low Risk (58,00%) hanya batal 9,69%, Medium Risk (15,70%) batal 51,43%, dan High Risk (26,30%) batal 90,46% "
        "dengan Revenue at Risk mencapai EUR 12,02 juta."
    )
    add_chart(doc, "05_dm_model_comparison.png", "Gambar 6.1 – Perbandingan Performa 4 Model Klasifikasi pada Data Uji")
    add_chart(doc, "06_dm_confusion_matrix_roc.png", "Gambar 6.2 – Confusion Matrix Model Terbaik (GBDT) dan Kurva ROC")
    add_chart(doc, "07_dm_feature_importance.png", "Gambar 6.3 – Top 12 Fitur Paling Berpengaruh terhadap Pembatalan Reservasi")

    # ===================== 7. DASHBOARD KPI & REKOMENDASI =====================
    add_heading_1(doc, "7. Perancangan Dashboard KPI & Rekomendasi Eksekutif")
    kpi_rows = []
    for item in kpi["kpis"]:
        val_s = f"EUR {item['actual']:,.2f}" if item["unit"] == "EUR" else f"{item['actual']:,.2f}{'%' if item['unit'] == '%' else ' ' + item['unit']}"
        kpi_rows.append([str(item["no"]), item["kpi"], val_s, item["target"], item["status"]])
    add_styled_table(doc, ["No", "KPI", "Nilai Aktual", "Target", "Status"], kpi_rows, status_col=4)

    add_body(
        doc,
        "Purwarupa dashboard interaktif tersedia pada outputs/dashboard_eksekutif_hotel.html, sedangkan dataset agregat "
        "siap publish ke Looker Studio / Power BI tersedia di folder outputs/dashboard_data/. "
        "[Tempelkan screenshot dashboard online Looker Studio / Power BI dan pastikan tautan publik dicantumkan di Cover.]"
    )
    add_heading_2(doc, "Rekomendasi Strategis bagi Tim Eksekutif")
    add_bullet(doc, "1. Kebijakan Deposit Bertahap pada Segmen High Risk: ", "Wajibkan DP 20–30% dan batas free cancellation H-14 khusus pemesanan Online TA, Groups, dan pasar domestik Portugal dengan probabilitas batal >= 65%.")
    add_bullet(doc, "2. Audit Kontrak Non Refund & Smart Overbooking: ", "Tinjau ulang mekanisme blok kamar Non Refund (batal 99,36%) dan manfaatkan skor probabilitas GBDT (AUC 0,9299) untuk menetapkan kuota overbooking terukur pada Peak Season.")
    add_bullet(doc, "3. Konversi Tamu ke Kanal Direct & Loyalty: ", "Berikan insentif parkir gratis atau prioritas special request pada pemesanan Direct (pembatalan hanya 15,39%, ADR EUR 117,71) guna menurunkan ketergantungan pada OTA.")

    # ===================== 8. PEMBAGIAN TUGAS TIM =====================
    add_heading_1(doc, "8. Pembagian Tugas Anggota Tim")
    add_styled_table(
        doc,
        ["No", "Nama / NIM", "Peran", "Tanggung Jawab"],
        [
            ["1", "[Anggota 1]", "Business Analyst & Dashboard", "Perumusan BSC, Objective, 5 KPI, Dashboard Looker Studio/Power BI, & Rekomendasi Eksekutif"],
            ["2", "[Anggota 2]", "Data Engineer (DW & SQL)", "Integrasi data pendukung, desain Star Schema, & implementasi DDL/Views PostgreSQL"],
            ["3", "[Anggota 3]", "ETL Engineer (Pentaho)", "Implementasi, pengujian, & dokumentasi transformasi ETL pada Pentaho PDI 9.4"],
            ["4", "[Anggota 4]", "Data Scientist (EDA & ML)", "Pelaksanaan EDA, pemodelan 4 algoritma klasifikasi, evaluasi ROC-AUC, & scoring risiko"],
        ],
    )

    # ===================== 9. LAMPIRAN BUKTI PENGGUNAAN AI =====================
    add_heading_1(doc, "9. Lampiran Bukti Penggunaan AI")
    add_body(
        doc,
        "Selama pengerjaan tugas besar ini, tim memanfaatkan asisten AI (Antigravity) secara transparan pada tahap: "
        "(1) perumusan Objective, BSC Keuangan, dan 5 KPI; (2) pembuatan skrip data pendukung & EDA beserta grafik; "
        "(3) perancangan Star Schema DDL PostgreSQL dan file transformasi Pentaho PDI 9.4 (.ktr); "
        "(4) pemodelan Data Mining prediktif (4 algoritma klasifikasi); serta (5) pembuatan purwarupa dashboard HTML dan penyusunan draft laporan."
    )
    add_body(doc, "Tautan / Lampiran Ekspor Percakapan AI: [Lampirkan link percakapan atau file HTML hasil ekspor percakapan di sini]")

    out_docx = os.path.join(LAP_DIR, "TugasBesar-DWBI-Perhotelan.docx")
    doc.save(out_docx)
    print(f"[OK] Word report saved to: {out_docx}")


if __name__ == "__main__":
    build_scored_fact()
    build_docx()
