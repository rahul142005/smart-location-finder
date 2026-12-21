"""
geo.py - distance calculations.

All distances are great-circle ("as the crow flies") distances computed
with the Haversine formula on a spherical Earth of radius 6371 km:

    a = sin^2(dphi/2) + cos(phi1) * cos(phi2) * sin^2(dlambda/2)
    c = 2 * atan2(sqrt(a), sqrt(1 - a))
    d = R * c
"""

import math

import numpy as np
import pandas as pd

EARTH_RADIUS_KM = 6371.0
COMPASS = ("North", "North-East", "East", "South-East",
           "South", "South-West", "West", "North-West")


def haversine(lat1, lon1, lat2, lon2):
    """Distance in km between two (latitude, longitude) points."""
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lambda = math.radians(lon2 - lon1)
    a = math.sin(d_phi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(d_lambda / 2) ** 2
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
    return EARTH_RADIUS_KM * c


def haversine_many(lat, lon, lats, lons):
    """Vectorised Haversine: distance from one point to many points (NumPy arrays)."""
    phi1 = np.radians(lat)
    phi2 = np.radians(np.asarray(lats, dtype=float))
    d_phi = phi2 - phi1
    d_lambda = np.radians(np.asarray(lons, dtype=float) - lon)
    a = np.sin(d_phi / 2) ** 2 + np.cos(phi1) * np.cos(phi2) * np.sin(d_lambda / 2) ** 2
    return EARTH_RADIUS_KM * 2 * np.arctan2(np.sqrt(a), np.sqrt(1 - a))


def bearing(lat1, lon1, lat2, lon2):
    """Initial compass bearing from point 1 to point 2, in degrees (0 = North)."""
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    d_lambda = math.radians(lon2 - lon1)
    x = math.sin(d_lambda) * math.cos(phi2)
    y = math.cos(phi1) * math.sin(phi2) - math.sin(phi1) * math.cos(phi2) * math.cos(d_lambda)
    return (math.degrees(math.atan2(x, y)) + 360) % 360


def compass_direction(degrees):
    """Turn a bearing into one of eight directions, e.g. 'North-East'."""
    return COMPASS[int((degrees + 22.5) // 45) % 8]


def distance_between(a, b):
    """Distance and direction between two location rows (pandas Series)."""
    km = haversine(a["Latitude"], a["Longitude"], b["Latitude"], b["Longitude"])
    deg = bearing(a["Latitude"], a["Longitude"], b["Latitude"], b["Longitude"])
    return {"km": km, "bearing": deg, "direction": compass_direction(deg)}


def with_distances(df, lat, lon):
    """Copy of df with a Distance_km column measured from (lat, lon)."""
    out = df.copy()
    out["Distance_km"] = haversine_many(lat, lon, out["Latitude"], out["Longitude"])
    return out


def nearest_locations(df, lat, lon, k=5, exclude_id=None):
    """The k closest locations to (lat, lon), closest first."""
    out = with_distances(df, lat, lon)
    if exclude_id is not None:
        out = out[out["Location_ID"] != exclude_id]
    return out.sort_values("Distance_km").head(k).reset_index(drop=True)


def within_radius(df, lat, lon, radius_km, exclude_id=None):
    """Every location within radius_km of (lat, lon), closest first."""
    out = with_distances(df, lat, lon)
    if exclude_id is not None:
        out = out[out["Location_ID"] != exclude_id]
    out = out[out["Distance_km"] <= radius_km]
    return out.sort_values("Distance_km").reset_index(drop=True)


def distance_matrix(df):
    """Square DataFrame of distances (km) between every pair of locations."""
    ids = df["Location_ID"].tolist()
    rows = [haversine_many(lat, lon, df["Latitude"], df["Longitude"])
            for lat, lon in zip(df["Latitude"], df["Longitude"])]
    return pd.DataFrame(np.array(rows), index=ids, columns=ids)


def pair_stats(df):
    """Closest pair, farthest pair and average distance over all pairs."""
    matrix = distance_matrix(df)
    values = matrix.to_numpy()
    upper = np.triu_indices(len(values), k=1)       # each pair counted once
    pair_d = values[upper]
    names = dict(zip(df["Location_ID"], df["Location_Name"]))
    ids = matrix.index.tolist()

    def describe(i):
        a, b = ids[upper[0][i]], ids[upper[1][i]]
        return {"from": names[a], "to": names[b], "km": float(pair_d[i])}

    return {
        "pairs": len(pair_d),
        "closest": describe(int(pair_d.argmin())),
        "farthest": describe(int(pair_d.argmax())),
        "average_km": float(pair_d.mean()),
        "median_km": float(np.median(pair_d)),
    }


def centre_point(df):
    """Geographic mean of all locations (good enough over a small area)."""
    return float(df["Latitude"].mean()), float(df["Longitude"].mean())


def isolation_ranking(df):
    """For each location: distance to its nearest neighbour. Big value = isolated."""
    matrix = distance_matrix(df).to_numpy(copy=True)
    np.fill_diagonal(matrix, np.inf)
    nearest_idx = matrix.argmin(axis=1)
    out = df[["Location_ID", "Location_Name", "City"]].copy()
    out["Nearest_Neighbour"] = df["Location_Name"].to_numpy()[nearest_idx]
    out["Nearest_km"] = matrix.min(axis=1)
    return out.sort_values("Nearest_km", ascending=False).reset_index(drop=True)
