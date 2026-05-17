# visualize.py — Visualization Module
# Preserves original logic from data_visualisation.py
# Returns chart data as JSON-serialisable dicts for the web frontend.

import pandas as pd
import os


# ── helpers ──────────────────────────────────────────────────────────────────

def _load(csv="weather_final_data.csv"):
    if not os.path.exists(csv):
        raise FileNotFoundError(f"{csv} not found.")
    return pd.read_csv(csv)


def _load_pre(csv="preprocessed_weather_data.csv"):
    if not os.path.exists(csv):
        raise FileNotFoundError(f"{csv} not found. Run preprocess.py first.")
    return pd.read_csv(csv)


# ── public API ────────────────────────────────────────────────────────────────

def condition_distribution():
    """
    Weather Condition Distribution (pie / doughnut).
    Returns: {labels: [...], values: [...]}
    """
    data = _load_pre()
    label_map = {0: "Cloudy", 1: "Rainy", 2: "Stormy", 3: "Sunny"}
    counts = data['Weather Condition'].value_counts().sort_index()
    return {
        "labels": [label_map.get(i, str(i)) for i in counts.index],
        "values": counts.tolist()
    }


def feature_importance():
    """
    Feature Importance from trained Random Forest.
    Returns: {features: [...], importance: [...]}
    """
    import joblib
    if not os.path.exists("weather_model.pkl"):
        raise FileNotFoundError("weather_model.pkl not found. Train model first.")
    data  = _load_pre()
    model = joblib.load("weather_model.pkl")
    features   = data.drop('Weather Condition', axis=1).columns.tolist()
    importance = model.feature_importances_.tolist()
    return {"features": features, "importance": importance}


def humidity_vs_condition():
    """
    Humidity vs Weather Condition scatter data.
    Returns: {conditions: {<label>: [humidity, ...]}, ...}
    """
    data = _load()
    result = {}
    for condition in data['Weather Condition'].unique():
        subset = data[data['Weather Condition'] == condition]
        result[condition] = subset['humidity'].tolist()
    return result


def wind_vs_condition():
    """Wind Speed vs Weather Condition."""
    data = _load()
    result = {}
    for condition in data['Weather Condition'].unique():
        subset = data[data['Weather Condition'] == condition]
        result[condition] = subset['wind_speed'].tolist()
    return result


def temperature_vs_condition():
    """Temperature vs Weather Condition."""
    data = _load()
    result = {}
    for condition in data['Weather Condition'].unique():
        subset = data[data['Weather Condition'] == condition]
        result[condition] = subset['temperature'].tolist()
    return result


def rain_vs_condition():
    """Rainfall vs Weather Condition."""
    data = _load()
    result = {}
    for condition in data['Weather Condition'].unique():
        subset = data[data['Weather Condition'] == condition]
        result[condition] = subset['rain_mm_1min'].tolist()
    return result


def get_all_charts():
    """
    Convenience wrapper — returns all available chart data as one dict.
    app.py calls this for the /charts endpoint.
    """
    charts = {}
    try: charts["condition_distribution"] = condition_distribution()
    except Exception as e: charts["condition_distribution"] = {"error": str(e)}

    try: charts["feature_importance"] = feature_importance()
    except Exception as e: charts["feature_importance"] = {"error": str(e)}

    try: charts["humidity_vs_condition"] = humidity_vs_condition()
    except Exception as e: charts["humidity_vs_condition"] = {"error": str(e)}

    try: charts["wind_vs_condition"] = wind_vs_condition()
    except Exception as e: charts["wind_vs_condition"] = {"error": str(e)}

    try: charts["temperature_vs_condition"] = temperature_vs_condition()
    except Exception as e: charts["temperature_vs_condition"] = {"error": str(e)}

    try: charts["rain_vs_condition"] = rain_vs_condition()
    except Exception as e: charts["rain_vs_condition"] = {"error": str(e)}

    return charts


if __name__ == "__main__":
    # Quick CLI smoke-test
    import json
    data = get_all_charts()
    for k, v in data.items():
        print(f"\n── {k} ──")
        if "error" in v:
            print("  ERROR:", v["error"])
        else:
            print(json.dumps(v, indent=2)[:300], "...")
