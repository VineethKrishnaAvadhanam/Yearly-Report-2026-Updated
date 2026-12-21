import os
import pandas as pd

from datetime import timedelta

from user_id_modules.config import OUTPUT_PATH


# ============================================================
# FETCH DISTINCT USER IDS FOR ONE DAY
# ============================================================

def fetch_daily_user_ids(
    cursor,
    table_name,
    date_column,
    current_date
):

    query = f"""
        SELECT DISTINCT user_id
        FROM `{table_name}`
        WHERE `{date_column}` >= %s
          AND `{date_column}` < %s
          AND user_id IS NOT NULL
    """

    next_date = current_date + timedelta(days=1)

    cursor.execute(
        query,
        (
            current_date.strftime("%Y-%m-%d"),
            next_date.strftime("%Y-%m-%d")
        )
    )

    rows = cursor.fetchall()

    df = pd.DataFrame(
        rows,
        columns=["user_id"]
    )

    return df.drop_duplicates(
        subset=["user_id"]
    )


# ============================================================
# EXTRACT DAILY USER IDS FOR ONE SOURCE
# ============================================================

def extract_daily_user_ids(
    cursor,
    folder_name,
    table_name,
    date_column,
    start_date,
    end_date
):

    print("\n" + "=" * 60)
    print(f"STARTING DAILY EXTRACTION: {folder_name.upper()}")
    print(f"Database table: {table_name}")
    print(f"Date column: {date_column}")
    print(f"Date range: {start_date} to {end_date}")
    print("=" * 60)

    output_folder = os.path.join(
        OUTPUT_PATH,
        folder_name
    )

    os.makedirs(
        output_folder,
        exist_ok=True
    )

    current_date = start_date

    total_days = (
        (end_date - start_date).days + 1
    )

    day_number = 0
    total_records = 0

    while current_date <= end_date:

        day_number += 1

        df = fetch_daily_user_ids(
            cursor,
            table_name,
            date_column,
            current_date
        )

        filename = (
            f"{folder_name}_user_id_"
            f"{current_date.strftime('%Y-%m-%d')}.csv"
        )

        output_file = os.path.join(
            output_folder,
            filename
        )

        df.to_csv(
            output_file,
            index=False
        )

        daily_count = len(df)

        total_records += daily_count

        print(
            f"{current_date} | "
            f"{day_number}/{total_days} | "
            f"{daily_count} users saved"
        )

        current_date += timedelta(days=1)

    print("\nDaily extraction completed.")
    print(f"Daily files generated: {day_number}")
    print(f"Total records extracted: {total_records}")

    return day_number, total_records