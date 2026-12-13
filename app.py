"""RuralCare AI - Flask backend. Run: python app.py  ->  http://127.0.0.1:5000"""
import os, json, sqlite3, datetime as dt
import numpy as np, pandas as pd, joblib
from flask import Flask, render_template, request, jsonify, send_file
import train_model as tm

BASE = tm.BASE
ON_VERCEL = bool(os.environ.get("VERCEL"))
DB = "/tmp/database.db" if ON_VERCEL else os.path.join(BASE, "database.db")
UPLOAD = "/tmp/uploaded.csv" if ON_VERCEL else os.path.join(BASE, "dataset", "uploaded.csv")
app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 5 * 1024 * 1024
CACHE = {}
MIN_MIN = 5  # predictions are floored at the smallest travel time seen in the demo data

PRETTY = {"population": "Population", "distance_km": "Distance to hospital", "facilities_nearby": "Nearby facilities",
          "doctors": "Doctors available", "income": "Household income", "road_condition": "Road condition",
          "transport_availability": "Transport availability", "public_transport": "Public transport"}


# ---------- database ----------
def db():
    c = sqlite3.connect(DB); c.row_factory = sqlite3.Row; return c

def init_db():
    with db() as c:
        c.execute("""CREATE TABLE IF NOT EXISTS feedback(id INTEGER PRIMARY KEY AUTOINCREMENT,
                     name TEXT, email TEXT, message TEXT, created_at TEXT)""")
        c.execute("""CREATE TABLE IF NOT EXISTS predictions(id INTEGER PRIMARY KEY AUTOINCREMENT,
                     village TEXT, inputs TEXT, predicted_minutes REAL, category TEXT, created_at TEXT)""")


# ---------- model helpers ----------
def bundle():
    if "bundle" not in CACHE:
        if not os.path.exists(tm.MODEL):
            tm.ensure_sample(); tm.train()
        CACHE["bundle"] = joblib.load(tm.MODEL)
    return CACHE["bundle"]

def metrics():
    if not os.path.exists(tm.METRICS):
        bundle()
    return json.load(open(tm.METRICS))

def category(mins):
    return "Good" if mins <= tm.GOOD_MAX else "Moderate" if mins <= tm.MODERATE_MAX else "Poor"

def predict_many(df):
    return np.clip(bundle()["pipeline"].predict(df[tm.FEATURES]), MIN_MIN, None)

def dataset():
    """Active dataset with model predictions attached (cached)."""
    if "df" not in CACHE:
        path = metrics()["dataset_path"]
        if not os.path.exists(path):
            path = tm.DATA
        df = tm.clean(pd.read_csv(path)).reset_index(drop=True)
        if "village" not in df.columns:
            df["village"] = [f"Row {i+1}" for i in range(len(df))]
        df["pred"] = predict_many(df).round(1)
        df["category"] = df["pred"].map(category)
        CACHE["df"] = df
    return CACHE["df"]

def reset_cache():
    CACHE.clear()

def num(v):
    return None if v is None or (isinstance(v, float) and np.isnan(v)) else v

def validate(d):
    """Return (clean_inputs, errors)."""
    err, out = [], {}
    def number(key, label, lo, hi, integer=False, optional=False):
        raw = d.get(key)
        if raw in (None, ""):
            if optional: out[key] = np.nan; return
            err.append(f"{label} is required."); return
        try:
            v = float(raw)
        except (TypeError, ValueError):
            err.append(f"{label} must be a number."); return
        if not lo <= v <= hi:
            err.append(f"{label} must be between {lo} and {hi}."); return
        if integer and v != int(v):
            err.append(f"{label} must be a whole number."); return
        out[key] = int(v) if integer else v
    number("population", "Population", 1, 1_000_000, True)
    number("distance_km", "Distance to hospital", 0, 300)
    number("facilities_nearby", "Healthcare facilities nearby", 0, 100, True)
    number("doctors", "Doctors available", 0, 500, True)
    number("income", "Household income", 0, 10_000_000, optional=True)
    for key, label in [("road_condition", "Road condition"), ("transport_availability", "Transportation availability"),
                       ("public_transport", "Public transport")]:
        v = str(d.get(key, "")).strip().title()
        if v not in tm.LEVELS[key]:
            err.append(f"{label} must be one of: {', '.join(tm.LEVELS[key])}.")
        else:
            out[key] = v
    return out, err

