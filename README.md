# EV charging demand forecast

Choose a charging location and a date to estimate how many sessions will start that day. Streamlit sends the request to FastAPI. The API reads seven days of demand from Oracle XE and runs a fitted scikit-learn pipeline.

## Results

The dataset contains 35,377 sessions across 12 locations. Counting daily starts produced 4,332 location-day records. After the first week at each site, 4,248 rows had enough history for training or testing.

| Model | MAE (sessions) | RMSE | R² |
|---|---:|---:|---:|
| Seven-day average | 1.7795 | 2.4859 | 0.8620 |
| Random forest | 1.8038 | 2.5723 | 0.8522 |
| Ridge, alpha 1 | 1.7444 | 2.3942 | 0.8720 |
| Ridge, alpha 100 | 1.7365 | 2.3919 | 0.8722 |

The split uses the first 80% of unique dates for training. Five expanding validation windows within training selected alpha by mean absolute error. The final period includes only BAR_2, KRO and OSL_T. Scores describe that period and were inspected during model comparison. Peak demand is often underestimated.

![Actual daily starts versus predictions](predictions.png)

## Run on Windows with Docker Desktop

1. Keep Oracle XE running on Windows. The backend uses host.docker.internal on port 1521 and service XEPDB1. Use an ev_project schema with session and table creation privileges and a tablespace quota.
2. Place your local Dataset1_charging_reports.csv beside dashboard.py as Ev_data.csv. The semicolon-delimited file uses decimal commas and columns location, user_id, session_id, plugin_time, plugout_time, connection_time and energy_session. The raw dataset and model binary are excluded from this repository.
3. Use Python 3.12. Install dependencies with the commands below. Run training.ipynb in that environment to generate ev_charging_model.pkl, or copy your own trusted model into this folder. Only run setup_db.py once on an empty schema. Skip it if DAILY_DEMAND is already populated.

```powershell
python -m pip install -r requirements.txt matplotlib seaborn ipykernel
# Only for a new schema
python setup_db.py
```

4. In PowerShell, from the project folder, start the containers. Keep credentials out of source control.

```powershell
$env:EV_DB_PASSWORD = [System.Net.NetworkCredential]::new("", (Read-Host "Oracle password" -AsSecureString)).Password
docker compose up --build -d
docker compose ps
```

5. Open [Streamlit](http://localhost:8501) or [Swagger](http://localhost:8001/docs). To check the running API from the same terminal, run

```powershell
Invoke-RestMethod -Method Post -Uri http://localhost:8001/predict -ContentType application/json -Body '{"location":"ASK","prediction_date":"2018-11-22"}'
```

The original model returned 9.67 sessions. The recorded count was 12. This example checks the integration. It is from the training period.

Stop the application with `docker compose down` in the same terminal.

## Forecast limits

The model uses calendar features, location, yesterday's count, the count seven days ago and the average over the preceding week. It forecasts one day ahead with observed history. Keep the dashboard CSV and Oracle records synchronized. Gaps between the first and last observations at each site count as zero sessions, so missing logs may distort the forecast. HTTP 400 means fewer than seven prior dates were available. HTTP 503 indicates a database configuration or access problem.

![Charging starts by hour across all sites](hourly.png)
