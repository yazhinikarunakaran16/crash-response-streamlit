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

st.set_page_config(page_title="Road Guard", page_icon="🚘", layout="wide")

# Initialize session state before any widget references it.
ss = st.session_state
ss.setdefault("my_loc", {"lat": 20.2913, "lng": 85.8294, "label": "Bhubaneswar (sample location)"})
ss.setdefault("loc_set", False)
ss.setdefault("contact", "")
ss.setdefault("ai_chat_history", [])
ss.setdefault("last_tts_audio", None)
ss.setdefault("last_tts_language", "en")
ss.setdefault("show_ai_audio", False)
ss.setdefault("show_admin_panel", False)
ss.setdefault("admin_unlocked", False)
ss.setdefault("roadguard_session_id", str(uuid.uuid4()))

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

# ---------------------------- TOP-LEFT PROFILE / ADMIN ENTRY ----------------------------
profile_col, spacer_col = st.columns([1.4, 8.6])
with profile_col:
    if st.button("👤 Admin", key="open_admin_profile", help="Open the private admin dashboard"):
        ss.show_admin_panel = not ss.show_admin_panel
        st.rerun()
    if ss.get("show_admin_panel", False):
        st.caption("Admin panel is open below the main page content — scroll down to the Admin Dashboard.")

# ---------------------------- THEME TOGGLE ----------------------------
if "site_theme" not in st.session_state:
    st.session_state.site_theme = "Light"
toggle_spacer, toggle_button = st.columns([18, 1])
with toggle_button:
    icon = "🌙 Dark mode" if st.session_state.site_theme == "Light" else "☀️ Light mode"
    if st.button(icon, key="theme_toggle", help="Switch between light and dark mode"):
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

# ---------------------------- HEADER / HERO ----------------------------
st.markdown("""
<div class="navline">
  <div class="brand"><div class="brand-mark">R</div>ROAD GUARD</div>
  <div class="nav-right">Emergency assistance • Location services</div>
</div>
<div class="hero" id="roadguard-hero">
  <div class="hero-kicker">ROAD SAFETY • RESPONSE SUPPORT</div>
  <h1>Help should never be far away.</h1>
  <p>Find nearby emergency services, view the location map and prepare an emergency message — all from one simple place.</p>
</div>
""", unsafe_allow_html=True)

# ---------------------------- EMERGENCY ACCESS ----------------------------
left, right = st.columns([1.5, 1], gap="large")
with left:
    st.markdown("""
    <div class="emergency">
      <h3>Need immediate emergency assistance?</h3>
      <p>In India, call the national emergency number. Do not rely on this demo website for dispatch.</p>
    </div>""", unsafe_allow_html=True)
with right:
    st.link_button("☎  Call India Emergency — 112", "tel:112", use_container_width=True)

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
    if not HAS_TTS or not text:
        return None
    # gTTS supports Tamil with language code "ta".
    audio_buffer = BytesIO()
    gTTS(text=text, lang=language_code, slow=False).write_to_fp(audio_buffer)
    audio_buffer.seek(0)
    audio_data = audio_buffer.getvalue()
    return audio_data or None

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
                start_prompt="Start recording",
                stop_prompt="Stop recording",
                just_once=True,
                key=f"roadguard_voice_{selected_language}"
            )
            if voice_question:
                st.info(f"Recognized: {voice_question}")
        except Exception as exc:
            st.warning(f"Voice input is unavailable right now: {str(exc)[:180]}")
    else:
        st.info("Voice input package is not installed. Run: py -m pip install streamlit-mic-recorder")

    typed_question = st.chat_input("Type your question here...")
    question = voice_question or typed_question or sample_question

    if question:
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

            if HAS_TTS:
                try:
                    audio_bytes = make_speech_audio(answer, tts_code)
                    if audio_bytes:
                        ss.last_tts_audio = audio_bytes
                        ss.last_tts_language = selected_language
                except Exception as exc:
                    st.warning(f"Voice output could not be generated: {str(exc)[:160]}")
            else:
                st.caption("For spoken replies, install gTTS using: py -m pip install gTTS")

    # Speaker control for the latest successful assistant response.
    if ss.last_tts_audio:
        speaker_col, note_col = st.columns([1.7, 4.3], vertical_alignment="center")
        with speaker_col:
            if st.button("🔊 Speak answer", key="roadguard_speak_answer",
                         help="Play the latest AI response aloud", use_container_width=True):
                ss.show_ai_audio = True
        with note_col:
            st.caption(f"Tap to hear the latest answer in {selected_language}. Tamil voice uses gTTS language code ta.")
        if ss.get("show_ai_audio", False):
            # Autoplay is attempted after the user's speaker-button click.
            # Some browsers may still require pressing Play in the audio player.
            st.audio(ss.last_tts_audio, format="audio/mp3", autoplay=False)
            if st.button("↻ Replay answer", key="roadguard_replay_voice"):
                st.audio(ss.last_tts_audio, format="audio/mp3", autoplay=True, key="roadguard_audio_replay_player")
    elif not HAS_TTS:
        st.info("AI voice output package is missing. Install it with: py -m pip install gTTS")

    if st.button("Clear chat", key="roadguard_clear_chat"):
        ss.ai_chat_history = []
        ss.last_tts_audio = None
        st.rerun()

    st.caption("AI answers are informational only. In an immediate emergency, call 112 in India. This assistant does not contact or dispatch emergency services.")