def predict_one(inp):
    row = pd.DataFrame([inp])[tm.FEATURES]
    return float(max(bundle()["pipeline"].predict(row)[0], MIN_MIN)), row

def contributions(row):
    b = bundle(); x = b["pipeline"].named_steps["prep"].transform(row)[0]
    coef = b["pipeline"].named_steps["reg"].coef_
    groups = {}
    for n, c, xv, mv in zip(b["names"], coef, x, b["means"]):
        key = n.split("__", 1)[1]
        key = next((f for f in PRETTY if key == f or key.startswith(f + "_")), key)
        groups[key] = groups.get(key, 0) + c * (xv - mv)
    res = [{"factor": PRETTY.get(k, k), "minutes": round(float(v), 1)} for k, v in groups.items()]
    return sorted(res, key=lambda r: -abs(r["minutes"]))

def recommend(inp, mins):
    r = []
    def add(icon, title, text): r.append({"icon": icon, "title": title, "text": text})
    per1000 = inp["doctors"] / inp["population"] * 1000
    if inp["facilities_nearby"] == 0:
        add("bi-hospital", "Establish a primary healthcare centre", "No facility is nearby. A PHC or sub-centre would cut the longest part of the journey.")
    if inp["distance_km"] > 15 or mins > tm.MODERATE_MAX:
        add("bi-truck", "Deploy mobile healthcare units", f"At {inp['distance_km']:g} km from the nearest hospital, scheduled mobile clinics can bring basic care to the village.")
    if inp["road_condition"] in ("Poor", "Average"):
        add("bi-sign-turn-right", "Improve road connectivity", f"The road is rated {inp['road_condition'].lower()}; upgrading it is predicted to shorten the journey.")
    if inp["transport_availability"] == "Low" or inp["public_transport"] == "No":
        add("bi-bus-front", "Expand public transport", "Add shuttle or ambulance-linked routes, or community transport pools, for medical trips.")
    if per1000 < 0.5:
        add("bi-person-heart", "Increase doctor availability", f"Only {per1000:.2f} doctors per 1,000 residents (project threshold: 0.5). Consider visiting-doctor schedules.")
    if mins > 45 or inp["distance_km"] > 10:
        add("bi-camera-video", "Promote telemedicine", "Video consultations at a village kiosk can handle non-emergency cases without travel.")
    if not r:
        add("bi-check-circle", "Maintain current services", "Access looks healthy. Keep roads and transport reliable and monitor changes in population.")
    return r


# ---------- pages ----------
def page(name):
    return lambda: render_template(name + ".html", GOOD=tm.GOOD_MAX, MOD=tm.MODERATE_MAX)
for route, endpoint, tpl in [("/", "index", "index"), ("/dashboard", "dashboard", "dashboard"), ("/predictor", "predictor", "predictor"),
                             ("/map", "map_page", "map"), ("/analysis", "analysis", "analysis"),
                             ("/comparison", "comparison", "comparison"), ("/about", "about", "about")]:
    app.add_url_rule(route, endpoint, page(tpl))


# ---------- API ----------
@app.get("/api/stats")
def api_stats():
    df = dataset(); m = metrics()
    bands = pd.cut(df.population, [0, 1000, 2500, 4000, 1e9], labels=["<1,000", "1,000-2,500", "2,500-4,000", ">4,000"])
    pop_fac = df.groupby(bands, observed=False).facilities_nearby.mean().round(2)
    counts = df.category.value_counts()
    tr = df.groupby("transport_availability").pred.mean().round(1)
    pub = df.groupby("public_transport").pred.mean().round(1)
    s = df.sample(min(250, len(df)), random_state=1)
    return jsonify({
        "total": int(len(df)), "avg_distance": round(float(df.distance_km.mean()), 1),
        "avg_time": round(float(df.pred.mean()), 1), "underserved": int((df.category == "Poor").sum()),
        "facility_availability": round(float((df.facilities_nearby > 0).mean() * 100), 1),
        "population_coverage": round(float(df.loc[df.pred <= tm.MODERATE_MAX, "population"].sum() / df.population.sum() * 100), 1),
        "r2": m["r2"], "synthetic": m["synthetic"],
        "pop_fac": {"labels": list(pop_fac.index.astype(str)), "values": [num(float(v)) for v in pop_fac.values]},
        "dist_time": [{"x": float(a), "y": float(b)} for a, b in zip(s.distance_km, s.pred)],
        "categories": {k: int(counts.get(k, 0)) for k in ["Good", "Moderate", "Poor"]},
        "transport": {"labels": [k for k in tm.LEVELS["transport_availability"] if k in tr.index],
                      "values": [float(tr[k]) for k in tm.LEVELS["transport_availability"] if k in tr.index],
                      "public_labels": [f"Public transport: {k}" for k in pub.index], "public_values": [float(v) for v in pub.values]}})

