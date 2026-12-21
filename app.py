"""
Smart Location Finder and Distance Analyzer - web app
Colleges and Universities, Ernakulam district, Kerala

Run locally:  streamlit run app.py
"""

import altair as alt
import pandas as pd
import streamlit as st
from streamlit_folium import st_folium

from slf import APP_NAME, APP_VERSION
from slf.data import DataError, filter_locations, load_data, search, summary
from slf.geo import (distance_between, distance_matrix, isolation_ranking,
                     nearest_locations, pair_stats, within_radius)
from slf.maps import distance_map, full_map, nearest_map

st.set_page_config(page_title="Smart Location Finder", page_icon="📍", layout="wide")

BLUE = "#257de0"
TEAM = ["Rahul Nair", "Kavya Raj", "Sahira Nazar", "Yashwant M"]


@st.cache_data
def get_data():
    return load_data()


def location_label(row):
    return f"{row['Location_ID']} · {row['Location_Name']}"


def show_map(fmap, key, height=480, clickable=False):
    """Render a Folium map. Only report clicks when asked, so panning doesn't rerun the app."""
    return st_folium(fmap, key=key, height=height, use_container_width=True,
                     returned_objects=["last_clicked"] if clickable else [])


# ---------------------------------------------------------------- data
try:
    all_df = get_data()
except DataError as exc:
    st.error(f"Could not load the dataset.\n\n{exc}")
    st.stop()

# ---------------------------------------------------------------- sidebar
st.sidebar.title("📍 Smart Location Finder")
st.sidebar.caption("Colleges & Universities · Ernakulam, Kerala")
types = st.sidebar.multiselect("Type", sorted(all_df["Type"].unique()), placeholder="All types")
cities = st.sidebar.multiselect("Town", sorted(all_df["City"].unique()), placeholder="All towns")
df = filter_locations(all_df, types, cities).reset_index(drop=True)
if types or cities:
    st.sidebar.info(f"Showing {len(df)} of {len(all_df)} locations")
st.sidebar.divider()
st.sidebar.markdown("**Team**  \n" + "  \n".join(TEAM))
st.sidebar.caption(f"MCA, JAIN (Deemed-to-be University), Kochi · v{APP_VERSION}")

if df.empty:
    st.warning("No locations match the filters. Clear a filter in the sidebar.")
    st.stop()

labels = {location_label(r): r for _, r in df.iterrows()}
label_list = list(labels)

# ---------------------------------------------------------------- header
st.title(APP_NAME)
st.caption("Find colleges and universities in Ernakulam district, measure distances between them, "
           "and discover what's nearby. Distances are straight-line (Haversine) distances.")

SECTIONS = ["🗺️ Map", "🔍 Search", "📏 Distance", "📍 Nearby", "📊 Analysis", "📁 Dataset"]
# A section switcher instead of st.tabs: only the visible section is drawn, so
# Leaflet maps always know their size (maps drawn inside hidden tabs zoom wrongly).
page = st.segmented_control("Section", SECTIONS, default=SECTIONS[0], label_visibility="collapsed") or SECTIONS[0]

# ======================================================= MAP
if page == "🗺️ Map":
    s = summary(df)
    c = st.columns(4)
    c[0].metric("Locations", s["locations"])
    c[1].metric("Universities", s["universities"])
    c[2].metric("Colleges", s["colleges"])
    c[3].metric("Towns covered", s["cities"])
    st.caption("Red markers = universities, blue = colleges. Click a marker for its address and coordinates.")
    show_map(full_map(df), key="overview", height=540)

# ======================================================= SEARCH
if page == "🔍 Search":
    col1, col2 = st.columns([3, 1])
    keyword = col1.text_input("Search", placeholder="Type part of a name, e.g. 'rajagiri' or 'kalamassery'")
    field = col2.radio("Search in", ["Name", "Town"], horizontal=True)
    if keyword.strip():
        results = search(df, keyword, "city" if field == "Town" else "name")
        if results.empty:
            st.warning("No location found. Check the spelling or try a shorter word.")
        else:
            st.success(f"{len(results)} result(s)")
            for _, row in results.iterrows():
                with st.container(border=True):
                    st.markdown(f"**{row['Location_Name']}**  ·  `{row['Location_ID']}`  ·  {row['Type']}")
                    st.write(row["Full_Address"])
                    st.caption(f"Latitude {row['Latitude']:.6f} · Longitude {row['Longitude']:.6f} · "
                               f"[Open in Google Maps](https://www.google.com/maps?q={row['Latitude']},{row['Longitude']})")
    else:
        st.info("Start typing to search. The search ignores capital letters and matches part of a word.")

# ======================================================= DISTANCE
if page == "📏 Distance":
    if len(label_list) < 2:
        st.info("Need at least two locations. Clear the filters in the sidebar.")
    else:
        col1, col2 = st.columns(2)
        first = col1.selectbox("From", label_list, index=0)
        second = col2.selectbox("To", label_list, index=1)
        if first == second:
            st.warning("Pick two different locations.")
        else:
            a, b = labels[first], labels[second]
            d = distance_between(a, b)
            m = st.columns(3)
            m[0].metric("Straight-line distance", f"{d['km']:.2f} km")
            m[1].metric("Direction", d["direction"], f"{d['bearing']:.0f}° bearing", delta_color="off")
            m[2].metric("Same town?", "Yes" if a["City"] == b["City"] else "No")
            st.caption("Road distance is usually longer than the straight-line distance.")
            show_map(distance_map(a, b, d["km"]), key="distance")

