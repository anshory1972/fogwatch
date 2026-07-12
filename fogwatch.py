#!/usr/bin/env python3
"""
Fogwatch - "sea of clouds" (negeri di atas awan) predictor
Spot: Puncak Bangku, Desa Situmandala, Kec. Rancah, Kabupaten Ciamis, Jawa Barat
      lat -7.192, lon 108.530  (decoded from Google Maps plus code 6P4CRG5H+5VV)

Two stages:
  forecast   Stage 1 - day-ahead probability for the next 7 dawns (ECMWF IFS 9km).
             Run in the EVENING to decide whether to set the alarm.
  nowcast    Stage 2 - same-morning check: live low-cloud/RH/wind at the spot
             + tap-to-view live Himawari satellite links. Run ~04:30 WIB.

Stdlib only (urllib, json) - no pip installs needed.
Optional Telegram push: set env vars TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID.

Usage:
    python fogwatch.py forecast
    python fogwatch.py nowcast
"""

import json, sys, os, urllib.request, urllib.parse
from datetime import datetime

# Windows consoles default to cp1252 and choke on emoji; force UTF-8.
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

# ---------------------------------------------------------------- config
LAT, LON = -7.192, 108.530
TZ   = "Asia/Jakarta"
NAME = "Puncak Bangku (Negeri di atas Awan), Ciamis"
DAWN_HOURS = ["05:00", "06:00", "07:00"]   # local window the phenomenon is judged over

# thresholds for the four sub-scores (see README for the physics)
def clamp(x, a=0.0, b=1.0): return max(a, min(b, x))
def f_rh(rh):    return clamp((rh - 85) / 15.0)    # saturation:  85%->0 , 100%->1
def f_calm(w):   return clamp((6.0 - w) / 4.0)     # calm wind:   >=6->0 , <=2 km/h->1
def f_low(low):  return clamp((low - 30) / 60.0)   # fog present: 30%->0 , 100%->1
def f_clear(hm): return clamp((70.0 - hm) / 60.0)  # clear above: >=70->0 , <=10%->1

# ---------------------------------------------------------------- http
def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": "fogwatch/1.0"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)

def om(params):
    return fetch("https://api.open-meteo.com/v1/forecast?" + urllib.parse.urlencode(params))

# ---------------------------------------------------------------- live satellite links (human eyeball)
def satellite_links():
    return [
        ("Windy (Himawari, live loop)", f"https://www.windy.com/-Satellite-satellite?satellite,{LAT},{LON},11"),
        ("Zoom Earth (live satellite)", f"https://zoom.earth/#view={LAT},{LON},11z"),
        ("BMKG Himawari (Indonesia)",   "https://www.bmkg.go.id/satelit/"),
    ]

# ---------------------------------------------------------------- Telegram (optional)
def notify(text):
    print(text)
    tok  = os.environ.get("TELEGRAM_BOT_TOKEN")
    chat = os.environ.get("TELEGRAM_CHAT_ID")
    if not (tok and chat):
        return
    data = urllib.parse.urlencode({
        "chat_id": chat, "text": text,
        "parse_mode": "HTML", "disable_web_page_preview": "true",
    }).encode()
    try:
        urllib.request.urlopen(
            urllib.request.Request(f"https://api.telegram.org/bot{tok}/sendMessage", data=data),
            timeout=20)
        print("  [telegram sent]")
    except Exception as e:
        print("  [telegram failed:", e, "]")

def verdict(P):
    return ("GO"    if P >= 0.60 else
            "MAYBE" if P >= 0.30 else
            "SKIP")

def confidence(spread, n):
    """Confidence from how much the models disagree (spread = max-min of their probs)."""
    if n < 2:      return "single"
    if spread < 0.20: return "HIGH"
    if spread < 0.40: return "MED"
    return "LOW"

# ---------------------------------------------------------------- STAGE 1: day-ahead forecast
# Three independent global models; we blend them and report the spread as confidence.
FORECAST_MODELS = [("ecmwf_ifs025", "E"), ("icon_seamless", "I"), ("gfs_seamless", "G")]

def get_forecast_model(model, days=7):
    """Return (elevation, {date: {prob, rh, wind, low, hm, sunrise}}) for one model."""
    d = om(dict(latitude=LAT, longitude=LON, timezone=TZ, forecast_days=days, models=model,
                hourly="relative_humidity_2m,cloud_cover_low,cloud_cover_mid,cloud_cover_high,"
                       "wind_speed_10m",
                daily="sunrise"))
    h = d["hourly"]
    lc = h.get("cloud_cover_low", [])
    if not lc or sum(1 for v in lc if v is None) > len(lc) // 2:
        return d.get("elevation"), {}          # this model has no usable low-cloud here
    idx = {t: i for i, t in enumerate(h["time"])}
    sr  = {s[:10]: s[-5:] for s in d.get("daily", {}).get("sunrise", [])}
    out = {}
    for day in sorted({t[:10] for t in h["time"]}):
        rows = [idx[f"{day}T{hr}"] for hr in DAWN_HOURS if f"{day}T{hr}" in idx]
        if not rows:
            continue
        col = lambda k: [h[k][i] for i in rows if h[k][i] is not None]
        rh, w, lo, mi, hi = (col("relative_humidity_2m"), col("wind_speed_10m"),
                             col("cloud_cover_low"), col("cloud_cover_mid"), col("cloud_cover_high"))
        if not (rh and w and lo):
            continue
        rh_m, w_m, low_max = sum(rh)/len(rh), sum(w)/len(w), max(lo)
        hm = sum(max(a, b) for a, b in zip(mi, hi)) / len(mi) if mi and hi else 0
        P = f_rh(rh_m) * f_calm(w_m) * f_low(low_max) * f_clear(hm)
        out[day] = dict(prob=P, rh=rh_m, wind=w_m, low=low_max, hm=hm, sunrise=sr.get(day, ""))
    return d.get("elevation"), out

