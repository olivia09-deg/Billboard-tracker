"""Builds docs/index.html: a streamgraph of Billboard Hot 100 #1 songs since 2000."""
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path

import plotly.graph_objects as go
import requests
from plotly.colors import qualitative

URL = "https://raw.githubusercontent.com/mhollingshead/billboard-hot-100/main/all.json"
START, END = "2000-01-01", "2026-12-31"

charts = requests.get(URL, timeout=120).json()
charts = sorted((c for c in charts if START <= c["date"] <= END), key=lambda c: c["date"])

# Songs that reached number 1 in the period
hits = {(e["song"], e["artist"]) for c in charts for e in c["data"] if e["this_week"] == 1}

# For each of them: {week: chart position}
songs = defaultdict(dict)
for chart in charts:
    for e in chart["data"]:
        key = (e["song"], e["artist"])
        if key in hits:
            songs[key][chart["date"]] = e["this_week"]

order = sorted(songs, key=lambda k: min(songs[k]))  # oldest first

# Stack the songs each week, centred on zero (this makes it a streamgraph)
layers = defaultdict(dict)  # song -> {week: (bottom, top)}
for chart in charts:
    week = chart["date"]
    active = [k for k in order if week in songs[k]]
    y = -sum(101 - songs[k][week] for k in active) / 2
    for k in active:
        height = 101 - songs[k][week]  # position 1 = 100, position 100 = 1
        layers[k][week] = (y, y + height)
        y += height

weeks = [c["date"] for c in charts]
colors = qualitative.Prism + qualitative.Safe
fig = go.Figure()

for i, key in enumerate(order):
    # Split into unbroken runs, so gaps (songs leaving the chart) stay empty
    runs, run = [], []
    for week in weeks:
        if week in layers[key]:
            run.append(week)
        elif run:
            runs.append(run)
            run = []
    if run:
        runs.append(run)

    xs, ys = [], []
    for run in runs:
        x = [date.fromisoformat(w) for w in run]
        bottom = [layers[key][w][0] for w in run]
        top = [layers[key][w][1] for w in run]
        x.append(x[-1] + timedelta(days=7))  # give the last week some width
        bottom.append(bottom[-1])
        top.append(top[-1])
        xs += x + x[::-1] + [None]
        ys += top + bottom[::-1] + [None]

    title, artist = key
    weeks_at_1 = sum(p == 1 for p in songs[key].values())
    fig.add_trace(go.Scatter(
        x=xs, y=ys, fill="toself", mode="lines", line_width=0,
        fillcolor=colors[i % len(colors)], hoveron="fills", hoverinfo="text",
        text=f"<b>{title}</b><br>{artist}<br>{len(songs[key])} weeks on chart, "
             f"{weeks_at_1} at number 1",
    ))

fig.update_layout(
    title=f"How long do number 1 hits last? Billboard Hot 100, 2000 to {weeks[-1][:4]}",
    showlegend=False, template="plotly_white", height=650,
    yaxis_visible=False, xaxis_rangeslider_visible=True,
)

Path("docs").mkdir(exist_ok=True)
fig.write_html("docs/index.html", include_plotlyjs="cdn")
print(f"{len(order)} songs, data up to {weeks[-1]}")
