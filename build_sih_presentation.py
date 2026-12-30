import os
import pptx
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN
from pptx.enum.shapes import MSO_SHAPE

TEMPLATE_PATH = os.environ.get("SIH_TEMPLATE_PATH", r"SIH2026-IDEA-Presentation-Format.pptx")
OUTPUT_PATH = r"SIH2026_PS26001_LEWS_Presentation.pptx"
ASSETS_DIR = os.path.join(os.getcwd(), "slide_assets")

if os.path.exists(TEMPLATE_PATH):
    prs = pptx.Presentation(TEMPLATE_PATH)
else:
    prs = pptx.Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    blank_layout = prs.slide_layouts[6] if len(prs.slide_layouts) > 6 else prs.slide_layouts[0]
    for _ in range(6):
        prs.slides.add_slide(blank_layout)

# Color Palette Constants
NAVY_DARK = RGBColor(15, 23, 42)      # #0f172a
NAVY_CARD = RGBColor(30, 41, 59)      # #1e293b
NAVY_BORDER = RGBColor(51, 65, 85)    # #334155
CYAN_ACCENT = RGBColor(56, 189, 248)  # #38bdf8
TEAL_ACCENT = RGBColor(13, 148, 136)  # #0d9488
GREEN_ALERT = RGBColor(16, 185, 129)  # #10b981
RED_ALERT = RGBColor(239, 68, 68)     # #ef4444
AMBER_ALERT = RGBColor(245, 158, 11)  # #f59e0b
WHITE = RGBColor(255, 255, 255)
LIGHT_GRAY = RGBColor(226, 232, 240)  # #e2e8f0
MUTED_GRAY = RGBColor(148, 163, 184)  # #94a3b8


def style_text_frame(tf):
    tf.word_wrap = True
    tf.margin_left = Inches(0.08)
    tf.margin_right = Inches(0.08)
    tf.margin_top = Inches(0.08)
    tf.margin_bottom = Inches(0.08)


def add_header(slide, title_text, font_size=20):
    bar = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0), Inches(0), Inches(13.333), Inches(1.05))
    bar.fill.solid()
    bar.fill.fore_color.rgb = NAVY_DARK
    bar.line.fill.background()

    title_box = slide.shapes.add_textbox(Inches(0.45), Inches(0.25), Inches(10.6), Inches(0.6))
    tf = title_box.text_frame
    tf.word_wrap = True
    p = tf.paragraphs[0]
    r = p.add_run()
    r.text = title_text
    r.font.size = Pt(font_size)
    r.font.bold = True
    r.font.color.rgb = WHITE
    r.font.name = "Segoe UI"

    pill = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(11.15), Inches(0.28), Inches(1.75), Inches(0.48))
    pill.fill.solid()
    pill.fill.fore_color.rgb = TEAL_ACCENT
    pill.line.color.rgb = CYAN_ACCENT
    pill.line.width = Pt(1)
    tp = pill.text_frame.paragraphs[0]
    tp.alignment = PP_ALIGN.CENTER
    rt = tp.add_run()
    rt.text = "Endurance • v0.5.0-m5"
    rt.font.size = Pt(9.5)
    rt.font.bold = True
    rt.font.color.rgb = WHITE
    rt.font.name = "Segoe UI"


def add_bullet_point(tf, bold_prefix, text_body, pt_size=9.5, bold_color=CYAN_ACCENT, body_color=LIGHT_GRAY, space_after=6):
    p = tf.add_paragraph()
    p.space_after = Pt(space_after)
    run_bold = p.add_run()
    run_bold.text = bold_prefix + ": " if bold_prefix else "• "
    run_bold.font.bold = True
    run_bold.font.size = Pt(pt_size)
    run_bold.font.color.rgb = bold_color
    run_bold.font.name = "Segoe UI"

    run_body = p.add_run()
    run_body.text = text_body
    run_body.font.bold = False
    run_body.font.size = Pt(pt_size)
    run_body.font.color.rgb = body_color
    run_body.font.name = "Segoe UI"
    return p


def set_bg(slide, color=RGBColor(241, 245, 249)):
    bg = slide.background
    fill = bg.fill
    fill.solid()
    fill.fore_color.rgb = color


