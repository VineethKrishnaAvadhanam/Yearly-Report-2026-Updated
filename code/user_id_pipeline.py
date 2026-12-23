
import argparse
import os
import pandas as pd

from datetime import datetime, timedelta

from utils.db_utils import get_db_connection

from user_id_modules.config import (
    TABLES,
    OUTPUT_PATH,
    CONSOLIDATED_PATH,
    create_output_directories
)

from user_id_modules.user_id_extractor import (
    extract_daily_user_ids
)
# ============================================================
# JOB 1: DAILY USER ID EXTRACTION
# ============================================================

def extract_users(
    cursor,
    folder_name,
    table_name,
    date_column,
    start_date,
    end_date
):

    print("\n" + "=" * 60)
    print(f"JOB 1: DAILY USER ID EXTRACTION - {folder_name.upper()}")
    print("=" * 60)

    daily_files, total_records = extract_daily_user_ids(
        cursor=cursor,
        folder_name=folder_name,
        table_name=table_name,
        date_column=date_column,
        start_date=start_date,
        end_date=end_date
    )

    print(f"Daily files generated: {daily_files}")
    print(f"Daily records extracted: {total_records}")

    return daily_files, total_records


# ============================================================
# JOB 2: VALIDATE DAILY CSV FILES
# ============================================================

def validate_daily_files(
    folder_name,
    start_date,
    end_date
):

    folder_path = os.path.join(
        OUTPUT_PATH,
        folder_name
    )

    if not os.path.isdir(folder_path):
        raise FileNotFoundError(
            f"Daily output folder not found: {folder_path}"
        )

    expected_dates = {
        start_date + timedelta(days=i)
        for i in range((end_date - start_date).days + 1)
    }

    existing_files = {}

    for filename in os.listdir(folder_path):

        if not filename.endswith(".csv"):
            continue

        prefix = f"{folder_name}_user_id_"

        if not filename.startswith(prefix):
            continue

        date_string = filename[len(prefix):-4]

        try:
            file_date = datetime.strptime(
                date_string,
                "%Y-%m-%d"
            ).date()

            existing_files[file_date] = os.path.join(
                folder_path,
                filename
            )

        except ValueError:
            continue

    existing_dates = set(existing_files.keys())

    missing_dates = sorted(
        expected_dates - existing_dates
    )

    if missing_dates:
        raise ValueError(
            f"Missing {len(missing_dates)} daily CSV files "
            f"for {folder_name}: {missing_dates}"
        )

    return [
        existing_files[current_date]
        for current_date in sorted(expected_dates)
    ]


# ============================================================
# JOB 2: CONSOLIDATE DAILY CSV FILES
# ============================================================

def consolidate_user_ids(
    folder_name,
    start_date,
    end_date
):

    print("\n" + "-" * 60)
    print(f"JOB 2: USER ID CONSOLIDATION - {folder_name.upper()}")
    print("-" * 60)

    csv_files = validate_daily_files(
        folder_name,
        start_date,
        end_date
    )

    print(f"Daily CSV files found: {len(csv_files)}")

    dataframes = []

    for file in csv_files:

        df = pd.read_csv(file)

        if "user_id" not in df.columns:
            raise ValueError(
                f"Missing user_id column in {file}"
            )

        dataframes.append(
            df[["user_id"]]
        )

    if dataframes:
        combined_df = pd.concat(
            dataframes,
            ignore_index=True
        )
    else:
        combined_df = pd.DataFrame(columns=["user_id"])

    total_records = len(combined_df)

    combined_df = (
        combined_df
        .dropna(subset=["user_id"])
        .drop_duplicates(subset=["user_id"])
        .sort_values(by="user_id")
        .reset_index(drop=True)
    )

    os.makedirs(
        CONSOLIDATED_PATH,
        exist_ok=True
    )

    output_file = os.path.join(
        CONSOLIDATED_PATH,
        f"{folder_name}_distinct_user_ids.csv"
    )

    combined_df.to_csv(
        output_file,
        index=False
    )

    distinct_users = len(combined_df)

    print(f"\nTotal records: {total_records}")
    print(f"Distinct users: {distinct_users}")
    print(f"Duplicates removed: {total_records - distinct_users}")
    print(f"Consolidated CSV saved: {output_file}")

    return distinct_users


# ============================================================
# PROCESS ONE SOURCE: JOB 1 + JOB 2
# ============================================================

