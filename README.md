# Fogwatch 🌫️

Predicts the morning **"negeri di atas awan"** (sea of clouds — valley fog seen from above) at
**Puncak Bangku**, Desa Situmandala, Kec. Rancah, Kabupaten Ciamis, Jawa Barat
(`lat -7.192, lon 108.530`, from Google Maps plus code `6P4CRG5H+5VV`).

Mobile-first Streamlit app — open it on your phone and it auto-updates the forecast on load.

## Two stages

| Stage | Question | Data |
|-------|----------|------|
| **1 — Next 7 mornings** | which dawn this week is worth waking up for? | ensemble day-ahead forecast (ECMWF + ICON + GFS) |
| **2 — Right now** | is the fog actually forming? | live conditions at the spot + live Himawari satellite |

Stage 1 looks forward (plan the evening before); stage 2 is the ~04:30 reality check before you drive up. The app shows both.

## The probability model

The phenomenon needs four things at once, so each is scored 0–1 and multiplied:

```
P_fog   = clamp((RH   - 85) / 15)     # valley air saturated?     85%→0 , 100%→1
P_calm  = clamp((6 - wind) / 4)       # wind gentle?              ≥6→0 , ≤2 km/h→1
P_low   = clamp((low  - 30) / 60)     # a low fog layer present?  30%→0 , 100%→1
P_clear = clamp((70 - hi/mid) / 60)   # clear ABOVE you (lit)     ≥70→0 , ≤10%→1
Probability = P_fog × P_calm × P_low × P_clear
```

Sampled over the 05:00–07:00 WIB dawn window. Stage 1 blends 3 models and reports a
**confidence** from their spread (they disagreed a lot the week this was built). Verdicts:
**GO ≥ 60 %**, **MAYBE 30–60 %**, **SKIP < 30 %**. Thresholds are physical judgment, not fitted
to local records — trust the *ranking* over the absolute %.

## Files

- `app.py` — Streamlit UI (mobile-first, auto-updates on open)
- `fogwatch.py` — compute backend (ensemble forecast + nowcast); also a CLI:
  `python fogwatch.py forecast` / `nowcast`
- `fogwatch_forecast.bat` / `fogwatch_nowcast.bat` — optional CLI + Telegram wrappers
- `requirements.txt` — just `streamlit` (data fetch uses the Python stdlib)

## Run locally

```bash
pip install -r requirements.txt
streamlit run app.py
```

## Deploy on Streamlit Community Cloud

1. Push this repo to GitHub (done: `anshory1972/fogwatch`).
2. Go to https://share.streamlit.io → **New app** → pick `anshory1972/fogwatch`, branch `main`,
   main file `app.py` → **Deploy**.
3. No secrets needed — the weather and satellite sources are keyless.

## Data & limits

- Forecast: Open-Meteo (ECMWF IFS ~9 km, ICON, GFS). Refreshed a few times a day.
- Live satellite: Himawari-9 (~0.5–2 km, every 10 min) via an embedded Windy map + links.
- Radiation-fog skill is trustworthy ~24–36 h out — the evening-before forecast is the one that
  matters, and the morning nowcast + satellite is the final confirmation.
