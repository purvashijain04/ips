"""RuralCare AI - dataset generation + Multiple Linear Regression training.

Run:  python train_model.py            (uses dataset/healthcare_data.csv, creates it if missing)
      python train_model.py path.csv   (train on another CSV with the same columns)

NOTE: the bundled dataset is SYNTHETIC (demonstration data). It is not real-world
measurement data and the model is not medically validated.
"""
import os, sys, json, datetime as dt
import numpy as np, pandas as pd, joblib
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder

BASE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(BASE, "dataset", "healthcare_data.csv")
FACILITIES = os.path.join(BASE, "dataset", "demo_facilities.csv")
MODEL = os.path.join(BASE, "model", "regression_model.pkl")
METRICS = os.path.join(BASE, "model", "metrics.json")

NUM = ["population", "distance_km", "facilities_nearby", "doctors", "income"]
CAT = ["road_condition", "transport_availability", "public_transport"]
FEATURES = NUM + CAT
TARGET = "travel_time_min"
LEVELS = {"road_condition": ["Good", "Average", "Poor"],
          "transport_availability": ["High", "Moderate", "Low"],
          "public_transport": ["Yes", "No"]}
GOOD_MAX, MODERATE_MAX = 30, 60  # project thresholds (minutes)


def haversine(lat1, lon1, lat2, lon2):
    p = np.pi / 180
    a = (np.sin((lat2 - lat1) * p / 2) ** 2 +
         np.cos(lat1 * p) * np.cos(lat2 * p) * np.sin((lon2 - lon1) * p / 2) ** 2)
    return 12742 * np.arcsin(np.sqrt(a))


def make_sample_data(n=400, seed=42):
    """Synthetic demo data. Coordinates are random points in a rural-like region;
    facilities are DEMO points, not real hospitals."""
    rng = np.random.default_rng(seed)
    fac = pd.DataFrame({
        "facility": [f"Demo Facility {i+1}" for i in range(30)],
        "type": rng.choice(["PHC", "CHC", "District Hospital"], 30, p=[.5, .35, .15]),
        "lat": rng.uniform(12.4, 13.2, 30).round(4),
        "lon": rng.uniform(76.6, 77.7, 30).round(4)})
    lat = rng.uniform(12.3, 13.3, n); lon = rng.uniform(76.5, 77.8, n)
    d = np.min([haversine(lat, lon, r.lat, r.lon) for r in fac.itertuples()], axis=0)
    dist = np.round(d * 1.3 + rng.uniform(0.3, 2, n), 1)  # road distance estimate
    road = rng.choice(LEVELS["road_condition"], n, p=[.3, .4, .3])
    trans = rng.choice(LEVELS["transport_availability"], n, p=[.25, .4, .35])
    pub = rng.choice(["Yes", "No"], n, p=[.4, .6])
    pop = rng.integers(300, 6000, n)
    fnear = np.clip(rng.poisson(np.maximum(.3, 3 - dist / 6)), 0, 8)
    docs = np.clip(rng.poisson(.5 + fnear * 1.3), 0, 20)
    inc = np.clip(rng.normal(14000, 5000, n), 4000, None).round(-2)
    r_add = pd.Series(road).map({"Good": 0, "Average": 6, "Poor": 14}).values
    t_add = pd.Series(trans).map({"High": 0, "Moderate": 5, "Low": 12}).values
    t = (8 + 1.8 * dist + r_add + t_add - 4 * (pub == "Yes") - 1.5 * fnear - .8 * docs
         + .4 * dist * (road == "Poor") + rng.normal(0, 5, n))
    df = pd.DataFrame({"village": [f"Demo Village {i+1:03d}" for i in range(n)],
                       "lat": lat.round(4), "lon": lon.round(4), "population": pop,
                       "distance_km": dist, "facilities_nearby": fnear, "doctors": docs,
                       "road_condition": road, "transport_availability": trans,
                       "public_transport": pub, "income": inc,
                       "travel_time_min": np.clip(t, 5, None).round(1), "data_source": "synthetic"})
    for col, frac in [("income", .04), ("doctors", .02), ("road_condition", .02)]:  # missing values
        df.loc[rng.random(n) < frac, col] = np.nan
    return df, fac


def ensure_sample():
    if not os.path.exists(DATA):
        os.makedirs(os.path.dirname(DATA), exist_ok=True)
        df, fac = make_sample_data()
        df.to_csv(DATA, index=False); fac.to_csv(FACILITIES, index=False)


def build_pipeline():
    prep = ColumnTransformer([
        ("num", SimpleImputer(strategy="median"), NUM),
        ("cat", Pipeline([("imp", SimpleImputer(strategy="most_frequent")),
                          ("oh", OneHotEncoder(handle_unknown="ignore", sparse_output=False))]), CAT)])
    return Pipeline([("prep", prep), ("reg", LinearRegression())])


def clean(df):
    df = df.copy()
    for c in NUM + [TARGET]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    for c in CAT:
        v = df[c].astype(str).str.strip().str.title()
        df[c] = v.where(v.isin(LEVELS[c]), np.nan).astype(object)
    df = df.dropna(subset=[TARGET])
    return df[df[TARGET] > 0]


def train(path=DATA):
    df = pd.read_csv(path)
    missing = [c for c in FEATURES + [TARGET] if c not in df.columns]
    if missing:
        raise ValueError("Missing required columns: " + ", ".join(missing))
    df = clean(df)
    if len(df) < 30:
        raise ValueError("At least 30 valid rows are required to train.")
    Xtr, Xte, ytr, yte = train_test_split(df[FEATURES], df[TARGET], test_size=.2, random_state=42)
    pipe = build_pipeline().fit(Xtr, ytr)
    pred = pipe.predict(Xte)
    names = list(pipe.named_steps["prep"].get_feature_names_out())
    means = pipe.named_steps["prep"].transform(Xtr).mean(axis=0)
    synthetic = "data_source" in df.columns and (df["data_source"] == "synthetic").all()
    m = {"r2": round(float(r2_score(yte, pred)), 4),
         "mae": round(float(mean_absolute_error(yte, pred)), 2),
         "rmse": round(float(np.sqrt(mean_squared_error(yte, pred))), 2),
         "n_rows": int(len(df)), "n_train": int(len(Xtr)), "n_test": int(len(Xte)),
         "intercept": round(float(pipe.named_steps["reg"].intercept_), 3),
         "coefficients": {n.split("__", 1)[1]: round(float(c), 3)
                          for n, c in zip(names, pipe.named_steps["reg"].coef_)},
         "actual_vs_pred": [{"x": round(float(a), 1), "y": round(float(p), 1)} for a, p in zip(yte, pred)],
         "dataset_path": os.path.abspath(path), "synthetic": bool(synthetic),
         "trained_at": dt.datetime.now().strftime("%Y-%m-%d %H:%M")}
    os.makedirs(os.path.dirname(MODEL), exist_ok=True)
    joblib.dump({"pipeline": pipe, "names": names, "means": means}, MODEL)
    json.dump(m, open(METRICS, "w"), indent=1)
    return m


if __name__ == "__main__":
    ensure_sample()
    m = train(sys.argv[1] if len(sys.argv) > 1 else DATA)
    print(f"Trained on {m['n_train']} rows, tested on {m['n_test']} rows")
    print(f"R2={m['r2']}  MAE={m['mae']} min  RMSE={m['rmse']} min")
    print("Model saved to model/regression_model.pkl")
