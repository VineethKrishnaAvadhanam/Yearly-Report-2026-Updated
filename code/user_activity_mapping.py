
import argparse
import os
import pandas as pd

from datetime import datetime

from user_id_modules.config import (
    TABLES,
    CONSOLIDATED_PATH,
    MAPPING_PATH,
    create_output_directories
)


# ============================================================
# JOB 1: LOAD CONSOLIDATED USER IDS
# ============================================================

def load_activity_user_ids():

    print("\n" + "=" * 60)
    print("LOADING CONSOLIDATED USER IDS")
    print("=" * 60)

    activity_data = {}

    for folder_name in TABLES:

        file_path = os.path.join(
            CONSOLIDATED_PATH,
            f"{folder_name}_distinct_user_ids.csv"
        )

        if not os.path.isfile(file_path):
            raise FileNotFoundError(
                f"Consolidated file not found: {file_path}"
            )

        df = pd.read_csv(file_path)

        if "user_id" not in df.columns:
            raise ValueError(
                f"user_id column missing in {file_path}"
            )

        df["user_id"] = pd.to_numeric(
            df["user_id"],
            errors="coerce"
        )

        df = df.dropna(subset=["user_id"])

        activity_data[folder_name] = set(
            df["user_id"].astype("int64")
        )

        print(
            f"{folder_name.upper()} | "
            f"Total users: {len(activity_data[folder_name])}"
        )

    return activity_data


# ============================================================
# JOB 2: GENERATE MAPPING FOR AVAILABLE USERS
# ============================================================

def generate_activity_mapping(activity_data, user_ids):

    # Create DataFrame using available user IDs in this chunk
    mapping_df = pd.DataFrame({
        "user_id": sorted(user_ids)
    })

    # Generate activity availability columns
    for folder_name, available_user_ids in activity_data.items():

        mapping_df[folder_name] = (
            mapping_df["user_id"].isin(available_user_ids)
        )

    return mapping_df


# ============================================================
# JOB 3: SAVE MAPPING FILE
# Filename uses actual minimum and maximum user IDs
# ============================================================

def save_activity_mapping(mapping_df, chunk_number):

    os.makedirs(
        MAPPING_PATH,
        exist_ok=True
    )

    # Get actual minimum and maximum user IDs in this chunk
    min_user_id = int(mapping_df["user_id"].min())
    max_user_id = int(mapping_df["user_id"].max())

    output_file = os.path.join(
        MAPPING_PATH,
        f"user_activity_availability_{min_user_id}_{max_user_id}.csv"
    )

    mapping_df.to_csv(
        output_file,
        index=False
    )

    print(f"\nSaved: {output_file}")
    print(f"Users in file: {len(mapping_df)}")

    return output_file


# ============================================================
# JOB 4: PRINT CHUNK SUMMARY
# ============================================================

def print_activity_summary(mapping_df):

    total_users = len(mapping_df)

    for folder_name in TABLES:

        available = int(
            mapping_df[folder_name].sum()
        )

        unavailable = total_users - available

        print(
            f"{folder_name.upper()} | "
            f"Available: {available} | "
            f"Unavailable: {unavailable}"
        )


# ============================================================
# JOB 5: RUN MAPPING PIPELINE
# Availability-based chunking
# ============================================================

