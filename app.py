import base64
import csv
import math
import os
import sqlite3
import uuid
from datetime import datetime, timezone
import urllib.parse
from io import BytesIO

import folium
import requests
import streamlit as st
import streamlit.components.v1 as components
from streamlit_folium import st_folium

# Optional packages
try:
    from streamlit_mic_recorder import speech_to_text
    HAS_VOICE_INPUT = True
except Exception:
    speech_to_text = None
    HAS_VOICE_INPUT = False

try:
    from gtts import gTTS
    HAS_TTS = True
except Exception:
    gTTS = None
    HAS_TTS = False

try:
    from streamlit_js_eval import get_geolocation
    HAS_GPS = True
except Exception:
    get_geolocation = None
    HAS_GPS = False

st.set_page_config(page_title="Road Guard", page_icon="🚘", layout="wide", initial_sidebar_state="expanded")

# Initialize session state before any widget references it.
ss = st.session_state
ss.setdefault("my_loc", {"lat": 20.2913, "lng": 85.8294, "label": "Bhubaneswar (sample location)"})
ss.setdefault("loc_set", False)
ss.setdefault("contact", "")
ss.setdefault("ai_chat_history", [])
ss.setdefault("last_tts_audio", None)
ss.setdefault("last_tts_text", "")
ss.setdefault("last_tts_language", "en")
ss.setdefault("show_ai_audio", False)
ss.setdefault("show_admin_panel", False)
ss.setdefault("admin_unlocked", False)
ss.setdefault("roadguard_session_id", str(uuid.uuid4()))
ss.setdefault("incident", None)
ss.setdefault("handover", None)
ss.setdefault("readiness", None)
ss.setdefault("vehicle_details", None)
ss.setdefault("route_result", None)
ss.setdefault("signal_result", None)

