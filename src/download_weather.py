from pathlib import Path
import geopandas as gpd
import pandas as pd
import requests
import argparse

def build_weather_lookup(dno_path):
    dno = gpd.read_file(dno_path)

    dno["centroid"] = dno.geometry.centroid
    centroids = dno.set_geometry("centroid").to_crs(epsg=4326)

    dno["lat"] = centroids.geometry.y
    dno["lon"] = centroids.geometry.x

    weather_lookup = (
        dno[["ID", "Name", "Area", "DNO", "DNO_Full", "lat", "lon"]]
        .rename(columns={"ID": "pes_id", "Name": "pes_name"})
    )

    return weather_lookup


def get_weather_for_region(
    pes_id,
    lat,
    lon,
    start_date="2025-01-01",
    end_date="2025-12-31"
) -> pd.DataFrame:

    url = "https://archive-api.open-meteo.com/v1/archive"

    params = {
        "latitude": lat,
        "longitude": lon,
        "start_date": start_date,
        "end_date": end_date,
        "hourly": [
            "temperature_2m",
            "cloud_cover",
            "precipitation",
            "wind_speed_10m",
            "shortwave_radiation",
        ],
        "timezone": "UTC",
    }

    response = requests.get(url, params=params)
    response.raise_for_status()

    hourly_data = response.json()["hourly"]

    weather_df = pd.DataFrame(hourly_data)
    weather_df["time"] = pd.to_datetime(weather_df["time"], utc=True)
    weather_df["pes_id"] = pes_id

    return weather_df


def download_weather_data(
    weather_lookup: pd.DataFrame,
    start_date: str,
    end_date: str
) -> pd.DataFrame:

    all_weather = []

    for _, row in weather_lookup.iterrows():
        print(f"Downloading weather for {row['pes_id']} - {row['Area']}")

        region_weather = get_weather_for_region(
            pes_id=row["pes_id"],
            lat=row["lat"],
            lon=row["lon"],
            start_date=start_date,
            end_date=end_date,
        )

        all_weather.append(region_weather)

    weather = pd.concat(all_weather, ignore_index=True)

    return weather


if __name__ == "__main__":

    parser = argparse.ArgumentParser()

    parser.add_argument("--start-date", required=True)
    parser.add_argument("--end-date", required=True)

    args = parser.parse_args()

    dno_path = "data/raw/gb-dno-license-areas-20240503-as-geojson.geojson"

    weather_lookup = build_weather_lookup(dno_path)

    weather = download_weather_data(
        weather_lookup=weather_lookup,
        start_date=args.start_date,
        end_date=args.end_date,
    )

    output_path = Path("data/raw/test_weather.csv")
    output_path.parent.mkdir(parents=True, exist_ok=True)

    weather.to_csv(output_path, index=False)

    print(weather.shape)