# ==============================================================================
# SLIDE 1: TITLE PAGE
# ==============================================================================
slide1 = prs.slides[0]
has_template = any(s.name == "TextBox 9" for s in slide1.shapes)

if has_template:
    for shape in slide1.shapes:
        if shape.name == "Subtitle 3" and shape.has_text_frame:
            shape.text_frame.clear()
        elif shape.name == "TextBox 9" and shape.has_text_frame:
            tf = shape.text_frame
            tf.clear()
            items = [
                ("Problem Statement ID", "26001 (SIH_26001)", RED_ALERT),
                ("Problem Statement Title", "AI-Powered Real-Time Landslide Early Warning & Monitoring System for NER", RGBColor(30, 58, 138)),
                ("Theme", "Disaster Management / Climate Resilience", CYAN_ACCENT),
                ("PS Category", "Software", GREEN_ALERT),
                ("Team ID / Name", "130283 — Endurance (TerraSentinel v0.5.0-m5)", AMBER_ALERT),
                ("Governance Status", "RESEARCH_ONLY (OPERATIONAL_WARNING_ELIGIBLE = False)", RGBColor(30, 58, 138)),
            ]
            for label, val, val_col in items:
                p = tf.add_paragraph()
                p.space_after = Pt(7)
                r1 = p.add_run()
                r1.text = f"• {label} – "
                r1.font.bold = True
                r1.font.size = Pt(12.5)
                r1.font.color.rgb = NAVY_DARK
                r1.font.name = "Segoe UI"
                r2 = p.add_run()
                r2.text = val
                r2.font.bold = True
                r2.font.size = Pt(12.5)
                r2.font.color.rgb = val_col
                r2.font.name = "Segoe UI"
else:
    set_bg(slide1, NAVY_DARK)
    add_header(slide1, "SIH 2026 — Problem Statement 26001 (TerraSentinel)", font_size=22)
    hero = slide1.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(0.65), Inches(1.55), Inches(12.0), Inches(3.85))
    hero.fill.solid()
    hero.fill.fore_color.rgb = NAVY_CARD
    hero.line.color.rgb = CYAN_ACCENT
    hero.line.width = Pt(2)
    tf = hero.text_frame
    style_text_frame(tf)
    p0 = tf.paragraphs[0]
    p0.space_after = Pt(12)
    rh = p0.add_run()
    rh.text = "TerraSentinel: Physics-Informed AI Landslide Early Warning Research Platform"
    rh.font.bold = True
    rh.font.size = Pt(22)
    rh.font.color.rgb = CYAN_ACCENT
    rh.font.name = "Segoe UI"
    for label, val, col in [
        ("Problem Statement", "SIH_26001 — Landslide Early Warning System for North Eastern Region (MDoNER)", WHITE),
        ("Team", "Endurance (Team ID: 130283) • Category: Software / Geo-AI Decision Support", AMBER_ALERT),
        ("Release", "FastAPI v0.5.0-m5 • Static HTML/JS PWA • PostgreSQL / PostGIS (asyncpg)", GREEN_ALERT),
        ("Live URL", "https://landslide-early-warning-system-sand.vercel.app", CYAN_ACCENT),
        ("Governance", "RESEARCH_ONLY — sensitive routes locked with HTTP 403 until auth is configured", LIGHT_GRAY),
    ]:
        add_bullet_point(tf, label, val, pt_size=13, bold_color=col, body_color=LIGHT_GRAY, space_after=10)

tag_shape = slide1.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(0.65), Inches(5.75), Inches(12.0), Inches(1.05))
tag_shape.fill.solid()
tag_shape.fill.fore_color.rgb = NAVY_CARD
tag_shape.line.color.rgb = TEAL_ACCENT
tag_shape.line.width = Pt(1.5)
tf_tag = tag_shape.text_frame
style_text_frame(tf_tag)
p1 = tf_tag.paragraphs[0]
r_tag = p1.add_run()
r_tag.text = "Verified Data & Physics Foundation (No Synthetic Shortcuts)"
r_tag.font.bold = True
r_tag.font.size = Pt(12)
r_tag.font.color.rgb = CYAN_ACCENT
p2 = tf_tag.add_paragraph()
r_sub = p2.add_run()
r_sub.text = "30,842×54 GSI parquet • 11,055 canonical events • 5 published threshold sources (8 equations) • TRIGRS/Iverson (2000) D1 = D0 / cos^2(alpha)"
r_sub.font.size = Pt(10)
r_sub.font.color.rgb = LIGHT_GRAY


