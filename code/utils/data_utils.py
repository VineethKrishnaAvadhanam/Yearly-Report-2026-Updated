
import os
import ast
import json
import pandas as pd

from utils.sql_queries import (
    TOTAL_STEPS_YEARLY_QUERY,
    MULTISPORT_QUERY,
    SLEEP_QUERY,
    SLEEP_RHYTHM_QUERY,
    VITALITY_INDEX_QUERY,
    HEART_RATE_MULTISPORT_QUERY,
    VO2_MAX_ANNUAL_CHANGE_QUERY,
    USER_DETAILS_QUERY
)


# ============================================================
# HEART RATE CONFIGURATION
# ============================================================

ZONES = [
    "warm_up",
    "fat_burning",
    "aerobic",
    "anaerobic",
    "extreme"
]


# ============================================================
# PARSE HEART RATE ZONES
# ============================================================

def parse_heart_rate_zones(value):
    """
    Parse heart_rate_zones into five numeric durations.
    Returns five zeros if the input is invalid.
    """

    default_values = [0, 0, 0, 0, 0]

    if value is None:
        return default_values

    if isinstance(value, list):
        values = value

    elif pd.isna(value):
        return default_values

    else:
        try:
            values = json.loads(value)

        except (ValueError, TypeError):
            try:
                values = ast.literal_eval(value)

            except (ValueError, SyntaxError):
                return default_values

    if not isinstance(values, (list, tuple)):
        return default_values

    if len(values) != 5:
        return default_values

    try:
        values = [float(v) for v in values]

    except (ValueError, TypeError):
        return default_values

    if any(not pd.notna(v) or v < 0 for v in values):
        return default_values

    return values


# ============================================================
# FORMAT DURATION
# ============================================================

def format_duration(seconds):
    """Convert seconds into hours and minutes."""

    total_minutes = round(seconds / 60)

    hours = total_minutes // 60
    minutes = total_minutes % 60

    if hours > 0 and minutes > 0:
        return f"{hours}h {minutes:02d}m"

    if hours > 0:
        return f"{hours}h"

    return f"{minutes}m"


# ============================================================
# PROCESS HEART RATE BY USER
# ============================================================

def process_heart_rate_by_user(results):
    """
    Aggregate Heart Rate Zones user-wise.
    Return one JSON string per user.
    """

    if not results:
        return pd.DataFrame(
            columns=["user_id", "heart_rate_zones"]
        )

    df = pd.DataFrame(results)

    df["zone_details"] = df[
        "heart_rate_zones"
    ].apply(parse_heart_rate_zones)

    for i in range(5):
        df[f"zone_{i+1}_duration"] = df[
            "zone_details"
        ].apply(lambda x: x[i])

    zone_columns = [
        f"zone_{i}_duration"
        for i in range(1, 6)
    ]

    user_df = (
        df.groupby("user_id")[zone_columns]
        .sum()
        .reset_index()
    )

    user_df["total_duration"] = user_df[
        zone_columns
    ].sum(axis=1)

    output = []

    for _, row in user_df.iterrows():

        zone_data = []

        for i in range(1, 6):

            duration = row[f"zone_{i}_duration"]
            total = row["total_duration"]

            percentage = (
                round((duration / total) * 100)
                if total > 0 else 0
            )

            zone_data.append({
                "key": "zone",
                "value": [
                    f"Zone {i}",
                    format_duration(duration),
                    f"{percentage}%"
                ]
            })

        output.append({
            "user_id": row["user_id"],
            "heart_rate_zones": json.dumps(
                zone_data,
                separators=(",", ":")
            )
        })

    return pd.DataFrame(output)


# ============================================================
# COMMON SQL EXECUTION
# ============================================================

def execute_query(query, params, connection):
    """Execute SQL and return results as a list of dictionaries."""

    cursor = None

    try:

        connection.ping(
            reconnect=True,
            attempts=3,
            delay=2
        )

        cursor = connection.cursor(dictionary=True)

        cursor.execute(query, params)

        return cursor.fetchall()

    except Exception as e:

        print(
            f"QUERY FAILED | "
            f"{type(e).__name__}: {e}"
        )

        raise

    finally:

        if cursor:
            cursor.close()


# ============================================================
# 1. YEARLY STEPS
# ============================================================

