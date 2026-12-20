"""First-aid assistant: fixed steps (default) + optional AI mode."""
import difflib
import json

import requests
import streamlit as st

AI_TAB = {"English": "🤖 AI Assistant", "தமிழ்": "🤖 AI உதவியாளர்", "हिन्दी": "🤖 AI सहायक"}
LK = {"English": "en", "தமிழ்": "ta", "हिन्दी": "hi"}

UI = {
    "en": {"ask": "Ask a first-aid question", "send": "Ask", "ph": "e.g. he is bleeding, what to do?",
           "disc": "General guidance, not medical advice or a substitute for training. "
                   "Content is to be reviewed by a medical professional. TODO: add source.",
           "mode_basic": "Basic mode (fixed steps)", "mode_ai": "AI mode (answers may be wrong)",
           "speak": "🔊 Speak answer", "call": "FIRST: call 108 or 112 now."},
    "ta": {"ask": "முதலுதவி கேள்வி கேளுங்கள்", "send": "கேள்", "ph": "எ.கா. ரத்தம் வருகிறது, என்ன செய்வது?",
           "disc": "பொது வழிகாட்டுதல் மட்டுமே, மருத்துவ ஆலோசனை அல்ல. மருத்துவ நிபுணரால் சரிபார்க்கப்பட வேண்டும்.",
           "mode_basic": "அடிப்படை முறை (நிலையான படிகள்)", "mode_ai": "AI முறை (பதில் தவறாகலாம்)",
           "speak": "🔊 பதிலை ஒலி", "call": "முதலில்: உடனே 108 அல்லது 112 அழையுங்கள்."},
    "hi": {"ask": "प्राथमिक उपचार का सवाल पूछें", "send": "पूछें", "ph": "जैसे: खून बह रहा है, क्या करें?",
           "disc": "सामान्य जानकारी, चिकित्सा सलाह नहीं। किसी चिकित्सा विशेषज्ञ से समीक्षा आवश्यक है।",
           "mode_basic": "बेसिक मोड (तय स्टेप)", "mode_ai": "AI मोड (जवाब गलत हो सकते हैं)",
           "speak": "🔊 जवाब सुनें", "call": "सबसे पहले: अभी 108 या 112 पर कॉल करें।"},
}

TOPICS = {
    "bleeding": {
        "kw": ["bleed", "blood", "cut", "wound", "bleeding", "bled", "ரத்த", "இரத்த", "खून", "रक्त", "घाव"],
        "en": ["Press firmly on the wound with a clean cloth and keep pressing.",
               "Do not remove the cloth if it soaks through; add more on top.",
               "Keep the person calm and lying down."],
        "ta": ["சுத்தமான துணியால் காயத்தை அழுத்திப் பிடியுங்கள்.",
               "துணி ரத்தத்தில் நனைந்தால் எடுக்காமல் மேலே இன்னொன்று வையுங்கள்.",
               "அவரை அமைதியாகப் படுக்க வையுங்கள்."],
        "hi": ["साफ कपड़े से घाव को मजबूती से दबाएँ और दबाए रखें।",
               "कपड़ा भीग जाए तो हटाएँ नहीं, ऊपर और कपड़ा रखें।",
               "व्यक्ति को शांत रखें और लिटाए रखें।"]},
    "breathing": {
        "kw": ["breath", "breathing", "unconscious", "not moving", "faint", "no response",
               "மூச்சு", "மயக்க", "सांस", "साँस", "बेहोश"],
        "en": ["Tap the shoulders and shout. Check if the chest is moving.",
               "If not breathing and you are trained, start CPR: push hard and fast in the centre of the chest.",
               "If breathing, do not give water. Stay with them until help arrives."],
        "ta": ["தோளைத் தட்டிக் கூப்பிடுங்கள். மார்பு அசைகிறதா என்று பாருங்கள்.",
               "மூச்சு இல்லை, உங்களுக்குப் பயிற்சி இருந்தால் மார்பின் நடுவில் வேகமாக அழுத்தி CPR தொடங்குங்கள்.",
               "மூச்சு இருந்தால் தண்ணீர் கொடுக்காதீர்கள். உதவி வரும் வரை உடன் இருங்கள்."],
        "hi": ["कंधे थपथपाकर आवाज़ दें। देखें कि छाती हिल रही है या नहीं।",
               "साँस नहीं है और आप प्रशिक्षित हैं तो छाती के बीच में तेज़ी से दबाकर CPR शुरू करें।",
               "साँस चल रही हो तो पानी न दें। मदद आने तक साथ रहें।"]},
    "spine": {
        "kw": ["neck", "back", "spine", "fracture", "broken", "bone", "helmet", "கழுத்து", "முதுகு",
               "எலும்பு", "गर्दन", "पीठ", "हड्डी", "हेलमेट"],
        "en": ["Do not move the person unless there is danger such as fire or traffic.",
               "Keep the head and neck still. Do not remove the helmet unless they cannot breathe.",
               "Do not straighten broken limbs. Wait for the ambulance."],
        "ta": ["தீ அல்லது போக்குவரத்து போன்ற ஆபத்து இல்லாவிட்டால் அவரை நகர்த்தாதீர்கள்.",
               "தலை, கழுத்தை அசைக்காமல் வையுங்கள். மூச்சுவிட முடியாவிட்டால் மட்டுமே ஹெல்மெட்டை எடுங்கள்.",
               "உடைந்த உறுப்பை நேராக்காதீர்கள். ஆம்புலன்ஸுக்குக் காத்திருங்கள்."],
        "hi": ["आग या ट्रैफिक जैसा खतरा न हो तो व्यक्ति को न हिलाएँ।",
               "सिर और गर्दन स्थिर रखें। साँस न ले पाए तभी हेलमेट हटाएँ।",
               "टूटे अंग को सीधा न करें। एम्बुलेंस का इंतज़ार करें।"]},
}
GENERAL = {
    "en": ["Move yourself away from traffic and switch on hazard lights.",
           "Do not move the injured person unless there is danger.",
           "Tell the 108 operator the exact location and how many are hurt.",
           "Stay with them. Do not give food or water."],
    "ta": ["போக்குவரத்திலிருந்து விலகி, ஹசார்டு விளக்குகளை ஒளிரவிடுங்கள்.",
           "ஆபத்து இல்லாவிட்டால் காயமடைந்தவரை நகர்த்தாதீர்கள்.",
           "108-இல் சரியான இடத்தையும் எத்தனை பேர் காயம் என்பதையும் சொல்லுங்கள்.",
           "அவருடன் இருங்கள். உணவு, தண்ணீர் கொடுக்காதீர்கள்."],
    "hi": ["ट्रैफिक से दूर हटें और हैज़र्ड लाइट चालू करें।",
           "खतरा न हो तो घायल को न हिलाएँ।",
           "108 पर सही लोकेशन और घायलों की संख्या बताएँ।",
           "उनके साथ रहें। खाना या पानी न दें।"],
}

