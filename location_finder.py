"""
Smart Location Finder and Distance Analyzer - console version
Category: Colleges and Universities (Ernakulam district, Kerala)

Run:      python location_finder.py
Web app:  streamlit run app.py
"""

import webbrowser

from slf import APP_NAME
from slf.data import DataError, export_json, get_by_id, load_data, search, summary
from slf.geo import (distance_between, isolation_ranking, nearest_locations,
                     pair_stats, within_radius)
from slf.maps import distance_map, full_map, nearest_map, save_map


# ---------------------------------------------------------------- helpers
def line(char="-", n=72):
    print(char * n)


def show_table(df, cols):
    print(df[cols].to_string(index=False))


def ask_open(path):
    if input("Open the map in your browser? (y/n): ").strip().lower() == "y":
        webbrowser.open(path.resolve().as_uri())


def pick_location(df, prompt):
    """Let the user type an ID (CU01) or part of a name, and pick one result."""
    while True:
        text = input(prompt).strip()
        if not text:
            return None
        row = get_by_id(df, text)
        if row is not None:
            return row
        matches = search(df, text)
        if matches.empty:
            print("  No match. Try again (or press Enter to cancel).")
        elif len(matches) == 1:
            row = matches.iloc[0]
            print(f"  Selected: {row['Location_Name']}")
            return row
        else:
            print("  More than one match:")
            show_table(matches, ["Location_ID", "Location_Name"])
            print("  Type the Location_ID to choose one.")


def ask_float(prompt, low, high):
    try:
        value = float(input(prompt))
    except ValueError:
        print("Please enter a number.")
        return None
    if not low <= value <= high:
        print(f"Please enter a value between {low} and {high}.")
        return None
    return value


def pick_start(df):
    """Starting point: a college from the list or the user's own coordinates."""
    print("Starting point:")
    print("  1. Pick a college from the list")
    print("  2. Enter my own latitude and longitude")
    choice = input("Choice: ").strip()
    if choice == "1":
        start = pick_location(df, "Starting college (ID or name): ")
        if start is None:
            return None
        return start["Latitude"], start["Longitude"], start["Location_Name"], start["Location_ID"]
    if choice == "2":
        lat = ask_float("Latitude  (e.g. 10.0159): ", -90, 90)
        lon = ask_float("Longitude (e.g. 76.3419): ", -180, 180) if lat is not None else None
        if lat is None or lon is None:
            return None
        return lat, lon, f"({lat:.5f}, {lon:.5f})", None
    print("Invalid choice.")
    return None


# ---------------------------------------------------------------- menu actions
def menu_list_all(df):
    line()
    show_table(df, ["Location_ID", "Location_Name", "Type", "City"])
    s = summary(df)
    print(f"\nTotal: {s['locations']} locations ({s['universities']} universities, "
          f"{s['colleges']} colleges) in {s['cities']} towns.")


def menu_search(df):
    field = "city" if input("Search by (1) name or (2) town? ").strip() == "2" else "name"
    keyword = input("Enter the search text: ")
    results = search(df, keyword, field)
    line()
    if results.empty:
        print("No location found.")
        return
    print(f"{len(results)} result(s) found:\n")
    for _, row in results.iterrows():
        print(f"[{row['Location_ID']}] {row['Location_Name']}  ({row['Type']})")
        print(f"   Address  : {row['Full_Address']}")
        print(f"   Latitude : {row['Latitude']:.6f}")
        print(f"   Longitude: {row['Longitude']:.6f}\n")


def menu_distance(df):
    print("Choose two locations (type a Location_ID like CU01, or part of a name).")
    a = pick_location(df, "First location : ")
    b = pick_location(df, "Second location: ") if a is not None else None
    if a is None or b is None:
        return
    d = distance_between(a, b)
    line()
    print(f"From      : {a['Location_Name']}")
    print(f"To        : {b['Location_Name']}")
    print(f"Distance  : {d['km']:.2f} km (straight line, Haversine)")
    print(f"Direction : {d['direction']} ({d['bearing']:.0f}°)")
    path = save_map(distance_map(a, b, d["km"]), "distance_map.html")
    print(f"Map saved : {path}")
    ask_open(path)


