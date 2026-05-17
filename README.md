# 🌤️ AtmosAI — Intelligent Weather Prediction System (v2)

Random Forest ML + Rule-Based Validation + OpenWeather API + Email Alerts + JSON Logging

---

## Quick Start

```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. Copy the config template and fill in your keys
cp .env.example .env
# Edit .env with your OpenWeather API key and Gmail credentials

# 3. Run
python app.py

# 4. Open browser
http://localhost:5000
```

---

## .env Setup (All Secrets Go Here)

```env
OPENWEATHER_API_KEY=your_key_here       # from openweathermap.org/api
GMAIL_USER=you@gmail.com                # your Gmail address
GMAIL_APP_PASSWORD=xxxx xxxx xxxx xxxx # Gmail App Password (NOT your login password)
ALERT_RECIPIENTS=you@gmail.com,other@example.com
SECRET_KEY=some-random-string
```

---

## Gmail App Password — Step by Step

1. Go to https://myaccount.google.com
2. Click **Security** in the left sidebar
3. Under "How you sign in to Google" → enable **2-Step Verification** (required)
4. Go back to Security → scroll down → click **App Passwords**
5. Select app: **Mail** | Device: **Other** → type `AtmosAI` → click **Generate**
6. Copy the 16-character password (format: `xxxx xxxx xxxx xxxx`)
7. Paste it into `.env` as `GMAIL_APP_PASSWORD` (spaces are fine or remove them)

---

## Project Structure

```
Weather_Project/
├── app.py                  ← Flask bridge (DO NOT add ML logic here)
├── preprocess.py           ← Your data cleaning pipeline
├── train_model.py          ← Your Random Forest training
├── predict.py              ← Your prediction logic
├── visualize.py            ← Your chart data functions
├── weather.csv             ← Raw training dataset
├── weather_log.json        ← Auto-appended prediction log
├── .env.example            ← Config template (copy to .env)
├── .env                    ← Your secrets (DO NOT commit to Git)
├── requirements.txt
├── templates/
│   └── index.html
└── static/
    ├── css/style.css
    └── js/script.js
```

---

## API Endpoints

| Method | Route | Description |
|--------|-------|-------------|
| GET | `/` | Web UI |
| POST | `/get_weather_city` | Fetch by city name → predict → log |
| POST | `/get_weather_location` | Fetch by GPS → predict → log |
| POST | `/predict` | Manual input → predict → log |
| POST | `/send_email` | Send HTML weather alert email |
| GET | `/weather_log` | Read weather_log.json (newest first) |
| GET | `/charts` | Chart data from visualize.py |
| POST | `/train` | Re-run preprocess.py + train_model.py |

### POST /get_weather_city
```json
{ "city": "Chennai" }
```
Returns: city, temperature, humidity, pressure, wind_speed, rain_mm,
         condition (ML), rule_condition, predictions_agree, alerts, timestamp

### POST /predict (manual sliders)
```json
{ "temperature": 25.0, "humidity": 80, "pressure": 1007, "rain_mm": 0, "wind_speed": 2.5 }
```

### POST /send_email
```json
{
  "condition": "Rainy",
  "location": "Chennai, IN",
  "timestamp": "2025-08-09 14:30:00",
  "params": { "temperature": 23, "humidity": 95, "pressure": 1006, "wind_speed": 2.1, "rain_mm": 1.2 },
  "rule_condition": "Rainy",
  "confidence": 91.4,
  "to_emails": ["recipient@example.com"]
}
```

---

## Rule-Based Logic

Runs alongside the ML model for validation:

```
IF rain_mm > 0        → Rainy
ELIF wind_speed > 4   → Stormy
ELIF humidity > 80    → Cloudy
ELSE                  → Sunny
```

The UI shows a badge indicating whether ML and rules agree (✅) or differ (⚠️).

---

## weather_log.json Format

Each entry appended automatically on every prediction:

```json
{
  "timestamp":       "2025-08-09 14:30:00",
  "location":        "Chennai, IN",
  "temperature_c":   23.5,
  "humidity_pct":    95,
  "pressure_hpa":    1006,
  "wind_speed_ms":   2.1,
  "rain_mm":         1.2,
  "ml_prediction":   "Rainy",
  "rule_prediction": "Rainy"
}
```

---

## Email Alert Subjects

| Condition | Subject |
|-----------|---------|
| Sunny | ☀️ Clear Weather Notification — AtmosAI |
| Rainy | 🌧️ Rain Alert — AtmosAI |
| Cloudy | ☁️ Cloud Alert — AtmosAI |
| Stormy | ⛈️ STORM WARNING — AtmosAI |

---

## Troubleshooting

**City/Auto modes show "API key not configured"**
→ Set `OPENWEATHER_API_KEY` in `.env` and restart `python app.py`

**Gmail auth failed**
→ Use an App Password (not your Gmail login password). 2-Step Verification must be on.

**rain_mm is always 0.0**
→ Normal — OpenWeatherMap only includes `rain` key when it's actually raining. Zero is correct for dry weather.

**Model not found on startup**
→ `app.py` trains automatically. If it fails, run `python preprocess.py` then `python train_model.py` manually first.
