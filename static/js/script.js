/* ═══════════════════════════════════════════════════════════
   AtmosAI — Frontend JavaScript  (Enhanced)
   Features: City API, Auto-Location, Email Alerts, Weather Log
   ═══════════════════════════════════════════════════════════ */

// ─── State ────────────────────────────────────────────────────
const state = {
    mode: 'manual',
    historyData: { temp: [], hum: [], wind: [], labels: [] },
    prediction: null,
    user: null,
    charts: {},
    cityName: null,
    lastResult: null,       // full response for email / log
    emailSending: false,
};

const WEATHER_ICONS = { Sunny: '☀️', Cloudy: '⛅', Rainy: '🌧️', Stormy: '⛈️' };
const PROB_COLORS   = { Sunny: '#fda085', Cloudy: '#66a6ff', Rainy: '#00f2fe', Stormy: '#4286f4' };
const ALERT_CLASS   = { success: 'info', info: 'info', warning: 'warning', critical: 'danger' };

// ─── Init ──────────────────────────────────────────────────────
document.addEventListener('DOMContentLoaded', () => {
    initCharts();
    updateSliderFills();
    loadDistributionChart();
    loadWeatherLog();
});

// ─── Mode ──────────────────────────────────────────────────────
function setMode(mode) {
    state.mode = mode;
    document.querySelectorAll('.mode-btn').forEach(b => b.classList.remove('active'));
    const btn = document.getElementById('mode' + mode.charAt(0).toUpperCase() + mode.slice(1));
    if (btn) btn.classList.add('active');
    document.getElementById('cityInputSection').style.display = mode === 'city'   ? 'block' : 'none';
    document.getElementById('autoSection').style.display      = mode === 'auto'   ? 'block' : 'none';
    document.getElementById('paramSection').style.display     = mode === 'manual' ? 'flex'  : 'none';
    if (mode !== 'manual') state.cityName = null;
}

// ─── Slider Updates ────────────────────────────────────────────
const SLIDER_MAP = {
    temp:  { id: 'tempSlider',  valId: 'tempVal',  fmt: v => `${parseFloat(v).toFixed(1)}°C` },
    hum:   { id: 'humSlider',   valId: 'humVal',   fmt: v => `${v}%` },
    press: { id: 'pressSlider', valId: 'pressVal', fmt: v => `${parseFloat(v).toFixed(1)} hPa` },
    rain:  { id: 'rainSlider',  valId: 'rainVal',  fmt: v => `${parseFloat(v).toFixed(1)} mm` },
    wind:  { id: 'windSlider',  valId: 'windVal',  fmt: v => `${parseFloat(v).toFixed(1)} m/s` }
};

function updateSlider(key, value) {
    const { valId, fmt } = SLIDER_MAP[key];
    document.getElementById(valId).textContent = fmt(value);
    updateSliderFill(document.getElementById(SLIDER_MAP[key].id));
}
function updateSliderFills() {
    Object.values(SLIDER_MAP).forEach(({ id }) => updateSliderFill(document.getElementById(id)));
}
function updateSliderFill(el) {
    if (!el) return;
    const pct = ((el.value - el.min) / (el.max - el.min)) * 100;
    el.style.background = `linear-gradient(to right, rgba(255,255,255,0.7) ${pct}%, rgba(255,255,255,0.15) ${pct}%)`;
}
function getSliderValues() {
    return {
        temperature: parseFloat(document.getElementById('tempSlider').value),
        humidity:    parseFloat(document.getElementById('humSlider').value),
        pressure:    parseFloat(document.getElementById('pressSlider').value),
        rain_mm:     parseFloat(document.getElementById('rainSlider').value),
        wind_speed:  parseFloat(document.getElementById('windSlider').value)
    };
}
function setSliderValues(data) {
    const clamp = (v, min, max) => Math.min(max, Math.max(min, v));
    const map = {
        tempSlider: [data.temperature, 18, 34],
        humSlider:  [data.humidity, 58, 98],
        pressSlider:[data.pressure, 1005, 1009],
        rainSlider: [data.rain_mm, 0, 5],
        windSlider: [data.wind_speed, 0.8, 4.5]
    };
    Object.entries(map).forEach(([id, [val, min, max]]) => {
        const el = document.getElementById(id);
        if (el) el.value = clamp(val, min, max);
    });
    [['temp', data.temperature], ['hum', data.humidity], ['press', data.pressure],
     ['rain', data.rain_mm], ['wind', data.wind_speed]].forEach(([k, v]) => updateSlider(k, v));
}