# ==============================================================================
# SLIDE 2: IDEA TITLE & PROPOSED SOLUTION
# ==============================================================================
slide2 = prs.slides[1]
if has_template:
    for s in slide2.shapes:
        if s.name == "Title 1" and s.has_text_frame:
            s.left = Inches(1.85)
            s.width = Inches(8.75)
            s.text_frame.text = "TerraSentinel: Physics-Informed LEWS for Northeast India"
            s.text_frame.paragraphs[0].font.size = Pt(20)
            s.text_frame.paragraphs[0].font.bold = True
            s.text_frame.paragraphs[0].font.color.rgb = RGBColor(30, 58, 138)
        elif s.name == "Oval 9" and s.has_text_frame:
            s.text_frame.text = "Endurance"
        elif s.name == "TextBox 8":
            s.text_frame.clear()
else:
    set_bg(slide2)
    add_header(slide2, "PROPOSED SOLUTION & SCIENTIFIC INTEGRITY", font_size=20)

y_pos = Inches(1.30)
box_height = Inches(1.55)
box_width = Inches(4.30)

cards_s2 = [
    ("Real-World Crisis", "Fragile Himalayan geology, hill cutting, and monsoonal storms trigger recurring slope failures across the 8 NER states, severing highway lifelines such as NH-10.", RED_ALERT),
    ("Data Reality & Audit", "We quarantined an early leaked 1.00 AUC baseline and audited 11,055 canonical records: only 314 distinct + 11 probable duplicate events are day-precise and training-eligible.", AMBER_ALERT),
    ("Our Solution", "Research-grade decision-support platform combining live Open-Meteo ECMWF feeds, 5 published rainfall threshold sources, TRIGRS/Iverson physics, and XGBoost v4_coverage_matched.", GREEN_ALERT),
]

for title, body, col in cards_s2:
    shape = slide2.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(0.40), y_pos, box_width, box_height)
    shape.fill.solid()
    shape.fill.fore_color.rgb = NAVY_CARD
    shape.line.color.rgb = col
    shape.line.width = Pt(1.5)
    tf = shape.text_frame
    style_text_frame(tf)
    r_t = tf.paragraphs[0].add_run()
    r_t.text = title
    r_t.font.bold = True
    r_t.font.size = Pt(11)
    r_t.font.color.rgb = col
    p_b = tf.add_paragraph()
    p_b.space_before = Pt(4)
    r_b = p_b.add_run()
    r_b.text = body
    r_b.font.size = Pt(9.2)
    r_b.font.color.rgb = LIGHT_GRAY
    y_pos += box_height + Inches(0.12)

proto_pill = slide2.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(0.40), y_pos, box_width, Inches(0.58))
proto_pill.fill.solid()
proto_pill.fill.fore_color.rgb = NAVY_DARK
proto_pill.line.color.rgb = CYAN_ACCENT
proto_pill.line.width = Pt(1.2)
p_pr = proto_pill.text_frame.paragraphs[0]
p_pr.alignment = PP_ALIGN.CENTER
r_pr = p_pr.add_run()
r_pr.text = "LIVE: Static HTML/JS PWA (Vercel) • FastAPI v0.5.0-m5"
r_pr.font.bold = True
r_pr.font.size = Pt(9.5)
r_pr.font.color.rgb = CYAN_ACCENT

core_img_path = os.path.join(ASSETS_DIR, "core_innovation.png")
if os.path.exists(core_img_path):
    slide2.shapes.add_picture(core_img_path, Inches(4.85), Inches(1.30), Inches(4.15), Inches(4.15))

y_match = Inches(1.30)
match_height = Inches(1.65)
match_width = Inches(3.75)