def process_source(
    cursor,
    folder_name,
    table_name,
    date_column,
    start_date,
    end_date
):

    print("\n" + "#" * 60)
    print(f"PROCESSING SOURCE: {folder_name.upper()}")
    print("#" * 60)

    # Job 1: Extract daily user IDs
    daily_files, total_records = extract_users(
        cursor=cursor,
        folder_name=folder_name,
        table_name=table_name,
        date_column=date_column,
        start_date=start_date,
        end_date=end_date
    )

    # Job 2: Consolidate daily user IDs
    distinct_users = consolidate_user_ids(
        folder_name=folder_name,
        start_date=start_date,
        end_date=end_date
    )

    print("\n" + "#" * 60)
    print(f"{folder_name.upper()} PROCESS COMPLETED")
    print(f"Daily files: {daily_files}")
    print(f"Total records: {total_records}")
    print(f"Distinct users: {distinct_users}")
    print("#" * 60)

    return {
        "source": folder_name,
        "daily_files": daily_files,
        "total_records": total_records,
        "distinct_users": distinct_users
    }






# ============================================================
# RUN COMPLETE PIPELINE
# ============================================================

def run_pipeline(start_date, end_date):

    connection = None
    cursor = None

    start_time = datetime.now()

    try:

        print("\n" + "=" * 60)
        print("USER ID EXTRACTION PIPELINE STARTED")
        print(f"Start date: {start_date}")
        print(f"End date: {end_date}")
        print("=" * 60)

        # STEP 1: Create output directories
        create_output_directories()

        # STEP 2: Establish database connection
        connection = get_db_connection()
        cursor = connection.cursor()

        print("\nDatabase connection successful.")

        results = []

        # STEP 3: Extract and consolidate each source
        for folder_name, config in TABLES.items():

            result = process_source(
                cursor=cursor,
                folder_name=folder_name,
                table_name=config["table_name"],
                date_column=config["date_column"],
                start_date=start_date,
                end_date=end_date
            )

            results.append(result)

        # STEP 4: Execution summary
        duration = datetime.now() - start_time

        print("\n" + "=" * 60)
        print("SOURCE-WISE EXECUTION SUMMARY")
        print("=" * 60)

        for result in results:

            print(
                f"{result['source'].upper()} | "
                f"Daily files: {result['daily_files']} | "
                f"Records: {result['total_records']} | "
                f"Distinct users: {result['distinct_users']}"
            )

        print("\n" + "=" * 60)
        print("PIPELINE EXECUTION DETAILS")
        print("=" * 60)

        print(f"Start date: {start_date}")
        print(f"End date: {end_date}")
        print(f"Sources processed: {len(results)}")
        print(f"Execution time: {duration}")
        print(f"Daily output: {OUTPUT_PATH}")
        print(f"Consolidated output: {CONSOLIDATED_PATH}")

        print("\n" + "=" * 60)
        print("USER ID EXTRACTION PIPELINE COMPLETED")
        print("=" * 60)

    except Exception as e:

        print("\n" + "!" * 60)
        print("USER ID EXTRACTION PIPELINE FAILED")
        print(f"Error: {e}")
        print("!" * 60)

        raise

    finally:

        if cursor is not None:
            cursor.close()

        if connection is not None:
            connection.close()

        print("\nDatabase connection closed.")



# ============================================================
# COMMAND-LINE ARGUMENTS
# ============================================================

def parse_arguments():

    parser = argparse.ArgumentParser(
        description="Daily User ID Extraction and Consolidation Pipeline"
    )

    parser.add_argument(
        "--start_date",
        required=True,
        help="Start date in YYYY-MM-DD format"
    )

    parser.add_argument(
        "--end_date",
        required=True,
        help="End date in YYYY-MM-DD format"
    )

    args = parser.parse_args()

    try:

        start_date = datetime.strptime(
            args.start_date,
            "%Y-%m-%d"
        ).date()

        end_date = datetime.strptime(
            args.end_date,
            "%Y-%m-%d"
        ).date()

    except ValueError as e:

        parser.error(
            f"Invalid date format. Use YYYY-MM-DD. Details: {e}"
        )

    if start_date > end_date:
        parser.error(
            "Start date cannot be greater than end date."
        )

    return start_date, end_date


# ============================================================
# MAIN EXECUTION
# ============================================================

def main():

    start_date, end_date = parse_arguments()

    try:

        run_pipeline(
            start_date=start_date,
            end_date=end_date
        )

    except Exception:
        return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