// ═══════════════════════════════════════════════════════════════
//  CITY WEATHER — calls /get_weather_city
// ═══════════════════════════════════════════════════════════════

async function fetchCityWeather() {
    const city = document.getElementById('cityInput').value.trim();
    if (!city) { showToast('Please enter a city name', 'error'); return; }
    const info = document.getElementById('cityInfo');
    info.style.display = 'block';
    info.innerHTML = '<span>⏳ Fetching weather data...</span>';
    try {
        const res  = await fetch('/get_weather_city', {
            method:  'POST',
            headers: { 'Content-Type': 'application/json' },
            body:    JSON.stringify({ city })
        });
        const data = await res.json();
        if (!data.success) throw new Error(data.error);
        populateLiveData(data, info);
        state.lastResult = data;
        renderResult(data);
        addHistoryFromAPI(data);
        applyTheme(data.condition);
    } catch (err) {
        info.innerHTML = `<span style="color:#ff6b6b">⚠️ ${err.message}</span>`;
        showState('default');
    }
}

// ═══════════════════════════════════════════════════════════════
//  AUTO-LOCATION — uses navigator.geolocation → /get_weather_location
// ═══════════════════════════════════════════════════════════════

async function detectLocation() {
    const info = document.getElementById('locationInfo');
    info.style.display = 'block';
    info.innerHTML = '<span>📡 Detecting your location...</span>';

    if (!navigator.geolocation) {
        info.innerHTML = '<span style="color:#ff6b6b">⚠️ Geolocation not supported by your browser.</span>';
        return;
    }

    navigator.geolocation.getCurrentPosition(
        async pos => {
            const { latitude: lat, longitude: lon } = pos.coords;
            info.innerHTML = `<span>📡 Location detected (${lat.toFixed(3)}, ${lon.toFixed(3)}) — fetching weather...</span>`;
            try {
                const res  = await fetch('/get_weather_location', {
                    method:  'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body:    JSON.stringify({ lat, lon })
                });
                const data = await res.json();
                if (!data.success) throw new Error(data.error);
                populateLiveData(data, info);
                state.lastResult = data;
                renderResult(data);
                addHistoryFromAPI(data);
                applyTheme(data.condition);
            } catch (err) {
                info.innerHTML = `<span style="color:#ff6b6b">⚠️ ${err.message}</span>`;
                showState('default');
            }
        },
        err => {
            const msgs = {
                1: 'Location access denied. Please allow location in browser settings.',
                2: 'Location unavailable. Try City mode instead.',
                3: 'Location request timed out. Try again.'
            };
            info.innerHTML = `<span style="color:#ff6b6b">⚠️ ${msgs[err.code] || err.message}</span>`;
        },
        { timeout: 10000, enableHighAccuracy: false }
    );
}

// ── Populate city info card + sliders from live API data ───────
function populateLiveData(data, infoEl) {
    const ruleNote = data.predictions_agree
        ? `<span style="color:#4eff91;font-size:0.78rem">✅ ML + Rules agree</span>`
        : `<span style="color:#fda085;font-size:0.78rem">⚠️ ML: ${data.condition} | Rules: ${data.rule_condition}</span>`;

    infoEl.innerHTML = `
        <div class="city-name">📍 ${data.city}, ${data.country}</div>
        <div>${data.description} • Feels like ${data.feels_like}°C • ${data.timestamp}</div>
        <div>💧 ${data.humidity}% &nbsp; 💨 ${data.wind_speed} m/s &nbsp; ☔ ${data.rain_mm} mm/min</div>
        <div style="margin-top:6px">${ruleNote}</div>
    `;
    document.getElementById('paramSection').style.display = 'flex';
    setSliderValues({
        temperature: data.temperature,
        humidity:    data.humidity,
        pressure:    data.pressure,
        rain_mm:     data.rain_mm,
        wind_speed:  data.wind_speed
    });
    state.cityName = data.location || `${data.city}, ${data.country}`;
    showToast(`Loaded weather for ${data.city}`, 'success');
}

