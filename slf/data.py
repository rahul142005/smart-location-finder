"""
data.py - loading, checking and searching the location dataset.

The dataset is a CSV file with one row per location:
Location_ID, Location_Name, Category, Type, Full_Address, City, Latitude, Longitude
"""

import json
from pathlib import Path

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parent.parent
CSV_FILE = PROJECT_ROOT / "data" / "colleges.csv"
JSON_FILE = PROJECT_ROOT / "data" / "colleges.json"

REQUIRED_COLUMNS = ["Location_ID", "Location_Name", "Category", "Type",
                    "Full_Address", "City", "Latitude", "Longitude"]

# Rough bounding box of Ernakulam district, used to catch typing mistakes
# in coordinates (for example, latitude and longitude swapped).
DISTRICT_BOUNDS = {"lat": (9.70, 10.35), "lon": (76.10, 76.80)}


class DataError(Exception):
    """Raised when the dataset file is missing or broken."""


def load_data(csv_path=CSV_FILE):
    """Read the CSV into a DataFrame and check it. Raises DataError on problems."""
    csv_path = Path(csv_path)
    if not csv_path.exists():
        raise DataError(f"Dataset not found: {csv_path}")

    df = pd.read_csv(csv_path)
    missing = [c for c in REQUIRED_COLUMNS if c not in df.columns]
    if missing:
        raise DataError("Dataset is missing columns: " + ", ".join(missing))

    df = df[REQUIRED_COLUMNS].copy()
    for col in ("Location_ID", "Location_Name", "Type", "City", "Full_Address"):
        df[col] = df[col].astype(str).str.strip()
    df["Latitude"] = pd.to_numeric(df["Latitude"], errors="coerce")
    df["Longitude"] = pd.to_numeric(df["Longitude"], errors="coerce")

    problems = validate(df)
    if problems:
        raise DataError("Dataset has problems:\n  " + "\n  ".join(problems))
    return df.reset_index(drop=True)


def validate(df):
    """Return a list of problems found in the data (empty list = all good)."""
    problems = []
    if df["Location_ID"].duplicated().any():
        dupes = df.loc[df["Location_ID"].duplicated(), "Location_ID"].tolist()
        problems.append(f"Duplicate Location_IDs: {dupes}")
    if df[["Latitude", "Longitude"]].isna().any().any():
        bad = df.loc[df[["Latitude", "Longitude"]].isna().any(axis=1), "Location_ID"].tolist()
        problems.append(f"Missing or non-numeric coordinates: {bad}")
    lat_lo, lat_hi = DISTRICT_BOUNDS["lat"]
    lon_lo, lon_hi = DISTRICT_BOUNDS["lon"]
    outside = df[~df["Latitude"].between(lat_lo, lat_hi) | ~df["Longitude"].between(lon_lo, lon_hi)]
    if not outside.empty:
        problems.append(f"Coordinates outside Ernakulam district: {outside['Location_ID'].tolist()}")
    return problems


def export_json(df, json_path=JSON_FILE):
    """Save the same dataset as JSON (a list of records)."""
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(df.to_dict(orient="records"), f, indent=2, ensure_ascii=False)
    return json_path


def search(df, keyword, field="name"):
    """Case-insensitive partial match on the name (field='name') or city (field='city')."""
    keyword = (keyword or "").strip()
    if not keyword:
        return df.iloc[0:0]
    column = "City" if field == "city" else "Location_Name"
    mask = df[column].str.contains(keyword, case=False, na=False, regex=False)
    return df[mask]


def get_by_id(df, loc_id):
    """Return one row (as a Series) for a Location_ID, or None."""
    match = df[df["Location_ID"].str.upper() == str(loc_id).strip().upper()]
    return None if match.empty else match.iloc[0]


def filter_locations(df, types=None, cities=None):
    """Keep only the chosen types and cities (None or empty = keep all)."""
    out = df
    if types:
        out = out[out["Type"].isin(types)]
    if cities:
        out = out[out["City"].isin(cities)]
    return out


def summary(df):
    """Quick facts for the dashboard."""
    return {
        "locations": len(df),
        "universities": int((df["Type"] == "University").sum()),
        "colleges": int((df["Type"] == "College").sum()),
        "cities": df["City"].nunique(),
        "busiest_city": df["City"].value_counts().idxmax(),
    }
