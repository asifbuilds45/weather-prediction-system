# ═══════════════════════════════════════════════════════════════════════════════
#  app.py  —  AtmosAI Flask Bridge
#  Calls: preprocess.py | train_model.py | predict.py | visualize.py
#  New:   OpenWeather API | JSON logging | Email alerts | Rule-based validation
# ═══════════════════════════════════════════════════════════════════════════════

import os
import json
import smtplib
import requests
from datetime import datetime
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from flask import Flask, render_template, request, jsonify, session

# ── Load .env if present (pip install python-dotenv) ─────────────────────────
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass   # dotenv optional; use real env vars in production

# ── Import our core modules (DO NOT MODIFY THESE) ────────────────────────────
import preprocess
import train_model
import predict as predictor
import visualize

# ═══════════════════════════════════════════════════════════════════════════════
#  CONFIGURATION  —  all secrets come from environment variables
#  Set them in a ".env" file (see .env.example) or in your OS environment.
# ═══════════════════════════════════════════════════════════════════════════════

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "atmosai-dev-secret-change-me")

# ── OpenWeatherMap API Key ────────────────────────────────────────────────────
# Place your key in .env:  OPENWEATHER_API_KEY=abc123...
OWM_KEY = os.environ.get("OPENWEATHER_API_KEY", "")

# ── Gmail SMTP credentials ────────────────────────────────────────────────────
# Place in .env:  GMAIL_USER=you@gmail.com  GMAIL_APP_PASSWORD=xxxx xxxx xxxx xxxx
GMAIL_USER     = os.environ.get("GMAIL_USER", "")
GMAIL_PASSWORD = os.environ.get("GMAIL_APP_PASSWORD", "")

# ── Alert recipients ──────────────────────────────────────────────────────────
# Place in .env:  ALERT_RECIPIENTS=a@example.com,b@example.com
_recipients_raw  = os.environ.get("ALERT_RECIPIENTS", "")
ALERT_RECIPIENTS = [r.strip() for r in _recipients_raw.split(",") if r.strip()]

# ── JSON log file ─────────────────────────────────────────────────────────────
WEATHER_LOG = os.path.join(os.path.dirname(os.path.abspath(__file__)), "weather_log.json")

# ═══════════════════════════════════════════════════════════════════════════════
#  STARTUP  —  auto-train if model not found
# ═══════════════════════════════════════════════════════════════════════════════

def _ensure_model():
    if not os.path.exists("weather_model.pkl"):
        print("[AtmosAI] No model found — running preprocessing + training...")
        if not os.path.exists("preprocessed_weather_data.csv"):
            preprocess.preprocess(csv_path="weather.csv")
        train_model.train()
        print("[AtmosAI] Model ready.")

_ensure_model()

# ═══════════════════════════════════════════════════════════════════════════════
#  RULE-BASED LOGIC  (runs alongside ML for validation + alerts)
# ═══════════════════════════════════════════════════════════════════════════════

def rule_based_condition(rain_mm, wind_speed, humidity):
    """
    IF rain_mm > 0        -> Rainy
    ELIF wind_speed > 4   -> Stormy
    ELIF humidity > 80    -> Cloudy
    ELSE                  -> Sunny
    """
    if rain_mm > 0:
        return "Rainy"
    elif wind_speed > 4:
        return "Stormy"
    elif humidity > 80:
        return "Cloudy"
    else:
        return "Sunny"

# ═══════════════════════════════════════════════════════════════════════════════
#  ALERT BUILDER  —  triggers for all 4 conditions
# ═══════════════════════════════════════════════════════════════════════════════

