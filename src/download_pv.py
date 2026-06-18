from datetime import datetime
from pathlib import Path
import argparse
import pandas as pd
import pytz
from pvlive_api import PVLive


def download_pv_data(start_date, end_date):
    """Download regional PVLive PES data between two dates."""

    pvl = PVLive(
        retries=3,
        ssl_verify=True,
        domain_url="api.pvlive.uk"
    )
#convert string to a datetime
    start = datetime.fromisoformat(start_date).replace(tzinfo=pytz.utc)
    end = datetime.fromisoformat(end_date).replace(tzinfo=pytz.utc)

#create empty list
    all_data = []

    #skip over the national average
    for pes_id in pvl.pes_ids:
        if pes_id == 0:
            continue

        print(f"Downloading PES region {pes_id}")

        df_region = pvl.between(
            start=start,
            end=end,
            entity_type="pes",
            entity_id=pes_id,
            extra_fields="installedcapacity_mwp",
            dataframe=True
        )

        all_data.append(df_region)

    df = pd.concat(all_data, ignore_index=True)
#sort values as they are ascending
    df = df.sort_values(["pes_id", "datetime_gmt"])
#create capacity factor column
    df["capacity_factor"] = (df["generation_mw"] / df["installedcapacity_mwp"])

    return df


if __name__ == "__main__":

    parser = argparse.ArgumentParser()

    parser.add_argument("--start-date", required=True)
    parser.add_argument("--end-date", required=True)

    args = parser.parse_args()

    df = download_pv_data(
        start_date=args.start_date,
        end_date=args.end_date
    )

    output_path = Path("data/raw/test_pv_data.csv")

    output_path.parent.mkdir(parents=True, exist_ok=True)

    df.to_csv(output_path, index=False)

    print(df.shape)