@app.get("/api/villages")
def api_villages():
    df = dataset()
    cols = [c for c in ["village", "lat", "lon", "population", "distance_km", "facilities_nearby", "doctors",
                        "road_condition", "transport_availability", "public_transport", "pred", "category"] if c in df.columns]
    out = df[cols].astype(object).where(df[cols].notna(), None)
    return jsonify(out.to_dict("records"))

@app.get("/api/facilities")
def api_facilities():
    if not os.path.exists(tm.FACILITIES):
        return jsonify([])
    return jsonify(pd.read_csv(tm.FACILITIES).to_dict("records"))

@app.post("/api/predict")
def api_predict():
    data = request.get_json(silent=True) or {}
    inp, err = validate(data)
    if err:
        return jsonify({"ok": False, "errors": err}), 400
    try:
        mins, row = predict_one(inp)
        cat = category(mins)
        clean = {k: num(v) for k, v in inp.items()}
        with db() as c:
            c.execute("INSERT INTO predictions(village,inputs,predicted_minutes,category,created_at) VALUES(?,?,?,?,?)",
                      (str(data.get("village", ""))[:80] or "Unnamed", json.dumps(clean), round(mins, 1), cat,
                       dt.datetime.now().isoformat(timespec="seconds")))
        return jsonify({"ok": True, "minutes": round(mins, 1), "category": cat, "factors": contributions(row)[:6],
                        "recommendations": recommend(inp, mins), "intercept_note": "Contributions are relative to the average village in the training data.",
                        "synthetic": metrics()["synthetic"]})
    except Exception as e:  # pragma: no cover
        return jsonify({"ok": False, "errors": [f"Prediction failed: {e}"]}), 500

@app.post("/api/simulate")
def api_simulate():
    d = request.get_json(silent=True) or {}
    base, err = validate(d.get("base", {}))
    if err:
        return jsonify({"ok": False, "errors": err}), 400
    def run(label, **chg):
        s = dict(base)
        s["facilities_nearby"] += chg.pop("add_fac", 0); s["doctors"] += chg.pop("add_doc", 0)
        if chg.get("distance_km") is not None: s["distance_km"] = min(s["distance_km"], chg["distance_km"])
        for k in ("road_condition", "transport_availability", "public_transport"):
            if chg.get(k): s[k] = chg[k]
        m, _ = predict_one(s)
        return {"label": label, "minutes": round(m, 1), "category": category(m)}
    c = d.get("custom", {})
    try:
        cd = float(c["distance_km"]) if c.get("distance_km") not in (None, "") else None
        custom = dict(add_fac=int(c.get("add_fac") or 0), add_doc=int(c.get("add_doc") or 0), distance_km=cd,
                      road_condition=c.get("road_condition"), transport_availability=c.get("transport_availability"),
                      public_transport=c.get("public_transport"))
    except (TypeError, ValueError):
        return jsonify({"ok": False, "errors": ["Scenario values must be numbers."]}), 400
    base_min, _ = predict_one(base)
    res = [{"label": "Current situation", "minutes": round(base_min, 1), "category": category(base_min)},
           run("New healthcare centre (3 km away)", add_fac=1, add_doc=2, distance_km=3),
           run("Better transport", transport_availability="High", public_transport="Yes"),
           run("Better roads", road_condition="Good"),
           run("All improvements", add_fac=1, add_doc=2, distance_km=3, transport_availability="High", public_transport="Yes", road_condition="Good"),
           run("Your custom scenario", **custom)]
    return jsonify({"ok": True, "scenarios": res, "note": "Scenario simulations from a statistical model - not guaranteed real-world outcomes."})

