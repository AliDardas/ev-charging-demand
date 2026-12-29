"""Run with python -m streamlit run dashboard.py from the project directory."""
import joblib
from datetime import timedelta
from pathlib import Path

import altair as alt
import pandas as pd

import streamlit as st

st.set_page_config(page_title="EV charging demand", page_icon="⚡", layout="wide")
ROOT = Path(__file__).parent

@st.cache_resource
def load_model():
    return joblib.load(ROOT / "ev_charging_model.pkl")

@st.cache_data
def load_history():
    return pd.read_csv(ROOT / "daily.csv", parse_dates=["Date"])

def predict(location, day, counts):
    features = pd.DataFrame([{
        "location": location, "year": day.year, "month": day.month,
        "day": day.day, "day_of_week": day.weekday(),
        "is_weekend": int(day.weekday() >= 5),
        "lag_1": counts.iloc[-1], "lag_7": counts.iloc[0],
        "rolling_mean_7": counts.mean()
    }])
    return round(max(0.0, float(load_model().predict(features)[0])), 2)


st.caption("NORWAY   /   12 RESIDENTIAL SITES   /   2018–2021")
st.title("EV charging demand")
st.write("Explore historical demand. Choose a site and date to estimate session starts using the previous seven days.")
history = load_history()
controls, plot = st.columns([1, 2], gap="large")
with controls:
    with st.container(border=True):
        st.subheader("Forecast settings")
        location = st.selectbox("Location", sorted(history.location.unique()))
        site = history[history.location == location]
        week = timedelta(days=7)
        start = site.Date.min().date() + week
        end = site.Date.max().date() + timedelta(days=1)
        day = st.date_input("Prediction date", value=end - week, min_value=end - week,
                            max_value=end, key=f"date_{location}", format="YYYY-MM-DD")
        if not day:
            st.stop()
        st.caption(f"Available dates from {start} to {end}")
        prior = site[(site.Date >= pd.Timestamp(day - week)) &
                     (site.Date < pd.Timestamp(day))].copy()
        value = predict(location, day, prior.Sessions)
        st.metric("Predicted sessions", f"{value:,.2f}")
        observed = site.loc[site.Date == pd.Timestamp(day), "Sessions"]
        if not observed.empty:
            st.caption(f"Recorded on this day · {int(observed.iloc[0])} sessions")
        else:
            st.caption("One day beyond the last observation.")
        if location == "KRO":
            st.caption("This site was absent from model training. Its location effect defaults to zero.")

with plot:
    with st.container(border=True):
        st.subheader(f"{location} · Previous seven days")
        a, b, c = st.columns(3)
        a.metric("Yesterday", int(prior.Sessions.iloc[-1]))
        b.metric("Same day last week", int(prior.Sessions.iloc[0]))
        c.metric("Daily average", f"{prior.Sessions.mean():.2f}")
        prior["Day"] = prior.Date.dt.strftime("%a %d")
        chart = alt.Chart(prior).mark_bar(color="#0d9488", cornerRadiusTopLeft=5,
                                          cornerRadiusTopRight=5).encode(
            x=alt.X("Day:N", sort=None, title=None, axis=alt.Axis(labelAngle=0)),
            y=alt.Y("Sessions:Q", axis=alt.Axis(tickMinStep=1)),
            tooltip=[alt.Tooltip("Date:T", format="%Y-%m-%d"), "Sessions:Q"]
        ).properties(height=235)
        st.altair_chart(chart, width="stretch")
st.caption("Historical demo · Ridge regression · Dates include training examples. Days without logs count as zero.")
st.caption("Daily counts adapted from [Norwegian residential charging reports](https://doi.org/10.5281/zenodo.12730566) · [Study](https://doi.org/10.1016/j.dib.2024.110883)")