def get_forecast_ensemble(days=7):
    """Blend FORECAST_MODELS. Returns (elevation, [row,...]) sorted by date.
    Each row: date, prob(mean), spread, confidence, per_model{label:prob}, rh/wind/low/hm(mean), sunrise.
    Any model that errors or lacks data is silently skipped (never crashes on one bad model)."""
    elev, per = None, {}
    for model, label in FORECAST_MODELS:
        try:
            e, rows = get_forecast_model(model, days)
            elev = elev or e
            if rows:
                per[label] = rows
        except Exception:
            continue                            # model down / bad id -> skip
    dates = sorted(set().union(*[set(r) for r in per.values()])) if per else []
    ens = []
    for day in dates:
        got = {lab: per[lab][day] for lab in per if day in per[lab]}
        if not got:
            continue
        probs = [g["prob"] for g in got.values()]
        mean  = sum(probs) / len(probs)
        spread = max(probs) - min(probs)
        avg = lambda k: sum(g[k] for g in got.values()) / len(got)
        sunrise = next((g["sunrise"] for g in got.values() if g["sunrise"]), "")
        ens.append(dict(date=day, prob=mean, spread=spread, n=len(probs),
                        confidence=confidence(spread, len(probs)),
                        per_model={lab: got[lab]["prob"] for lab in got},
                        rh=avg("rh"), wind=avg("wind"), low=avg("low"), hm=avg("hm"),
                        sunrise=sunrise))
    return elev, ens

# ---------------------------------------------------------------- STAGE 2: same-morning nowcast
def get_nowcast():
    """Return current conditions + fog-now score as a dict (used by CLI and the web app)."""
    d = om(dict(latitude=LAT, longitude=LON, timezone=TZ, forecast_days=1, models="best_match",
                current="cloud_cover,cloud_cover_low,relative_humidity_2m,wind_speed_10m,temperature_2m"))
    c = d["current"]
    low = c.get("cloud_cover_low")
    if low is None:
        low = c.get("cloud_cover", 0)
    rh, w, temp = c["relative_humidity_2m"], c["wind_speed_10m"], c.get("temperature_2m")
    P = f_rh(rh) * f_calm(w) * f_low(low)       # clarity above is judged by eye on the satellite
    return dict(time=c.get("time", ""), prob=P, verdict=verdict(P),
                low=low, rh=rh, wind=w, temp=temp)

# ---------------------------------------------------------------- CLI printers
_TAG = {"GO": "\U0001F7E2", "MAYBE": "\U0001F7E1", "SKIP": "\U0001F534"}

def print_forecast():
    elev, days = get_forecast_ensemble()
    lines = [f"<b>Fogwatch - {NAME}</b>",
             f"Day-ahead sea-of-clouds probability (ensemble: ECMWF+ICON+GFS, grid {elev} m)",
             f"Generated {datetime.now():%Y-%m-%d %H:%M} local", ""]
    best = max(days, key=lambda r: r["prob"]) if days else None
    for r in days:
        v = verdict(r["prob"])
        pm = " ".join(f"{lab}{p*100:.0f}" for lab, p in r["per_model"].items())
        lines.append(f"{_TAG[v]} {r['date']}  {r['prob']*100:3.0f}%  {v:5} [{r['confidence']}]"
                     f"  RH{r['rh']:3.0f}% wind{r['wind']:3.1f} low{r['low']:3.0f}%"
                     f" above{r['hm']:3.0f}%  sun {r['sunrise']}  ({pm})")
    if best:
        note = " - models disagree, confirm with the 04:30 nowcast" if best["confidence"] == "LOW" else ""
        lines += ["", f"Best morning: <b>{best['date']}</b> at {best['prob']*100:.0f}% "
                      f"[{best['confidence']} confidence]{note} "
                      f"(be set up before sunrise {best['sunrise']} WIB)."]
    notify("\n".join(lines))

def print_nowcast():
    n = get_nowcast()
    lines = [f"<b>Fogwatch nowcast - {NAME}</b>",
             f"Observed {n['time']} WIB",
             f"{_TAG[n['verdict']]} fog-now score <b>{n['prob']*100:.0f}%</b>  ({n['verdict']})",
             f"low-cloud {n['low']:.0f}%   RH {n['rh']:.0f}%   wind {n['wind']:.1f} km/h"
             + (f"   temp {n['temp']:.0f}C" if n['temp'] is not None else ""),
             "",
             "Confirm the valley visually on live Himawari:"]
    for label, url in satellite_links():
        lines.append(f"  - {label}: {url}")
    lines += ["", "Look for a low white layer pooled in the valley below the ridge (not solid overcast)."]
    notify("\n".join(lines))

# ---------------------------------------------------------------- main
if __name__ == "__main__":
    mode = sys.argv[1].lower() if len(sys.argv) > 1 else "forecast"
    if mode.startswith("now"):
        print_nowcast()
    else:
        print_forecast()