# English keywords only (used for typo matching such as "beeding" -> "bleeding")
EN_WORDS = sorted({k for tp in TOPICS.values() for k in tp["kw"] if k.isascii() and " " not in k})


def _matches(question, tp):
    """True if any keyword is inside the question, or an English word is a close typo of a keyword."""
    ql = question.lower()
    if any(k in ql for k in tp["kw"]):
        return True
    topic_words = [k for k in tp["kw"] if k.isascii() and " " not in k]
    for w in ql.replace(",", " ").replace(".", " ").replace("?", " ").split():
        if len(w) >= 4 and w.isascii() and difflib.get_close_matches(w, topic_words, n=1, cutoff=0.8):
            return True
    return False


def basic_answer(q, lk):
    for tp in TOPICS.values():
        if _matches(q, tp):
            return tp[lk]
    return GENERAL[lk]


def ai_answer(q, lang):
    """Optional: Claude via API. Needs ANTHROPIC_API_KEY in Streamlit secrets. Returns None on any failure."""
    try:
        key = st.secrets["ANTHROPIC_API_KEY"]
    except Exception:
        return None
    system = ("You are a road-crash first-aid helper for bystanders in India. Reply in " + lang +
              ". The first line must tell them to call 108 or 112. Then give at most 5 short, simple steps. "
              "Do not diagnose, do not suggest medicines or doses, do not tell them to give food or water. "
              "If unsure, say so and tell them to wait for the ambulance.")
    try:
        r = requests.post("https://api.anthropic.com/v1/messages", timeout=20,
                          headers={"x-api-key": key, "anthropic-version": "2023-06-01",
                                   "content-type": "application/json"},
                          data=json.dumps({"model": "claude-sonnet-5-5", "max_tokens": 400,
                                           "system": system,
                                           "messages": [{"role": "user", "content": q}]}))
        return r.json()["content"][0]["text"]
    except Exception:
        return None


def render_assistant(lang, speech_code, speak_widget):
    lk = LK[lang]
    u = UI[lk]
    st.error(u["call"])
    st.caption(u["disc"])
    try:
        has_key = "ANTHROPIC_API_KEY" in st.secrets
    except Exception:
        has_key = False
    use_ai = st.toggle(u["mode_ai"], value=False, disabled=not has_key)
    if not has_key:
        st.caption(u["mode_basic"] + " (AI key not set)")
    with st.form("ask_form", clear_on_submit=False):
        q = st.text_input(u["ask"], placeholder=u["ph"])
        go = st.form_submit_button(u["send"])
    if go and q.strip():
        ans = ai_answer(q, lang) if use_ai else None
        if ans:
            st.session_state.ai_last = ("AI", ans)
        else:
            steps = basic_answer(q, lk)
            st.session_state.ai_last = ("BASIC", "\n".join(f"{i+1}. {s}" for i, s in enumerate(steps)))
    last = st.session_state.get("ai_last")
    if last:
        st.markdown(f"**{u['call']}**")
        st.write(last[1])
        st.caption("AI-generated, may be wrong." if last[0] == "AI" else u["mode_basic"])
        speak_widget(u["call"] + " " + last[1], speech_code, u["speak"])