matches = [
    ("UNVERIFIED ALERTING", "Black-box scores risk false alarms or silent misses.",
     "RESEARCH_ONLY GUARDRAIL", "OPERATIONAL_WARNING_ELIGIBLE = False + HTTP 403 route locks.", RED_ALERT, GREEN_ALERT),
    ("MISSING DEM / WEATHER", "Raw Copernicus tiles & IMD grids are external prerequisites.",
     "EXPLICIT FALLBACKS", "Packaged Sikkim SRTM 30m NPZ or Open-Meteo Elevation API.", AMBER_ALERT, CYAN_ACCENT),
    ("SPATIAL-ONLY CATALOGS", "10,408 GSI NER records lack verified event-day dates.",
     "HONEST FILTERING", "Excluded from event-day ML; retained for spatial context only.", RGBColor(244, 63, 94), RGBColor(52, 211, 153)),
]

for r_t, r_b, s_t, s_b, r_c, s_c in matches:
    cnt = slide2.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(9.15), y_match, match_width, match_height)
    cnt.fill.solid()
    cnt.fill.fore_color.rgb = NAVY_CARD
    cnt.line.color.rgb = NAVY_BORDER
    cnt.line.width = Pt(1)
    tf_m = cnt.text_frame
    style_text_frame(tf_m)
    p_r = tf_m.paragraphs[0]
    run_rt = p_r.add_run()
    run_rt.text = f"Challenge: {r_t} — "
    run_rt.font.bold = True
    run_rt.font.size = Pt(9.2)
    run_rt.font.color.rgb = r_c
    run_rb = p_r.add_run()
    run_rb.text = r_b
    run_rb.font.size = Pt(8.8)
    run_rb.font.color.rgb = LIGHT_GRAY

    p_s = tf_m.add_paragraph()
    p_s.space_before = Pt(5)
    run_st = p_s.add_run()
    run_st.text = f"Approach: {s_t} — "
    run_st.font.bold = True
    run_st.font.size = Pt(9.2)
    run_st.font.color.rgb = s_c
    run_sb = p_s.add_run()
    run_sb.text = s_b
    run_sb.font.size = Pt(8.8)
    run_sb.font.color.rgb = WHITE
    y_match += match_height + Inches(0.12)


# ==============================================================================
# SLIDE 3: TECHNICAL APPROACH
# ==============================================================================
slide3 = prs.slides[2]
if has_template:
    for s in slide3.shapes:
        if s.name == "Title 1" and s.has_text_frame:
            s.left = Inches(1.85)
            s.width = Inches(8.75)
            s.text_frame.text = "TECHNICAL APPROACH & SYSTEM ARCHITECTURE"
        elif s.name in ["Oval 10", "Oval 9"] and s.has_text_frame:
            s.text_frame.text = "Endurance"
        elif s.name == "TextBox 8":
            s.text_frame.clear()
else:
    set_bg(slide3)
    add_header(slide3, "TECHNICAL APPROACH & SYSTEM ARCHITECTURE", font_size=20)

arch_img_path = os.path.join(ASSETS_DIR, "architecture_pipeline.png")
if os.path.exists(arch_img_path):
    slide3.shapes.add_picture(arch_img_path, Inches(0.40), Inches(1.30), Inches(8.30), Inches(4.30))

tech_cards = [
    ("Frontend (Static PWA)", "Static HTML/JS in public/ using Tailwind CSS CDN, Leaflet 1.9.4, manifest.json & sw.js (no React build step).", CYAN_ACCENT),
    ("Backend & Database", "FastAPI v0.5.0-m5 on Vercel serverless (6 slim deps in requirements.txt). PostgreSQL/PostGIS via asyncpg (Supabase RLS on 8 tables).", TEAL_ACCENT),
    ("ML Research Scorer (v4)", "v4_coverage_matched XGBoost: AUC 0.7822 (core, n=105) / 0.7881 (core+supp, n=114); spatial CV 0.7296 / 0.7370. Small-sample research model.", AMBER_ALERT),
    ("Physics & Terrain", "TRIGRS/Iverson (2000) aligned across iverson.py & physics_engine.py: D1 = D0 / cos^2(alpha), t* = 4*D1*t/Z^2. SRTM/Open-Meteo fallback.", GREEN_ALERT),
]

