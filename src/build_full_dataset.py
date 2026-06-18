from datetime import datetime 
from pathlib import Path
import argparse

import pandas as pd
import geopandas as gpd
import pytz
import requests
from pvlive_api import PVLive 

def download_pv_data(start_date, end_date):
    pvl = PVLive(retries=3, ssl_verify=True, domain_url="api.pvlive.uk")
#create datetime objects from start and end date strings 
    start = datetime.fromisoformat(start_date).replace(tzinfo=pytz.utc)
    end = datetime.fromisoformat(end_date).replace(tzinfo=pytz.utc)

#create dataframe that stores all the pv data from all regions 
    all_data=[]

    for pes_id in pvl.pes_ids:
        #skip over national average pes_id=0
        if pes_id == 0:
            continue
        print(f"Downloading PV data for pes {pes_id}")

        df_region = pvl.between(start=start, end=end, entity_type="pes",
                                entity_id=pes_id, extra_fields="installedcapacity_mwp",
                                dataframe=True)
        all_data.append(df_region)

    pv = pd.concat(all_data, ignore_index = True)
    #df comes in descending order change to ascending order
    pv = pv.sort_values(["pes_id", "datetime_gmt"])
    #create capacity factor column
    pv["capacity_factor"] = (pv["generation_mw"]/pv["installedcapacity_mwp"])

    return pv


def build_weather_lookup(dno_path):
    'Function that gets lat lon of middle of each pes region to then get weather for'
    'PV generation estimates aggregated by DNO License Area '
    '(a.k.a PES region) ie getting DNO licensce area boundary'
    ' file from NESO to get lat and lon points per region downloaded '
    'from https://www.neso.energy/data-portal/gis-boundaries-gb-dno-license-areas'
   
    dno = gpd.read_file(dno_path)

    dno["centroid"] = dno.geometry.centroid
    centroids = dno.set_geometry("centroid").to_crs(epsg=4326)

    dno["lat"] = centroids.geometry.y
    dno["lon"] = centroids.geometry.x

    
    weather_lookup = (dno[["ID", "Name", "Area", "DNO", "DNO_Full", "lat", "lon"]]
        .rename(columns={"ID": "pes_id", "Name": "pes_name"}))

    return weather_lookup


def get_weather_for_region(pes_id, lat, lon, start_date, end_date):
    'get weather for lat lon regions from open meteo'
    
    url = "https://archive-api.open-meteo.com/v1/archive"

    params = {"latitude": lat,"longitude": lon, "start_date": start_date,
              "end_date": end_date,
            "hourly": ["temperature_2m","cloud_cover","precipitation","wind_speed_10m",
            "shortwave_radiation",],"timezone": "UTC",}

    response = requests.get(url, params=params)
    response.raise_for_status()

    weather = pd.DataFrame(response.json()["hourly"])
    weather["time"] = pd.to_datetime(weather["time"], utc=True)
    weather["pes_id"] = pes_id

    return weather


def download_weather_data(weather_lookup, start_date, end_date):
    all_weather = []

    for _, row in weather_lookup.iterrows():
        print(f"Downloading weather for {row['pes_id']} - {row['Area']}")

        region_weather = get_weather_for_region(
            pes_id=row["pes_id"],lat=row["lat"],lon=row["lon"],start_date=start_date,
            end_date=end_date,)

        all_weather.append(region_weather)

    weather = pd.concat(all_weather, ignore_index=True)

    return weather


def build_final_dataset(pv, weather):
    pv["datetime_gmt"] = pd.to_datetime(pv["datetime_gmt"], utc=True)

    pv_hourly = (pv.set_index("datetime_gmt").groupby("pes_id").resample("1h")
        .mean(numeric_only=True).reset_index())

    weather = weather.rename(columns={"time": "datetime_gmt"})

    #merge weather and pv data
    df = pd.merge(pv_hourly,weather,on=["datetime_gmt", "pes_id"],how="inner")

    return df


if __name__ == "__main__":
    parser = argparse.ArgumentParser()

    parser.add_argument("--start-date", required=True)
    parser.add_argument("--end-date", required=True)

    args = parser.parse_args()

    dno_path = "data/raw/gb-dno-license-areas-20240503-as-geojson.geojson"

    pv = download_pv_data(start_date=args.start_date,end_date=args.end_date)

    weather_lookup = build_weather_lookup(dno_path)

    weather = download_weather_data(weather_lookup=weather_lookup,
                        start_date=args.start_date,end_date=args.end_date)

    df = build_final_dataset(pv, weather)

    output_path = Path(f"data/processed/test_weather_solar_{args.start_date}_to_{args.end_date}.csv")

    output_path.parent.mkdir(parents=True, exist_ok=True)

    df.to_csv(output_path, index=False)

    print(f"Saved final dataset to {output_path}")
    print(df.shape)