// ═══════════════════════════════════════════════════════════════
//  MANUAL PREDICTION — calls /predict
// ═══════════════════════════════════════════════════════════════

async function runPrediction() {
    const btn = document.getElementById('predictBtn');
    btn.classList.add('loading');
    document.getElementById('predictBtnContent').innerHTML =
        '<span class="spinner-ring" style="width:18px;height:18px;border-width:2px;display:inline-block;vertical-align:middle;margin-right:8px"></span> Analyzing...';

    showState('loading');
    await animateLoadingSteps();

    try {
        const params = getSliderValues();
        const res    = await fetch('/predict', {
            method:  'POST',
            headers: { 'Content-Type': 'application/json' },
            body:    JSON.stringify(params)
        });
        const data = await res.json();
        if (!data.success) throw new Error(data.error);

        // Normalise shape to match API response shape
        const normalised = {
            ...data,
            temperature: params.temperature,
            humidity:    params.humidity,
            pressure:    params.pressure,
            rain_mm:     params.rain_mm,
            wind_speed:  params.wind_speed,
            location:    'Manual Input',
            timestamp:   new Date().toLocaleString(),
        };
        state.prediction = normalised;
        state.lastResult  = normalised;
        renderResult(normalised);
        updateCharts(params);
        addHistory(normalised, params);
        applyTheme(data.condition);

    } catch (err) {
        showState('default');
        showToast(`Prediction failed: ${err.message}`, 'error');
    } finally {
        btn.classList.remove('loading');
        document.getElementById('predictBtnContent').innerHTML = '<span class="btn-icon">🧠</span> Predict Weather';
    }
}

function animateLoadingSteps() {
    return new Promise(resolve => {
        const steps = ['ls1', 'ls2', 'ls3', 'ls4'];
        steps.forEach(s => { const el = document.getElementById(s); if (el) el.className = 'load-step'; });
        document.getElementById(steps[0])?.classList.add('active');
        let i = 1;
        const interval = setInterval(() => {
            document.getElementById(steps[i - 1])?.classList.replace('active', 'done');
            if (i < steps.length) {
                document.getElementById(steps[i])?.classList.add('active');
                i++;
            } else {
                clearInterval(interval);
                setTimeout(resolve, 300);
            }
        }, 400);
    });
}

// ═══════════════════════════════════════════════════════════════
//  RENDER RESULT  (works for both manual + API responses)
// ═══════════════════════════════════════════════════════════════

