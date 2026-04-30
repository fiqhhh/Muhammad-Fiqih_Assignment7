from flask import Flask, jsonify, Response, request, abort
import os

import geopandas as gpd

app = Flask(__name__)

OUTPUT_DIR = r"F:\Fiqih\magang\bootcamp\Muhammad Fiqih_Assignment7"
FILES = {
    "buffer": "buffer_100m.geojson",
    "simplify": "simplify_50m.geojson",
    "clipped": "clipped_bbox.geojson",
    "dissolved": "dissolved_by_kelas.geojson",
    "union": "union_all_polygon.geojson",
    "area": "polygon_with_area.geojson",
    "subset_buahbatu": "subset_BUAHBATU.geojson",
}


def normalize_series(series):
    min_value = series.min()
    max_value = series.max()
    if max_value - min_value <= 0:
        return series * 0 + 50
    return ((series - min_value) / (max_value - min_value)) * 100


def pick_first_column(frame, candidates):
    for candidate in candidates:
        if candidate in frame.columns:
            return candidate
    return None


def load_layer(key):
    if key not in FILES:
        return None
    path = os.path.join(OUTPUT_DIR, FILES[key])
    if not os.path.exists(path):
        return None
    try:
        gdf = gpd.read_file(path)
        return gdf
    except Exception:
        return None


@app.route("/")
def index():
    links = {"layers": "/layers", "intersect_example": "/intersect?layer1=buffer&layer2=area"}
    html = "<h3>Task Sesi 7 — Flask API</h3>"
    html += "<p>Available endpoints:</p><ul>"
    for k in FILES:
        html += f"<li><a href=\"/geojson/{k}\">/geojson/{k}</a></li>"
    html += "</ul>"
    html += f"<p>List layers: <a href=\"/layers\">/layers</a></p>"
    html += f"<p>Intersect example: <a href=\"/intersect?layer1=buffer&layer2=area\">/intersect?layer1=buffer&layer2=area</a></p>"
    return html


@app.route("/layers")
def list_layers():
    out = {}
    for k, fname in FILES.items():
        path = os.path.join(OUTPUT_DIR, fname)
        if os.path.exists(path):
            try:
                gdf = gpd.read_file(path)
                out[k] = {"file": fname, "features": len(gdf)}
            except Exception as e:
                out[k] = {"file": fname, "error": str(e)}
        else:
            out[k] = {"file": fname, "exists": False}
    return jsonify(out)


@app.route("/geojson/<layer_key>")
def serve_geojson(layer_key):
    gdf = load_layer(layer_key)
    if gdf is None:
        return abort(404, description="Layer not found or cannot be read")
    # ensure GeoJSON output
    return Response(gdf.to_json(), mimetype="application/geo+json")


@app.route("/intersect")
def intersect_layers():
    layer1 = request.args.get('layer1')
    layer2 = request.args.get('layer2')
    if not layer1 or not layer2:
        return abort(400, description="Provide layer1 and layer2 query params")
    gdf1 = load_layer(layer1)
    gdf2 = load_layer(layer2)
    if gdf1 is None or gdf2 is None:
        return abort(404, description="One or both layers not found")

    # reproject to metric for accurate area calculations and overlay
    try:
        g1 = gdf1.to_crs(epsg=3857)
        g2 = gdf2.to_crs(epsg=3857)
    except Exception:
        g1 = gdf1.copy()
        g2 = gdf2.copy()

    # perform intersection (overlay)
    try:
        inter = gpd.overlay(g1, g2, how='intersection')
    except Exception as e:
        return abort(500, description=f"Overlay failed: {e}")

    if inter.empty:
        return jsonify({"features": 0, "geojson": None})

    # compute area (m2) and LUAS_KM2 if not present
    if 'LUAS_KM2' not in inter.columns:
        inter['area_m2'] = inter.geometry.area
        inter['LUAS_KM2'] = inter['area_m2'] / 1e6

    # scoring: combine two variables so the task clearly uses more than one attribute
    area_score = normalize_series(inter['LUAS_KM2'])
    population_column = pick_first_column(
        inter,
        ['JUMLAH PENDUDUK', 'JUMLAH PENDUDUK_1', 'JUMLAH PENDUDUK_2']
    )
    if population_column is not None:
        population_score = normalize_series(inter[population_column])
        inter['score'] = (0.6 * area_score) + (0.4 * population_score)
    else:
        inter['score'] = area_score

    inter['score'] = inter['score'].round(2)

    # return GeoJSON with score attribute
    inter = inter.to_crs(epsg=4326)
    geojson = inter.to_json()
    return Response(geojson, mimetype='application/geo+json')


if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)
