import time
import pandas as pd
import plotly.express as px
import requests
import streamlit as st

st.set_page_config(page_title="F1 2026 Season Dashboard", page_icon="🏎️", layout="wide")

def fetch(endpoint, key, session):
    rows, offset = [], 0
    while True:
        r = requests.get(f"https://api.jolpi.ca/ergast/f1/2026/{endpoint}.json",
                         params={"limit": 100, "offset": offset}, timeout=30)
        r.raise_for_status()
        data = r.json()["MRData"]
        for race in data["RaceTable"]["Races"]:
            for x in race[key]:
                rows.append({
                    "round": int(race["round"]), "race": race["raceName"], "session": session,
                    "driver": f'{x["Driver"]["givenName"]} {x["Driver"]["familyName"]}',
                    "team": x["Constructor"]["name"], "grid": int(x["grid"]),
                    "position": int(x["position"]), "points": float(x["points"]),
                    "laps": int(x["laps"]), "status": x["status"]})
        offset += int(data["limit"])
        if offset >= int(data["total"]):
            return rows
        time.sleep(0.5)

@st.cache_data(ttl=86400, show_spinner="Loading race results...")
def load():
    return pd.DataFrame(fetch("results", "Results", "Grand Prix") +
                        fetch("sprint", "SprintResults", "Sprint"))

st.title("🏎️ F1 2026 Season Dashboard")
st.caption("Grand Prix and Sprint results. Data: Jolpica F1 API. Built by Shreya.")

try:
    data = load()
except Exception:
    st.error("Could not load the race data right now. Please refresh in a minute.")
    st.stop()

teams = st.sidebar.multiselect("Filter by team", sorted(data["team"].unique()))
df = data[data["team"].isin(teams)] if teams else data

drivers = df.groupby("driver")["points"].sum().sort_values(ascending=False)
team_points = df.groupby("team")["points"].sum().sort_values(ascending=False)

c1, c2, c3, c4 = st.columns(4)
c1.metric("Top driver", drivers.index[0], f"{drivers.iloc[0]:.0f} pts", delta_color="off")
c2.metric("Top team", team_points.index[0], f"{team_points.iloc[0]:.0f} pts", delta_color="off")
c3.metric("Points scored", f"{df['points'].sum():,.0f}")
c4.metric("Laps completed", f"{df['laps'].sum():,}")

tab1, tab2, tab3 = st.tabs(["Title race", "Drivers and teams", "Finishes and grid"])

with tab1:
    cum = (df.pivot_table(index="round", columns="driver", values="points", aggfunc="sum")
             .fillna(0).cumsum()[drivers.head(5).index])
    st.plotly_chart(px.line(cum, markers=True, title="Cumulative points: top 5 drivers",
                            labels={"round": "Round", "value": "Points"}), use_container_width=True)

with tab2:
    a, b = st.columns(2)
    a.plotly_chart(px.bar(drivers.head(10)[::-1], orientation="h", title="Top 10 drivers"),
                   use_container_width=True)
    b.plotly_chart(px.bar(team_points[::-1], orientation="h", title="Points by team"),
                   use_container_width=True)

with tab3:
    def group(s):
        s = s.lower()
        if s == "finished" or "lap" in s: return "Classified finish"
        if "did not" in s or "withdr" in s: return "Did not start"
        if "disqual" in s: return "Disqualified"
        return "Did not finish"
    a, b = st.columns(2)
    counts = df["status"].apply(group).value_counts()
    a.plotly_chart(px.pie(values=counts.values, names=counts.index, title="How entries ended"),
                   use_container_width=True)
    gp = df[(df["session"] == "Grand Prix") & (df["grid"] > 0)]
    gained = (gp["grid"] - gp["position"]).groupby(gp["driver"]).mean().sort_values(ascending=False)
    b.plotly_chart(px.bar(gained.head(10)[::-1], orientation="h",
                          title="Average places gained per Grand Prix"), use_container_width=True)

with st.expander("See the data"):
    st.dataframe(df, hide_index=True)
