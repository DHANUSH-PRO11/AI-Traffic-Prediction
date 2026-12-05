import os
import sys

_ENGINE_DIR = os.path.dirname(os.path.abspath(__file__))
if _ENGINE_DIR not in sys.path:
    sys.path.insert(0, _ENGINE_DIR)

import json
import datetime
import pandas as pd
from flask import Flask, request, jsonify, render_template
from flask_cors import CORS

try:
    from app.sat_engine.config import FESTIVAL_CSV, DEBUG, MODELS_DIR
    from app.sat_engine.weather import get_weather
    from app.sat_engine.predict import predict_traffic, predict_traffic_details
    from app.sat_engine.dijkstra import find_best_route
    from app.sat_engine.database import save_history, save_prediction, get_history, clear_history
    from app.sat_engine.graph_loader import geocode_location
    from app.sat_engine.osmnx_manager import (
        get_osmnx_features,
        get_osmnx_datasets_summary,
        get_osmnx_graph,
    )
except ImportError:
    from config import FESTIVAL_CSV, DEBUG, MODELS_DIR
    from weather import get_weather
    from predict import predict_traffic, predict_traffic_details
    from dijkstra import find_best_route
    from database import save_history, save_prediction, get_history, clear_history
    from graph_loader import geocode_location
    from osmnx_manager import (
        get_osmnx_features,
        get_osmnx_datasets_summary,
        get_osmnx_graph,
    )

app = Flask(__name__, template_folder="templates", static_folder="static")
CORS(app)

def _is_festival(dt: datetime.datetime) -> int:
    try:
        if os.path.exists(FESTIVAL_CSV):
            df = pd.read_csv(FESTIVAL_CSV)
            for _, row in df.iterrows():
                parts = str(row["date"]).split("-")
                if int(parts[1]) == dt.month and int(parts[2]) == dt.day:
                    return 1
    except Exception:
        pass
    return 0

@app.route("/")
def index():
    return render_template("index.html")

@app.route("/history-page")
def history_page():
    return render_template("history.html")

@app.route("/about")
def about():
    return render_template("about.html")

@app.route("/result")
def result():
    return render_template("result.html")

@app.route("/route", methods=["POST"])
def route():
    body = request.get_json(silent=True) or {}
    source = (body.get("source") or "").strip()
    destination = (body.get("destination") or "").strip()

    vehicle_type = (body.get("vehicle_type") or "car").strip()
    if not source or not destination:
        return jsonify({"error": "source and destination are required"}), 400

    try:
        result_data = find_best_route(source, destination, vehicle_type)
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 404
    except Exception as exc:
        return jsonify({"error": f"Routing failed: {exc}"}), 500

    save_history(
        source=result_data["source"],
        destination=result_data["destination"],
        prediction=result_data["traffic"],
        distance_km=result_data["distance_km"],
        travel_time_min=result_data["travel_time_min"],
    )

    return jsonify(result_data)

@app.route("/predict", methods=["POST"])
def predict():
    body = request.get_json(silent=True) or {}

    now = datetime.datetime.now()
    features = {
        "hour":          int(body.get("hour",          now.hour)),
        "day":           int(body.get("day",           now.weekday())),
        "festival":      int(body.get("festival",      _is_festival(now))),
        "rainfall":      float(body.get("rainfall",    0.0)),
        "temperature":   float(body.get("temperature", 30.0)),
        "road_type":     body.get("road_type",         "highway"),
        "vehicle_count": int(body.get("vehicle_count", 180)),
    }

    traffic = predict_traffic(features)
    save_prediction(features, traffic)

    return jsonify({"traffic": traffic, "features": features})

