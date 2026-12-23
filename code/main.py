
import re
import tempfile
from pathlib import Path

import pandas as pd

from utils.db_utils import get_db_connection
from utils.data_utils import run_data_extraction
from user_id_modules.config import MAPPING_PATH


# ============================================================
# PATH CONFIGURATION
# ============================================================

BASE_DIR = Path(__file__).resolve().parent

MAPPING_DIR = Path(MAPPING_PATH)

OUTPUT_DIR = (
    BASE_DIR / "output" / "sql_fetching_outputs"
)


# ============================================================
# FIND ALL MAPPING FILES
# ============================================================

def find_mapping_files():

    # Supports both:
    # user_activity_availability_19_52033.csv
    # user_activity_availability_19_52033_chunk_1.csv

    pattern = re.compile(
        r"user_activity_availability_(\d+)_(\d+)(?:_chunk_(\d+))?\.csv"
    )

    print("\n" + "=" * 60)
    print("SEARCHING FOR MAPPING FILES")
    print(f"Mapping directory: {MAPPING_DIR}")
    print("=" * 60)

    if not MAPPING_DIR.exists():
        raise FileNotFoundError(
            f"Mapping directory not found: {MAPPING_DIR}"
        )

    mapping_files = []

    csv_files = list(MAPPING_DIR.glob("*.csv"))

    print(f"CSV files found: {len(csv_files)}")

    for file_path in csv_files:

        match = pattern.fullmatch(file_path.name)

        if not match:
            print(f"Skipping unmatched filename: {file_path.name}")
            continue

        file_start = int(match.group(1))
        file_end = int(match.group(2))

        # Old filenames without chunk number get chunk number 0
        chunk_number = int(match.group(3) or 0)

        mapping_files.append(
            (
                file_start,
                file_end,
                chunk_number,
                file_path
            )
        )

    mapping_files.sort(
        key=lambda item: (item[0], item[1], item[2])
    )

    print(f"Valid mapping files found: {len(mapping_files)}")

    return mapping_files

# ============================================================
# LOAD AVAILABLE USERS FROM MAPPING FILE
# ============================================================

def load_mapping_users(mapping_file):

    mapping_df = pd.read_csv(mapping_file)

    if "user_id" not in mapping_df.columns:
        raise ValueError(
            f"user_id column missing in {mapping_file}"
        )

    mapping_df["user_id"] = pd.to_numeric(
        mapping_df["user_id"],
        errors="coerce"
    )

    mapping_df = mapping_df.dropna(
        subset=["user_id"]
    ).copy()

    mapping_df["user_id"] = (
        mapping_df["user_id"].astype("int64")
    )

    mapping_df = mapping_df.drop_duplicates(
        subset=["user_id"]
    )

    mapping_df = mapping_df.sort_values(
        "user_id"
    ).reset_index(drop=True)

    return mapping_df


# ============================================================
# PROCESS ALL MAPPING FILES
# ============================================================

def process_mapping_files(connection):

    mapping_files = find_mapping_files()

    if not mapping_files:
        raise FileNotFoundError(
            f"No mapping files found in {MAPPING_DIR}"
        )

    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    processed_files = 0
    skipped_files = 0
    total_users_processed = 0

    processed_user_ids = set()

    print("\n" + "=" * 60)
    print("DATA EXTRACTION PIPELINE STARTED")
    print(f"Mapping files found: {len(mapping_files)}")
    print("=" * 60)

    for file_start, file_end, chunk_number, mapping_file in mapping_files:

        print("\n" + "-" * 60)
        print(f"Mapping file: {mapping_file.name}")
        print(f"Chunk number: {chunk_number}")
        print(f"File user ID range: {file_start}-{file_end}")
        print("-" * 60)

        # STEP 1: Load actual available users
        mapping_df = load_mapping_users(mapping_file)

        if mapping_df.empty:

            print("No available users. Skipping file.")

            skipped_files += 1
            continue

        # STEP 2: Remove duplicate users across files
        mapping_df = mapping_df[
            ~mapping_df["user_id"].isin(processed_user_ids)
        ].copy()

        if mapping_df.empty:

            print("All users already processed. Skipping file.")

            skipped_files += 1
            continue

        user_ids = mapping_df["user_id"].tolist()

        process_start = int(min(user_ids))
        process_end = int(max(user_ids))

        print(f"Available users: {len(user_ids)}")
        print(f"Minimum user ID: {process_start}")
        print(f"Maximum user ID: {process_end}")

        # STEP 3: Create temporary filtered mapping file
        with tempfile.TemporaryDirectory(
            prefix="filtered_mapping_"
        ) as temp_dir:

            temp_mapping_file = (
                Path(temp_dir) / mapping_file.name
            )

            mapping_df.to_csv(
                temp_mapping_file,
                index=False
            )

            # STEP 4: Execute data extraction
            run_data_extraction(
                mapping_file=temp_mapping_file,
                connection=connection,
                output_dir=OUTPUT_DIR,
                start_user_id=process_start,
                end_user_id=process_end
            )

        processed_user_ids.update(user_ids)

        processed_files += 1
        total_users_processed += len(user_ids)

        print(f"Completed chunk {chunk_number}.")

    # ========================================================
    # EXECUTION SUMMARY
    # ========================================================

    print("\n" + "=" * 60)
    print("DATA EXTRACTION EXECUTION SUMMARY")
    print("=" * 60)

    print(f"Mapping files found: {len(mapping_files)}")
    print(f"Files processed: {processed_files}")
    print(f"Files skipped: {skipped_files}")
    print(f"Total unique users processed: {total_users_processed}")
    print(f"Output directory: {OUTPUT_DIR}")

    print("\n" + "=" * 60)
    print("DATA EXTRACTION COMPLETED")
    print("=" * 60)


# ============================================================
# MAIN EXECUTION
# ============================================================

def main():

    connection = None

    try:

        connection = get_db_connection()

        process_mapping_files(
            connection=connection
        )

        return 0

    except Exception as e:

        print("\n" + "!" * 60)
        print("DATA EXTRACTION PIPELINE FAILED")
        print(f"Error: {e}")
        print("!" * 60)

        return 1

    finally:

        if connection is not None:
            connection.close()


if __name__ == "__main__":
    raise SystemExit(main())