y_tech = Inches(1.30)
t_height = Inches(1.02)
t_width = Inches(4.15)
for title, details, col in tech_cards:
    card = slide3.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(8.85), y_tech, t_width, t_height)
    card.fill.solid()
    card.fill.fore_color.rgb = NAVY_CARD
    card.line.color.rgb = col
    card.line.width = Pt(1.5)
    tf_c = card.text_frame
    style_text_frame(tf_c)
    r_th = tf_c.paragraphs[0].add_run()
    r_th.text = title
    r_th.font.bold = True
    r_th.font.size = Pt(10)
    r_th.font.color.rgb = col
    p_d = tf_c.add_paragraph()
    p_d.space_before = Pt(2)
    r_dt = p_d.add_run()
    r_dt.text = details
    r_dt.font.size = Pt(8.5)
    r_dt.font.color.rgb = LIGHT_GRAY
    y_tech += t_height + Inches(0.12)

links_bar = slide3.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(0.40), Inches(5.80), Inches(12.60), Inches(0.75))
links_bar.fill.solid()
links_bar.fill.fore_color.rgb = NAVY_DARK
links_bar.line.color.rgb = CYAN_ACCENT
links_bar.line.width = Pt(1.5)
p_lb = links_bar.text_frame.paragraphs[0]
p_lb.alignment = PP_ALIGN.CENTER
r_l = p_lb.add_run()
r_l.text = "v4 TRAINING INPUTS:  "
r_l.font.bold = True
r_l.font.size = Pt(9.8)
r_l.font.color.rgb = WHITE
r_l2 = p_lb.add_run()
r_l2.text = "NASA GLC + IMD 0.25° daily rainfall (2010–2017) + Copernicus DEM  (NO soil moisture, NO GSI, NO Open-Meteo forcing)  •  217 pytest tests collected"
r_l2.font.size = Pt(9.3)
r_l2.font.color.rgb = CYAN_ACCENT


# ==============================================================================
# SLIDE 4: FEASIBILITY, GOVERNANCE & VIABILITY
# ==============================================================================
slide4 = prs.slides[3]
if has_template:
    for s in slide4.shapes:
        if s.name == "Title 1" and s.has_text_frame:
            s.left = Inches(1.85)
            s.width = Inches(8.75)
            s.text_frame.text = "FEASIBILITY, GOVERNANCE & VIABILITY"
        elif s.name in ["Oval 11", "Oval 10"] and s.has_text_frame:
            s.text_frame.text = "Endurance"
        elif s.name == "TextBox 8":
            s.text_frame.clear()
else:
    set_bg(slide4)
    add_header(slide4, "FEASIBILITY, GOVERNANCE & VIABILITY", font_size=20)

col_width = Inches(4.05)
col_height = Inches(5.25)
y_c = Inches(1.35)

c1 = slide4.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(0.40), y_c, col_width, col_height)
c1.fill.solid()
c1.fill.fore_color.rgb = NAVY_CARD
c1.line.color.rgb = AMBER_ALERT
c1.line.width = Pt(1.5)
tf1 = c1.text_frame
style_text_frame(tf1)
p_h1 = tf1.paragraphs[0]
p_h1.alignment = PP_ALIGN.CENTER
r_h1 = p_h1.add_run()
r_h1.text = "FEASIBILITY & DEPLOYMENT\nLEAN SERVERLESS STACK"
r_h1.font.bold = True
r_h1.font.size = Pt(11.5)
r_h1.font.color.rgb = AMBER_ALERT
add_bullet_point(tf1, "Slim Runtime", "Root requirements.txt has 6 serverless dependencies (fastapi, pydantic, httpx, requests, numpy, asyncpg); dev/research deps separated cleanly.", 9.0, CYAN_ACCENT, space_after=8)
add_bullet_point(tf1, "Cloud Hosting", "Vercel hosts both the static HTML/JS PWA (public/) and FastAPI v0.5.0-m5 (api/index.py) with graceful pool disable when DATABASE_URL is unset.", 9.0, CYAN_ACCENT, space_after=8)
add_bullet_point(tf1, "External Data Ready", "90 Copernicus GLO-30 tile specs and IMD 0.25° daily grids remain external prerequisites; runtime falls back to Sikkim SRTM 30m or Open-Meteo Elevation.", 9.0, CYAN_ACCENT, space_after=8)
add_bullet_point(tf1, "Cost Profile", "Open-source stack avoids immediate proprietary hardware outlay while remaining ready for future LoRaWAN gauge telemetry.", 9.0, CYAN_ACCENT, space_after=6)

