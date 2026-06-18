from pathlib import Path
import pandas as pd


def build_dataset(pv_path, weather_path):
    pv = pd.read_csv(pv_path)
    weather = pd.read_csv(weather_path)

    # Convert PV to hourly
    pv["datetime_gmt"] = pd.to_datetime(pv["datetime_gmt"], utc=True)

    pv_hourly = (
        pv
        .set_index("datetime_gmt")
        .groupby("pes_id")
        .resample("1h")
        .mean(numeric_only=True)
        .reset_index()
    )

    # Clean weather data
    weather = weather.drop(columns=["Unnamed: 0"], errors="ignore")
    weather["time"] = pd.to_datetime(weather["time"], utc=True)
    weather = weather.rename(columns={"time": "datetime_gmt"})

    # Merge PV and weather
    df = pd.merge(
        pv_hourly,
        weather,
        on=["datetime_gmt", "pes_id"],
        how="inner"
    )

    df = df.drop(columns=["Unnamed: 0"], errors="ignore")

    return df


if __name__ == "__main__":

    pv_path = "data/raw/pv_2025_all_regions.csv"
    weather_path = "data/raw/weather_2025_all_regions.csv"

    df = build_dataset(pv_path, weather_path)

    output_path = Path("data/processed/test_weather_solar_2025_all_regions.csv")
    output_path.parent.mkdir(parents=True, exist_ok=True)

    df.to_csv(output_path, index=False)

    print(f"Saved processed dataset to {output_path}")
    print(df.shape)