def _build_alerts(condition, humidity, wind_speed, rain_mm):
    alerts = []
    if condition == "Sunny":
        alerts.append({"severity": "success", "icon": "☀️",
                        "title": "Clear Weather",
                        "message": "Pleasant conditions. Great time to go outside!"})
    if condition == "Cloudy":
        alerts.append({"severity": "info", "icon": "☁️",
                        "title": "Cloud Alert",
                        "message": f"Overcast sky. Humidity at {humidity}%."})
    if condition == "Rainy":
        msg = f"Rainfall at {rain_mm} mm/min."
        if rain_mm > 3.0:
            msg += " Risk of flooding — stay indoors."
        alerts.append({"severity": "warning", "icon": "🌧️",
                        "title": "Rain Alert", "message": msg})
    if condition == "Stormy":
        alerts.append({"severity": "critical", "icon": "⛈️",
                        "title": "Storm Warning",
                        "message": "Dangerous conditions. Avoid outdoor activity."})
    if wind_speed > 4.0 and condition != "Stormy":
        alerts.append({"severity": "warning", "icon": "💨",
                        "title": "High Wind Speed",
                        "message": f"Wind at {wind_speed} m/s. Secure loose objects."})
    return alerts

# ═══════════════════════════════════════════════════════════════════════════════
#  HEAT INDEX
# ═══════════════════════════════════════════════════════════════════════════════

def _heat_index(temp, humidity):
    try:
        T  = temp * 9 / 5 + 32
        R  = humidity
        HI = (-42.379 + 2.04901523*T + 10.14333127*R
              - 0.22475541*T*R - 0.00683783*T*T
              - 0.05481717*R*R + 0.00122874*T*T*R
              + 0.00085282*T*R*R - 0.00000199*T*T*R*R)
        return round((HI - 32) * 5 / 9, 1)
    except Exception:
        return temp

# ═══════════════════════════════════════════════════════════════════════════════
#  JSON WEATHER LOGGER  —  append mode, never overwrites
# ═══════════════════════════════════════════════════════════════════════════════

def _log_weather(location, temperature, humidity, pressure,
                 wind_speed, rain_mm, ml_condition, rule_condition):
    entry = {
        "timestamp":       datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "location":        location,
        "temperature_c":   temperature,
        "humidity_pct":    humidity,
        "pressure_hpa":    pressure,
        "wind_speed_ms":   wind_speed,
        "rain_mm":         rain_mm,
        "ml_prediction":   ml_condition,
        "rule_prediction": rule_condition,
    }
    if os.path.exists(WEATHER_LOG):
        try:
            with open(WEATHER_LOG, "r") as f:
                log = json.load(f)
        except (json.JSONDecodeError, IOError):
            log = []
    else:
        log = []
    log.append(entry)
    with open(WEATHER_LOG, "w") as f:
        json.dump(log, f, indent=2)
    return entry

# ═══════════════════════════════════════════════════════════════════════════════
#  OPENWEATHERMAP FETCHER  (shared by city + location routes)
# ═══════════════════════════════════════════════════════════════════════════════

def _fetch_owm(params: dict):
    if not OWM_KEY:
        raise ValueError(
            "OpenWeather API key not configured. "
            "Add OPENWEATHER_API_KEY=your_key to your .env file."
        )
    params["appid"] = OWM_KEY
    params["units"] = "metric"
    r = requests.get("https://api.openweathermap.org/data/2.5/weather",
                     params=params, timeout=8)
    if r.status_code == 401:
        raise ValueError("Invalid API key. Double-check OPENWEATHER_API_KEY in .env.")
    if r.status_code == 404:
        raise ValueError(f"City not found: '{params.get('q', '')}'. Check the spelling.")
    if r.status_code != 200:
        raise ValueError(r.json().get("message", f"API error {r.status_code}"))

    data = r.json()

    # rain_mm — handle missing key gracefully
    rain_raw = data.get("rain", {})
    rain_mm  = rain_raw.get("1h", rain_raw.get("3h", 0.0))
    rain_mm  = round(float(rain_mm) / 60, 3)   # mm/h → mm/min

    return {
        "city":        data["name"],
        "country":     data["sys"]["country"],
        "lat":         data["coord"]["lat"],
        "lon":         data["coord"]["lon"],
        "temperature": round(float(data["main"]["temp"]), 1),
        "feels_like":  round(float(data["main"]["feels_like"]), 1),
        "humidity":    int(data["main"]["humidity"]),
        "pressure":    int(data["main"]["pressure"]),
        "wind_speed":  round(float(data["wind"]["speed"]), 2),
        "rain_mm":     rain_mm,
        "description": data["weather"][0]["description"].title(),
        "icon_code":   data["weather"][0]["icon"],
    }