c2 = slide4.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(4.65), y_c, col_width, col_height)
c2.fill.solid()
c2.fill.fore_color.rgb = NAVY_CARD
c2.line.color.rgb = GREEN_ALERT
c2.line.width = Pt(1.5)
tf2 = c2.text_frame
style_text_frame(tf2)
p_h2 = tf2.paragraphs[0]
p_h2.alignment = PP_ALIGN.CENTER
r_h2 = p_h2.add_run()
r_h2.text = "MODEL VALIDATION REALITY\nHONEST METRICS SUMMARY"
r_h2.font.bold = True
r_h2.font.size = Pt(11.5)
r_h2.font.color.rgb = GREEN_ALERT
add_bullet_point(tf2, "v4 Default Scorer", "0.7822 core (n=105, 30 pos) vs rain_sum_3d 0.7258; 0.7881 core+supp (n=114, 38 pos) vs 0.7524. Spatial block CV: 0.7296 / 0.7370.", 9.0, GREEN_ALERT, space_after=8)
add_bullet_point(tf2, "v3 & v2 Context", "v3_season_matched scored 0.6749 / 0.6989 (below rain_sum_3d). v2 scored 0.8066 / 0.8049 but was superseded (inflated by seasonality).", 9.0, GREEN_ALERT, space_after=8)
add_bullet_point(tf2, "Fusion Holdout (n=77)", "metrics.json reports meta-learner ROC-AUC 0.518 (CI 0.314–0.708), FAR 68.2%, precision 13.5%, measured_lead_time_hours: null.", 9.0, GREEN_ALERT, space_after=8)
add_bullet_point(tf2, "Replay Disclaimer", "replay_mangan_2024.json is an illustrative clipped window (flat 0.65), NOT an empirically measured warning lead time.", 9.0, GREEN_ALERT, space_after=6)

c3 = slide4.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(8.90), y_c, col_width, col_height)
c3.fill.solid()
c3.fill.fore_color.rgb = NAVY_CARD
c3.line.color.rgb = CYAN_ACCENT
c3.line.width = Pt(1.5)
tf3 = c3.text_frame
style_text_frame(tf3)
p_h3 = tf3.paragraphs[0]
p_h3.alignment = PP_ALIGN.CENTER
r_h3 = p_h3.add_run()
r_h3.text = "GOVERNANCE & SAFETY\nSTATUTORY GUARDRAILS"
r_h3.font.bold = True
r_h3.font.size = Pt(11.5)
r_h3.font.color.rgb = CYAN_ACCENT
add_bullet_point(tf3, "RESEARCH_ONLY Lock", "OPERATIONAL_WARNING_ELIGIBLE = False in backend/app/config.py; public alert issuance requires statutory authority.", 9.0, WHITE, space_after=8)
add_bullet_point(tf3, "HTTP 403 Route Policy", "route_policy.py disables /api/v1/feedback (GET), /api/v1/alerts, /api/v1/ingestion/trigger, /api/community-reports, /api/subscribers, /api/alerts.", 9.0, WHITE, space_after=8)
add_bullet_point(tf3, "Database Security", "PostgreSQL / PostGIS via asyncpg on Supabase with Row-Level Security (RLS) enabled across all 8 application tables.", 9.0, WHITE, space_after=8)
add_bullet_point(tf3, "Zero Silent Fabrication", "Missing telemetry stays explicit null; unverified probabilities carry background-sample caveats.", 9.0, WHITE, space_after=6)


# ==============================================================================
# SLIDE 5: IMPACT, LIMITATIONS & ROADMAP
# ==============================================================================
slide5 = prs.slides[4]
if has_template:
    for s in slide5.shapes:
        if s.name == "Title 1" and s.has_text_frame:
            s.left = Inches(1.85)
            s.width = Inches(8.75)
            s.text_frame.text = "TARGET IMPACT & OPERATIONAL ROADMAP"
        elif s.name in ["Oval 11", "Oval 10"] and s.has_text_frame:
            s.text_frame.text = "Endurance"
        elif s.name == "TextBox 8":
            s.text_frame.clear()