def fetch_total_steps_yearly(user_ids, connection):

    if not user_ids:
        return []

    placeholders = ",".join(["%s"] * len(user_ids))

    query = TOTAL_STEPS_YEARLY_QUERY.format(
        placeholders=placeholders
    )

    params = tuple(user_ids)

    return execute_query(query, params, connection)


# ============================================================
# 2. MULTISPORT
# ============================================================

def fetch_multisport(user_ids, connection):

    if not user_ids:
        return []

    placeholders = ",".join(["%s"] * len(user_ids))

    query = MULTISPORT_QUERY.format(
        placeholders=placeholders
    )

    params = tuple(user_ids)

    return execute_query(query, params, connection)


# ============================================================
# 3. SLEEP
# ============================================================

def fetch_sleep(user_ids, connection):

    if not user_ids:
        return []

    placeholders = ",".join(["%s"] * len(user_ids))

    query = SLEEP_QUERY.format(
        placeholders=placeholders
    )

    params = tuple(user_ids)

    return execute_query(query, params, connection)


# ============================================================
# 4. SLEEP RHYTHM
# ============================================================

def fetch_sleep_rythm(user_ids, connection):

    if not user_ids:
        return []

    placeholders = ",".join(["%s"] * len(user_ids))

    query = SLEEP_RHYTHM_QUERY.format(
        placeholders=placeholders
    )

    params = tuple(user_ids)

    return execute_query(query, params, connection)


# ============================================================
# 5. VITALITY INDEX
# ============================================================

def fetch_vitality_index(user_ids, connection):

    if not user_ids:
        return []

    placeholders = ",".join(["%s"] * len(user_ids))

    query = VITALITY_INDEX_QUERY.format(
        placeholders=placeholders
    )

    params = tuple(user_ids)

    print("Placeholders:", query.count("%s"))
    print("Parameters:", len(params))

    return execute_query(query, params, connection)


# ============================================================
# 6. HEART RATE MULTISPORT EXTRACTION
# ============================================================

def fetch_heart_rate_multisport(user_ids, connection):

    if not user_ids:
        return []

    placeholders = ",".join(["%s"] * len(user_ids))

    query = HEART_RATE_MULTISPORT_QUERY.format(
        placeholders=placeholders
    )

    params = tuple(user_ids)

    return execute_query(query, params, connection)


# ============================================================
# CALCULATE HEART RATE ZONE PERCENTAGES
# ============================================================

def calculate_zone_percentages(details):
    """
    Calculate percentage distribution across five Heart Rate Zones.
    """

    if not isinstance(details, (list, tuple)) or len(details) != 5:
        return [0, 0, 0, 0, 0]

    total_duration = sum(details)

    if total_duration <= 0:
        return [0, 0, 0, 0, 0]

    percentages = [
        round((duration / total_duration) * 100)
        for duration in details
    ]

    return percentages


# ============================================================
# 7. VO2 MAX ANNUAL CHANGE
# ============================================================

# def fetch_vo2_max_annual_change(user_ids, connection):

#     if not user_ids:
#         return []

#     placeholders = ",".join(["%s"] * len(user_ids))

#     query = VO2_MAX_ANNUAL_CHANGE_QUERY.format(
#         placeholders=placeholders
#     )

#     params = tuple(user_ids)

#     return execute_query(query, params, connection)

def fetch_vo2_max_annual_change(user_ids, connection):

    if not user_ids:
        return []

    placeholders = ",".join(["%s"] * len(user_ids))

    query = VO2_MAX_ANNUAL_CHANGE_QUERY.format(
        placeholders=placeholders
    )

    params = tuple(user_ids)

    results = execute_query(query, params, connection)

    # Debugging
    df = pd.DataFrame(results)

    print("\nVO2 DEBUG")
    print("Total records:", len(df))

    if not df.empty:

        print(
            "Negative VO2 changes:",
            len(
                df[
                    pd.to_numeric(
                        df["vo2_max_annual_change"],
                        errors="coerce"
                    ) < 0
                ]
            )
        )

        print(
            df[
                [
                    "user_id",
                    "first_vo2_max",
                    "latest_vo2_max",
                    "vo2_max_annual_change"
                ]
            ].head(20).to_string(index=False)
        )

    return results


