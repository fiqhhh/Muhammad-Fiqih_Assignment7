import streamlit as st
import os
import geopandas as gpd
import folium
from streamlit_folium import st_folium
from shapely.geometry.base import BaseGeometry

OUTPUT_DIR = r"F:\Fiqih\magang\bootcamp\Muhammad Fiqih_Assignment7"
FILES = {
    "Buffer (100m)": "buffer_100m.geojson",
    "Simplify (50m)": "simplify_50m.geojson",
    "Clipped BBox": "clipped_bbox.geojson",
    "Dissolved by KELAS": "dissolved_by_kelas.geojson",
    "Union All": "union_all_polygon.geojson",
    "With Area": "polygon_with_area.geojson",
    "Subset BUAHBATU": "subset_BUAHBATU.geojson",
}

st.title("Task Sesi 7 — Spatial Analytics (Preview)")
st.write("Memuat hasil export dari folder:", OUTPUT_DIR)

available = {}
for name, fname in FILES.items():
    path = os.path.join(OUTPUT_DIR, fname)
    if os.path.exists(path):
        try:
            g = gpd.read_file(path)
            available[name] = (path, g)
        except Exception as e:
            st.warning(f"Error membaca {fname}: {e}")

if not available:
    st.error("Tidak ada file output ditemukan di folder output.")
    st.write("Pastikan notebook sudah dijalankan dan file-file GeoJSON tersimpan.")
    st.stop()

layer = st.selectbox("Pilih layer untuk ditampilkan", list(available.keys()))
path, gdf = available[layer]

st.markdown(f"**File:** {path}")
st.markdown(f"**Jumlah fitur:** {len(gdf)}")

# Safe preview: convert geometry to WKT/string to avoid pyarrow serialization issues
df_preview = gdf.copy()
if 'geometry' in df_preview.columns:
    df_preview['geometry'] = df_preview.geometry.apply(lambda geom: geom.wkt if isinstance(geom, BaseGeometry) else str(geom))
st.write(df_preview.head())

# prepare map
try:
    # prefer union_all if available to avoid deprecation
    if hasattr(gdf.geometry, "union_all"):
        union_geom = gdf.geometry.union_all()
    else:
        union_geom = gdf.geometry.unary_union
except Exception:
    union_geom = gdf.geometry.unary_union

if union_geom is None or getattr(union_geom, 'is_empty', False):
    st.warning("Geometry kosong.")
else:
    centroid = union_geom.centroid
    m = folium.Map(location=[centroid.y, centroid.x], zoom_start=12)
    folium.GeoJson(gdf.__geo_interface__, name=layer).add_to(m)
    st_data = st_folium(m, width=800, height=600)

st.markdown("---")
st.write("Keterangan: gunakan `streamlit run streamlit_app.py` dari folder proyek untuk menjalankan aplikasi.")