# ---------------------------- DESIGN SYSTEM ----------------------------
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700;800&family=Manrope:wght@500;600;700;800&display=swap');
:root { --ink:#172033; --muted:#687386; --red:#e5484d; --line:#e8edf3; }
html, body, [class*="css"] { font-family:'DM Sans',sans-serif; }
.stApp { background:#f5f7fb; color:var(--ink); }
.block-container { max-width:1280px; padding:1.3rem 2.2rem 3rem; }
#MainMenu, footer {visibility:hidden;}
header[data-testid="stHeader"] {background:transparent;}
.brand {display:flex;align-items:center;gap:12px;font-weight:800;letter-spacing:.3px;font-size:1.12rem;color:#172033;}
.brand-mark {width:42px;height:42px;border-radius:13px;background:#e5484d;color:white;display:grid;place-items:center;font-size:22px;box-shadow:0 8px 20px #e5484d33;}
.navline {display:flex;justify-content:space-between;align-items:center;padding:5px 0 22px;border-bottom:1px solid #e6eaf0;margin-bottom:25px;}
.nav-right {font-size:13px;color:#687386;}
.hero {background:linear-gradient(115deg,#111b2e 0%,#1b2c49 58%,#263f62 100%);border-radius:25px;padding:48px 50px;color:#fff;position:relative;overflow:hidden;margin-bottom:24px;min-height:250px;display:flex;flex-direction:column;justify-content:center;}
/* No oversized decorative plus: keep the headline completely unobstructed. */
.hero:after {content:none !important;display:none !important;}
.hero-kicker {font-size:12px;letter-spacing:2px;text-transform:uppercase;color:#ffb9b9;font-weight:800;margin-bottom:15px;position:relative;z-index:1;}
.hero h1 {font-family:Manrope,sans-serif;font-size:clamp(34px,4vw,50px);line-height:1.12;margin:0 0 16px;color:#fff;font-weight:800;max-width:760px;position:relative;z-index:1;}
.hero p {font-size:16px;line-height:1.7;color:#e0e7f2;max-width:760px;margin:0;position:relative;z-index:1;}
.hero-side {display:none !important;}
.section-head {display:flex;justify-content:space-between;align-items:end;margin:28px 0 14px;}
.section-head h2 {font-family:Manrope,sans-serif;font-size:23px;margin:0;color:#172033;}
.section-head p {margin:4px 0 0;color:#687386;font-size:13px;}
.panel {background:white;border:1px solid var(--line);border-radius:19px;padding:22px;box-shadow:0 8px 24px #18253a08;}
.panel-title {font-weight:800;font-size:17px;color:#172033;margin-bottom:5px;}
.panel-sub {color:#758095;font-size:13px;margin-bottom:15px;}
.info-strip {background:#fff7f1;border:1px solid #ffe0cf;color:#85452a;padding:13px 16px;border-radius:13px;font-size:13px;margin:15px 0 22px;}
.emergency {background:linear-gradient(110deg,#fff,#fff7f7);border:1px solid #f6d9dc;border-radius:18px;padding:18px 20px;}
.emergency h3 {margin:0;color:#a92e38;font-size:18px;}
.emergency p {margin:5px 0 0;color:#7b6870;font-size:13px;}
.metricbox {background:white;border:1px solid var(--line);border-radius:16px;padding:17px 18px;}
.metric-label {font-size:12px;color:#7a8495;text-transform:uppercase;letter-spacing:1px;font-weight:700;}
.metric-value {font-size:20px;color:#172033;font-weight:800;margin-top:5px;}
.small-note {color:#8490a0;font-size:12px;line-height:1.5;}
div.stButton > button, div.stLinkButton > a {border-radius:11px!important;font-weight:700!important;min-height:44px;}
div.stButton > button[kind="primary"] {background:#e5484d;border-color:#e5484d;}
div[data-testid="stTextInput"] input, div[data-testid="stSelectbox"] div[role="combobox"] {border-radius:10px;}
hr {border-color:#e9edf3;}
@media(max-width:850px){.hero{padding:32px 25px;min-height:220px}.hero h1{font-size:clamp(30px,7vw,42px)}.block-container{padding:1rem 1rem 2rem}}
</style>
""", unsafe_allow_html=True)

# ---------------------------- ADMIN SIDEBAR VISIBILITY ----------------------------
st.markdown("""
<style>
section[data-testid="stSidebar"] { min-width: 340px !important; }
section[data-testid="stSidebar"] > div { width: 340px !important; }
</style>
""", unsafe_allow_html=True)

# ---------------------------- TOP BAR: ADMIN + THEME ----------------------------
if "site_theme" not in st.session_state:
    st.session_state.site_theme = "Light"

admin_col, top_spacer, theme_col = st.columns([1.15, 7.3, 1.55], gap="small")
with admin_col:
    if st.button("👤 Admin", key="open_admin_profile", help="Open the private admin dashboard", use_container_width=True):
        # Always open the dashboard; closing is handled from inside the sidebar.
        ss.show_admin_panel = True
        st.rerun()

with theme_col:
    icon = "🌙 Dark mode" if st.session_state.site_theme == "Light" else "☀️ Light mode"
    if st.button(icon, key="theme_toggle", help="Switch between light and dark mode", use_container_width=True):
        st.session_state.site_theme = "Dark" if st.session_state.site_theme == "Light" else "Light"
        st.rerun()

if st.session_state.site_theme == "Dark":
    st.markdown("""
    <style>
    .stApp {background:#101827!important;color:#e7edf6!important;}
    .block-container {color:#e7edf6!important;}
    .brand,.section-head h2,.panel-title,.metric-value {color:#f2f5fa!important;}
    .navline {border-color:#29364a!important;}
    .nav-right,.section-head p,.panel-sub,.small-note {color:#aab6c8!important;}
    .panel,.metricbox,[data-testid="stVerticalBlockBorderWrapper"] {background:#182438!important;border-color:#2a3a52!important;}
    .emergency {background:#2b2028!important;border-color:#65343d!important;}
    .emergency h3 {color:#ffb8bd!important;}
    .emergency p {color:#e1c4c8!important;}
    div[data-testid="stTextInput"] input,div[data-testid="stTextArea"] textarea,
    div[data-testid="stSelectbox"] div[role="combobox"] {background:#1b2a40!important;color:#f2f5fa!important;border-color:#3b4b62!important;}
    .stMarkdown,.stCaption,label {color:#e1e8f2;}
    .info-strip {background:#30291f!important;border-color:#5a4930!important;color:#f0d8b4!important;}
    hr {border-color:#2a3a52!important;}
    </style>
    """, unsafe_allow_html=True)


# ---------------------------- CHAT INPUT THEME FIX ----------------------------
if st.session_state.site_theme == "Light":
    st.markdown("""
    <style>
    /* Keep the chat composer clean and readable in Light mode */
    div[data-testid="stChatInput"] {
        background: #ffffff !important;
        border: 1px solid #dce3ed !important;
        border-radius: 14px !important;
        box-shadow: 0 4px 16px rgba(23,32,51,.06) !important;
        padding: 4px 8px !important;
    }
    div[data-testid="stChatInput"] > div,
    div[data-testid="stChatInput"] form {
        background: #ffffff !important;
        border: 0 !important;
        box-shadow: none !important;
    }
    div[data-testid="stChatInput"] textarea,
    div[data-testid="stChatInput"] textarea:focus {
        background: #ffffff !important;
        color: #172033 !important;
        -webkit-text-fill-color: #172033 !important;
        caret-color: #e5484d !important;
        border: 0 !important;
        box-shadow: none !important;
        opacity: 1 !important;
    }
    div[data-testid="stChatInput"] textarea::placeholder {
        color: #7b8798 !important;
        -webkit-text-fill-color: #7b8798 !important;
        opacity: 1 !important;
    }
    div[data-testid="stChatInput"] button {
        background: #e5484d !important;
        color: #ffffff !important;
        border: 0 !important;
        border-radius: 10px !important;
    }
    div[data-testid="stChatInput"] button svg {
        fill: #ffffff !important;
        color: #ffffff !important;
    }
    </style>
    """, unsafe_allow_html=True)
else:
    st.markdown("""
    <style>
    /* Dark mode chat composer */
    div[data-testid="stChatInput"] {
        background: #1b2a40 !important;
        border: 1px solid #3b4b62 !important;
        border-radius: 14px !important;
        box-shadow: none !important;
        padding: 4px 8px !important;
    }
    div[data-testid="stChatInput"] > div,
    div[data-testid="stChatInput"] form {
        background: #1b2a40 !important;
        border: 0 !important;
        box-shadow: none !important;
    }
    div[data-testid="stChatInput"] textarea {
        background: transparent !important;
        color: #f2f5fa !important;
        -webkit-text-fill-color: #f2f5fa !important;
        caret-color: #ffb2b6 !important;
        border: 0 !important;
        box-shadow: none !important;
    }
    div[data-testid="stChatInput"] textarea::placeholder {
        color: #aab6c8 !important;
        -webkit-text-fill-color: #aab6c8 !important;
        opacity: 1 !important;
    }
    div[data-testid="stChatInput"] button {
        background: #e5484d !important;
        color: #ffffff !important;
        border: 0 !important;
        border-radius: 10px !important;
    }
    </style>
    """, unsafe_allow_html=True)


# ---------------------------- LIGHT THEME READABILITY FIX ----------------------------
if st.session_state.site_theme == "Light":
    st.markdown("""
    <style>
    /* Restore readable dark text across Streamlit's generated components. */
    .stApp, .stApp [data-testid="stMarkdownContainer"],
    .stApp [data-testid="stMarkdownContainer"] p,
    .stApp [data-testid="stMarkdownContainer"] li,
    .stApp [data-testid="stMarkdownContainer"] span,
    .stApp [data-testid="stMarkdownContainer"] strong,
    .stApp [data-testid="stChatMessage"] p,
    .stApp [data-testid="stChatMessage"] li,
    .stApp [data-testid="stChatMessage"] span,
    .stApp label,
    .stApp .stCaption,
    .stApp [data-testid="stCaptionContainer"] {
        color: #172033 !important;
        opacity: 1 !important;
    }

    /* Keep the hero's intentional white typography. */
    .stApp .hero, .stApp .hero h1, .stApp .hero p,
    .stApp .hero .hero-kicker, .stApp .hero .hero-side {
        color: #ffffff !important;
    }
    .stApp .hero .hero-kicker { color: #ffb9b9 !important; }
    .stApp .hero p { color: #d4dceb !important; }

    /* Inputs, dropdowns and chat composer. */
    .stApp input, .stApp textarea,
    .stApp [data-baseweb="select"] > div,
    .stApp [data-testid="stChatInput"] textarea {
        background: #ffffff !important;
        color: #172033 !important;
        -webkit-text-fill-color: #172033 !important;
        border-color: #d7dfeb !important;
        opacity: 1 !important;
    }
    .stApp input::placeholder, .stApp textarea::placeholder,
    .stApp [data-testid="stChatInput"] textarea::placeholder {
        color: #687386 !important;
        -webkit-text-fill-color: #687386 !important;
        opacity: 1 !important;
    }
    .stApp [data-testid="stChatInput"] {
        background: #ffffff !important;
        border: 1px solid #d7dfeb !important;
        border-radius: 14px !important;
    }
    .stApp [data-testid="stChatInput"] button {
        color: #ffffff !important;
        background: #e5484d !important;
        border: 1px solid #e5484d !important;
    }
    .stApp div.stButton > button:not([kind="primary"]) {
        background: #ffffff !important;
        color: #172033 !important;
        border: 1px solid #d7dfeb !important;
    }
    .stApp div.stButton > button[kind="primary"],
    .stApp div.stLinkButton > a {
        background: #e5484d !important;
        color: #ffffff !important;
        border-color: #e5484d !important;
    }

    /* Chat message surface and text. */
    .stApp [data-testid="stChatMessage"] {
        background: #ffffff !important;
        border: 1px solid #e5eaf1 !important;
        border-radius: 14px !important;
    }
    .stApp [data-testid="stChatMessage"] [data-testid="stMarkdownContainer"] * {
        color: #172033 !important;
        opacity: 1 !important;
    }
    .stApp [data-testid="stAlert"] * {
        color: #172033 !important;
        opacity: 1 !important;
    }
    </style>
    """, unsafe_allow_html=True)

# ---------------------------- FINAL HERO + THEME BUTTON CONTRAST FIX ----------------------------
st.markdown("""
<style>
/* Hero text must stay bright on its navy background in both themes. */
.stApp #roadguard-hero,
.stApp #roadguard-hero h1,
.stApp #roadguard-hero p,
.stApp #roadguard-hero .hero-side {
    color: #ffffff !important;
    -webkit-text-fill-color: #ffffff !important;
    opacity: 1 !important;
}
.stApp #roadguard-hero .hero-kicker {
    color: #ffb9b9 !important;
    -webkit-text-fill-color: #ffb9b9 !important;
}
.stApp #roadguard-hero p {
    color: #e3eaf5 !important;
    -webkit-text-fill-color: #e3eaf5 !important;
}
.stApp #roadguard-hero h1 {
    color: #ffffff !important;
    -webkit-text-fill-color: #ffffff !important;
    text-shadow: 0 1px 2px rgba(0,0,0,.12) !important;
}

/* Remove the old oversized plus/emoji decoration from the hero banner. */
.stApp #roadguard-hero::before,
.stApp #roadguard-hero::after {
    content: none !important;
    display: none !important;
}
.stApp #roadguard-hero {
    isolation: isolate !important;
    min-height: 250px !important;
    padding: 48px 50px !important;
}
.stApp #roadguard-hero h1 {
    max-width: 760px !important;
    margin-bottom: 16px !important;
    overflow-wrap: break-word !important;
}
.stApp #roadguard-hero p {
    max-width: 760px !important;
}
/* Make the Light/Dark toggle clearly visible instead of a dark blank square. */
.stApp .st-key-theme_toggle button,
.stApp div[data-testid="stButton"] button[title*="Switch between light and dark mode"] {
    min-width: 118px !important;
    min-height: 44px !important;
    padding: 0 13px !important;
    border-radius: 12px !important;
    background: #172033 !important;
    color: #ffffff !important;
    -webkit-text-fill-color: #ffffff !important;
    border: 1px solid #172033 !important;
    font-weight: 700 !important;
    box-shadow: 0 4px 12px rgba(23,32,51,.16) !important;
}
.stApp .st-key-theme_toggle button p,
.stApp .st-key-theme_toggle button span,
.stApp div[data-testid="stButton"] button[title*="Switch between light and dark mode"] p,
.stApp div[data-testid="stButton"] button[title*="Switch between light and dark mode"] span {
    color: #ffffff !important;
    -webkit-text-fill-color: #ffffff !important;
}
.stApp .st-key-theme_toggle button:hover,
.stApp div[data-testid="stButton"] button[title*="Switch between light and dark mode"]:hover {
    background: #e5484d !important;
    border-color: #e5484d !important;
}
</style>
""", unsafe_allow_html=True)


# ---------------------------- FORM BUTTON CONTRAST FIX ----------------------------
if st.session_state.site_theme == "Dark":
    st.markdown("""
    <style>
    .stApp div[data-testid="stFormSubmitButton"] button {
        background: #f4f6fa !important;
        color: #111827 !important;
        -webkit-text-fill-color: #111827 !important;
        border: 1px solid #f4f6fa !important;
        border-radius: 11px !important;
        font-weight: 700 !important;
        min-height: 44px !important;
        opacity: 1 !important;
    }
    .stApp div[data-testid="stFormSubmitButton"] button p,
    .stApp div[data-testid="stFormSubmitButton"] button span {
        color: #111827 !important;
        -webkit-text-fill-color: #111827 !important;
        opacity: 1 !important;
    }
    .stApp div[data-testid="stFormSubmitButton"] button:hover {
        background: #dce3ed !important;
        border-color: #dce3ed !important;
    }
    </style>
    """, unsafe_allow_html=True)
else:
    st.markdown("""
    <style>
    .stApp div[data-testid="stFormSubmitButton"] button {
        background: #172033 !important;
        color: #ffffff !important;
        -webkit-text-fill-color: #ffffff !important;
        border: 1px solid #172033 !important;
        border-radius: 11px !important;
        font-weight: 700 !important;
        min-height: 44px !important;
        opacity: 1 !important;
    }
    .stApp div[data-testid="stFormSubmitButton"] button p,
    .stApp div[data-testid="stFormSubmitButton"] button span {
        color: #ffffff !important;
        -webkit-text-fill-color: #ffffff !important;
        opacity: 1 !important;
    }
    .stApp div[data-testid="stFormSubmitButton"] button:hover {
        background: #303d55 !important;
        border-color: #303d55 !important;
    }
    </style>
    """, unsafe_allow_html=True)


# ---------------------------- ADMIN BUTTON CONTRAST FIX ----------------------------
st.markdown("""
<style>
/* Keep the Admin button readable in both Light and Dark themes. */
.stApp .st-key-open_admin_profile button,
.stApp div[data-testid="stButton"] button[title="Open the private admin dashboard"] {
    background: #ffffff !important;
    color: #172033 !important;
    -webkit-text-fill-color: #172033 !important;
    border: 1px solid #cbd5e1 !important;
    border-radius: 12px !important;
    min-height: 48px !important;
    padding: 0 16px !important;
    font-weight: 800 !important;
    box-shadow: 0 4px 14px rgba(23,32,51,.10) !important;
}
.stApp .st-key-open_admin_profile button p,
.stApp .st-key-open_admin_profile button span,
.stApp div[data-testid="stButton"] button[title="Open the private admin dashboard"] p,
.stApp div[data-testid="stButton"] button[title="Open the private admin dashboard"] span {
    color: #172033 !important;
    -webkit-text-fill-color: #172033 !important;
}
.stApp .st-key-open_admin_profile button:hover,
.stApp div[data-testid="stButton"] button[title="Open the private admin dashboard"]:hover {
    background: #eef3fa !important;
    border-color: #94a3b8 !important;
}
</style>
""", unsafe_allow_html=True)

# ---------------------------- MONOCHROME BRAND + CLEAN ALERTS ----------------------------
if st.session_state.site_theme == "Dark":
    alert_bg, alert_text, alert_border = "#182438", "#e7edf6", "#34445b"
    brand_text = "#ffffff"
else:
    alert_bg, alert_text, alert_border = "#ffffff", "#172033", "#dce3ed"
    brand_text = "#172033"
st.markdown(f"""
<style>
/* Keep the brand as clean text, not a coloured card or banner. */
.roadguard-wordmark {{color:{brand_text} !important; -webkit-text-fill-color:{brand_text} !important;}}
/* Replace yellow Streamlit warning/info cards with neutral monochrome surfaces. */
.stApp [data-testid="stAlert"] {{
    background:{alert_bg} !important; color:{alert_text} !important;
    border:1px solid {alert_border} !important; border-radius:13px !important;
    box-shadow:none !important;
}}
.stApp [data-testid="stAlert"] * {{color:{alert_text} !important; -webkit-text-fill-color:{alert_text} !important;}}
.stApp .info-strip {{
    background:{alert_bg} !important; color:{alert_text} !important;
    border:1px solid {alert_border} !important;
}}
.stApp .info-strip * {{color:{alert_text} !important;}}
/* Place the theme switch at the far right of the top bar. */
.stApp .st-key-theme_toggle {{margin-left:auto !important;}}
</style>
""", unsafe_allow_html=True)

# ---------------------------- DATA & HELPERS ----------------------------
COUNTRIES = {
    "India": "in", "United States": "us", "United Kingdom": "gb",
    "Australia": "au", "Canada": "ca", "United Arab Emirates": "ae",
    "Singapore": "sg", "Malaysia": "my", "Sri Lanka": "lk", "Nepal": "np"
}
CITIES = {
    "in": ["Bhubaneswar","Cuttack","Puri","Rourkela","Chennai","Coimbatore","Madurai","Tiruchirappalli","Salem","Bengaluru","Hyderabad","Mumbai","Pune","Delhi","Kolkata","Kochi"],
    "us": ["New York","Los Angeles","Chicago","Houston","San Francisco"],
    "gb": ["London","Manchester","Birmingham","Edinburgh"],
    "au": ["Sydney","Melbourne","Brisbane","Perth"],
    "ca": ["Toronto","Vancouver","Montreal"],
    "ae": ["Dubai","Abu Dhabi","Sharjah"],
    "sg": ["Singapore"], "my": ["Kuala Lumpur","George Town","Johor Bahru"],
    "lk": ["Colombo","Kandy","Galle","Jaffna"], "np": ["Kathmandu","Pokhara"]
}
ss = st.session_state
ss.setdefault("my_loc", {"lat":20.2913,"lng":85.8294,"label":"Bhubaneswar (sample location)"})
ss.setdefault("loc_set", False)
ss.setdefault("contact", "")
ss.setdefault("ai_chat_history", [])
ss.setdefault("last_tts_audio", None)
ss.setdefault("last_tts_language", "en")
ss.setdefault("show_ai_audio", False)
ss.setdefault("show_admin_panel", False)
ss.setdefault("admin_unlocked", False)
ss.setdefault("roadguard_session_id", str(uuid.uuid4()))
ss.setdefault("incident", None)
ss.setdefault("handover", None)
ss.setdefault("readiness", None)
ss.setdefault("vehicle_details", None)
ss.setdefault("route_result", None)
ss.setdefault("signal_result", None)

# Privacy-conscious analytics: no names, phone numbers, IP addresses, exact addresses,
# GPS coordinates, or full AI prompts are stored. Only aggregate event categories are saved.
ANALYTICS_DB = os.getenv("ROADGUARD_ANALYTICS_DB", "roadguard_analytics.db")

def analytics_connection():
    conn = sqlite3.connect(ANALYTICS_DB, timeout=10)
    conn.execute("CREATE TABLE IF NOT EXISTS visits (session_id TEXT PRIMARY KEY, opened_at TEXT NOT NULL)")
    conn.execute("""CREATE TABLE IF NOT EXISTS events (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        session_id TEXT NOT NULL,
        event_type TEXT NOT NULL,
        category TEXT NOT NULL,
        detail TEXT NOT NULL,
        created_at TEXT NOT NULL
    )""")
    conn.commit()
    return conn

def log_event(event_type, category="general", detail=""):
    try:
        with analytics_connection() as conn:
            conn.execute(
                "INSERT INTO events (session_id,event_type,category,detail,created_at) VALUES (?,?,?,?,?)",
                (ss.roadguard_session_id, event_type, category, str(detail)[:80], datetime.now(timezone.utc).isoformat())
            )
    except Exception:
        # Analytics must never interrupt emergency-support features.
        pass

def register_visit():
    try:
        with analytics_connection() as conn:
            conn.execute(
                "INSERT OR IGNORE INTO visits (session_id, opened_at) VALUES (?,?)",
                (ss.roadguard_session_id, datetime.now(timezone.utc).isoformat())
            )
    except Exception:
        pass

register_visit()

def distance(a, b, c, d):
    rad = math.pi / 180
    x = (c-a)*rad
    y = (d-b)*rad
    h = math.sin(x/2)**2 + math.cos(a*rad)*math.cos(c*rad)*math.sin(y/2)**2
    return 6371 * 2 * math.asin(math.sqrt(h))

@st.cache_data
def load_services():
    rows = []
    try:
        with open("data/services.csv", encoding="utf-8-sig", newline="") as f:
            for row in csv.DictReader(f):
                try:
                    lat = float(row.get("Latitude", ""))
                    lng = float(row.get("Longitude", ""))
                except (TypeError, ValueError):
                    continue
                category = (row.get("Category") or "").lower()
                cat = next((x for x in ["hospital", "ambulance", "police", "fire"] if x in category), None)
                if cat:
                    phone = "".join(ch for ch in (row.get("Phone") or "") if ch.isdigit() or ch == "+")
                    rows.append({
                        "category": cat,
                        "name": (row.get("Name") or "Emergency service").strip(),
                        "phone": phone, "lat": lat, "lng": lng,
                        "city": (row.get("City") or "").strip()
                    })
    except FileNotFoundError:
        return []
    return rows

def nearby(category, count=5):
    lat, lng = ss.my_loc["lat"], ss.my_loc["lng"]
    found = []
    for row in load_services():
        if row["category"] == category:
            item = row.copy()
            item["km"] = distance(lat, lng, row["lat"], row["lng"])
            found.append(item)
    return sorted(found, key=lambda x: x["km"])[:count]

def geocode(place, code):
    try:
        res = requests.get(
            "https://nominatim.openstreetmap.org/search",
            params={"q": place, "format": "json", "limit": 1, "countrycodes": code},
            headers={"User-Agent": "RoadGuard-Student-Project"}, timeout=8
        ).json()
        if res:
            return float(res[0]["lat"]), float(res[0]["lon"]), res[0]["display_name"]
    except requests.RequestException:
        pass
    except (ValueError, TypeError, KeyError, IndexError):
        pass
    return None

# ---------------------------- ROAD GUARD LOGO (REPLACES HERO BANNER) ----------------------------
# This is the user's first uploaded Road Guard logo image, embedded directly in this file.
ROAD_GUARD_LOGO_B64 = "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"
st.markdown("""
<style>
.roadguard-wordmark {
    display: flex; align-items: center; justify-content: center; gap: 12px;
    width: 100%; text-align: center;
    margin: 10px auto 28px; padding: 0;
    font-family: Manrope, sans-serif; font-size: clamp(30px, 4vw, 44px);
    font-weight: 800; letter-spacing: -1.2px; line-height: 1.1;
    color: #172033; background: transparent; border: 0; box-shadow: none;
}
.roadguard-wordmark .wordmark-icon {font-size: 34px; line-height: 1;}
[data-theme="dark"] .roadguard-wordmark {color: #ffffff;}
@media (max-width: 600px) {.roadguard-wordmark {font-size: 32px;}}
</style>
<div class="roadguard-wordmark"><span class="wordmark-icon">🚘</span><span>ROAD GUARD</span></div>
""", unsafe_allow_html=True)

# ---------------------------- LOCATION ----------------------------
st.markdown('<div class="section-head"><div><h2>Find help around you</h2><p>Choose your location to see nearby emergency facilities.</p></div></div>', unsafe_allow_html=True)
loc_col, search_col = st.columns([1, 1.4], gap="large")
with loc_col:
    st.markdown('<div class="panel"><div class="panel-title">Your location</div><div class="panel-sub">Use device location or enter a place.</div>', unsafe_allow_html=True)
    if st.button("⌖  Use my current location", use_container_width=True):
        if HAS_GPS:
            st.session_state["request_gps"] = True
        else:
            st.warning("GPS support is not installed. Use manual search.")
    if ss.get("request_gps") and HAS_GPS:
        try:
            loc = get_geolocation(component_key="roadguard_location")
            if loc and isinstance(loc, dict) and "coords" in loc:
                ss.my_loc = {"lat": loc["coords"]["latitude"], "lng": loc["coords"]["longitude"], "label": "Current device location"}
                ss.loc_set = True
                ss.request_gps = False
                st.rerun()
            elif loc and "error" in loc:
                st.info("Location permission was not granted. You can search manually.")
        except Exception:
            st.info("Allow location access in your browser, or use manual search.")
    st.markdown(f'<div class="small-note">Selected: {ss.my_loc["label"]}</div></div>', unsafe_allow_html=True)

with search_col:
    st.markdown('<div class="panel"><div class="panel-title">Search an area</div><div class="panel-sub">Enter a city or a more specific address.</div>', unsafe_allow_html=True)
    country = st.selectbox("Country", list(COUNTRIES.keys()), index=0)
    code = COUNTRIES[country]
    city = st.selectbox("City", ["Choose a city"] + CITIES.get(code, []))
    area = st.text_input("Area / street (optional)", placeholder="e.g. Peelamedu, Coimbatore")
    if st.button("Search this location", type="primary", use_container_width=True):
        query = ", ".join(x for x in [area.strip(), city if city != "Choose a city" else "", country] if x)
        if query:
            result = geocode(query, code)
            if result:
                ss.my_loc = {"lat": result[0], "lng": result[1], "label": result[2].split(",")[0]}
                ss.loc_set = True
                safe_place = city if city != "Choose a city" else country
                log_event("location_search", "location", f"{safe_place}, {country}")
                st.rerun()
            else:
                st.error("Location not found. Try a nearby city or a simpler spelling.")
    st.markdown("</div>", unsafe_allow_html=True)

# ---------------------------- SERVICE DISCOVERY ----------------------------
rows = load_services()
st.markdown('<div class="section-head"><div><h2>Nearby emergency services</h2><p>Facilities are ordered by distance from the selected location.</p></div></div>', unsafe_allow_html=True)
if not rows:
    st.warning("The service list could not be loaded. Keep your services.csv file inside the data folder.")
else:
    cats = [("hospital", "Hospitals", "🏥"), ("ambulance", "Ambulance", "🚑"), ("police", "Police", "🚓"), ("fire", "Fire & rescue", "🚒")]
    category_labels = {f"{icon}  {label}": (cat, label) for cat, label, icon in cats}
    chosen_label = st.selectbox("Choose service category", list(category_labels.keys()), key="service_category_choice")
    cat, label = category_labels[chosen_label]
    if ss.get("last_logged_service_category") != cat:
        log_event("service_category_view", cat, label)
        ss.last_logged_service_category = cat
    items = nearby(cat, 6)
    if not items:
        st.info(f"No {label.lower()} entries were found in the current dataset.")
    else:
        for item in items:
            a, b, c = st.columns([3, 1, 1.25], vertical_alignment="center")
            with a:
                st.markdown(f"**{item['name']}**")
                st.caption(item["city"] or label)
            with b:
                st.markdown(f"**{item['km']:.1f} km**")
                st.caption("Approx. straight-line")
            with c:
                if item["phone"]:
                    st.link_button("Call", "tel:" + item["phone"], use_container_width=True)
                else:
                    st.caption("Phone unavailable")
            st.divider()

# ---------------------------- MAP ----------------------------
st.markdown('<div class="section-head"><div><h2>Location map</h2><p>Explore the selected area and nearby hospitals.</p></div></div>', unsafe_allow_html=True)
lat, lng = ss.my_loc["lat"], ss.my_loc["lng"]
hospitals = nearby("hospital", 20)
m = folium.Map(location=[lat, lng], zoom_start=12, tiles="OpenStreetMap", control_scale=True)
folium.Marker([lat, lng], tooltip="Selected location", icon=folium.Icon(color="blue", icon="user")).add_to(m)
for h in hospitals:
    folium.Marker(
        [h["lat"], h["lng"]], tooltip=h["name"],
        popup=f'{h["name"]} • {h["km"]:.1f} km',
        icon=folium.Icon(color="green", icon="plus-sign")
    ).add_to(m)
st_folium(m, height=430, use_container_width=True, key="roadguard_map", returned_objects=[])

# ---------------------------- MESSAGE PREPARATION ----------------------------
st.markdown('<div class="section-head"><div><h2>Emergency message</h2><p>Prepare your location details to share with a trusted contact.</p></div></div>', unsafe_allow_html=True)
with st.container(border=True):
    st.text_input("Trusted contact number (include country code)", key="contact", placeholder="+91XXXXXXXXXX")
    map_url = f"https://www.google.com/maps?q={lat},{lng}"
    closest = hospitals[0]["name"] if hospitals else "Not available in dataset"
    message = f"Emergency assistance needed. My location: {map_url}. Nearest listed hospital: {closest}. Please contact me and call emergency services if required."
    st.text_area("Message preview", value=message, height=100)
    if ss.contact.strip():
        encoded = urllib.parse.quote(message)
        number = "".join(ch for ch in ss.contact if ch.isdigit())
        c1, c2 = st.columns(2)
        with c1:
            st.link_button("Open SMS", f"sms:{number}?body={encoded}", use_container_width=True)
        with c2:
            st.link_button("Open WhatsApp", f"https://wa.me/{number}?text={encoded}", use_container_width=True)
    else:
        st.caption("Enter a contact number to enable the message shortcuts.")


# ---------------------------- CRASH RESPONSE WORKSPACE ----------------------------
# Uses the same selected location and verified-by-project CSV service list as the main app.
lat, lng = ss.my_loc["lat"], ss.my_loc["lng"]
location_label = ss.my_loc["label"]
nearby_hospitals = []
for hospital in nearby("hospital", 20):
    hospital["distance"] = hospital["km"]
    nearby_hospitals.append(hospital)

st.markdown('<div class="section-head"><div><h2>Crash response workspace</h2><p>Simulation and information-capture tools for the student prototype.</p></div></div>', unsafe_allow_html=True)
(
    detection_tab, alert_tab, routing_tab,
    responder_tab, trauma_tab, vehicle_tab
) = st.tabs([
    "Crash detection", "Emergency alert", "Ambulance route",
    "First responder", "Trauma readiness", "Vehicle safety"
])

with detection_tab:
    st.subheader("Simulated crash signal")
    st.caption("Synthetic data only; phone or vehicle sensors are not connected.")
    scenario = st.selectbox(
        "Choose signal scenario",
        ["Crash-like impact", "Road bump", "Phone drop", "Normal travel"],
        key="signal_scenario"
    )
    if st.button("Generate signal", key="generate_signal"):
        signal = [1.0 + 0.08 * math.sin(i * 0.7) for i in range(60)]
        impact_index = 30
        if scenario == "Crash-like impact":
            signal[impact_index:impact_index + 3] = [5.4, 2.8, 1.9]
            for i in range(impact_index + 3, 60):
                signal[i] = 1.0 + 0.04 * math.sin(i * 0.8)
        elif scenario == "Road bump":
            signal[impact_index:impact_index + 2] = [3.9, 2.2]
            for i in range(impact_index + 3, 60):
                signal[i] = 1.0 + 0.35 * math.sin(i * 1.9)
        elif scenario == "Phone drop":
            signal[impact_index - 5:impact_index] = [0.2] * 5
            signal[impact_index:impact_index + 2] = [5.0, 2.0]

        peak_index = max(range(len(signal)), key=lambda i: signal[i])
        peak_g = signal[peak_index]
        before = signal[max(0, peak_index - 5):peak_index]
        after = signal[peak_index + 3:peak_index + 13]
        avg_after = sum(after) / len(after) if after else 0
        variance_after = (
            sum((value - avg_after) ** 2 for value in after) / len(after)
            if after else 999
        )
        std_after = math.sqrt(variance_after)
        freefall_before = bool(before) and min(before) < 0.5
        stillness_after = (
            len(after) == 10 and std_after <= 0.22
            and abs(avg_after - 1.0) <= 0.3
        )
        possible_crash = peak_g >= 3.5 and not freefall_before and stillness_after

        if freefall_before:
            explanation = "Free-fall signal before impact; this may be a phone drop."
        elif peak_g < 3.5:
            explanation = "The demo impact signal did not cross the threshold."
        elif not stillness_after:
            explanation = "Movement continued after impact; this may be a bump."
        else:
            explanation = "Possible crash pattern. Human review is required."

        ss.signal_result = {
            "signal": signal, "scenario": scenario,
            "peak_g": round(peak_g, 2),
            "possible_crash": possible_crash,
            "explanation": explanation
        }

    result = ss.get("signal_result")
    if result:
        st.line_chart({"Simulated acceleration (g)": result["signal"]})
        st.metric("Peak signal", f'{result["peak_g"]} g')
        st.info(result["explanation"])
        if result["possible_crash"]:
            incident_location = st.text_input(
                "Incident location", value=location_label, key="incident_location"
            )
            if st.button("Create demo incident", key="create_incident"):
                ss.incident = {
                    "id": "RG-" + uuid.uuid4().hex[:6].upper(),
                    "location": incident_location.strip() or location_label,
                    "time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                    "scenario": result["scenario"],
                    "peak_g": result["peak_g"],
                    "status": "Needs human review"
                }
                st.success("Demo incident created.")
        else:
            st.caption("No demo incident created from this signal.")
    st.caption("Thresholds are illustrative, not validated for real crash detection.")

with alert_tab:
    st.subheader("Emergency alert preview")
    incident = ss.incident
    if not incident:
        st.info("Create a demo incident from the Crash detection tab first.")
    else:
        st.write(f'**{incident["id"]}** · {incident["location"]} · {incident["status"]}')
        injury = st.selectbox(
            "Injury report",
            ["Unknown — confirmation needed", "Injury reported", "No injury reported"],
            key="alert_injury"
        )
        occupants = st.selectbox(
            "Occupants indicated", ["Unknown", "1", "2", "3", "4 or more"],
            key="alert_occupants"
        )
        vehicle_signal = st.selectbox(
            "Vehicle safety signal",
            ["Unknown", "Airbag signal reported", "Seatbelt signal available",
             "Multiple occupants indicated"],
            key="alert_vehicle_signal"
        )
        alert_message = (
            f"ROAD GUARD DEMO ALERT\nIncident: {incident['id']}\n"
            f"Location: {incident['location']}\nTime: {incident['time']}\n"
            f"Signal: {incident['peak_g']} g (simulated)\n"
            f"Injury report: {injury}\nOccupants indicated: {occupants}\n"
            f"Vehicle signal: {vehicle_signal}\n"
            "Verify details and follow official emergency procedures.\n"
            "DEMO ONLY — NOT SENT"
        )
        st.code(alert_message, language=None)
        st.caption("This preview does not send an alert or dispatch a responder.")

with routing_tab:
    st.subheader("Road route estimate")
    st.caption("Uses a public demo routing service. Live traffic and ambulance locations are not connected.")
    if not nearby_hospitals:
        st.info("No hospital coordinates are available. Add hospital records to data/services.csv.")
    else:
        destination_name = st.selectbox(
            "Destination hospital",
            [h["name"] for h in nearby_hospitals],
            key="route_destination"
        )
        destination = next(h for h in nearby_hospitals if h["name"] == destination_name)
        st.caption(f'Approx. straight-line distance: {destination["distance"]:.1f} km')
        if st.button("Estimate road route", key="estimate_road_route"):
            route_url = (
                "https://router.project-osrm.org/route/v1/driving/"
                f'{lng},{lat};{destination["lng"]},{destination["lat"]}'
            )
            try:
                response = requests.get(
                    route_url,
                    params={"overview": "full", "geometries": "geojson"},
                    timeout=12
                )
                response.raise_for_status()
                routes = response.json().get("routes", [])
                if routes:
                    ss.route_result = {
                        "destination": destination_name,
                        "route": routes[0],
                        "hospital": destination
                    }
                else:
                    ss.route_result = None
                    st.error("Routing service returned no route.")
            except requests.RequestException as error:
                ss.route_result = None
                st.error(f"Route estimate unavailable: {error}")

        route_result = ss.route_result
        if route_result and route_result["destination"] == destination_name:
            route = route_result["route"]
            distance_col, time_col = st.columns(2)
            distance_col.metric("Estimated road distance", f'{route["distance"] / 1000:.1f} km')
            time_col.metric("Estimated travel time", f'{route["duration"] / 60:.0f} min')
            route_map = folium.Map(location=[lat, lng], zoom_start=11, tiles="OpenStreetMap")
            folium.Marker([lat, lng], tooltip="Selected incident location",
                          icon=folium.Icon(color="red")).add_to(route_map)
            folium.Marker(
                [destination["lat"], destination["lng"]],
                tooltip=destination_name, icon=folium.Icon(color="green")
            ).add_to(route_map)
            points = [[lat_value, lng_value]
                      for lng_value, lat_value in route["geometry"]["coordinates"]]
            folium.PolyLine(points, color="#e5484d", weight=5).add_to(route_map)
            st_folium(
                route_map, height=350, use_container_width=True,
                key="roadguard_route_map", returned_objects=[]
            )

with responder_tab:
    st.subheader("First-responder handover")
    st.caption("Scene information capture only; no medical treatment instructions.")
    incident = ss.incident
    if incident:
        st.write(f'Incident: **{incident["id"]}** · {incident["location"]}')
    else:
        st.write(f"Selected location: **{location_label}**")
    with st.form("handover_form"):
        hazards = st.multiselect(
            "Reported scene hazards",
            ["Moving traffic", "Fire or smoke", "Fuel or fluid spill",
             "Unstable vehicle", "Electrical hazard", "No hazard reported", "Unknown"]
        )
        road_access = st.selectbox(
            "Road access", ["Unknown", "Appears clear", "Partly blocked", "Blocked"]
        )
        people_needing_help = st.selectbox(
            "People reported needing help", ["Unknown", "1", "2", "3", "4 or more"]
        )
        handover_note = st.text_area(
            "Short handover note", placeholder="Add incident facts for responder coordination."
        )
        save_handover = st.form_submit_button("Save demo handover")
    if save_handover:
        ss.handover = {
            "incident_id": incident["id"] if incident else "Not linked",
            "hazards": hazards, "road_access": road_access,
            "people_reported": people_needing_help,
            "note": handover_note.strip(),
            "time": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        }
        st.success("Demo handover saved. It has not been sent.")
    if ss.handover:
        with st.expander("Latest demo handover"):
            st.json(ss.handover)

with trauma_tab:
    st.subheader("Trauma-care readiness")
    st.warning(
        "The service dataset has no live beds, ICU or trauma-team data. "
        "Entries here are demo operator reports only."
    )
    if not nearby_hospitals:
        st.info("No hospital records are available for a readiness report.")
    else:
        hospital_name = st.selectbox(
            "Hospital", [h["name"] for h in nearby_hospitals],
            key="readiness_hospital"
        )
        with st.form("readiness_form"):
            readiness_status = st.selectbox(
                "Reported receiving status",
                ["Unknown / not verified", "Reported accepting",
                 "Reported limited", "Reported unavailable"]
            )
            capabilities = st.multiselect(
                "Reported capabilities — verify directly",
                ["Emergency department", "Trauma team", "Emergency surgery",
                 "ICU", "Blood bank", "Imaging"]
            )
            status_source = st.text_input(
                "Source / last checked", placeholder="Example: dispatcher check and time"
            )
            save_readiness = st.form_submit_button("Save demo readiness")
        if save_readiness:
            ss.readiness = {
                "hospital": hospital_name, "status": readiness_status,
                "capabilities": capabilities,
                "source": status_source.strip() or "Not provided",
                "updated": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            }
            st.success("Demo readiness saved. No message was sent.")
    if ss.readiness:
        st.json(ss.readiness)

with vehicle_tab:
    st.subheader("Vehicle and occupant details")
    st.caption("These indicators can give responders context; they do not prove crash severity.")
    with st.form("vehicle_form"):
        vehicle_type = st.selectbox(
            "Vehicle type", ["Unknown", "Car", "Motorcycle", "Bus", "Truck", "Other"]
        )
        restraint = st.selectbox(
            "Seatbelt / helmet signal",
            ["Unknown", "Seatbelt signal reported", "No seatbelt signal reported",
             "Helmet use reported"]
        )
        airbag = st.selectbox(
            "Airbag signal", ["Unknown", "Deployment reported", "No deployment reported"]
        )
        occupant_count = st.selectbox(
            "Occupants indicated", ["Unknown", "1", "2", "3", "4 or more"]
        )
        battery_hazard = st.selectbox(
            "EV / battery hazard signal",
            ["Unknown", "No hazard reported", "Battery hazard reported"]
        )
        save_vehicle = st.form_submit_button("Save demo vehicle details")
    if save_vehicle:
        ss.vehicle_details = {
            "vehicle_type": vehicle_type, "restraint": restraint,
            "airbag": airbag, "occupants": occupant_count,
            "battery_hazard": battery_hazard,
            "updated": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        }
        st.success("Demo vehicle details saved.")
    if ss.vehicle_details:
        st.json(ss.vehicle_details)


# ---------------------------- AI + MULTILINGUAL VOICE ASSISTANT ----------------------------
st.markdown('<div class="section-head"><div><h2>Road Guard AI Assistant</h2><p>Type or speak in English, Tamil or Hindi.</p></div></div>', unsafe_allow_html=True)

def get_api_key():
    key = os.getenv("MODEL_API_KEY", "").strip()
    if not key:
        try:
            key = str(st.secrets.get("MODEL_API_KEY", "")).strip()
        except Exception:
            key = ""
    return key

def extract_ai_text(data):
    """Extract assistant text from Meta's OpenAI-compatible chat response."""
    if not isinstance(data, dict):
        return None, "The API response was not a JSON object."

    choices = data.get("choices")
    if not isinstance(choices, list) or not choices:
        return None, f"No choices were returned. Response fields: {', '.join(map(str, data.keys()))}"

    first = choices[0]
    if not isinstance(first, dict):
        return None, "The first API choice had an unexpected format."

    message = first.get("message")
    if isinstance(message, dict):
        content = message.get("content")

        if isinstance(content, str) and content.strip():
            return content.strip(), None

        # Some compatible endpoints may return content as typed text blocks.
        if isinstance(content, list):
            pieces = []
            for part in content:
                if isinstance(part, str) and part.strip():
                    pieces.append(part.strip())
                elif isinstance(part, dict):
                    text_part = part.get("text")
                    if isinstance(text_part, str) and text_part.strip():
                        pieces.append(text_part.strip())
            if pieces:
                return "\n".join(pieces), None

        # Check other common assistant text fields without exposing hidden reasoning.
        for field in ("output_text", "text"):
            value = message.get(field)
            if isinstance(value, str) and value.strip():
                return value.strip(), None

        refusal = message.get("refusal")
        if isinstance(refusal, str) and refusal.strip():
            return refusal.strip(), None

    # Legacy completion-style response.
    text_value = first.get("text")
    if isinstance(text_value, str) and text_value.strip():
        return text_value.strip(), None

    finish_reason = first.get("finish_reason", "not provided")
    choice_fields = ", ".join(map(str, first.keys()))
    message_fields = ", ".join(map(str, message.keys())) if isinstance(message, dict) else "message missing"
    return None, (
        "Meta API returned a choice but no displayable assistant text. "
        f"finish_reason: {finish_reason}. Choice fields: {choice_fields}. "
        f"Message fields: {message_fields or 'none'}."
    )

def ask_roadguard_ai(question, nearby_context, language_name):
    api_key = get_api_key()
    if not api_key:
        return None, "API key missing. Add MODEL_API_KEY in .streamlit/secrets.toml and restart the app."

    prompt = (
        f"Reply in {language_name}. Use simple, clear language and concise steps. "
        "You are Road Guard's informational assistant. Explain this website and summarize "
        "nearby service records supplied below. Do not diagnose injuries, prescribe treatment, "
        "claim a crash is verified, or claim to contact or dispatch emergency services. "
        "For an immediate emergency in India, advise calling 112 and seeking help from a trusted adult "
        "or emergency professional. The service records are unverified project data; remind users to "
        "verify phone numbers and availability.\n\n"
        f"Nearby service context: {nearby_context}\n\nUser question: {question}"
    )

    api_url = os.getenv("MODEL_API_URL", "https://api.meta.ai/v1/chat/completions").strip()
    model_name = os.getenv("LLM_MODEL", "muse-spark-1.3").strip()

    try:
        response = requests.post(
            api_url,
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
                "Accept": "application/json"
            },
            json={
                "model": model_name,
                "messages": [
                    {"role": "developer", "content": "You are the Road Guard information assistant. Be clear, calm and safety-focused."},
                    {"role": "user", "content": prompt}
                ],
                "max_completion_tokens": 4096,
                "reasoning_effort": "low"
            },
            timeout=60
        )

        if not response.ok:
            detail = (response.text or "").strip().replace("\n", " ")[:350]
            return None, f"Meta API error ({response.status_code}). {detail or 'The server returned no details.'}"

        try:
            data = response.json()
        except ValueError:
            return None, "Meta API returned a response that was not valid JSON. Check the API endpoint."

        answer, parse_error = extract_ai_text(data)
        if answer:
            return answer, None

        # Include finish reason and returned shape to diagnose empty model output.
        return None, parse_error or "The API response did not contain assistant text."

    except requests.exceptions.Timeout:
        return None, "Meta API request timed out. Please try again."
    except requests.exceptions.ConnectionError:
        return None, "Could not connect to the Meta API. Check your internet connection and API URL."
    except requests.exceptions.RequestException as exc:
        return None, f"API request failed: {str(exc)[:220]}"
    except Exception as exc:
        return None, f"Unexpected AI error: {str(exc)[:220]}"

def make_speech_audio(text, language_code):
    # Browser speech synthesis is used for faster voice playback; no MP3 download needed.
    return None

def classify_question_intent(question):
    q = question.lower()
    if any(word in q for word in ["hospital", "மருத்துவமனை", "अस्पताल"]):
        return "hospital_information"
    if any(word in q for word in ["ambulance", "ஆம்புலன்ஸ்", "एम्बुलेंस"]):
        return "ambulance_information"
    if any(word in q for word in ["police", "காவல்", "पुलिस"]):
        return "police_information"
    if any(word in q for word in ["fire", "தீயணைப்பு", "अग्निशमन"]):
        return "fire_information"
    if any(word in q for word in ["location", "gps", "இடம்", "लोकेशन"]):
        return "location_help"
    if any(word in q for word in ["emergency", "அவசர", "आपातकाल"]):
        return "emergency_guidance"
    return "general_roadguard_question"

service_context = []
for category_name in ["hospital", "ambulance", "police", "fire"]:
    for service in nearby(category_name, 3):
        service_context.append(
            f"{category_name}: {service['name']}, {service['km']:.1f} km, "
            f"phone: {service['phone'] or 'not listed'}"
        )
context_text = "; ".join(service_context) if service_context else "No nearby service records available."

language_settings = {
    "English": {"speech": "en-IN", "tts": "en"},
    "தமிழ்": {"speech": "ta-IN", "tts": "ta"},
    "हिन्दी": {"speech": "hi-IN", "tts": "hi"}
}
selected_language = st.selectbox("Assistant language", list(language_settings.keys()), key="roadguard_language")
speech_code = language_settings[selected_language]["speech"]
tts_code = language_settings[selected_language]["tts"]

sample_questions = {
    "English": [
        "What can Road Guard do?",
        "How do I find the nearest hospital?",
        "How can I share my location with a trusted contact?",
        "What should I do in an emergency?"
    ],
    "தமிழ்": [
        "Road Guard என்ன செய்யும்?",
        "அருகிலுள்ள மருத்துவமனையை எப்படி கண்டுபிடிப்பது?",
        "எனது இடத்தை நம்பகமான தொடர்புக்கு எப்படி பகிர்வது?",
        "அவசரநிலையில் நான் என்ன செய்ய வேண்டும்?"
    ],
    "हिन्दी": [
        "Road Guard क्या कर सकता है?",
        "पास का अस्पताल कैसे खोजें?",
        "अपनी लोकेशन किसी भरोसेमंद व्यक्ति को कैसे भेजें?",
        "आपातकाल में मुझे क्या करना चाहिए?"
    ]
}

with st.container(border=True):
    st.caption("Powered by Meta Model API (Muse Spark)")
    st.markdown("**💡 Try asking**")
    st.caption("Tap a sample question to send it to the AI assistant.")

    sample_question = None
    sample_cols = st.columns(2)
    for index, sample in enumerate(sample_questions[selected_language]):
        with sample_cols[index % 2]:
            if st.button(sample, key=f"roadguard_sample_{selected_language}_{index}", use_container_width=True):
                sample_question = sample

    # Show previous chat turns.
    for msg in ss.ai_chat_history:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])

    voice_question = None
    if HAS_VOICE_INPUT:
        st.markdown("**🎤 Speak your question**")
        try:
            voice_question = speech_to_text(
                language=speech_code,
                start_prompt="🎙️",
                stop_prompt="⏹️",
                just_once=True,
                key=f"roadguard_voice_{selected_language}"
            )
            if voice_question:
                st.info(f"Recognized: {voice_question}")
        except Exception as exc:
            st.warning(f"Voice input is unavailable right now: {str(exc)[:180]}")
    else:
        st.info("Voice input package is not installed. Run: py -m pip install streamlit-mic-recorder")

    # Keep the speaker control visible before the user sends a question.
    # It becomes active automatically after an AI reply has been generated.
    speaker_placeholder = st.empty()

    typed_question = st.chat_input("Type your question here...")
    question = voice_question or typed_question or sample_question

    if question:
        # Do not let the speaker replay an older answer while a new one is being prepared.
        ss.last_tts_audio = None
        log_event("ai_question", classify_question_intent(question), "question category only")
        ss.ai_chat_history.append({"role": "user", "content": question})
        with st.chat_message("user"):
            st.markdown(question)

        with st.spinner("Road Guard AI is preparing a response..."):
            answer, error = ask_roadguard_ai(question, context_text, selected_language)

        if error:
            st.error(error)
        else:
            ss.ai_chat_history.append({"role": "assistant", "content": answer})
            with st.chat_message("assistant"):
                st.markdown(answer)

            # Store the text immediately. Browser speech synthesis speaks it without
            # waiting for a separate text-to-speech network request.
            ss.last_tts_text = answer
            ss.last_tts_language = selected_language

    # Speaker control is always visible; browser-native speech avoids slow gTTS generation.
    if ss.ai_chat_history and ss.ai_chat_history[-1].get("role") == "assistant":
        latest_answer = ss.ai_chat_history[-1].get("content", "")
        import json
        answer_js = json.dumps(latest_answer, ensure_ascii=False)
        voice_lang = {"English": "en-IN", "தமிழ்": "ta-IN", "हिन्दी": "hi-IN"}.get(selected_language, "en-IN")
        with speaker_placeholder:
            components.html(
                f"""
                <div style="display:flex;align-items:center;gap:10px;font-family:Arial,sans-serif;">
                  <button id="roadGuardSpeak" aria-label="Speak latest AI answer"
                    style="background:#202124;color:#fff;border:0;border-radius:50%;width:46px;height:46px;font-size:21px;cursor:pointer;">🔊</button>
                  <span id="roadGuardSpeakStatus" style="font-size:13px;color:var(--text-color,#687386);">Tap to hear the latest answer</span>
                </div>
                <script>
                  const speakButton = document.getElementById('roadGuardSpeak');
                  const status = document.getElementById('roadGuardSpeakStatus');
                  const answerText = {answer_js};
                  speakButton.addEventListener('click', () => {{
                    if (!('speechSynthesis' in window)) {{ status.textContent = 'Voice playback is not supported in this browser.'; return; }}
                    window.speechSynthesis.cancel();
                    const utterance = new SpeechSynthesisUtterance(answerText);
                    utterance.lang = '{voice_lang}';
                    utterance.rate = 1;
                    utterance.onstart = () => status.textContent = 'Playing…';
                    utterance.onend = () => status.textContent = 'Finished. Tap to replay.';
                    utterance.onerror = () => status.textContent = 'Voice playback unavailable.';
                    window.speechSynthesis.speak(utterance);
                  }});
                </script>
                """,
                height=60,
            )
    else:
        with speaker_placeholder:
            st.markdown(
                "<button disabled title='The speaker becomes active after the AI answers' "
                "style='background:#aeb6c2;color:#fff;border:0;border-radius:50%;width:46px;height:46px;"
                "font-size:21px;cursor:not-allowed;opacity:.75;'>🔊</button> "
                "<span style='font-size:13px;color:#687386;'>Speaker is ready — ask a question to enable it.</span>",
                unsafe_allow_html=True,
            )

    if st.button("Clear chat", key="roadguard_clear_chat"):
        ss.ai_chat_history = []
        ss.last_tts_audio = None
        ss.last_tts_text = ""
        ss.last_tts_language = "en"
        ss.show_ai_audio = False
        st.rerun()

    st.caption("AI answers are informational only. In an immediate emergency, call 112 in India. This assistant does not contact or dispatch emergency services.")

# ---------------------------- PRIVATE ADMIN ANALYTICS (LEFT SIDEBAR) ----------------------------
if ss.get("show_admin_panel", False):
    with st.sidebar:
        st.markdown("### 👤 Admin Dashboard")
        if st.button("✕ Close admin panel", key="close_admin_sidebar"):
            ss.show_admin_panel = False
            st.rerun()
        st.divider()
        # Keep the admin area readable regardless of the website's Light/Dark theme.
        st.markdown("""
        <style>
        /* Admin sidebar heading and controls must stay readable in dark mode. */
        section[data-testid="stSidebar"] h3,
        section[data-testid="stSidebar"] [data-testid="stMarkdownContainer"] h3 {
            color: #ffffff !important;
            -webkit-text-fill-color: #ffffff !important;
            opacity: 1 !important;
            font-size: 1.25rem !important;
            font-weight: 800 !important;
        }
        section[data-testid="stSidebar"] .st-key-close_admin_sidebar button {
            background: #ffffff !important;
            color: #172033 !important;
            -webkit-text-fill-color: #172033 !important;
            border: 1px solid #dbe3ee !important;
        }
        section[data-testid="stSidebar"] .st-key-close_admin_sidebar button p,
        section[data-testid="stSidebar"] .st-key-close_admin_sidebar button span {
            color: #172033 !important;
            -webkit-text-fill-color: #172033 !important;
        }
        /* Admin dashboard: force a readable light surface in either app theme. */
        .stApp .st-key-roadguard_admin_panel {
            background: #ffffff !important;
            color: #172033 !important;
            border-color: #dbe3ee !important;
            color-scheme: light !important;
        }
        .stApp .st-key-roadguard_admin_panel *,
        .stApp .st-key-roadguard_admin_panel p,
        .stApp .st-key-roadguard_admin_panel label,
        .stApp .st-key-roadguard_admin_panel span,
        .stApp .st-key-roadguard_admin_panel small,
        .stApp .st-key-roadguard_admin_panel [data-testid="stMarkdownContainer"] * {
            color: #172033 !important;
            -webkit-text-fill-color: #172033 !important;
            opacity: 1 !important;
        }
        .stApp .st-key-roadguard_admin_panel input {
            background: #ffffff !important;
            color: #172033 !important;
            -webkit-text-fill-color: #172033 !important;
            border: 1px solid #cbd5e1 !important;
            color-scheme: light !important;
        }
        .stApp .st-key-roadguard_admin_panel [data-testid="stMetric"] {
            background: #f3f6fb !important;
            border: 1px solid #dbe3ee !important;
            border-radius: 12px !important;
            padding: 12px !important;
        }
        .stApp .st-key-roadguard_admin_panel [data-testid="stMetricValue"],
        .stApp .st-key-roadguard_admin_panel [data-testid="stMetricLabel"] {
            color: #172033 !important;
            -webkit-text-fill-color: #172033 !important;
        }
        .stApp .st-key-roadguard_admin_panel div[data-testid="stDataFrame"],
        .stApp .st-key-roadguard_admin_panel [data-testid="stTable"] {
            background: #ffffff !important;
            color: #172033 !important;
            color-scheme: light !important;
        }
        .stApp .st-key-roadguard_admin_panel div.stButton > button {
            background: #172033 !important;
            color: #ffffff !important;
            -webkit-text-fill-color: #ffffff !important;
            border: 1px solid #172033 !important;
            border-radius: 10px !important;
            font-weight: 700 !important;
        }
        .stApp .st-key-roadguard_admin_panel div.stButton > button[kind="primary"] {
            background: #e5484d !important;
            color: #ffffff !important;
            -webkit-text-fill-color: #ffffff !important;
            border-color: #e5484d !important;
        }
        div[data-testid="stAudio"] {
            background: #ffffff !important;
            border: 1px solid #dbe3ee !important;
            border-radius: 12px !important;
            padding: 6px !important;
            color-scheme: light !important;
        }
        </style>
        """, unsafe_allow_html=True)
        st.caption("Private, aggregate website activity analytics.")
        try:
            admin_password = str(st.secrets.get("ADMIN_PASSWORD", "")).strip()
        except Exception:
            admin_password = ""
        if not admin_password:
            admin_password = os.getenv("ADMIN_PASSWORD", "").strip()

        with st.container(key="roadguard_admin_panel", border=True):
            if not admin_password:
                st.warning("Admin access is not configured. Add ADMIN_PASSWORD to .streamlit/secrets.toml before using this dashboard.")
            elif not ss.get("admin_unlocked", False):
                entered_password = st.text_input("Admin password", type="password", key="roadguard_admin_password")
                if st.button("Unlock admin dashboard", key="roadguard_admin_unlock", type="primary"):
                    ss.admin_unlocked = entered_password == admin_password
                    if not ss.admin_unlocked:
                        st.error("Incorrect password.")
                    else:
                        st.rerun()
            else:
                top_a, top_b = st.columns([5, 1])
                with top_a:
                    st.success("Admin access enabled")
                with top_b:
                    if st.button("Lock", key="roadguard_admin_lock"):
                        ss.admin_unlocked = False
                        st.rerun()
                try:
                    with analytics_connection() as conn:
                        total_visits = conn.execute("SELECT COUNT(*) FROM visits").fetchone()[0]
                        total_events = conn.execute("SELECT COUNT(*) FROM events").fetchone()[0]
                        service_stats = conn.execute(
                            "SELECT category, COUNT(*) FROM events WHERE event_type='service_category_view' GROUP BY category ORDER BY COUNT(*) DESC"
                        ).fetchall()
                        location_stats = conn.execute(
                            "SELECT detail, COUNT(*) FROM events WHERE event_type='location_search' GROUP BY detail ORDER BY COUNT(*) DESC LIMIT 15"
                        ).fetchall()
                        question_stats = conn.execute(
                            "SELECT category, COUNT(*) FROM events WHERE event_type='ai_question' GROUP BY category ORDER BY COUNT(*) DESC"
                        ).fetchall()
                    m1, m2 = st.columns(2)
                    m1.metric("Website sessions", total_visits)
                    m2.metric("Recorded interactions", total_events)
                    st.markdown("**Emergency service categories viewed**")
                    if service_stats:
                        st.dataframe([{"Category": row[0], "Views": row[1]} for row in service_stats], use_container_width=True, hide_index=True)
                    else:
                        st.caption("No service category views recorded yet.")
                    st.markdown("**Location searches (city/country only)**")
                    if location_stats:
                        st.dataframe([{"City / Country": row[0], "Searches": row[1]} for row in location_stats], use_container_width=True, hide_index=True)
                    else:
                        st.caption("No location searches recorded yet.")
                    st.markdown("**AI question topics (not the actual questions)**")
                    if question_stats:
                        st.dataframe([{"Topic": row[0], "Questions": row[1]} for row in question_stats], use_container_width=True, hide_index=True)
                    else:
                        st.caption("No AI question topics recorded yet.")
                    st.caption("Privacy: visitor names, IP addresses, phone numbers, exact addresses, GPS coordinates and full AI questions are not stored. Session counts are not verified unique people. Emergency calls cannot be confirmed by this website.")
                except Exception as exc:
                    st.error(f"Could not load analytics: {str(exc)[:180]}")


# ---------------------------- FORM + STATUS MESSAGE CONTRAST FIX ----------------------------
# Keep multiselect/selectbox controls and saved-handover messages readable
# in both themes. These selectors are intentionally placed at the end so
# they override earlier broad theme rules.
if st.session_state.site_theme == "Dark":
    form_bg = "#1b2a40"
    form_text = "#f2f5fa"
    form_border = "#46566e"
    menu_bg = "#182438"
    success_bg, success_text, success_border = "#123c31", "#d9fbe9", "#24785d"
    info_bg, info_text, info_border = "#193451", "#e0f0ff", "#376b9b"
    warning_bg, warning_text, warning_border = "#40331d", "#ffedc2", "#80652e"
    error_bg, error_text, error_border = "#421f28", "#ffe2e5", "#91404b"
else:
    form_bg = "#ffffff"
    form_text = "#172033"
    form_border = "#cbd5e1"
    menu_bg = "#ffffff"
    success_bg, success_text, success_border = "#e8f7ef", "#14532d", "#86c9a2"
    info_bg, info_text, info_border = "#edf5ff", "#174477", "#a9c9ef"
    warning_bg, warning_text, warning_border = "#fff7e6", "#754c00", "#e8c879"
    error_bg, error_text, error_border = "#fff0f0", "#8b1e2d", "#e5a3aa"

st.markdown(f"""
<style>
/* Multiselect and selectbox: readable field, selected values and dropdown. */
.stApp div[data-testid="stMultiSelect"] [data-baseweb="select"] > div,
.stApp div[data-testid="stSelectbox"] [data-baseweb="select"] > div {{
    background: {form_bg} !important;
    color: {form_text} !important;
    border: 1px solid {form_border} !important;
    color-scheme: {'dark' if st.session_state.site_theme == 'Dark' else 'light'} !important;
    opacity: 1 !important;
}}
.stApp div[data-testid="stMultiSelect"] input,
.stApp div[data-testid="stSelectbox"] input {{
    color: {form_text} !important;
    -webkit-text-fill-color: {form_text} !important;
    caret-color: {form_text} !important;
    opacity: 1 !important;
}}
.stApp div[data-testid="stMultiSelect"] [data-baseweb="tag"] {{
    background: #e5484d !important;
    color: #ffffff !important;
}}
.stApp div[data-testid="stMultiSelect"] [data-baseweb="tag"] *,
.stApp div[data-testid="stMultiSelect"] [data-baseweb="tag"] svg {{
    color: #ffffff !important;
    fill: #ffffff !important;
    -webkit-text-fill-color: #ffffff !important;
}}
.stApp [data-baseweb="popover"],
.stApp [data-baseweb="menu"],
.stApp ul[role="listbox"] {{
    background: {menu_bg} !important;
    color: {form_text} !important;
}}
.stApp [role="option"],
.stApp [role="listbox"] * {{
    color: {form_text} !important;
    -webkit-text-fill-color: {form_text} !important;
}}
.stApp [role="option"]:hover {{
    background: {'#293b55' if st.session_state.site_theme == 'Dark' else '#edf2f8'} !important;
}}

/* Text area inside the first-responder handover form. */
.stApp div[data-testid="stTextArea"] textarea {{
    background: {form_bg} !important;
    color: {form_text} !important;
    -webkit-text-fill-color: {form_text} !important;
    border: 1px solid {form_border} !important;
    opacity: 1 !important;
}}
.stApp div[data-testid="stTextArea"] textarea::placeholder {{
    color: {'#aab6c8' if st.session_state.site_theme == 'Dark' else '#687386'} !important;
    -webkit-text-fill-color: {'#aab6c8' if st.session_state.site_theme == 'Dark' else '#687386'} !important;
    opacity: 1 !important;
}}

/* Explicit status-message colors; avoid dark text on dark green/blue bars. */
.stApp [data-testid="stAlert"]:has([data-testid="stAlertContentSuccess"]),
.stApp [data-testid="stNotification"]:has([data-testid="stAlertContentSuccess"]) {{
    background: {success_bg} !important;
    border: 1px solid {success_border} !important;
}}
.stApp [data-testid="stAlert"]:has([data-testid="stAlertContentInfo"]),
.stApp [data-testid="stNotification"]:has([data-testid="stAlertContentInfo"]) {{
    background: {info_bg} !important;
    border: 1px solid {info_border} !important;
}}
.stApp [data-testid="stAlert"]:has([data-testid="stAlertContentWarning"]),
.stApp [data-testid="stNotification"]:has([data-testid="stAlertContentWarning"]) {{
    background: {warning_bg} !important;
    border: 1px solid {warning_border} !important;
}}
.stApp [data-testid="stAlert"]:has([data-testid="stAlertContentError"]),
.stApp [data-testid="stNotification"]:has([data-testid="stAlertContentError"]) {{
    background: {error_bg} !important;
    border: 1px solid {error_border} !important;
}}
.stApp [data-testid="stAlert"] *,
.stApp [data-testid="stNotification"] *,
.stApp [data-baseweb="notification"] * {{
    opacity: 1 !important;
}}
/* The saved handover confirmation should always be legible. */
.stApp [data-testid="stAlert"] [data-testid="stAlertContentSuccess"] *,
.stApp [data-testid="stNotification"] [data-testid="stAlertContentSuccess"] * {{
    color: {success_text} !important;
    -webkit-text-fill-color: {success_text} !important;
}}
.stApp [data-testid="stAlert"] [data-testid="stAlertContentInfo"] *,
.stApp [data-testid="stNotification"] [data-testid="stAlertContentInfo"] * {{
    color: {info_text} !important;
    -webkit-text-fill-color: {info_text} !important;
}}
.stApp [data-testid="stAlert"] [data-testid="stAlertContentWarning"] *,
.stApp [data-testid="stNotification"] [data-testid="stAlertContentWarning"] * {{
    color: {warning_text} !important;
    -webkit-text-fill-color: {warning_text} !important;
}}
.stApp [data-testid="stAlert"] [data-testid="stAlertContentError"] *,
.stApp [data-testid="stNotification"] [data-testid="stAlertContentError"] * {{
    color: {error_text} !important;
    -webkit-text-fill-color: {error_text} !important;
}}
</style>
""", unsafe_allow_html=True)

st.markdown("""
<div style="text-align:center;color:#8993a2;font-size:12px;padding:12px 0 0">ROAD GUARD · Emergency response support</div>
""", unsafe_allow_html=True)