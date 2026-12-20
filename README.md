# Nexora - Crash Response System
Road Safety Hackathon 2027 - Theme 03: Emergency Care that Saves Crash Victims

## Problem
Deaths per 100 accidents rose from 21.6 (2005) to 36.3 (2024), and 70.8% of road deaths in 2024
were in rural areas (source: hackathon theme brief). TODO: add MoRTH report source.
After a crash on a rural highway, help is often delayed, phone networks are weak, and the nearest
hospital may not have trauma facilities.

## Solution
Detect crash -> alert the nearest TRAUMA-READY hospital (SMS fallback when offline) -> route and ETA.
Extras: one-tap emergency button, English / Tamil / Hindi, voice read-out (text-to-speech),
place search, hospital search, admin panel, first-aid assistant.

## Theme 03 coverage
| Theme 03 area | Implemented |
|---|---|
| Crash detection | detect.py, Detection Tests tab |
| Emergency alerts | Alerts tab, SMS fallback, one-tap SOS |
| Ambulance routing | OSRM route + ETA on Map tab |
| Trauma-care readiness | Trauma-ready flag only (no beds/blood data) |
| First-responder tools | First-aid assistant tab (no volunteer alerts yet) |
| Vehicle protection | Not in this version (future work) |

## How to run
    pip install -r requirements.txt
    py -m streamlit run app.py

## How to test
Open the "Detection Tests" tab (40 synthetic traces, re-run with fresh noise).
Results: TODO: paste your measured accuracy range after running several seeds.

## Tech stack and credits
Streamlit, folium, streamlit-folium, OpenStreetMap (map tiles, Nominatim place search),
OSRM public demo server (routing), numpy, pandas, browser SpeechSynthesis API.

## Limitations
- Tested only on synthetic data; hospital data is SAMPLE; alerts are simulated
- SMS fallback only prepares a message; the user must press Send. No SMS gateway is connected,
  so hospitals do not actually receive messages in this prototype.
- Live phone sensor and real GPS are not in this version (location is searched or typed)
- Voice is text-to-speech only and depends on device voices; no voice input
- Tamil and Hindi text not reviewed by native speakers or medical professionals
- First-aid assistant: basic mode uses fixed steps; AI mode (optional) may be wrong; not medical advice
- Admin panel uses a demo password and session-only storage
- OSRM demo server and Nominatim are not for production
- Night, rain, GPS error and no-network conditions not tested
- Severity thresholds are not clinically validated

## Future work
Real phone GPS and sensors, SMS gateway, volunteer alerts, hospital readiness data (beds, blood, ICU),
pilot with ambulance services, voice input.

## AI tools used
TODO: edit to match what you really used, e.g. "Antigravity and Claude were used to help write code;
we reviewed and tested it."