"""Точка входа для веб-сервера (gunicorn wsgi:app)."""
import json
import os
import datetime as dt
import sqlite3
from pathlib import Path

from flask import Flask, request, jsonify, render_template

from app.config import load_env
load_env()

from app.feature_builder import build_features
from app.demo_data import build_demo_features

app = Flask(__name__)

CACHE_DB = os.environ.get("CACHE_DB", "/tmp/footy_cache.sqlite")


def _init_cache():
    con = sqlite3.connect(CACHE_DB)
    con.execute("""CREATE TABLE IF NOT EXISTS cache(
        key TEXT PRIMARY KEY, payload TEXT, ts TEXT)""")
    con.commit()
    con.close()


def _cache_get(key, max_age_hours=12):
    con = sqlite3.connect(CACHE_DB)
    row = con.execute("SELECT payload, ts FROM cache WHERE key=?", (key,)).fetchone()
    con.close()
    if not row:
        return None
    ts = dt.datetime.fromisoformat(row[1])
    if (dt.datetime.utcnow() - ts).total_seconds() > max_age_hours * 3600:
        return None
    return json.loads(row[0])


def _cache_put(key, payload):
    con = sqlite3.connect(CACHE_DB)
    con.execute("REPLACE INTO cache VALUES(?,?,?)",
                (key, json.dumps(payload), dt.datetime.utcnow().isoformat()))
    con.commit()
    con.close()


_init_cache()


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/health")
def health():
    return jsonify({"status": "ok", "time": dt.datetime.utcnow().isoformat()})


@app.route("/api/features")
def api_features():
    """Параметры: league, season, understat (опц.)."""
    league = request.args.get("league", "PL")
    season = int(request.args.get("season", dt.date.today().year))
    understat = request.args.get("understat") or None

    fresh = request.args.get("fresh", "").lower() in ("1", "true", "yes")
    demo = request.args.get("demo", "").lower() in ("1", "true", "yes")

    # --- офлайн-демо: синтетические данные, без сети и API-ключа ---
    if demo:
        try:
            df = build_demo_features(season)
            rows = json.loads(df.to_json(orient="records", date_format="iso"))
            return jsonify({"cached": False, "demo": True, "rows": rows})
        except Exception as e:  # noqa: BLE001
            return jsonify({"error": f"demo: {e}"}), 500

    cache_key = f"{league}:{season}:{understat}"
    cached = None if fresh else _cache_get(cache_key)
    if cached is not None:
        return jsonify({"cached": True, "rows": cached})

    # клубы можно подгрузить из конфига; здесь пустой список -> только расписание+xG
    clubs_path = Path(__file__).parent / "app" / "clubs" / f"{league}.json"
    clubs = json.loads(clubs_path.read_text()) if clubs_path.exists() else []

    try:
        df = build_features(league, season, clubs, understat_league=understat)
        rows = json.loads(df.to_json(orient="records", date_format="iso"))
        _cache_put(cache_key, rows)
        return jsonify({"cached": False, "rows": rows})
    except Exception as e:  # noqa: BLE001
        return jsonify({"error": str(e)}), 502


SERVICE_WORKER_JS = """
self.addEventListener('install', e => self.skipWaiting());
self.addEventListener('activate', e => e.waitUntil(self.clients.claim()));
self.addEventListener('notificationclick', e => {
  e.notification.close();
  e.waitUntil(self.clients.matchAll({type:'window'}).then(cs => {
    for (const c of cs) { if ('focus' in c) return c.focus(); }
    if (self.clients.openWindow) return self.clients.openWindow('/');
  }));
});
"""


@app.route("/sw.js")
def service_worker():
    resp = app.response_class(SERVICE_WORKER_JS, mimetype="application/javascript")
    resp.headers["Cache-Control"] = "no-cache"
    return resp


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 8000))
    app.run(host="0.0.0.0", port=port)
