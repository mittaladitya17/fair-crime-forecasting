"""Flask server for the forecast map. Run: python app/app.py  ->  http://localhost:5000

The page is static (app/static/index.html) and reads app/data/<city>.json, written by
src/run_experiments.py, so the same folder can also be hosted on GitHub Pages.
"""
import json
from pathlib import Path

from flask import Flask, abort, jsonify, send_from_directory

HERE = Path(__file__).resolve().parent
app = Flask(__name__, static_folder=None)


@app.route("/")
def index():
    return send_from_directory(HERE / "static", "index.html")


@app.route("/data/<city>.json")
def city_data(city):
    if city not in {"chicago", "nyc", "seattle"}:
        abort(404)
    return send_from_directory(HERE / "data", f"{city}.json")


@app.route("/api/<city>/<int:week>")
def week_forecast(city, week):
    """Forecasts for one test week: [{cell, lat, lon, forecast, actual}] sorted by risk."""
    path = HERE / "data" / f"{city}.json"
    if not path.exists():
        abort(404)
    d = json.loads(path.read_text())
    if not 0 <= week < len(d["weeks"]):
        abort(404)
    rows = [{"cell": c["id"], "lat": c["lat"], "lon": c["lon"], "income": c["income"],
             "forecast": d["fair"][i][week] / 100, "actual": d["actual"][i][week]}
            for i, c in enumerate(d["cells"])]
    return jsonify(week=d["weeks"][week], cells=sorted(rows, key=lambda r: -r["forecast"]))


if __name__ == "__main__":
    import os
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 8050)))