# ═══════════════════════════════════════════════════════════════════════════════
#  EMAIL SYSTEM  —  Gmail SMTP, HTML emails for all 4 conditions
# ═══════════════════════════════════════════════════════════════════════════════

_EMAIL_SUBJECTS = {
    "Sunny":  "☀️ Clear Weather Notification — AtmosAI",
    "Rainy":  "🌧️ Rain Alert — AtmosAI",
    "Cloudy": "☁️ Cloud Alert — AtmosAI",
    "Stormy": "⛈️ STORM WARNING — AtmosAI",
}
_EMAIL_COLORS = {
    "Sunny": "#fda085", "Rainy": "#4facfe",
    "Cloudy": "#89d4cf", "Stormy": "#4286f4",
}

def _build_email_html(condition, location, timestamp, params, rule_condition, confidence):
    color = _EMAIL_COLORS.get(condition, "#667eea")
    agree = condition == rule_condition
    validation_note = (
        "✅ ML model and rule-based logic agree on this prediction."
        if agree else
        f"⚠️ ML predicted <strong>{condition}</strong>; "
        f"rule-based logic predicted <strong>{rule_condition}</strong>. "
        "Review parameters carefully."
    )
    return f"""<!DOCTYPE html><html><head><meta charset="utf-8"></head>
<body style="margin:0;padding:0;font-family:Arial,sans-serif;background:#f4f4f4;">
<table width="100%" cellpadding="0" cellspacing="0">
<tr><td align="center" style="padding:30px 10px;">
<table width="600" style="background:#fff;border-radius:12px;overflow:hidden;
       box-shadow:0 4px 24px rgba(0,0,0,0.12);max-width:600px;">
<tr><td style="background:{color};padding:36px 32px;text-align:center;">
  <h1 style="margin:0;color:#fff;font-size:30px;font-weight:800;">🌤️ AtmosAI</h1>
  <p  style="margin:6px 0 0;color:rgba(255,255,255,0.9);font-size:15px;">
     Intelligent Weather Prediction System</p>
</td></tr>
<tr><td style="padding:32px 32px 0;text-align:center;">
  <div style="display:inline-block;background:{color}22;border:2px solid {color};
       border-radius:50px;padding:12px 32px;">
    <span style="color:{color};font-size:24px;font-weight:700;">{condition}</span>
  </div>
  <p style="color:#888;font-size:14px;margin:12px 0 0;">
    📍 {location} &nbsp;|&nbsp; 🕐 {timestamp}</p>
</td></tr>
<tr><td style="padding:24px 32px;">
  <h3 style="color:#333;font-size:15px;margin:0 0 12px;
       border-bottom:2px solid #f0f0f0;padding-bottom:8px;">Weather Parameters</h3>
  <table width="100%" style="border-collapse:collapse;font-size:14px;">
    <tr style="background:#fafafa;">
      <td style="padding:10px 12px;color:#666;">🌡️ Temperature</td>
      <td style="padding:10px 12px;color:#222;font-weight:600;">{params.get('temperature','—')}°C</td>
      <td style="padding:10px 12px;color:#666;">💧 Humidity</td>
      <td style="padding:10px 12px;color:#222;font-weight:600;">{params.get('humidity','—')}%</td>
    </tr>
    <tr>
      <td style="padding:10px 12px;color:#666;">💨 Wind Speed</td>
      <td style="padding:10px 12px;color:#222;font-weight:600;">{params.get('wind_speed','—')} m/s</td>
      <td style="padding:10px 12px;color:#666;">⏱️ Pressure</td>
      <td style="padding:10px 12px;color:#222;font-weight:600;">{params.get('pressure','—')} hPa</td>
    </tr>
    <tr style="background:#fafafa;">
      <td style="padding:10px 12px;color:#666;">🌧️ Rainfall</td>
      <td style="padding:10px 12px;color:#222;font-weight:600;">{params.get('rain_mm','0')} mm/min</td>
      <td style="padding:10px 12px;color:#666;">🤖 ML Confidence</td>
      <td style="padding:10px 12px;color:#222;font-weight:600;">{confidence}%</td>
    </tr>
  </table>
</td></tr>
<tr><td style="padding:0 32px 28px;">
  <div style="background:#f8f9fa;border-left:4px solid {color};border-radius:0 8px 8px 0;
       padding:12px 16px;font-size:13px;color:#555;">{validation_note}</div>
</td></tr>
<tr><td style="background:#f8f8f8;padding:18px 32px;text-align:center;border-top:1px solid #eee;">
  <p style="margin:0;color:#bbb;font-size:12px;">
    Sent automatically by AtmosAI · Random Forest ML + Rule-Based Validation<br>
    Do not reply to this email.</p>
</td></tr>
</table>
</td></tr>
</table>
</body></html>"""

