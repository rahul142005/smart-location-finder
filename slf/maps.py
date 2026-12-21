"""
maps.py - interactive Folium (Leaflet) maps.

Each function returns a folium.Map. save_map() writes it to an HTML file
that opens in any web browser; the web app shows the same maps directly.
"""

from pathlib import Path

import folium

import math

from .data import PROJECT_ROOT

OUTPUT_DIR = PROJECT_ROOT / "output"
TYPE_COLOURS = {"University": "red", "College": "blue"}


def _view(points, width_px=800, height_px=480):
    """Centre and zoom that fit all points.

    Computed in Python instead of Leaflet's fitBounds(), because fitBounds()
    gets the size wrong when a map is drawn inside a hidden Streamlit tab.
    """
    lats = [p[0] for p in points]
    lons = [p[1] for p in points]
    centre = [(min(lats) + max(lats)) / 2, (min(lons) + max(lons)) / 2]
    span_lon = max(max(lons) - min(lons), 0.002) * 1.5
    span_lat = max(max(lats) - min(lats), 0.002) * 1.5
    zoom_x = math.log2(width_px * 360 / (256 * span_lon))
    zoom_y = math.log2(height_px * 360 / (256 * span_lat / math.cos(math.radians(centre[0]))))
    return centre, max(8, min(16, int(min(zoom_x, zoom_y))))


def _popup_html(row, extra=""):
    return (
        f"<b>{row['Location_Name']}</b><br>"
        f"ID: {row['Location_ID']} &nbsp;|&nbsp; {row['Type']}<br>"
        f"{row['Full_Address']}<br>"
        f"Lat: {row['Latitude']:.6f}, Lon: {row['Longitude']:.6f}{extra}"
    )


def _marker(row, colour, icon="graduation-cap", extra="", tooltip=None):
    return folium.Marker(
        [row["Latitude"], row["Longitude"]],
        popup=folium.Popup(_popup_html(row, extra), max_width=300),
        tooltip=tooltip or row["Location_Name"],
        icon=folium.Icon(color=colour, icon=icon, prefix="fa"),
    )


def _legend(fmap):
    html = """
    <div style="position: fixed; bottom: 30px; left: 30px; z-index: 9999;
                background: white; padding: 10px 14px; border: 1px solid #999;
                border-radius: 6px; font: 13px Arial;">
      <b>Colleges &amp; Universities<br>Ernakulam District</b><br>
      <span style="color:#d63e2a;">&#9679;</span> University<br>
      <span style="color:#38aadd;">&#9679;</span> College
    </div>"""
    fmap.get_root().html.add_child(folium.Element(html))


def full_map(df, legend=True):
    """All locations. Red = university, blue = college."""
    centre, zoom = _view(df[["Latitude", "Longitude"]].values.tolist())
    fmap = folium.Map(location=centre, zoom_start=zoom, tiles="OpenStreetMap")
    for _, row in df.iterrows():
        _marker(row, TYPE_COLOURS.get(row["Type"], "gray")).add_to(fmap)
    if legend:
        _legend(fmap)
    return fmap


def nearest_map(lat, lon, nearest, start_label, radius_km=None):
    """Starting point plus nearby locations, joined with lines."""
    points = [[lat, lon]] + nearest[["Latitude", "Longitude"]].values.tolist()
    if radius_km:  # make sure the whole circle is visible
        d = radius_km / 111.0
        points += [[lat - d, lon - d], [lat + d, lon + d]]
    centre, zoom = _view(points)
    fmap = folium.Map(location=centre, zoom_start=zoom)
    folium.Marker(
        [lat, lon], tooltip=f"Start: {start_label}",
        popup=folium.Popup(f"<b>Start:</b> {start_label}", max_width=250),
        icon=folium.Icon(color="green", icon="home", prefix="fa"),
    ).add_to(fmap)
    if radius_km:
        folium.Circle([lat, lon], radius=radius_km * 1000, color="green",
                      fill=True, fill_opacity=0.06, weight=1).add_to(fmap)
    for rank, row in nearest.iterrows():
        label = f"#{rank + 1} {row['Location_Name']} ({row['Distance_km']:.2f} km)"
        _marker(row, "orange", extra=f"<br><b>#{rank + 1}: {row['Distance_km']:.2f} km away</b>",
                tooltip=label).add_to(fmap)
        folium.PolyLine([[lat, lon], [row["Latitude"], row["Longitude"]]],
                        weight=2, color="orange", opacity=0.7,
                        tooltip=f"{row['Distance_km']:.2f} km").add_to(fmap)
    return fmap


def distance_map(a, b, km):
    """Two locations with a straight line between them."""
    centre, zoom = _view([[a["Latitude"], a["Longitude"]], [b["Latitude"], b["Longitude"]]])
    fmap = folium.Map(location=centre, zoom_start=zoom)
    for row in (a, b):
        _marker(row, "purple").add_to(fmap)
    folium.PolyLine([[a["Latitude"], a["Longitude"]], [b["Latitude"], b["Longitude"]]],
                    color="purple", weight=3, tooltip=f"{km:.2f} km (straight line)").add_to(fmap)
    return fmap


def save_map(fmap, filename):
    """Write the map to output/<filename> and return the path."""
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    path = Path(OUTPUT_DIR) / filename
    fmap.save(str(path))
    return path
