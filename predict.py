# predict.py — Prediction Module
# Preserves original logic from prediction.py

import pandas as pd
import numpy as np
import joblib
import os
from datetime import datetime


# Label mapping — same as training
LABEL_MAP = {0: "Cloudy", 1: "Rainy", 2: "Stormy", 3: "Sunny"}


def _load_artifacts():
    """Load model, scaler, and verify they exist."""
    for f in ("weather_model.pkl", "scaler.pkl"):
        if not os.path.exists(f):
            raise FileNotFoundError(
                f"{f} not found. Run preprocess.py and train_model.py first."
            )
    model  = joblib.load("weather_model.pkl")
    scaler = joblib.load("scaler.pkl")
    return model, scaler


def _cyclic(value, period):
    """Return (sin, cos) cyclic encoding for a value."""
    return (
        np.sin(2 * np.pi * value / period),
        np.cos(2 * np.pi * value / period),
    )


def predict(temperature, humidity, pressure, rain_mm, wind_speed,
            year=None, hour=None, day=None, month=None):
    """
    Predict weather condition from sensor inputs.

    Parameters
    ----------
    temperature  : float  — °C
    humidity     : float  — %
    pressure     : float  — hPa
    rain_mm      : float  — mm / 1 min
    wind_speed   : float  — m/s
    year/hour/day/month : int (optional — defaults to current time)

    Returns
    -------
    dict with keys:
        condition   : str   — Cloudy / Rainy / Stormy / Sunny
        confidence  : float — 0-100
        probabilities : dict[str, float]
        feature_importances : dict[str, float]
    """

    model, scaler = _load_artifacts()

    # Default time to now
    now = datetime.now()
    if year  is None: year  = now.year
    if hour  is None: hour  = now.hour
    if day   is None: day   = now.day
    if month is None: month = now.month

    # Cyclic time encoding
    hour_sin,  hour_cos  = _cyclic(hour,  24)
    day_sin,   day_cos   = _cyclic(day,   31)
    month_sin, month_cos = _cyclic(month, 12)

    # Build input DataFrame — same column order as training
    input_data = pd.DataFrame([[
        temperature, humidity, pressure, rain_mm, wind_speed, year,
        hour_sin, hour_cos,
        day_sin,  day_cos,
        month_sin, month_cos
    ]], columns=[
        'temperature', 'humidity', 'pressure', 'rain_mm_1min', 'wind_speed', 'year',
        'hour_sin', 'hour_cos',
        'day_sin',  'day_cos',
        'month_sin', 'month_cos'
    ])

    # Scale
    input_scaled = pd.DataFrame(
        scaler.transform(input_data),
        columns=input_data.columns
    )

    # Predict
    pred        = model.predict(input_scaled)[0]
    proba       = model.predict_proba(input_scaled)[0]
    condition   = LABEL_MAP[pred]
    confidence  = round(float(proba[pred]) * 100, 1)

    # Build probability dict
    probabilities = {
        LABEL_MAP[i]: round(float(p) * 100, 1)
        for i, p in enumerate(proba)
    }

    # Feature importances
    feature_importances = {
        col: round(float(imp), 4)
        for col, imp in zip(input_data.columns, model.feature_importances_)
    }

    return {
        "condition":           condition,
        "confidence":          confidence,
        "probabilities":       probabilities,
        "feature_importances": feature_importances,
    }


if __name__ == "__main__":
    # Interactive CLI — mirrors original prediction.py
    print("=== AtmosAI Weather Prediction ===")
    temperature = float(input("Enter Temperature (°C): "))
    humidity    = float(input("Enter Humidity (%): "))
    pressure    = float(input("Enter Pressure (hPa): "))
    rain_mm     = float(input("Enter Rain (mm): "))
    wind_speed  = float(input("Enter Wind Speed (m/s): "))
    hour        = int(input("Enter Hour (0-23): "))
    day         = int(input("Enter Day (1-31): "))
    month       = int(input("Enter Month (1-12): "))
    year        = int(input("Enter Year: "))

    result = predict(temperature, humidity, pressure, rain_mm, wind_speed,
                     year=year, hour=hour, day=day, month=month)

    print(f"\n🌤️  Predicted Weather: {result['condition']}")
    print(f"    Confidence       : {result['confidence']}%")
    print(f"    Probabilities    : {result['probabilities']}")