function renderResult(data) {
    const condition = data.condition;
    const confidence = data.confidence || (data.weather_data ? 0 : 0);
    const conf = typeof confidence === 'number' ? confidence : parseFloat(confidence) || 0;

    // Unpack weather params from either shape
    const wd = data.weather_data || data;

    showState('result');

    document.getElementById('weatherIconBig').textContent   = WEATHER_ICONS[condition] || '🌤️';
    document.getElementById('weatherCondition').textContent = condition;
    document.getElementById('weatherLocation').textContent  = state.cityName || data.location || 'Manual Input';
    document.getElementById('confPct').textContent          = `${conf}%`;
    setTimeout(() => { document.getElementById('confFill').style.width = `${conf}%`; }, 100);

    document.getElementById('statTemp').textContent  = `${wd.temperature || wd.temperature_c || '—'}°C`;
    document.getElementById('statHum').textContent   = `${wd.humidity || wd.humidity_pct || '—'}%`;
    document.getElementById('statWind').textContent  = `${wd.wind_speed || wd.wind_speed_ms || '—'} m/s`;
    document.getElementById('statPres').textContent  = `${wd.pressure || wd.pressure_hpa || '—'} hPa`;
    document.getElementById('statRain').textContent  = `${wd.rain_mm || '0'} mm`;
    document.getElementById('statHeat').textContent  = `${wd.heat_index || wd.temperature || '—'}°C`;

    // Rule-based validation badge
    const ruleEl = document.getElementById('ruleBadge');
    if (ruleEl) {
        const rc = data.rule_condition;
        if (rc) {
            ruleEl.style.display = 'block';
            ruleEl.textContent   = data.predictions_agree
                ? `✅ Rules confirm: ${rc}`
                : `⚠️ Rule logic: ${rc} (ML: ${condition})`;
            ruleEl.style.color = data.predictions_agree ? '#4eff91' : '#fda085';
        } else {
            ruleEl.style.display = 'none';
        }
    }

    // Class probabilities
    const probs    = data.class_probabilities || {};
    const probGrid = document.getElementById('probGrid');
    probGrid.innerHTML = '';
    Object.entries(probs).forEach(([cls, pct]) => {
        const isActive = cls === condition;
        probGrid.innerHTML += `
            <div class="prob-item ${isActive ? 'active' : ''}">
                <div class="prob-label"><span>${WEATHER_ICONS[cls] || '🌤️'}</span><span>${cls}</span></div>
                <div class="prob-bar">
                    <div class="prob-fill" style="width:0%;background:${PROB_COLORS[cls]}"
                         id="pf${cls}"></div>
                </div>
                <div class="prob-pct">${pct}%</div>
            </div>`;
    });
    setTimeout(() => {
        Object.entries(probs).forEach(([cls, pct]) => {
            const el = document.getElementById(`pf${cls}`);
            if (el) el.style.width = `${pct}%`;
        });
    }, 200);

    // Alerts
    const alerts    = data.alerts || [];
    const alertsSec = document.getElementById('alertsSection');
    const alertsList= document.getElementById('alertsList');
    if (alerts.length > 0) {
        alertsSec.style.display = 'block';
        alertsList.innerHTML = alerts.map(a => `
            <div class="alert-item ${a.severity}">
                <span class="alert-icon">${a.icon}</span>
                <div>
                    <div class="alert-title">${a.title}</div>
                    <div class="alert-msg">${a.message}</div>
                </div>
            </div>`).join('');
        document.getElementById('alertActions').style.display = 'block';
    } else {
        alertsSec.style.display = 'none';
    }
}

// ═══════════════════════════════════════════════════════════════
//  EMAIL ALERT — calls /send_email
// ═══════════════════════════════════════════════════════════════

async function triggerEmailAlert() {
    if (state.emailSending) return;

    const data = state.lastResult || state.prediction;
    if (!data) { showToast('No prediction to send.', 'error'); return; }

    // Ask for recipient if logged in user has email, otherwise prompt
    let toEmails = [];
    if (state.user?.alert_email) {
        toEmails = [state.user.alert_email];
    } else if (state.user?.email) {
        toEmails = [state.user.email];
    }
    // Note: if no user logged in, backend uses ALERT_RECIPIENTS from .env

    state.emailSending = true;
    const btn = document.querySelector('[onclick="triggerEmailAlert()"]');
    if (btn) { btn.disabled = true; btn.textContent = '📧 Sending...'; }

    try {
        const wd = data.weather_data || data;
        const res = await fetch('/send_email', {
            method:  'POST',
            headers: { 'Content-Type': 'application/json' },
            body:    JSON.stringify({
                condition:      data.condition,
                location:       state.cityName || data.location || 'Manual Input',
                timestamp:      data.timestamp || new Date().toLocaleString(),
                params: {
                    temperature: wd.temperature || wd.temperature_c,
                    humidity:    wd.humidity    || wd.humidity_pct,
                    pressure:    wd.pressure    || wd.pressure_hpa,
                    wind_speed:  wd.wind_speed  || wd.wind_speed_ms,
                    rain_mm:     wd.rain_mm,
                },
                rule_condition: data.rule_condition || data.condition,
                confidence:     data.confidence || 0,
                to_emails:      toEmails,
            })
        });
        const result = await res.json();
        if (!result.success) throw new Error(result.error);
        showToast(`📧 ${result.message}`, 'success');
    } catch (err) {
        showToast(`Email failed: ${err.message}`, 'error');
    } finally {
        state.emailSending = false;
        if (btn) { btn.disabled = false; btn.textContent = '📧 Send Email Alert'; }
    }
}