def send_weather_email(condition, location, timestamp, params,
                       rule_condition, confidence, to_emails):
    if not GMAIL_USER or not GMAIL_PASSWORD:
        return False, ("Gmail not configured. "
                       "Set GMAIL_USER and GMAIL_APP_PASSWORD in .env.")
    recipients = to_emails if to_emails else ALERT_RECIPIENTS
    if not recipients:
        return False, "No recipient addresses. Set ALERT_RECIPIENTS in .env."

    subject   = _EMAIL_SUBJECTS.get(condition, "Weather Alert — AtmosAI")
    html_body = _build_email_html(condition, location, timestamp,
                                  params, rule_condition, confidence)
    msg             = MIMEMultipart("alternative")
    msg["Subject"]  = subject
    msg["From"]     = GMAIL_USER
    msg["To"]       = ", ".join(recipients)
    msg.attach(MIMEText(html_body, "html"))

    try:
        with smtplib.SMTP_SSL("smtp.gmail.com", 465) as server:
            server.login(GMAIL_USER, GMAIL_PASSWORD)
            server.sendmail(GMAIL_USER, recipients, msg.as_string())
        return True, f"Email sent to {', '.join(recipients)}"
    except smtplib.SMTPAuthenticationError:
        return False, ("Gmail authentication failed. "
                       "Use an App Password (not your regular password). "
                       "See .env.example for setup steps.")
    except smtplib.SMTPException as e:
        return False, f"SMTP error: {e}"
    except Exception as e:
        return False, f"Email error: {e}"

# ═══════════════════════════════════════════════════════════════════════════════
#  SHARED: run prediction pipeline + build response
# ═══════════════════════════════════════════════════════════════════════════════

def _process_and_respond(weather: dict):
    t   = weather["temperature"]
    h   = weather["humidity"]
    p   = weather["pressure"]
    r   = weather["rain_mm"]
    w   = weather["wind_speed"]
    loc = f"{weather['city']}, {weather['country']}"
    ts  = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    try:
        ml      = predictor.predict(t, h, p, r, w)
        ml_cond = ml["condition"]
        ml_conf = ml["confidence"]
        ml_prob = ml["probabilities"]
    except Exception as e:
        print(f"[predict.py] {e}")
        ml_cond, ml_conf, ml_prob = "Unknown", 0.0, {}

    rule_cond = rule_based_condition(r, w, h)

    try:
        _log_weather(loc, t, h, p, w, r, ml_cond, rule_cond)
    except Exception as e:
        print(f"[log] {e}")

    return jsonify({
        "success":             True,
        "city":                weather["city"],
        "country":             weather["country"],
        "location":            loc,
        "timestamp":           ts,
        "description":         weather.get("description", ""),
        "feels_like":          weather.get("feels_like", t),
        "icon_code":           weather.get("icon_code", ""),
        "temperature":         t,
        "humidity":            h,
        "pressure":            p,
        "wind_speed":          w,
        "rain_mm":             r,
        "heat_index":          _heat_index(t, h),
        "condition":           ml_cond,
        "confidence":          ml_conf,
        "class_probabilities": ml_prob,
        "rule_condition":      rule_cond,
        "predictions_agree":   ml_cond == rule_cond,
        "alerts":              _build_alerts(ml_cond, h, w, r),
    })