@app.post("/api/compare")
def api_compare():
    names = (request.get_json(silent=True) or {}).get("villages", [])
    if not isinstance(names, list) or not 2 <= len(names) <= 5:
        return jsonify({"ok": False, "errors": ["Select between 2 and 5 villages."]}), 400
    df = dataset(); sub = df[df.village.isin(names)]
    if len(sub) < 2:
        return jsonify({"ok": False, "errors": ["Villages not found in dataset."]}), 400
    cols = ["village", "distance_km", "population", "facilities_nearby", "doctors", "pred", "category"]
    return jsonify({"ok": True, "rows": sub[cols].astype(object).where(sub[cols].notna(), None).to_dict("records")})

@app.get("/api/metrics")
def api_metrics():
    m = metrics(); m["thresholds"] = {"good": tm.GOOD_MAX, "moderate": tm.MODERATE_MAX}
    return jsonify(m)

@app.get("/api/dataset")
def api_dataset():
    df = dataset(); page_no = max(int(request.args.get("page", 1)), 1); size = 15
    raw = pd.read_csv(metrics()["dataset_path"] if os.path.exists(metrics()["dataset_path"]) else tm.DATA)
    part = raw.iloc[(page_no - 1) * size: page_no * size]
    return jsonify({"columns": list(raw.columns), "rows": part.astype(object).where(part.notna(), None).to_dict("records"),
                    "total": int(len(raw)), "pages": int(np.ceil(len(raw) / size)), "page": page_no,
                    "missing": {c: int(v) for c, v in raw.isna().sum().items() if v > 0},
                    "source": os.path.basename(metrics()["dataset_path"]), "synthetic": metrics()["synthetic"]})

@app.get("/download/sample")
def download_sample():
    tm.ensure_sample()
    return send_file(tm.DATA, as_attachment=True, download_name="healthcare_data_sample.csv")

@app.post("/api/upload")
def api_upload():
    f = request.files.get("file")
    if not f or not f.filename.lower().endswith(".csv"):
        return jsonify({"ok": False, "errors": ["Please choose a .csv file."]}), 400
    try:
        df = pd.read_csv(f)
    except Exception:
        return jsonify({"ok": False, "errors": ["The file could not be read as CSV."]}), 400
    missing = [c for c in tm.FEATURES + [tm.TARGET] if c not in df.columns]
    if missing:
        return jsonify({"ok": False, "errors": ["Missing required columns: " + ", ".join(missing)]}), 400
    valid = tm.clean(df)
    if len(valid) < 30:
        return jsonify({"ok": False, "errors": [f"Only {len(valid)} valid rows found; at least 30 are needed."]}), 400
    df.to_csv(UPLOAD, index=False)
    return jsonify({"ok": True, "rows": int(len(df)), "valid_rows": int(len(valid)), "dropped": int(len(df) - len(valid)),
                    "missing": {c: int(v) for c, v in df[tm.FEATURES].isna().sum().items() if v > 0},
                    "message": "Valid dataset saved. Missing values will be filled automatically (median / most frequent)."})

@app.post("/api/retrain")
def api_retrain():
    src = (request.get_json(silent=True) or {}).get("source", "sample")
    path = UPLOAD if src == "uploaded" else tm.DATA
    if not os.path.exists(path):
        return jsonify({"ok": False, "errors": ["No uploaded dataset found."]}), 400
    try:
        m = tm.train(path)
    except Exception as e:
        return jsonify({"ok": False, "errors": [str(e)]}), 400
    reset_cache()
    return jsonify({"ok": True, "r2": m["r2"], "mae": m["mae"], "rmse": m["rmse"]})

@app.post("/api/feedback")
def api_feedback():
    d = request.get_json(silent=True) or {}
    name, email, msg = (str(d.get(k, "")).strip() for k in ("name", "email", "message"))
    err = []
    if not 2 <= len(name) <= 80: err.append("Please enter your name (2-80 characters).")
    if "@" not in email or "." not in email.split("@")[-1] or len(email) > 120: err.append("Please enter a valid email address.")
    if not 5 <= len(msg) <= 1000: err.append("Feedback must be 5-1000 characters.")
    if err:
        return jsonify({"ok": False, "errors": err}), 400
    with db() as c:
        c.execute("INSERT INTO feedback(name,email,message,created_at) VALUES(?,?,?,?)",
                  (name, email, msg, dt.datetime.now().isoformat(timespec="seconds")))
    return jsonify({"ok": True, "message": "Thank you! Your feedback has been saved."})

@app.errorhandler(413)
def too_big(e):
    return jsonify({"ok": False, "errors": ["File too large (max 5 MB)."]}), 413

init_db()
if __name__ == "__main__":
    bundle()
    app.run(debug=True)
