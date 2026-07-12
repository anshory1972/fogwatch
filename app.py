"""
Fogwatch - mobile web app for the "negeri di atas awan" (sea of clouds) at
Puncak Bangku, Ciamis. Opens on a phone, auto-updates the forecast on load.

Run locally:   streamlit run app.py
Deploy:        Streamlit Community Cloud (see README.md)
"""

import streamlit as st
from datetime import datetime, timezone, timedelta

import fogwatch as fw

WIB = timezone(timedelta(hours=7))

# ---- colors per verdict ----
STYLE = {
    "GO":    ("#1a7f37", "#e7f5ec", "\U0001F7E2"),   # green
    "MAYBE": ("#b8860b", "#fdf4e3", "\U0001F7E1"),   # amber
    "SKIP":  ("#b02a37", "#fbeaec", "\U0001F534"),   # red
}
CONF_LABEL = {"HIGH": "high confidence", "MED": "medium confidence",
              "LOW": "models disagree", "single": "one model only"}

# ---------------------------------------------------------------- data (auto-updates on open)
@st.cache_data(ttl=900, show_spinner=False)   # 15-min cache; opening a fresh session re-pulls
def load_forecast():
    return fw.get_forecast_ensemble()

@st.cache_data(ttl=900, show_spinner=False)
def load_nowcast():
    return fw.get_nowcast()

# ---------------------------------------------------------------- page + mobile CSS
st.set_page_config(page_title="Fogwatch - Puncak Bangku",
                   page_icon="\U0001F32B️", layout="centered")

st.markdown("""
<style>
  .block-container {padding-top: 1.2rem; padding-bottom: 3rem; max-width: 520px;}
  .fw-title {font-size: 1.5rem; font-weight: 800; margin-bottom: .1rem;}
  .fw-sub {color: #667; font-size: .85rem; margin-bottom: .2rem;}
  .fw-card {border-radius: 14px; padding: 14px 16px; margin: 10px 0;
            border-left: 9px solid var(--c); background: var(--bg);}
  .fw-row {display:flex; align-items:center; justify-content:space-between; gap:10px;}
  .fw-date {font-size: 1.05rem; font-weight: 700;}
  .fw-prob {font-size: 2.1rem; font-weight: 800; line-height: 1; color: var(--c);}
  .fw-verdict {font-size: .8rem; font-weight: 700; color: var(--c); letter-spacing:.5px;}
  .fw-meta {color:#555; font-size:.82rem; margin-top:6px;}
  .fw-chips {margin-top:6px;}
  .fw-chip {display:inline-block; background:#0001; border-radius:8px;
            padding:1px 8px; margin-right:5px; font-size:.75rem; color:#334;}
  .fw-banner {border-radius:16px; padding:18px 18px; margin:6px 0 14px;
              border:2px solid var(--c); background: var(--bg);}
  .fw-banner .big {font-size:2.6rem; font-weight:800; color:var(--c); line-height:1;}
</style>
""", unsafe_allow_html=True)

def card_vars(v):
    c, bg, _ = STYLE[v]
    return f"--c:{c}; --bg:{bg};"

# ---------------------------------------------------------------- header
st.markdown('<div class="fw-title">\U0001F32B️ Fogwatch</div>', unsafe_allow_html=True)
st.markdown(f'<div class="fw-sub">{fw.NAME}<br>'
            f'{fw.LAT}, {fw.LON} &nbsp;·&nbsp; '
            f'<a href="https://maps.app.goo.gl/qbj1hD9e9u8bTmtM9" target="_blank">map</a></div>',
            unsafe_allow_html=True)

col1, col2 = st.columns([3, 1])
with col2:
    if st.button("Refresh", use_container_width=True):
        st.cache_data.clear()
        st.rerun()

# ---------------------------------------------------------------- load
try:
    elev, days = load_forecast()
    now = load_nowcast()
except Exception as e:
    st.error(f"Could not load weather data: {e}")
    st.stop()

updated = datetime.now(WIB).strftime("%a %d %b %H:%M")
with col1:
    st.markdown(f'<div class="fw-sub">Updated {updated} WIB · grid {elev} m</div>',
                unsafe_allow_html=True)

# ================================================================ STAGE 1: forecast
st.markdown("#### Next 7 mornings")