# ═══════════════════════════════════════════════════════════════════════════════
#  ROUTES
# ═══════════════════════════════════════════════════════════════════════════════

@app.route("/")
def index():
    return render_template("index.html")

# ── City-based weather fetch ──────────────────────────────────────────────────

@app.route("/get_weather_city", methods=["GET", "POST"])
def get_weather_city():
    try:
        if request.method == "POST":
            city = (request.get_json(force=True) or {}).get("city", "").strip()
        else:
            city = request.args.get("city", "").strip()
        if not city:
            return jsonify({"success": False, "error": "City name is required."}), 400
        weather = _fetch_owm({"q": city})
        return _process_and_respond(weather)
    except ValueError as e:
        return jsonify({"success": False, "error": str(e)}), 400
    except requests.Timeout:
        return jsonify({"success": False, "error": "API timed out. Try again."}), 504
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500

# ── GPS-based weather fetch ───────────────────────────────────────────────────

@app.route("/get_weather_location", methods=["GET", "POST"])
def get_weather_location():
    try:
        if request.method == "POST":
            body = request.get_json(force=True) or {}
            lat, lon = body.get("lat"), body.get("lon")
        else:
            lat = request.args.get("lat")
            lon = request.args.get("lon")
        if lat is None or lon is None:
            return jsonify({"success": False,
                            "error": "Latitude and longitude are required."}), 400
        weather = _fetch_owm({"lat": float(lat), "lon": float(lon)})
        return _process_and_respond(weather)
    except ValueError as e:
        return jsonify({"success": False, "error": str(e)}), 400
    except requests.Timeout:
        return jsonify({"success": False, "error": "API timed out. Try again."}), 504
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500

# ── Legacy /weather alias ─────────────────────────────────────────────────────

@app.route("/weather")
def weather_route():
    city = request.args.get("city")
    lat  = request.args.get("lat")
    lon  = request.args.get("lon")
    if city:
        return get_weather_city()
    elif lat and lon:
        return get_weather_location()
    return jsonify({"success": False, "error": "Provide city or lat/lon"}), 400

# ── Manual prediction (slider input) ─────────────────────────────────────────

@app.route("/predict", methods=["POST"])
def predict_route():
    try:
        body = request.get_json(force=True)
        t    = float(body["temperature"])
        h    = float(body["humidity"])
        p    = float(body["pressure"])
        r    = float(body["rain_mm"])
        w    = float(body["wind_speed"])

        ml        = predictor.predict(t, h, p, r, w)
        ml_cond   = ml["condition"]
        rule_cond = rule_based_condition(r, w, h)

        try:
            _log_weather("Manual Input", t, h, p, w, r, ml_cond, rule_cond)
        except Exception as e:
            print(f"[log] {e}")

        return jsonify({
            "success":             True,
            "condition":           ml_cond,
            "confidence":          ml["confidence"],
            "class_probabilities": ml["probabilities"],
            "rule_condition":      rule_cond,
            "predictions_agree":   ml_cond == rule_cond,
            "weather_data": {
                "temperature": t, "humidity": h, "pressure": p,
                "rain_mm": r, "wind_speed": w, "heat_index": _heat_index(t, h),
            },
            "alerts": _build_alerts(ml_cond, h, w, r),
        })
    except FileNotFoundError as e:
        return jsonify({"success": False, "error": str(e)}), 503
    except KeyError as e:
        return jsonify({"success": False, "error": f"Missing field: {e}"}), 400
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500