// ═══════════════════════════════════════════════════════════════
//  WEATHER LOG — calls /weather_log
// ═══════════════════════════════════════════════════════════════

async function loadWeatherLog() {
    const container = document.getElementById('logContainer');
    if (!container) return;
    try {
        const res  = await fetch('/weather_log');
        const data = await res.json();
        if (!data.success || data.log.length === 0) {
            container.innerHTML = '<div class="history-empty">No logged entries yet</div>';
            return;
        }
        container.innerHTML = data.log.slice(0, 10).map(entry => `
            <div class="history-item">
                <span class="history-item-icon">${WEATHER_ICONS[entry.ml_prediction] || '🌤️'}</span>
                <div class="history-item-info">
                    <div class="history-item-cond">${entry.ml_prediction}
                        ${entry.ml_prediction !== entry.rule_prediction
                            ? `<span style="font-size:0.7rem;color:#fda085;margin-left:6px">⚠️ Rules: ${entry.rule_prediction}</span>`
                            : ''}
                    </div>
                    <div class="history-item-meta">
                        📍 ${entry.location} &nbsp;|&nbsp; ${entry.timestamp}<br>
                        🌡️ ${entry.temperature_c}°C &nbsp; 💧 ${entry.humidity_pct}% &nbsp; 💨 ${entry.wind_speed_ms} m/s
                    </div>
                </div>
            </div>`).join('');
        const badge = document.getElementById('logCount');
        if (badge) badge.textContent = data.count;
    } catch (e) {
        if (container) container.innerHTML = '<div class="history-empty">Could not load log</div>';
    }
}

async function refreshLog() {
    await loadWeatherLog();
    showToast('Log refreshed', 'success');
}

// ═══════════════════════════════════════════════════════════════
//  THEME & STATE DISPLAY
// ═══════════════════════════════════════════════════════════════

function applyTheme(condition) {
    const themes = { Sunny: 'sunny', Cloudy: 'cloudy', Rainy: 'rainy', Stormy: 'stormy' };
    document.getElementById('appBody').className = `theme-${themes[condition] || 'default'}`;
}
function showState(name) {
    const map = { default: 'defaultState', loading: 'loadingState', result: 'resultState' };
    Object.values(map).forEach(id => { const el = document.getElementById(id); if (el) el.style.display = 'none'; });
    const target = document.getElementById(map[name]);
    if (!target) return;
    target.style.display = (name === 'result') ? 'block' : 'flex';
}

// ═══════════════════════════════════════════════════════════════
//  HISTORY
// ═══════════════════════════════════════════════════════════════

function addHistoryFromAPI(data) {
    const wd = data.weather_data || data;
    addHistory(data, {
        temperature: wd.temperature || wd.temperature_c,
        humidity:    wd.humidity    || wd.humidity_pct,
        wind_speed:  wd.wind_speed  || wd.wind_speed_ms,
    });
}

function addHistory(data, params) {
    state.historyData.temp.push(params.temperature);
    state.historyData.hum.push(params.humidity);
    state.historyData.wind.push(params.wind_speed);
    const now = new Date();
    state.historyData.labels.push(`${now.getHours()}:${String(now.getMinutes()).padStart(2, '0')}`);

    const list  = document.getElementById('historyList');
    if (!list) return;
    const empty = list.querySelector('.history-empty');
    if (empty) empty.remove();

    const item = document.createElement('div');
    item.className = 'history-item';
    item.innerHTML = `
        <span class="history-item-icon">${WEATHER_ICONS[data.condition] || '🌤️'}</span>
        <div class="history-item-info">
            <div class="history-item-cond">${data.condition}</div>
            <div class="history-item-meta">${params.temperature}°C · ${params.humidity}% · ${params.wind_speed} m/s</div>
        </div>
        <div class="history-item-conf">${data.confidence || 0}%</div>`;
    list.prepend(item);
    const items = list.querySelectorAll('.history-item');
    if (items.length > 8) items[items.length - 1].remove();
    refreshCharts();
}