else:
    set_bg(slide5)
    add_header(slide5, "TARGET IMPACT & OPERATIONAL ROADMAP", font_size=20)

y_imp = Inches(1.35)
imp_height = Inches(1.15)
imp_width = Inches(5.80)

impacts = [
    ("1. Corridor Situational Awareness (Target)", "Supports risk screening along strategic NER lifelines (e.g., NH-10) using live ECMWF rainfall, terrain slope, and published I-D/E-D curves.", GREEN_ALERT),
    ("2. Transparent Scientific Basis", "Exposes exact threshold equations, physics diffusivity, and small-sample model caveats instead of opaque risk scores.", CYAN_ACCENT),
    ("3. Next Step: Larger Event-Day Data", "Expand day-precise, <5 km verified landslide catalogs beyond the current 314 distinct + 11 probable duplicate training-eligible records.", AMBER_ALERT),
    ("4. Next Step: Auth, IoT & Field Dispatch", "Enable RBAC for locked routes, validate unclipped lead times empirically, integrate LoRaWAN sensors, and support authorized CAP SMS.", RED_ALERT),
]

for title, desc, col in impacts:
    card = slide5.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(0.40), y_imp, imp_width, imp_height)
    card.fill.solid()
    card.fill.fore_color.rgb = NAVY_CARD
    card.line.color.rgb = col
    card.line.width = Pt(1.5)
    tf_i = card.text_frame
    style_text_frame(tf_i)
    r_it = tf_i.paragraphs[0].add_run()
    r_it.text = title
    r_it.font.bold = True
    r_it.font.size = Pt(10.5)
    r_it.font.color.rgb = col
    p_d = tf_i.add_paragraph()
    p_d.space_before = Pt(3)
    r_id = p_d.add_run()
    r_id.text = desc
    r_id.font.size = Pt(9.0)
    r_id.font.color.rgb = LIGHT_GRAY
    y_imp += imp_height + Inches(0.12)

chart_img_path = os.path.join(ASSETS_DIR, "impact_comparison.png")
if os.path.exists(chart_img_path):
    slide5.shapes.add_picture(chart_img_path, Inches(6.45), Inches(1.35), Inches(6.45), Inches(4.15))

trans_banner = slide5.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(6.45), Inches(5.65), Inches(6.45), Inches(0.85))
trans_banner.fill.solid()
trans_banner.fill.fore_color.rgb = NAVY_DARK
trans_banner.line.color.rgb = GREEN_ALERT
trans_banner.line.width = Pt(1.5)
p_tb = trans_banner.text_frame.paragraphs[0]
p_tb.alignment = PP_ALIGN.CENTER
r_tb1 = p_tb.add_run()
r_tb1.text = "PATH TO OPERATIONS:\n"
r_tb1.font.bold = True
r_tb1.font.size = Pt(10.5)
r_tb1.font.color.rgb = GREEN_ALERT
r_tb2 = p_tb.add_run()
r_tb2.text = "RESEARCH_ONLY Baseline  ->  Validated Holdouts & RBAC  ->  Authorized LEWS"
r_tb2.font.bold = True
r_tb2.font.size = Pt(10.5)
r_tb2.font.color.rgb = WHITE


# ==============================================================================
# SLIDE 6: RESEARCH, THRESHOLDS & REFERENCES
# ==============================================================================
slide6 = prs.slides[5]
if has_template:
    for s in slide6.shapes:
        if s.name == "Title 1" and s.has_text_frame:
            s.left = Inches(1.85)
            s.width = Inches(8.75)
            s.text_frame.text = "PUBLISHED THRESHOLDS, DATASETS & REFERENCES"
        elif s.name in ["Oval 8", "Oval 9"] and s.has_text_frame:
            s.text_frame.text = "Endurance"
        elif s.name == "TextBox 8":
            s.text_frame.clear()
else:
    set_bg(slide6)
    add_header(slide6, "PUBLISHED THRESHOLDS, DATASETS & REFERENCES", font_size=20)