# ── Email alert endpoint ──────────────────────────────────────────────────────

@app.route("/send_email", methods=["POST"])
def send_email_route():
    try:
        body       = request.get_json(force=True) or {}
        condition  = body.get("condition", "Unknown")
        location   = body.get("location", "Unknown")
        timestamp  = body.get("timestamp", datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
        params     = body.get("params", {})
        rule_cond  = body.get("rule_condition", condition)
        confidence = body.get("confidence", 0)
        to_emails  = body.get("to_emails", [])

        if isinstance(to_emails, str):
            to_emails = [e.strip() for e in to_emails.split(",") if e.strip()]

        ok, msg = send_weather_email(condition, location, timestamp,
                                     params, rule_cond, confidence, to_emails)
        if ok:
            return jsonify({"success": True, "message": msg})
        return jsonify({"success": False, "error": msg}), 500
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500

# ── Legacy /send-alert alias ──────────────────────────────────────────────────

@app.route("/send-alert", methods=["POST"])
def send_alert_alias():
    return send_email_route()

# ── Weather log viewer ────────────────────────────────────────────────────────

@app.route("/weather_log")
def weather_log_route():
    try:
        if not os.path.exists(WEATHER_LOG):
            return jsonify({"success": True, "log": [], "count": 0})
        with open(WEATHER_LOG, "r") as f:
            log = json.load(f)
        return jsonify({"success": True, "log": list(reversed(log))[:100],
                        "count": len(log)})
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500

# ── Charts ────────────────────────────────────────────────────────────────────

@app.route("/charts")
def charts_route():
    try:
        return jsonify({"success": True, "charts": visualize.get_all_charts()})
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500

# ── Retrain ───────────────────────────────────────────────────────────────────

@app.route("/train", methods=["POST"])
def train_route():
    try:
        preprocess.preprocess(csv_path="weather.csv")
        _, acc, report = train_model.train()
        return jsonify({"success": True, "accuracy": round(acc * 100, 2),
                        "report": report})
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500

# ── Auth ──────────────────────────────────────────────────────────────────────

@app.route("/login", methods=["POST"])
def login_route():
    body     = request.get_json(force=True)
    email    = body.get("email", "").strip().lower()
    password = body.get("password", "")
    if not email or not password:
        return jsonify({"success": False, "error": "Missing credentials"}), 400
    session["user"] = {"email": email, "notifications_enabled": False,
                       "alert_email": email}
    return jsonify({"success": True, "email": email, "notifications_enabled": False})

@app.route("/logout", methods=["POST"])
def logout_route():
    session.pop("user", None)
    return jsonify({"success": True})

@app.route("/user/settings", methods=["POST"])
def user_settings_route():
    if "user" not in session:
        return jsonify({"success": False, "error": "Not logged in"}), 401
    body = request.get_json(force=True)
    session["user"]["notifications_enabled"] = body.get("notifications_enabled", False)
    session["user"]["alert_email"]           = body.get("alert_email", "")
    return jsonify({"success": True})

# ─────────────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    print("\n" + "=" * 62)
    print("  AtmosAI — Intelligent Weather Prediction System")
    print("=" * 62)
    print(f"  OpenWeather API : {'OK - City/Auto modes enabled' if OWM_KEY else 'NOT SET - add OPENWEATHER_API_KEY to .env'}")
    print(f"  Gmail SMTP      : {'OK - Email alerts enabled' if GMAIL_USER else 'NOT SET - add GMAIL_USER + GMAIL_APP_PASSWORD to .env'}")
    print(f"  Alert recipients: {', '.join(ALERT_RECIPIENTS) if ALERT_RECIPIENTS else 'None - add ALERT_RECIPIENTS to .env'}")
    print(f"  Weather log     : {WEATHER_LOG}")
    print("-" * 62)
    print("  Open: http://localhost:5000")
    print("=" * 62 + "\n")
    app.run(host="127.0.0.1", port=5000, debug=True, use_reloader=False)