// ═══════════════════════════════════════════════════════════════
//  CHARTS
// ═══════════════════════════════════════════════════════════════

const CHART_DEFAULTS = {
    responsive: true, maintainAspectRatio: false,
    plugins: { legend: { display: false } },
    scales: {
        x: { grid: { color: 'rgba(255,255,255,0.06)' }, ticks: { color: 'rgba(255,255,255,0.5)', font: { size: 11 } } },
        y: { grid: { color: 'rgba(255,255,255,0.06)' }, ticks: { color: 'rgba(255,255,255,0.5)', font: { size: 11 } } }
    },
    animation: { duration: 800, easing: 'easeInOutQuart' }
};

function initCharts() {
    const makeGrad = (ctx, c1, c2) => {
        const g = ctx.createLinearGradient(0, 0, 0, 200);
        g.addColorStop(0, c1); g.addColorStop(1, c2);
        return g;
    };
    const initLabels = ['--','--','--','--','--'];
    const zeros      = [0,0,0,0,0];

    const tempCtx = document.getElementById('tempChart')?.getContext('2d');
    if (tempCtx) state.charts.temp = new Chart(tempCtx, {
        type: 'line', data: { labels: initLabels, datasets: [{
            data: zeros, borderColor: '#fda085',
            backgroundColor: makeGrad(tempCtx,'rgba(253,160,133,0.3)','rgba(253,160,133,0)'),
            fill: true, tension: 0.4, pointBackgroundColor: '#fda085', pointRadius: 4
        }]}, options: { ...CHART_DEFAULTS }
    });

    const humCtx = document.getElementById('humidityChart')?.getContext('2d');
    if (humCtx) state.charts.hum = new Chart(humCtx, {
        type: 'line', data: { labels: initLabels, datasets: [{
            data: zeros, borderColor: '#66a6ff',
            backgroundColor: makeGrad(humCtx,'rgba(102,166,255,0.3)','rgba(102,166,255,0)'),
            fill: true, tension: 0.4, pointBackgroundColor: '#66a6ff', pointRadius: 4
        }]}, options: { ...CHART_DEFAULTS }
    });

    const windCtx = document.getElementById('windChart')?.getContext('2d');
    if (windCtx) state.charts.wind = new Chart(windCtx, {
        type: 'bar', data: { labels: initLabels, datasets: [{
            data: zeros, backgroundColor: 'rgba(78,255,145,0.4)',
            borderColor: '#4eff91', borderWidth: 1, borderRadius: 6
        }]}, options: { ...CHART_DEFAULTS }
    });

    const radarCtx = document.getElementById('radarChart')?.getContext('2d');
    if (radarCtx) state.charts.radar = new Chart(radarCtx, {
        type: 'radar', data: {
            labels: ['Temp','Humidity','Pressure','Rain','Wind'],
            datasets: [{ data:[0,0,0,0,0], backgroundColor:'rgba(102,126,234,0.25)',
                borderColor:'#667eea', pointBackgroundColor:'#667eea', pointRadius:4 }]
        }, options: { responsive:true, maintainAspectRatio:false,
            plugins:{legend:{display:false}},
            scales:{r:{grid:{color:'rgba(255,255,255,0.1)'},ticks:{display:false},
                       pointLabels:{color:'rgba(255,255,255,0.6)',font:{size:11}}}}}
    });

    const distCtx = document.getElementById('distChart')?.getContext('2d');
    if (distCtx) state.charts.dist = new Chart(distCtx, {
        type: 'doughnut', data: {
            labels: ['Cloudy','Rainy','Stormy','Sunny'],
            datasets:[{data:[0,0,0,0],
                backgroundColor:['#66a6ff','#00f2fe','#4286f4','#fda085'],
                borderColor:'rgba(255,255,255,0.1)', borderWidth:2, hoverOffset:6}]
        }, options: { responsive:true, maintainAspectRatio:false,
            plugins:{legend:{display:true,position:'right',
                labels:{color:'rgba(255,255,255,0.7)',font:{size:11},padding:12}}}}
    });
}