@app.route("/predict-live", methods=["POST"])
def predict_live():
    body = request.get_json(silent=True) or {}
    now = datetime.datetime.now()

    features = {
        "hour":          int(body.get("hour",          now.hour)),
        "day":           int(body.get("day",           now.weekday())),
        "festival":      int(body.get("festival",      0)),
        "rainfall":      float(body.get("rainfall",    0.0)),
        "temperature":   float(body.get("temperature", 30.0)),
        "road_type":     body.get("road_type",         "highway"),
        "vehicle_count": int(body.get("vehicle_count", 180)),
    }

    details = predict_traffic_details(features)
    save_prediction(features, details["traffic"])

    return jsonify({
        "status": "success",
        "features": features,
        "prediction": details["traffic"],
        "confidence": details["confidence"],
        "multiplier": details["multiplier"],
        "probabilities": details["probabilities"]
    })

@app.route("/history", methods=["GET", "DELETE"])
def history():
    if request.method == "DELETE":
        deleted_count = clear_history()
        return jsonify({"status": "success", "message": "Search history cleared", "deleted": deleted_count})

    limit = min(int(request.args.get("limit", 100)), 200)
    records = get_history(limit)
    return jsonify({"history": records, "count": len(records)})

@app.route("/analytics", methods=["GET"])
def analytics():
    meta_path = os.path.join(MODELS_DIR, "model_metadata.json")
    if os.path.exists(meta_path):
        try:
            with open(meta_path, "r") as f:
                meta = json.load(f)
            return jsonify(meta)
        except Exception:
            pass

    return jsonify({
        "accuracy": 0.9733,
        "total_samples": 3000,
        "feature_importances": {
            "vehicle_count": 0.5736,
            "hour": 0.1714,
            "road_type": 0.0701,
            "festival": 0.0659,
            "day": 0.0508,
            "rainfall": 0.0373,
            "temperature": 0.0309
        },
        "class_distribution": {"Medium": 1149, "Heavy": 1120, "Low": 547, "Very Heavy": 184}
    })

@app.route("/weather", methods=["GET"])
def weather():
    place = request.args.get("place", "").strip()
    lat   = request.args.get("lat")
    lon   = request.args.get("lon")

    try:
        if lat and lon:
            data = get_weather(float(lat), float(lon))
        elif place:
            lat_f, lon_f = geocode_location(place)
            data = get_weather(lat_f, lon_f)
        else:
            return jsonify({"error": "Provide 'place' or 'lat'+'lon' query params"}), 400
    except Exception as exc:
        return jsonify({"error": str(exc)}), 500

    return jsonify(data)

@app.route("/api/osmnx/datasets", methods=["GET"])
def osmnx_datasets_summary():
    try:
        summary = get_osmnx_datasets_summary()
        return jsonify(summary)
    except Exception as exc:
        return jsonify({"error": f"Failed to get OSMnx datasets summary: {exc}"}), 500

@app.route("/api/osmnx/features", methods=["GET"])
def osmnx_features():
    feature_type = request.args.get("type", "traffic_signals").strip()
    place        = request.args.get("place", "Tamil Nadu, India").strip()

    try:
        features = get_osmnx_features(place=place, feature_type=feature_type)
        return jsonify({
            "status": "success",
            "type": feature_type,
            "place": place,
            "count": len(features),
            "features": features
        })
    except Exception as exc:
        return jsonify({"error": f"Failed to fetch OSMnx features: {exc}"}), 500

@app.route("/api/osmnx/download", methods=["POST"])
def osmnx_download():
    body = request.get_json(silent=True) or {}
    place = (body.get("place") or "Tamil Nadu, India").strip()
    feature_type = (body.get("feature_type") or "traffic_signals").strip()
    network_type = (body.get("network_type") or "drive").strip()

    try:
        features = get_osmnx_features(place=place, feature_type=feature_type, fetch_live=True)
        graph = get_osmnx_graph(place=place, network_type=network_type)
        return jsonify({
            "status": "success",
            "message": f"Successfully fetched OSMnx dataset for '{place}'",
            "place": place,
            "feature_type": feature_type,
            "network_type": network_type,
            "features_count": len(features),
            "graph_nodes": len(graph.nodes),
            "graph_edges": len(graph.edges)
        })
    except Exception as exc:
        return jsonify({"error": f"OSMnx fetch failed: {exc}"}), 500

if __name__ == "__main__":
    app.run(debug=DEBUG, host="0.0.0.0", port=5000, use_reloader=False)