# ============================================================
# 8. USER DETAILS
# ============================================================

def fetch_user_details(user_ids, connection):

    if not user_ids:
        return []

    placeholders = ",".join(["%s"] * len(user_ids))

    query = USER_DETAILS_QUERY.format(
        placeholders=placeholders
    )

    params = tuple(user_ids)

    return execute_query(query, params, connection)


# ============================================================
# SAVE RESULTS
# ============================================================

def save_results(
    results,
    output_dir,
    folder_name,
    file_prefix,
    start_user_id,
    end_user_id
):

    if not results:
        print(f"No records found for {file_prefix}")
        return

    folder_path = os.path.join(
        output_dir,
        folder_name
    )

    os.makedirs(
        folder_path,
        exist_ok=True
    )

    filename = (
        f"{file_prefix}_{start_user_id}_{end_user_id}.csv"
    )

    file_path = os.path.join(
        folder_path,
        filename
    )

    df = pd.DataFrame(results)

    df.to_csv(
        file_path,
        index=False
    )

    print(f"Saved {len(df)} records: {file_path}")


# ============================================================
# BOOLEAN CONVERSION
# ============================================================

def is_enabled(value):
    """Convert CSV boolean values into Python boolean."""

    if pd.isna(value):
        return False

    if isinstance(value, bool):
        return value

    return str(value).strip().upper() in ("TRUE", "1", "YES")


# ============================================================
# MAIN MAPPING-BASED EXECUTION
# ============================================================