async function loadDistributionChart() {
    try {
        const res  = await fetch('/charts');
        const data = await res.json();
        if (!data.success) return;
        const dist = data.charts.condition_distribution;
        if (dist && !dist.error && state.charts.dist) {
            state.charts.dist.data.labels = dist.labels;
            state.charts.dist.data.datasets[0].data = dist.values;
            state.charts.dist.update();
        }
    } catch (_) {}
}

function refreshCharts() {
    const h = state.historyData;
    const n = h.labels.length;
    const labels = n > 0 ? h.labels : ['--','--','--','--','--'];
    const pad    = arr => n === 0 ? [0,0,0,0,0] : arr;
    if (state.charts.temp)  { state.charts.temp.data.labels = labels; state.charts.temp.data.datasets[0].data = pad(h.temp); state.charts.temp.update(); }
    if (state.charts.hum)   { state.charts.hum.data.labels  = labels; state.charts.hum.data.datasets[0].data  = pad(h.hum);  state.charts.hum.update(); }
    if (state.charts.wind)  { state.charts.wind.data.labels = labels; state.charts.wind.data.datasets[0].data = pad(h.wind); state.charts.wind.update(); }
}
function updateCharts(params) {
    if (!state.charts.radar) return;
    const norm = {
        temp:  ((params.temperature-18)/(34-18))*100,
        hum:   ((params.humidity-58)/(98-58))*100,
        press: ((params.pressure-1005)/(1009-1005))*100,
        rain:  (params.rain_mm/5)*100,
        wind:  ((params.wind_speed-0.8)/(4.5-0.8))*100
    };
    state.charts.radar.data.datasets[0].data = [norm.temp,norm.hum,norm.press,norm.rain,norm.wind];
    state.charts.radar.update();
}
function showChart(name, event) {
    ['temp','humidity','wind','radar','dist'].forEach(n => {
        const el = document.getElementById('chart'+n.charAt(0).toUpperCase()+n.slice(1));
        if (el) el.style.display = 'none';
    });
    const t = document.getElementById('chart'+name.charAt(0).toUpperCase()+name.slice(1));
    if (t) t.style.display = 'block';
    document.querySelectorAll('.ctab').forEach(b => b.classList.remove('active'));
    if (event?.target) event.target.classList.add('active');
}

// ═══════════════════════════════════════════════════════════════
//  TRAIN BUTTON
// ═══════════════════════════════════════════════════════════════

async function triggerTrain() {
    const btn = document.getElementById('trainBtn');
    if (!btn) return;
    btn.disabled = true;
    btn.textContent = '⏳ Training...';
    showToast('Training model — please wait...', 'info');
    try {
        const res  = await fetch('/train', { method: 'POST' });
        const data = await res.json();
        if (!data.success) throw new Error(data.error);
        showToast(`✅ Model trained! Accuracy: ${data.accuracy}%`, 'success');
        loadDistributionChart();
    } catch (err) {
        showToast(`Training failed: ${err.message}`, 'error');
    } finally {
        btn.disabled = false;
        btn.textContent = '🔄 Train';
    }
}

// ═══════════════════════════════════════════════════════════════
//  AUTH
// ═══════════════════════════════════════════════════════════════

let authMode = 'login';