def menu_nearest(df):
    start = pick_start(df)
    if start is None:
        return
    lat, lon, label, exclude = start
    k = int(ask_float("How many results? (1-25): ", 1, 25) or 5)
    nearest = nearest_locations(df, lat, lon, k=k, exclude_id=exclude)
    line()
    print(f"{k} nearest colleges/universities to {label}:\n")
    for i, row in nearest.iterrows():
        print(f"{i + 1:>2}. {row['Location_Name']:<60} {row['Distance_km']:>7.2f} km")
    path = save_map(nearest_map(lat, lon, nearest, label), "nearest_map.html")
    print(f"\nMap saved: {path}")
    ask_open(path)


def menu_radius(df):
    start = pick_start(df)
    if start is None:
        return
    lat, lon, label, exclude = start
    radius = ask_float("Radius in km (e.g. 5): ", 0.1, 200)
    if radius is None:
        return
    found = within_radius(df, lat, lon, radius, exclude_id=exclude)
    line()
    if found.empty:
        print(f"No colleges within {radius} km of {label}.")
        return
    print(f"{len(found)} location(s) within {radius} km of {label}:\n")
    for i, row in found.iterrows():
        print(f"{i + 1:>2}. {row['Location_Name']:<60} {row['Distance_km']:>7.2f} km")
    path = save_map(nearest_map(lat, lon, found, label, radius_km=radius), "radius_map.html")
    print(f"\nMap saved: {path}")
    ask_open(path)


def menu_stats(df):
    s = pair_stats(df)
    line()
    print(f"Pairs compared   : {s['pairs']}")
    print(f"Closest pair     : {s['closest']['from']} <-> {s['closest']['to']} "
          f"({s['closest']['km']:.2f} km)")
    print(f"Farthest pair    : {s['farthest']['from']} <-> {s['farthest']['to']} "
          f"({s['farthest']['km']:.2f} km)")
    print(f"Average distance : {s['average_km']:.2f} km   (median {s['median_km']:.2f} km)")
    print("\nMost isolated locations (distance to nearest other location):")
    top = isolation_ranking(df).head(5)
    for _, row in top.iterrows():
        print(f"  {row['Location_Name']:<55} {row['Nearest_km']:>6.2f} km")


def menu_map(df):
    path = save_map(full_map(df), "colleges_map.html")
    print(f"Interactive map with {len(df)} markers saved: {path}")
    ask_open(path)


# ---------------------------------------------------------------- main
def main():
    try:
        df = load_data()
    except DataError as exc:
        print(f"Could not load the dataset:\n{exc}")
        return
    export_json(df)  # keep the JSON copy in sync with the CSV

    actions = {
        "1": ("View all locations", menu_list_all),
        "2": ("Search by name or town", menu_search),
        "3": ("Distance between two locations", menu_distance),
        "4": ("Find nearest locations", menu_nearest),
        "5": ("Find locations within a radius", menu_radius),
        "6": ("Distance statistics", menu_stats),
        "7": ("Generate interactive map", menu_map),
    }

    while True:
        line("=")
        print(f" {APP_NAME.upper()}")
        print(" Category: Colleges and Universities - Ernakulam, Kerala")
        line("=")
        for key, (label, _) in actions.items():
            print(f" {key}. {label}")
        print(" 0. Exit")
        choice = input("\nEnter your choice: ").strip()

        if choice == "0":
            print("Goodbye!")
            break
        if choice in actions:
            try:
                actions[choice][1](df)
            except (KeyboardInterrupt, EOFError):
                print("\nCancelled.")
            input("\nPress Enter to continue...")
        else:
            print("Invalid choice, try again.")


if __name__ == "__main__":
    main()