# ---------------------------- PRIVATE ADMIN ANALYTICS ----------------------------
if ss.get("show_admin_panel", False):
    # Keep the admin area readable regardless of the website's Light/Dark theme.
    st.markdown("""
    <style>
    /* Admin dashboard: force a readable light surface in either app theme. */
    div[class*="roadguard_admin_panel"] {
        background: #ffffff !important;
        color: #172033 !important;
        border-color: #dbe3ee !important;
        color-scheme: light !important;
    }
    div[class*="roadguard_admin_panel"] *,
    div[class*="roadguard_admin_panel"] p,
    div[class*="roadguard_admin_panel"] label,
    div[class*="roadguard_admin_panel"] span,
    div[class*="roadguard_admin_panel"] small,
    div[class*="roadguard_admin_panel"] [data-testid="stMarkdownContainer"] * {
        color: #172033 !important;
        -webkit-text-fill-color: #172033 !important;
        opacity: 1 !important;
    }
    div[class*="roadguard_admin_panel"] input {
        background: #ffffff !important;
        color: #172033 !important;
        -webkit-text-fill-color: #172033 !important;
        border: 1px solid #cbd5e1 !important;
        color-scheme: light !important;
    }
    div[class*="roadguard_admin_panel"] [data-testid="stMetric"] {
        background: #f3f6fb !important;
        border: 1px solid #dbe3ee !important;
        border-radius: 12px !important;
        padding: 12px !important;
    }
    div[class*="roadguard_admin_panel"] [data-testid="stMetricValue"],
    div[class*="roadguard_admin_panel"] [data-testid="stMetricLabel"] {
        color: #172033 !important;
        -webkit-text-fill-color: #172033 !important;
    }
    div[class*="roadguard_admin_panel"] div[data-testid="stDataFrame"],
    div[class*="roadguard_admin_panel"] [data-testid="stTable"] {
        background: #ffffff !important;
        color: #172033 !important;
        color-scheme: light !important;
    }
    div[class*="roadguard_admin_panel"] div.stButton > button {
        background: #172033 !important;
        color: #ffffff !important;
        -webkit-text-fill-color: #ffffff !important;
        border: 1px solid #172033 !important;
        border-radius: 10px !important;
        font-weight: 700 !important;
    }
    div[class*="roadguard_admin_panel"] div.stButton > button[kind="primary"] {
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
    st.markdown('<div class="section-head"><div><h2>👤 Admin Dashboard</h2><p>Private, aggregate website activity analytics.</p></div></div>', unsafe_allow_html=True)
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

st.markdown("""
<div class="info-strip"><b>Important:</b> Road Guard is a student prototype. Location and facility details depend on device permission and the supplied dataset. Distances are estimates; phone numbers and service availability must be verified. This app does not confirm a crash or dispatch emergency teams.</div>
<div style="text-align:center;color:#8993a2;font-size:12px;padding:12px 0 0">ROAD GUARD · Emergency response support</div>
""", unsafe_allow_html=True)
