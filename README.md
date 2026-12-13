# RuralCare AI – Bridging the Rural Healthcare Gap

Predicts estimated travel time to the nearest healthcare facility with **Multiple Linear Regression** (Scikit-learn) and shows rural accessibility on a dashboard, map and planner. Flask + SQLite + Chart.js + Leaflet.

> **Data disclosure:** the bundled dataset (`dataset/healthcare_data.csv`), village coordinates and facilities (`dataset/demo_facilities.csv`) are **synthetic demonstration data**. Predictions are not real-world measurements and are not medically validated. Upload your own CSV on the *Model & Data* page to train on real data.

## 1. Install
```
cd ruralcare-ai
python -m venv venv
venv\Scripts\activate        # Windows   (macOS/Linux: source venv/bin/activate)
pip install -r requirements.txt
```
## 2. Train the model
```
python train_model.py
```
Prints R², MAE and RMSE (computed on the 20% test split) and saves `model/regression_model.pkl` + `model/metrics.json`. (The app also trains automatically on first run if no model exists.)

## 3. Run
```
python app.py
```
## 4. Open
Go to **http://127.0.0.1:5000** in your browser (internet needed for fonts, Chart.js, Leaflet and map tiles).

## Thresholds
Good ≤ 30 min · Moderate ≤ 60 min · Poor > 60 min (defined in `train_model.py`). Underserved village = predicted time > 60 min.

## Database (`database.db`)
`feedback` (contact form) and `predictions` (every prediction made on the Predictor page).

## CSV format
Required columns: `population, distance_km, facilities_nearby, doctors, income, road_condition (Good/Average/Poor), transport_availability (High/Moderate/Low), public_transport (Yes/No), travel_time_min`. Optional: `village, lat, lon`. Missing values are imputed.