def run_mapping_pipeline(start_id, end_id, chunk):

    start_time = datetime.now()

    print("\n" + "=" * 60)
    print("USER ACTIVITY MAPPING PIPELINE STARTED")
    print(f"Requested Start ID: {start_id}")
    print(f"Requested End ID: {end_id}")
    print(f"Chunk size: {chunk} available users")
    print("=" * 60)

    try:

        # STEP 1: Create output directories
        create_output_directories()

        # STEP 2: Load consolidated activity user IDs
        activity_data = load_activity_user_ids()

        # STEP 3: Filter each activity source by requested ID range
        filtered_activity_data = {}

        for folder_name, user_ids in activity_data.items():

            filtered_activity_data[folder_name] = {
                user_id
                for user_id in user_ids
                if start_id <= user_id <= end_id
            }

        # STEP 4: Collect distinct users available in any activity
        all_user_ids = sorted(
            set().union(*filtered_activity_data.values())
        )

        total_users = len(all_user_ids)

        if total_users == 0:

            print(
                f"\nNo available users found between "
                f"{start_id} and {end_id}."
            )

            return []

        # STEP 5: Calculate number of chunks
        total_chunks = (
            total_users + chunk - 1
        ) // chunk

        print("\n" + "=" * 60)
        print(f"Requested ID range: {start_id} - {end_id}")
        print(f"Total available users: {total_users}")
        print(f"Chunk size: {chunk}")
        print(f"Total chunks: {total_chunks}")
        print("=" * 60)

        generated_files = []
        total_users_processed = 0

        # STEP 6: Process available users in chunks
        for chunk_number, start_index in enumerate(
            range(0, total_users, chunk),
            start=1
        ):

            # Select the next batch of available users
            chunk_user_ids = all_user_ids[
                start_index:start_index + chunk
            ]

            print("\n" + "-" * 60)
            print(
                f"PROCESSING CHUNK "
                f"{chunk_number}/{total_chunks}"
            )
            print(
                f"Users in chunk: {len(chunk_user_ids)}"
            )
            print(
                f"Actual user ID range: "
                f"{chunk_user_ids[0]} - {chunk_user_ids[-1]}"
            )
            print("-" * 60)

            # Generate activity mapping for this chunk
            mapping_df = generate_activity_mapping(
                activity_data=filtered_activity_data,
                user_ids=chunk_user_ids
            )

            # Save using actual minimum and maximum user IDs
            output_file = save_activity_mapping(
                mapping_df=mapping_df,
                chunk_number=chunk_number
            )

            # Print availability summary
            print_activity_summary(mapping_df)

            total_users_processed += len(mapping_df)
            generated_files.append(output_file)

        # STEP 7: Final execution summary
        duration = datetime.now() - start_time

        print("\n" + "=" * 60)
        print("MAPPING PIPELINE EXECUTION SUMMARY")
        print("=" * 60)

        print(f"Requested ID range: {start_id} - {end_id}")
        print(f"Total available users: {total_users}")
        print(f"Chunk size: {chunk}")
        print(f"Total chunks processed: {total_chunks}")
        print(f"Total mapped users: {total_users_processed}")
        print(f"Generated mapping files: {len(generated_files)}")
        print(f"Execution time: {duration}")
        print(f"Output directory: {MAPPING_PATH}")

        print("\n" + "=" * 60)
        print("USER ACTIVITY MAPPING COMPLETED")
        print("=" * 60)

        return generated_files

    except Exception as e:

        print("\n" + "!" * 60)
        print("USER ACTIVITY MAPPING PIPELINE FAILED")
        print(f"Error: {e}")
        print("!" * 60)

        raise


# ============================================================
# COMMAND-LINE ARGUMENTS
# ============================================================

def parse_arguments():

    parser = argparse.ArgumentParser(
        description=(
            "User Activity Mapping with "
            "Availability-Based Chunking"
        )
    )

    parser.add_argument(
        "--start_id",
        "--start-id",
        dest="start_id",
        type=int,
        required=True,
        help="Starting user ID"
    )

    parser.add_argument(
        "--end_id",
        "--end-id",
        dest="end_id",
        type=int,
        required=True,
        help="Ending user ID"
    )

    parser.add_argument(
        "--chunk",
        type=int,
        default=50,
        help="Number of available users per chunk"
    )

    args = parser.parse_args()

    if args.start_id < 0 or args.end_id < 0:
        parser.error("User IDs cannot be negative.")

    if args.start_id > args.end_id:
        parser.error(
            "Start ID cannot be greater than End ID."
        )

    if args.chunk <= 0:
        parser.error(
            "Chunk size must be greater than zero."
        )

    return (
        args.start_id,
        args.end_id,
        args.chunk
    )


# ============================================================
# MAIN EXECUTION
# ============================================================

def main():

    start_id, end_id, chunk = parse_arguments()

    try:

        run_mapping_pipeline(
            start_id=start_id,
            end_id=end_id,
            chunk=chunk
        )

    except Exception:
        return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