pipeline_steps = [
    ("1. Data & DEM", "NASA GLC, IMD, SRTM"),
    ("2. Thresholds", "5 Published Sources"),
    ("3. Iverson Physics", "D1 = D0 / cos^2(alpha)"),
    ("4. XGBoost v4", "AUC 0.782–0.788"),
    ("5. Locked API", "HTTP 403 / RESEARCH"),
]

x_p = Inches(0.40)
p_w = Inches(2.45)
for step, sub in pipeline_steps:
    pbox = slide6.shapes.add_shape(MSO_SHAPE.CHEVRON, x_p, Inches(1.30), p_w, Inches(0.65))
    pbox.fill.solid()
    pbox.fill.fore_color.rgb = NAVY_CARD
    pbox.line.color.rgb = CYAN_ACCENT
    pbox.line.width = Pt(1.2)
    p_step = pbox.text_frame.paragraphs[0]
    p_step.alignment = PP_ALIGN.CENTER
    r_s1 = p_step.add_run()
    r_s1.text = f"{step}\n"
    r_s1.font.bold = True
    r_s1.font.size = Pt(9.0)
    r_s1.font.color.rgb = WHITE
    r_s2 = p_step.add_run()
    r_s2.text = sub
    r_s2.font.size = Pt(7.5)
    r_s2.font.color.rgb = CYAN_ACCENT
    x_p += p_w + Inches(0.08)

citations = [
    ("Monga & Ganguli (2026)", "NEH E=-8.93+0.54*D\nGTK -15.53+0.80125*D\nKLP -9.87+0.550*D", CYAN_ACCENT),
    ("Dikshit & Satyam (2018)", "I = 3.52 * D^-0.41\n(mm/h, h)", TEAL_ACCENT),
    ("Harilal et al. (2019)", "Sikkim 43.26*D^-0.78\nGangtok 100.0*D^-0.92\n(mm/day, days)", GREEN_ALERT),
    ("Koley et al. (2019)", "I = 4.045 * D^-0.25\n(mm/h, h)", AMBER_ALERT),
    ("Caine (1980)", "I = 14.82 * D^-0.39\nGlobal screening\n(mm/h, h)", RED_ALERT),
    ("Iverson (2000) / TRIGRS", "D1 = D0 / cos^2(alpha)\nt* = 4*D1*t / Z^2", RGBColor(168, 85, 247)),
    ("XGBoost v4 Scorer", "0.7822 core / 0.7881\ncore+supp (n=105/114)\nGLC + IMD + DEM", RGBColor(236, 72, 153)),
]

x_c = Inches(0.40)
c_width = Inches(1.73)
for title, subtitle, col in citations:
    cite_card = slide6.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, x_c, Inches(2.10), c_width, Inches(1.18))
    cite_card.fill.solid()
    cite_card.fill.fore_color.rgb = NAVY_CARD
    cite_card.line.color.rgb = col
    cite_card.line.width = Pt(1.2)
    tf_c = cite_card.text_frame
    style_text_frame(tf_c)
    p_ct = tf_c.paragraphs[0]
    p_ct.alignment = PP_ALIGN.CENTER
    r_ct = p_ct.add_run()
    r_ct.text = f"{title}\n"
    r_ct.font.bold = True
    r_ct.font.size = Pt(8.0)
    r_ct.font.color.rgb = col
    r_cs = p_ct.add_run()
    r_cs.text = subtitle
    r_cs.font.size = Pt(6.9)
    r_cs.font.color.rgb = LIGHT_GRAY
    x_c += c_width + Inches(0.08)

ui_img_path = os.path.join(ASSETS_DIR, "ui_showcase_panels.png")
if os.path.exists(ui_img_path):
    slide6.shapes.add_picture(ui_img_path, Inches(0.40), Inches(3.42), Inches(12.60), Inches(3.20))

if len(prs.slides) > 6:
    rId = prs.slides._sldIdLst[6].rId
    prs.part.drop_rel(rId)
    del prs.slides._sldIdLst[6]

prs.save(OUTPUT_PATH)
print(f"Successfully generated 6-slide SIH Presentation: {OUTPUT_PATH}")
print(f"Final slide count: {len(prs.slides)}")
