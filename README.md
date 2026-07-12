# Fogwatch — "Negeri di atas Awan" predictor

Predicts the morning **sea-of-clouds** (valley/radiation fog viewed from above) at
**Puncak Bangku**, Desa Situmandala, Kec. Rancah, Kabupaten Ciamis, Jawa Barat
(`lat -7.192, lon 108.530`, decoded from Google Maps plus code `6P4CRG5H+5VV`).

Two stages:

| Stage | Command | When to run | What it gives |
|-------|---------|-------------|---------------|
| 1. Day-ahead forecast | `python fogwatch.py forecast` | evening (~20:00 WIB) | probability for the next 7 dawns → decide whether to set the alarm |
| 2. Same-morning nowcast | `python fogwatch.py nowcast` | ~04:30 WIB | live low-cloud/RH/wind at the spot + tap-to-view Himawari satellite links |

No dependencies — pure Python 3 standard library.

---

## The probability model

The phenomenon needs **four things at once**, so each is scored 0–1 and multiplied
(a chain — miss one and the shot fails):

```
P_fog   = clamp((RH   - 85) / 15)     # valley air saturated?   85%→0 , 100%→1
P_calm  = clamp((6 - wind) / 4)       # wind gentle?            ≥6→0 , ≤2 km/h→1
P_low   = clamp((low  - 30) / 60)     # a low fog layer present? 30%→0 , 100%→1
P_clear = clamp((70 - hi/mid) / 60)   # clear ABOVE you (lit,    ≥70→0 , ≤10%→1
                                      #   not a grey whiteout)

Probability = P_fog × P_calm × P_low × P_clear
```

Sampled over the **05:00–07:00 WIB** dawn window (RH/wind averaged, low-cloud = max so
fog counts if it appears in any hour, the "lid" = mean of max(mid,high)).
Verdicts: **GO ≥ 60%**, **MAYBE 30–60%**, **SKIP < 30%**.

The thresholds are physical judgment, not fitted to local observations — trust the
*ranking* of mornings more than the absolute %.

---

## Data sources

- **Stage 1:** Open-Meteo Forecast API, model **ECMWF IFS ~9 km** (`models=ecmwf_ifs025`),
  auto-fallback to blended `best_match` (ICON) if fields are missing. Refreshed ~4×/day.
- **Stage 2 number:** Open-Meteo current conditions (`best_match`/ICON, exposes low cloud),
  refreshed hourly.
- **Stage 2 visual:** live **Himawari-9** geostationary satellite (~0.5–2 km, every 10 min)
  via Windy / Zoom Earth / BMKG deep-links centered on the spot.

Radiation-fog skill is only trustworthy ~24–36 h out — **the evening-before forecast is the
one that matters**, and the 04:30 nowcast + satellite is the final confirmation.

---

## Optional: Telegram push

1. In Telegram, message **@BotFather** → `/newbot` → copy the **bot token**.
2. Message your new bot once (say "hi"), then open
   `https://api.telegram.org/bot<TOKEN>/getUpdates` in a browser and copy your **chat id**.
3. Put both into `fogwatch_forecast.bat` and `fogwatch_nowcast.bat` (uncomment the two
   `set` lines), or export them as environment variables. If unset, the scripts just print.

---

## Optional: schedule it (Windows Task Scheduler)

Run these once in an **Administrator** PowerShell/CMD (adjust the path if needed):

```bat
schtasks /Create /TN "Fogwatch evening forecast" /TR "E:\fogwatch\fogwatch_forecast.bat" /SC DAILY /ST 20:00 /F
schtasks /Create /TN "Fogwatch morning nowcast"  /TR "E:\fogwatch\fogwatch_nowcast.bat"  /SC DAILY /ST 04:30 /F
```

To remove them later:

```bat
schtasks /Delete /TN "Fogwatch evening forecast" /F
schtasks /Delete /TN "Fogwatch morning nowcast"  /F
```

(Equivalent cron: `0 20 * * *` and `30 4 * * *` calling `python fogwatch.py forecast|nowcast`.)

---

## Files

- `fogwatch.py` — the tool (both stages)
- `fogwatch_forecast.bat` / `fogwatch_nowcast.bat` — wrappers for Task Scheduler + Telegram
- `README.md` — this file
