import os
from datetime import date
from pathlib import Path

import joblib
import oracledb
import pandas as pd
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, ConfigDict, Field

app = FastAPI(title="EV Charging Prediction API")

model = joblib.load(
    Path(__file__).with_name("ev_charging_model.pkl")
)


class PredictionInput(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    location: str = Field(min_length=1, max_length=30)
    prediction_date: date


@app.get("/")
def home():
    return {"message": "EV Charging Prediction API is running"}


def get_historical_data(location: str, prediction_date: date):

    password = os.getenv("EV_DB_PASSWORD")

    if not password:
        raise HTTPException(
            status_code=503,
            detail="Database password is not configured"
        )

    try:
        with oracledb.connect(
            user="ev_project",
            password=password,
            dsn=os.getenv("EV_DB_DSN", "localhost:1521/XEPDB1")
        ) as connection:

            with connection.cursor() as cursor:

                cursor.execute("""
                    SELECT
                        MAX(CASE WHEN demand_date = :pred_date - 1
                            THEN demand END),

                        MAX(CASE WHEN demand_date = :pred_date - 7
                            THEN demand END),

                        AVG(demand),
                        COUNT(*)

                    FROM daily_demand

                    WHERE location = :loc
                    AND demand_date >= :pred_date - 7
                    AND demand_date < :pred_date
                    AND demand_date = TRUNC(demand_date)
                """, loc=location, pred_date=prediction_date)

                lag_1, lag_7, rolling_mean_7, days = cursor.fetchone()

    except oracledb.Error as exc:
        raise HTTPException(
            status_code=503,
            detail="Unable to read Oracle demand history"
        ) from exc

    if days != 7:
        raise HTTPException(
            status_code=400,
            detail="Insufficient historical data"
        )

    return lag_1, lag_7, rolling_mean_7


@app.post("/predict")
def predict(data: PredictionInput):

    location = data.location.upper()
    d = data.prediction_date

    lag_1, lag_7, rolling_mean_7 = get_historical_data(location, d)

    features = pd.DataFrame([{
        "location": location,
        "year": d.year,
        "month": d.month,
        "day": d.day,
        "day_of_week": d.weekday(),
        "is_weekend": int(d.weekday() >= 5),
        "lag_1": lag_1,
        "lag_7": lag_7,
        "rolling_mean_7": rolling_mean_7
    }])

    prediction = float(model.predict(features)[0])

    return {
        "location": location,
        "prediction_date": d,
        "predicted_demand": round(max(0.0, prediction), 2)
    }

                        