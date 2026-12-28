"""Run with python -m streamlit run dashboard.py from the project directory."""
import os
from datetime import timedelta
from pathlib import Path

import altair as alt
import pandas as pd
import requests
import streamlit as st

st.set_page_config(page_title="EV charging demand", page_icon="⚡", layout="wide")
API = os.getenv("EV_API_URL", "http://127.0.0.1:8001").rstrip("/")
CSV = Path(__file__).with_name("Ev_data.csv")


@st.cache_data
def load_history(path, modified):
    sessions = pd.read_csv(path, sep=";", usecols=["location", "plugin_time"],
                           parse_dates=["plugin_time"])
    return (sessions.set_index("plugin_time").groupby("location")
            .resample("D").size().rename("Sessions").reset_index()
            .rename(columns={"plugin_time": "Date"}))


def predict(location, day):
    # This is the same JSON request you tested in Swagger.
    payload = {"location": location, "prediction_date": day.isoformat()}
    try:
        response = requests.post(f"{API}/predict", json=payload, timeout=12)
        if response.status_code == 400:
            st.warning("Oracle needs seven days of history. Try another date.")
            return
        if response.status_code == 503:
            st.error("The API could not access Oracle. Check the database and EV_DB_PASSWORD in the server terminal.")
            return
        response.raise_for_status()
        return float(response.json()["predicted_demand"])
    except requests.HTTPError as error:
        st.error(f"Prediction failed (HTTP {error.response.status_code}). Check /docs on the API server.")
    except requests.RequestException:
        st.error(f"Could not reach {API}. Check that Uvicorn is running and retry.")
    except (KeyError, TypeError, ValueError):
        st.error("The API response did not contain a valid prediction.")


st.caption("EV NETWORK   /   DAILY FORECAST")
st.title("Charging demand")
st.write("Estimate how many charging sessions will start at one location on a selected day.")
try:
    history = load_history(CSV, CSV.stat().st_mtime_ns)
except (OSError, ValueError, TypeError):
    st.error("Place Ev_data.csv beside dashboard.py. It needs location and plugin_time columns separated by semicolons.")
    st.stop()

controls, plot = st.columns([1, 2], gap="large")
with controls:
    with st.container(border=True):
        st.subheader("Forecast settings")
        location = st.selectbox("Location", sorted(history.location.unique()))
        site = history[history.location == location]
        week = timedelta(days=7)
        start = site.Date.min().date() + week
        end = site.Date.max().date() + timedelta(days=1)
        day = st.date_input("Prediction date", value=start, min_value=start,
                            max_value=end, key=f"date_{location}", format="YYYY-MM-DD")
        if not day:
            st.stop()
        st.caption(f"Available dates from {start} to {end}")
        if st.button("Predict demand", type="primary", width="stretch"):
            with st.spinner("Requesting forecast from FastAPI…"):
                value = predict(location, day)
            if value is not None:
                st.metric("Predicted sessions", f"{value:,.2f}")
                st.caption(f"About {round(value)} sessions at {location} on {day}.")

with plot:
    with st.container(border=True):
        st.subheader(f"{location} · Previous seven days")
        prior = site[(site.Date >= pd.Timestamp(day - week)) &
                     (site.Date < pd.Timestamp(day))].copy()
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
st.caption("The chart and date limits use Ev_data.csv. FastAPI reads Oracle history for each prediction. Dates are limited to the recorded period plus one day.")

