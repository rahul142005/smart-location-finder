# 📍 Smart Location Finder and Distance Analyzer

**Category:** Colleges and Universities, Ernakulam district, Kerala
**Live app:** https://ernakulam-location-finder.streamlit.app

A Python application that helps students and parents find colleges and universities in Ernakulam district, measure the distance between any two of them, and see what's nearby on an interactive map.

Built by **Rahul Nair, Kavya Raj, Sahira Nazar and Yashwant M** (MCA, JAIN Deemed-to-be University, Kochi) for Employability Skills.

## Features

| Feature | What it does |
|---|---|
| 🗺️ Interactive map | All 26 locations on an OpenStreetMap map. Red = university, blue = college. Click a marker for the address and coordinates. |
| 🔍 Search | Case-insensitive partial search by name or by town, with a Google Maps link for each result. |
| 📏 Distance | Straight-line distance (Haversine formula) and compass direction between any two locations, drawn on a map. |
| 📍 Nearby | The k nearest locations, or everything within a chosen radius, starting from a college, your own coordinates, or a point you click on the map. |
| 📊 Analysis | Average, closest and farthest pairs, locations per town, the most isolated colleges, and a full distance matrix (downloadable). |
| 📁 Dataset | View the data and download it as CSV or JSON. |
| 🧭 Filters | Limit everything to universities or colleges, or to chosen towns. |

There are two ways to use it: the **web app** (`app.py`) and the original **console menu** (`location_finder.py`). Both use the same logic in the `slf` package.

## How to run

```bash
pip install -r requirements.txt
streamlit run app.py              # web app, opens in the browser
python location_finder.py         # console menu
python -m unittest discover tests # 14 unit tests
```

## Project structure

```
SmartLocationFinder/
├── app.py                 # Streamlit web app (6 tabs)
├── location_finder.py     # console menu (7 options)
├── slf/
│   ├── data.py            # load, validate, search, filter, export JSON
│   ├── geo.py             # Haversine, bearing, nearest, radius, distance matrix, statistics
│   └── maps.py            # Folium maps (all locations, nearest, distance)
├── data/
│   ├── colleges.csv       # the dataset (26 locations)
│   └── colleges.json      # same data in JSON
├── tests/test_core.py     # unit tests
└── requirements.txt
```

## Haversine formula

```
a = sin²(Δφ/2) + cos φ1 · cos φ2 · sin²(Δλ/2)
c = 2 · atan2(√a, √(1−a))
d = R · c          (R = 6371 km)
```

Distances are straight-line ("as the crow flies"), so road distances on Google Maps are longer.

## Data source

Names, addresses and coordinates were collected from OpenStreetMap (Nominatim) and Wikipedia, and cross-checked on Google Maps.
Fields: `Location_ID, Location_Name, Category, Type, Full_Address, City, Latitude, Longitude`.