function openAuth() { document.getElementById('authModal')?.classList.add('open'); }
document.getElementById('closeAuth')?.addEventListener('click', () => {
    document.getElementById('authModal')?.classList.remove('open');
});
function switchTab(mode) {
    authMode = mode;
    document.getElementById('tabLogin')?.classList.toggle('active', mode === 'login');
    document.getElementById('tabRegister')?.classList.toggle('active', mode === 'register');
    const re = document.getElementById('registerExtra');
    if (re) re.style.display = mode === 'register' ? 'block' : 'none';
    const at = document.getElementById('authTitle');    if (at) at.textContent = mode === 'login' ? 'Welcome Back' : 'Create Account';
    const as = document.getElementById('authSubtitle'); if (as) as.textContent = mode === 'login' ? 'Sign in to enable smart alerts' : 'Register to unlock email alerts';
    const ab = document.getElementById('authSubmit');   if (ab) ab.textContent = mode === 'login' ? 'Sign In' : 'Create Account';
    const ae = document.getElementById('authError');    if (ae) ae.textContent = '';
}
async function handleAuth() {
    const email    = document.getElementById('authEmail')?.value.trim();
    const password = document.getElementById('authPassword')?.value;
    const confirm  = document.getElementById('authConfirm')?.value;
    const errEl    = document.getElementById('authError');
    if (!email || !password) { if (errEl) errEl.textContent = 'Please fill in all fields'; return; }
    if (authMode === 'register' && password !== confirm) { if (errEl) errEl.textContent = 'Passwords do not match'; return; }
    try {
        const res  = await fetch('/login', { method:'POST', headers:{'Content-Type':'application/json'},
                                            body: JSON.stringify({ email, password, action: authMode }) });
        const data = await res.json();
        if (!data.success) throw new Error(data.error);
        state.user = { email: data.email, notifications_enabled: data.notifications_enabled,
                       alert_email: data.email };
        updateUserZone();
        document.getElementById('authModal')?.classList.remove('open');
        showToast(`Welcome, ${email.split('@')[0]}! 👋`, 'success');
    } catch (err) {
        if (errEl) errEl.textContent = err.message;
    }
}
function updateUserZone() {
    const zone = document.getElementById('userZone');
    if (!zone) return;
    if (state.user) {
        const initials = state.user.email.substring(0, 2).toUpperCase();
        zone.innerHTML = `
            <div class="user-logged-in">
                <span class="user-email-short">${state.user.email.split('@')[0]}</span>
                <div class="user-avatar" onclick="openSettings()" title="Settings">${initials}</div>
            </div>`;
    } else {
        zone.innerHTML = `<button class="btn-outline" onclick="openAuth()">🔐 Login</button>`;
    }
}
async function handleLogout() {
    await fetch('/logout', { method: 'POST' });
    state.user = null;
    updateUserZone();
    document.getElementById('settingsModal')?.classList.remove('open');
    showToast('Logged out', 'success');
}
function openSettings() {
    if (!state.user) return;
    const se = document.getElementById('settingsEmail');
    const nt = document.getElementById('notifToggle');
    if (se) se.value   = state.user.alert_email || state.user.email;
    if (nt) nt.checked = state.user.notifications_enabled || false;
    document.getElementById('settingsModal')?.classList.add('open');
}
function closeSettings() { document.getElementById('settingsModal')?.classList.remove('open'); }
async function saveSettings() {
    const alertEmail = document.getElementById('settingsEmail')?.value.trim();
    const notif      = document.getElementById('notifToggle')?.checked;
    try {
        const res  = await fetch('/user/settings', { method:'POST',
            headers:{'Content-Type':'application/json'},
            body: JSON.stringify({ notifications_enabled: notif, alert_email: alertEmail }) });
        const data = await res.json();
        if (!data.success) throw new Error(data.error);
        if (state.user) { state.user.notifications_enabled = notif; state.user.alert_email = alertEmail; }
        closeSettings();
        showToast('Settings saved ✓', 'success');
    } catch (err) { showToast(`Error: ${err.message}`, 'error'); }
}

// ═══════════════════════════════════════════════════════════════
//  TOAST
// ═══════════════════════════════════════════════════════════════

function showToast(message, type = 'info') {
    let toast = document.querySelector('.toast');
    if (toast) toast.remove();
    toast = document.createElement('div');
    toast.className = `toast ${type}`;
    toast.textContent = message;
    document.body.appendChild(toast);
    requestAnimationFrame(() => requestAnimationFrame(() => toast.classList.add('show')));
    setTimeout(() => { toast.classList.remove('show'); setTimeout(() => toast.remove(), 400); }, 3500);
}

// ─── Modal overlay clicks ──────────────────────────────────────
document.getElementById('authModal')?.addEventListener('click', e => {
    if (e.target === document.getElementById('authModal')) document.getElementById('authModal').classList.remove('open');
});
document.getElementById('settingsModal')?.addEventListener('click', e => {
    if (e.target === document.getElementById('settingsModal')) closeSettings();
});