if days:
    best = max(days, key=lambda r: r["prob"])
    v = fw.verdict(best["prob"])
    dt = datetime.strptime(best["date"], "%Y-%m-%d").strftime("%A %d %b")
    note = f" — {CONF_LABEL[best['confidence']]}" if best["confidence"] in ("LOW", "single") else ""
    st.markdown(
        f'<div class="fw-banner" style="{card_vars(v)}">'
        f'<div class="fw-sub">Best morning to go</div>'
        f'<div class="fw-row"><div><b>{dt}</b><br>'
        f'<span class="fw-verdict">{STYLE[v][2]} {v}{note}</span></div>'
        f'<div class="big">{best["prob"]*100:.0f}%</div></div>'
        f'<div class="fw-meta">Be set up before sunrise {best["sunrise"]} WIB.</div>'
        f'</div>', unsafe_allow_html=True)

for r in days:
    v = fw.verdict(r["prob"])
    dt = datetime.strptime(r["date"], "%Y-%m-%d").strftime("%a %d %b")
    chips = "".join(f'<span class="fw-chip">{lab} {p*100:.0f}%</span>'
                    for lab, p in r["per_model"].items())
    conf = CONF_LABEL[r["confidence"]]
    st.markdown(
        f'<div class="fw-card" style="{card_vars(v)}">'
        f'<div class="fw-row">'
        f'<div><div class="fw-date">{dt}</div>'
        f'<div class="fw-verdict">{STYLE[v][2]} {v} · {conf}</div></div>'
        f'<div class="fw-prob">{r["prob"]*100:.0f}%</div>'
        f'</div>'
        f'<div class="fw-meta">RH {r["rh"]:.0f}% · wind {r["wind"]:.1f} km/h · '
        f'low-cloud {r["low"]:.0f}% · lid above {r["hm"]:.0f}% · sunrise {r["sunrise"]}</div>'
        f'<div class="fw-chips">{chips}</div>'
        f'</div>', unsafe_allow_html=True)
else:
    st.warning("No forecast rows returned.")

# ================================================================ STAGE 2: nowcast
st.markdown("#### Right now")
v = now["verdict"]
temp = f' · {now["temp"]:.0f}°C' if now["temp"] is not None else ""
st.markdown(
    f'<div class="fw-card" style="{card_vars(v)}">'
    f'<div class="fw-row">'
    f'<div><div class="fw-date">Fog-now</div>'
    f'<div class="fw-verdict">{STYLE[v][2]} {v}</div></div>'
    f'<div class="fw-prob">{now["prob"]*100:.0f}%</div>'
    f'</div>'
    f'<div class="fw-meta">low-cloud {now["low"]:.0f}% · RH {now["rh"]:.0f}% · '
    f'wind {now["wind"]:.1f} km/h{temp} &nbsp;({now["time"]} WIB)</div>'
    f'</div>', unsafe_allow_html=True)

# ================================================================ live satellite
st.markdown("#### Live valley satellite (Himawari)")
windy = (f"https://embed.windy.com/embed2.html?lat={fw.LAT}&lon={fw.LON}"
         f"&detailLat={fw.LAT}&detailLon={fw.LON}&zoom=9&level=surface&overlay=satellite"
         f"&menu=&message=&marker=true&type=map&location=coordinates&detail=&metricWind=default"
         f"&metricTemp=default&radarRange=-1")
st.iframe(windy, height=320)
links = " · ".join(f'<a href="{u}" target="_blank">{l.split(" (")[0]}</a>'
                   for l, u in fw.satellite_links())
st.markdown(f'<div class="fw-sub">If the embed is blank: {links}</div>', unsafe_allow_html=True)

# ================================================================ how to read
with st.expander("How to read this"):
    st.markdown("""
The **sea of clouds** is shallow valley fog that pools below the peak at dawn while you stand
above it. It needs four things at once — the probability multiplies them:

- **Saturated valley air** (RH near 100%)
- **Calm wind** (fog disperses above ~6 km/h)
- **A low fog layer present** (low-cloud high)
- **Clear *above* you** (so you're above the layer and it's lit — not a grey whiteout)

**Stage 1 (Next 7 mornings)** is the day-ahead forecast — blended from 3 models
(**E**=ECMWF, **I**=ICON, **G**=GFS). When they disagree the confidence drops.
**Stage 2 (Right now)** is live conditions — the reality check at ~04:30 before you drive up.
Radiation-fog forecasts firm up ~24-36 h out, so trust the ranking more than the exact %,
and always confirm on the satellite before heading out.
""")