def run_data_extraction(
    mapping_file,
    connection,
    output_dir,
    start_user_id=None,
    end_user_id=None,
    chunk_size=5000
):

    mapping_df = pd.read_csv(mapping_file)

    required_columns = [
        "user_id",
        "steps",
        "sleep",
        "multisport",
        "vitality"
    ]

    missing_columns = (
        set(required_columns) - set(mapping_df.columns)
    )

    if missing_columns:
        raise ValueError(
            f"Missing columns: {missing_columns}"
        )

    if chunk_size <= 0:
        raise ValueError(
            "chunk_size must be greater than zero"
        )

    # ------------------------------------------
    # FILTER USER ID RANGE
    # ------------------------------------------

    mapping_df["user_id"] = pd.to_numeric(
        mapping_df["user_id"],
        errors="coerce"
    )

    mapping_df = mapping_df.dropna(
        subset=["user_id"]
    )

    if start_user_id is not None:
        mapping_df = mapping_df[
            mapping_df["user_id"] >= start_user_id
        ]

    if end_user_id is not None:
        mapping_df = mapping_df[
            mapping_df["user_id"] <= end_user_id
        ]

    mapping_df = (
        mapping_df
        .sort_values("user_id")
        .drop_duplicates(subset=["user_id"])
        .reset_index(drop=True)
    )

    total_users = len(mapping_df)

    print(f"\nUsers in selected range: {total_users}")
    print(f"Chunk size: {chunk_size}")

    if total_users == 0:
        print("No users found in the selected range.")
        return

    # ------------------------------------------
    # RESET PREVIOUS OUTPUT FILES
    # ------------------------------------------

    os.makedirs(
        output_dir,
        exist_ok=True
    )

    steps_file = os.path.join(output_dir, "yearly_steps.csv")
    multisport_file = os.path.join(output_dir, "multisport.csv")
    sleep_file = os.path.join(output_dir, "sleep.csv")
    sleep_rythm_file = os.path.join(output_dir, "sleep_rythm.csv")
    vitality_index_file = os.path.join(output_dir, "vitality_index.csv")
    heart_rate_file = os.path.join(output_dir, "heart_rate.csv")
    vo2_file = os.path.join(output_dir, "vo2.csv")

    for file_path in [
        steps_file,
        multisport_file,
        sleep_file,
        sleep_rythm_file,
        vitality_index_file,
        heart_rate_file,
        vo2_file
    ]:

        if os.path.exists(file_path):
            os.remove(file_path)

    # ------------------------------------------
    # PROCESS USERS IN CHUNKS
    # ------------------------------------------

    total_chunks = (
        total_users + chunk_size - 1
    ) // chunk_size

    for chunk_number, start in enumerate(
        range(0, total_users, chunk_size),
        start=1
    ):

        chunk_df = mapping_df.iloc[
            start:start + chunk_size
        ]

        print("\n" + "=" * 55)
        print(f"PROCESSING CHUNK {chunk_number}/{total_chunks}")

        print(
            f"User ID range: "
            f"{int(chunk_df['user_id'].min())} - "
            f"{int(chunk_df['user_id'].max())}"
        )

        print(f"Users in chunk: {len(chunk_df)}")
        print("=" * 55)

        # ------------------------------------------
        # PREPARE ACTIVITY-WISE USER ID LISTS
        # ------------------------------------------

        steps_user_ids = chunk_df.loc[
            chunk_df["steps"].apply(is_enabled),
            "user_id"
        ].astype(int).tolist()

        sleep_user_ids = chunk_df.loc[
            chunk_df["sleep"].apply(is_enabled),
            "user_id"
        ].astype(int).tolist()

        multisport_user_ids = chunk_df.loc[
            chunk_df["multisport"].apply(is_enabled),
            "user_id"
        ].astype(int).tolist()

        vitality_user_ids = chunk_df.loc[
            chunk_df["vitality"].apply(is_enabled),
            "user_id"
        ].astype(int).tolist()

        vo2_user_ids = chunk_df.loc[
            chunk_df["multisport"].apply(is_enabled),
            "user_id"
        ].astype(int).tolist()

        all_user_ids = (
            chunk_df["user_id"]
            .astype(int)
            .tolist()
        )

        # ------------------------------------------
        # EXECUTE BATCH QUERIES
        # ------------------------------------------

        print(f"Steps users: {len(steps_user_ids)}")
        print(f"Sleep users: {len(sleep_user_ids)}")
        print(f"Multisport users: {len(multisport_user_ids)}")
        print(f"Vitality users: {len(vitality_user_ids)}")
        print(f"VO2 users: {len(vo2_user_ids)}")

        steps_results = fetch_total_steps_yearly(
            steps_user_ids,
            connection
        )

        sleep_results = fetch_sleep(
            sleep_user_ids,
            connection
        )

        sleep_rythm_results = fetch_sleep_rythm(
            sleep_user_ids,
            connection
        )

        multisport_results = fetch_multisport(
            multisport_user_ids,
            connection
        )

        vitality_index_results = fetch_vitality_index(
            vitality_user_ids,
            connection
        )

        heart_rate_results = fetch_heart_rate_multisport(
            multisport_user_ids,
            connection
        )

        heart_rate_user_results = process_heart_rate_by_user(
            heart_rate_results
        )

        vo2_results = fetch_vo2_max_annual_change(
            vo2_user_ids,
            connection
        )

        user_details_results = fetch_user_details(
            all_user_ids,
            connection
        )

        # ------------------------------------------
        # SAVE EACH CHUNK INTO RESPECTIVE FOLDERS
        # ------------------------------------------

        chunk_start_id = int(
            chunk_df["user_id"].min()
        )

        chunk_end_id = int(
            chunk_df["user_id"].max()
        )

        save_results(
            steps_results,
            output_dir,
            "yearly_steps",
            "yearly_steps",
            chunk_start_id,
            chunk_end_id
        )

        save_results(
            multisport_results,
            output_dir,
            "multisport",
            "multisport",
            chunk_start_id,
            chunk_end_id
        )

        save_results(
            sleep_results,
            output_dir,
            "sleep",
            "sleep",
            chunk_start_id,
            chunk_end_id
        )

        save_results(
            sleep_rythm_results,
            output_dir,
            "sleep_rythm",
            "sleep_rythm",
            chunk_start_id,
            chunk_end_id
        )

        save_results(
            vitality_index_results,
            output_dir,
            "vitality_index",
            "vitality_index",
            chunk_start_id,
            chunk_end_id
        )

        save_results(
            heart_rate_results,
            output_dir,
            "heart_rate_processed",
            "heart_rate",
            chunk_start_id,
            chunk_end_id
        )

        save_results(
            vo2_results,
            output_dir,
            "vo2_max",
            "vo2_max",
            chunk_start_id,
            chunk_end_id
        )

        save_results(
            user_details_results,
            output_dir,
            "user_details",
            "user_details",
            chunk_start_id,
            chunk_end_id
        )

        print(f"\nChunk {chunk_number} completed.")