# ======================================================= NEARBY
if page == "📍 Nearby":
    mode = st.radio("Start from", ["A college in the list", "My own coordinates", "A point I click on the map"],
                    horizontal=True)
    lat = lon = None
    exclude = None
    start_label = ""
    if mode == "A college in the list":
        start = labels[st.selectbox("Starting college", label_list, key="near_start")]
        lat, lon, start_label, exclude = start["Latitude"], start["Longitude"], start["Location_Name"], start["Location_ID"]
    elif mode == "My own coordinates":
        c1, c2 = st.columns(2)
        lat = c1.number_input("Latitude", -90.0, 90.0, 10.0159, format="%.5f")
        lon = c2.number_input("Longitude", -180.0, 180.0, 76.3419, format="%.5f")
        start_label = f"({lat:.5f}, {lon:.5f})"
    else:
        st.caption("Click anywhere on this map to set your starting point.")
        picked = show_map(full_map(df, legend=False), key="picker", height=360, clickable=True)
        click = (picked or {}).get("last_clicked")
        if click:
            st.session_state.clicked = (click["lat"], click["lng"])
        if "clicked" in st.session_state:
            lat, lon = st.session_state.clicked
            start_label = f"clicked point ({lat:.5f}, {lon:.5f})"
            st.success(f"Starting point: {lat:.5f}, {lon:.5f}")
        else:
            st.info("No point chosen yet.")

    if lat is not None:
        how = st.radio("Show", ["The closest few", "Everything within a radius"], horizontal=True)
        if how == "The closest few":
            k = st.slider("How many?", 1, max(1, len(df) - (1 if exclude else 0)), min(5, len(df)))
            found = nearest_locations(df, lat, lon, k=k, exclude_id=exclude)
            radius = None
        else:
            radius = st.slider("Radius (km)", 1, 50, 5)
            found = within_radius(df, lat, lon, radius, exclude_id=exclude)

        if found.empty:
            st.warning("Nothing found. Try a bigger radius.")
        else:
            table = found[["Location_Name", "Type", "City", "Distance_km"]].copy()
            table.index = range(1, len(table) + 1)
            st.dataframe(table.style.format({"Distance_km": "{:.2f} km"}), width="stretch")
            show_map(nearest_map(lat, lon, found, start_label, radius_km=radius), key="nearby")

# ======================================================= ANALYSIS
if page == "📊 Analysis":
    if len(df) < 2:
        st.info("Need at least two locations for the analysis.")
    else:
        stats = pair_stats(df)
        c = st.columns(3)
        c[0].metric("Average distance between two locations", f"{stats['average_km']:.1f} km")
        c[1].metric("Closest pair", f"{stats['closest']['km']:.2f} km")
        c[2].metric("Farthest pair", f"{stats['farthest']['km']:.1f} km")
        st.caption(f"Closest: {stats['closest']['from']} ↔ {stats['closest']['to']}.  "
                   f"Farthest: {stats['farthest']['from']} ↔ {stats['farthest']['to']}.  "
                   f"Based on {stats['pairs']} pairs.")

        left, right = st.columns(2)
        with left:
            st.markdown("##### Locations per town")
            per_town = df["City"].value_counts().rename_axis("Town").reset_index(name="Locations")
            chart = alt.Chart(per_town).mark_bar(color=BLUE, cornerRadiusEnd=4).encode(
                x=alt.X("Locations:Q", title="Number of locations", axis=alt.Axis(tickMinStep=1)),
                y=alt.Y("Town:N", sort="-x", title=None, axis=alt.Axis(labelOverlap=False)),
                tooltip=["Town", "Locations"],
            ).properties(height=max(220, 30 * len(per_town)))
            st.altair_chart(chart, width="stretch")
        with right:
            st.markdown("##### How far is the nearest neighbour?")
            iso = isolation_ranking(df)
            chart = alt.Chart(iso).mark_bar(color=BLUE, cornerRadiusEnd=4).encode(
                x=alt.X("Nearest_km:Q", title="Distance to nearest other location (km)"),
                y=alt.Y("Location_ID:N", sort="-x", title=None, axis=alt.Axis(labelOverlap=False)),
                tooltip=["Location_Name", "Nearest_Neighbour",
                         alt.Tooltip("Nearest_km:Q", format=".2f", title="km")],
            ).properties(height=max(220, 24 * len(iso)))
            st.altair_chart(chart, width="stretch")
            st.caption("Long bars are isolated colleges: students there have few alternatives nearby.")

        st.markdown("##### Distance matrix (km)")
        matrix = distance_matrix(df).round(1)
        st.dataframe(matrix.style.background_gradient(cmap="Blues").format("{:.1f}"), width="stretch")
        st.download_button("⬇️ Download distance matrix (CSV)", matrix.to_csv().encode("utf-8"),
                           "distance_matrix.csv", "text/csv")

# ======================================================= DATASET
if page == "📁 Dataset":
    st.markdown(f"**{len(df)} locations** collected from OpenStreetMap and Wikipedia, cross-checked on Google Maps.")
    st.dataframe(df, width="stretch", hide_index=True)
    c1, c2 = st.columns(2)
    c1.download_button("⬇️ Download CSV", df.to_csv(index=False).encode("utf-8"), "colleges.csv", "text/csv")
    c2.download_button("⬇️ Download JSON", df.to_json(orient="records", indent=2).encode("utf-8"),
                       "colleges.json", "application/json")
