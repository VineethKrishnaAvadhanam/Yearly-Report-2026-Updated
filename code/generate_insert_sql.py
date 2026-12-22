
import ast
import json
import math
import re

from pathlib import Path

import pandas as pd


# --------------------------------------------------
# PATH CONFIGURATION
# --------------------------------------------------

BASE_DIR = Path(__file__).resolve().parent

INPUT_DIR = BASE_DIR / "output" / "consolidated_csv"

OUTPUT_DIR = BASE_DIR / "output" / "insert_sql"


# --------------------------------------------------
# DATABASE CONFIGURATION
# --------------------------------------------------

TABLE_NAME = "wellness_wrapped_2026"

# Business columns only.
# created_time and last_modified_time are managed by MySQL.

INSERT_COLUMNS = [
    "user_id",
    "user_code",
    "total_steps",
    "distance_covered",
    "calories_burned",
    "hours_on_the_move",
    "average_steps_per_day",
    "biggest_movement_day_steps",
    "biggest_movement_day_date",
    "top_movement_month",
    "workouts_completed",
    "top_workout_month",
    "favourite_multisport_activities",
    "vo2_max",
    "vo2_max_category",
    "vo2_max_annual_change",
    "age",
    "age_group",
    "heart_rate_zones",
    "total_recoveries",
    "longest_sleep_duration",
    "average_sleep_duration",
    "best_sleep_score",
    "average_sleep_score",
    "sleep_schedule_status",
    "vitality_index_score",
    "vitality_index_band",
    "activity_consistency_score",
    "sleep_quality_consistency_score",
    "sleep_schedule_consistency_score",
    "hourly_mobility_consistency_score",
    "cardio_fitness_check_score",
    "persona_name",
    "persona_code",
    "persona_description",
    "sports_explored",
    "favourite_sport",
    "total_workout_time"
]

# --------------------------------------------------
# CSV TO MYSQL COLUMN MAPPING
# --------------------------------------------------

COLUMN_MAPPING = {
    "total_distance": "distance_covered",
    "total_calories": "calories_burned",
    "avg_steps": "average_steps_per_day",
    "most_active_day_steps": "biggest_movement_day_steps",
    "most_active_date": "biggest_movement_day_date",
    "max_steps_month": "top_movement_month",
    "top_5_activities": "favourite_multisport_activities",
    "latest_vo2_max": "vo2_max",
    "sleep_rhythm": "sleep_schedule_status",
    "vitality_index_avg": "vitality_index_score",
    "vitality_index_category": "vitality_index_band",
    "consistency_avg": "activity_consistency_score",
    "hourly_mobility_avg": "hourly_mobility_consistency_score",
    "sleep_quality_avg": "sleep_quality_consistency_score",
    "sleep_schedule_avg": "sleep_schedule_consistency_score",
    "wellness_personality": "persona_name"
}
# Columns that must contain valid JSON
JSON_COLUMNS = {
    "favourite_multisport_activities",
    "heart_rate_zones",
    "sports_explored"
}

def map_columns_to_mysql(df):

    for source, target in COLUMN_MAPPING.items():

        if source in df.columns:

            if target in df.columns:
                raise ValueError(
                    f"Both source and target columns exist: "
                    f"{source}, {target}"
                )

            df = df.rename(
                columns={source: target}
            )

    return df
# --------------------------------------------------
# SQL VALUE CONVERSION
# --------------------------------------------------

def is_null(value):

    if value is None:
        return True

    if isinstance(value, (list, dict)):
        return False

    try:
        return bool(pd.isna(value))
    except (TypeError, ValueError):
        return False


def escape_sql_string(value):

    value = str(value)

    # Escape backslashes and single quotes
    value = value.replace("\\", "\\\\")
    value = value.replace("'", "''")

    return f"'{value}'"


def convert_json_value(value, column_name):

    if is_null(value):
        return "NULL"

    if isinstance(value, (dict, list)):
        parsed_value = value

    else:

        try:
            parsed_value = json.loads(str(value))

        except (ValueError, TypeError):

            try:
                parsed_value = ast.literal_eval(str(value))

            except (ValueError, SyntaxError):
                raise ValueError(
                    f"Invalid JSON value in column "
                    f"'{column_name}': {value}"
                )

    if not isinstance(parsed_value, (dict, list)):
        raise ValueError(
            f"Column '{column_name}' must contain "
            "a JSON object or array."
        )

    json_string = json.dumps(
        parsed_value,
        ensure_ascii=False,
        separators=(",", ":")
    )

    return escape_sql_string(json_string)


def convert_sql_value(value, column_name):

    if is_null(value):
        return "NULL"

    if column_name == "user_id":

        numeric_value = float(value)

        if not math.isfinite(numeric_value):
            raise ValueError(
                f"Invalid user_id: {value}"
            )

        if not numeric_value.is_integer():
            raise ValueError(
                f"user_id must be an integer: {value}"
            )

        user_id = int(numeric_value)

        if user_id < 0 or user_id > 4294967295:
            raise ValueError(
                f"user_id outside MySQL INT UNSIGNED range: {value}"
            )

        return str(user_id)

    if column_name in JSON_COLUMNS:
        return convert_json_value(value, column_name)

    return escape_sql_string(value)


# --------------------------------------------------
# VALIDATE CSV
# --------------------------------------------------

def validate_dataframe(df, file_path):

    if "user_id" not in df.columns:
        raise ValueError(
            f"user_id column missing in {file_path.name}"
        )

    if "user_code" not in df.columns:
        raise ValueError(
            f"user_code column missing in {file_path.name}"
        )

    if df["user_id"].isna().any():
        raise ValueError(
            f"NULL user_id found in {file_path.name}"
        )

    if df["user_code"].isna().any():
        raise ValueError(
            f"NULL user_code found in {file_path.name}"
        )

    if df["user_id"].duplicated().any():
        raise ValueError(
            f"Duplicate user_id found in {file_path.name}"
        )

    if df["user_code"].duplicated().any():
        raise ValueError(
            f"Duplicate user_code found in {file_path.name}"
        )

    missing_optional_columns = [
        column
        for column in INSERT_COLUMNS
        if column not in df.columns
        and column not in {"user_id", "user_code"}
    ]

    if missing_optional_columns:

        print(
            f"Warning: Missing optional columns in "
            f"{file_path.name}: {missing_optional_columns}"
        )

        print(
            "These columns will be inserted as NULL."
        )


# --------------------------------------------------
# GENERATE ONE INSERT STATEMENT
# --------------------------------------------------

def generate_insert_statement(row):

    values = []

    for column_name in INSERT_COLUMNS:

        if column_name in row.index:

            value = row[column_name]

        else:

            value = None

        sql_value = convert_sql_value(
            value,
            column_name
        )

        values.append(sql_value)

    columns_string = ", ".join(
        f"`{column}`"
        for column in INSERT_COLUMNS
    )

    values_string = ", ".join(values)

    statement = (
        f"INSERT INTO `{TABLE_NAME}` "
        f"({columns_string}) "
        f"VALUES ({values_string});"
    )

    return statement


# --------------------------------------------------
# IDENTIFY USER ID RANGE
# --------------------------------------------------

def extract_user_range(file_path):

    pattern = re.compile(
        r"^yearly_report_(\d+)_(\d+)\.csv$"
    )

    match = pattern.match(file_path.name)

    if not match:
        raise ValueError(
            f"Invalid consolidated CSV filename: "
            f"{file_path.name}"
        )

    return (
        int(match.group(1)),
        int(match.group(2))
    )


# --------------------------------------------------
# GENERATE SQL FILE
# --------------------------------------------------

def generate_sql_file(file_path):

    print("\n" + "-" * 60)
    print(f"Processing: {file_path.name}")
    print("-" * 60)

    start_id, end_id = extract_user_range(file_path)

    # Read consolidated CSV
    df = pd.read_csv(
        file_path,
        dtype={"user_code": "string"}
    )
    df = map_columns_to_mysql(df)

    print(f"Records loaded: {len(df)}")

    # Validate data
    validate_dataframe(
        df,
        file_path
    )

    # Sort by user_id
    df = df.sort_values(
        by="user_id"
    )

    # Validate that IDs are within the original range
    if not df.empty:

        if (
            (df["user_id"] < start_id).any()
            or (df["user_id"] > end_id).any()
        ):
            raise ValueError(
                f"User IDs outside filename range "
                f"{start_id}-{end_id} in {file_path.name}"
            )

    # Output filename
    output_file = (
        OUTPUT_DIR /
        f"wellness_wrapped_2026_{start_id}_{end_id}.sql"
    )

    # Generate INSERT statements
    with open(
        output_file,
        "w",
        encoding="utf-8"
    ) as sql_file:

        for _, row in df.iterrows():

            insert_statement = generate_insert_statement(row)

            sql_file.write(
                insert_statement + "\n"
            )

    print(f"User ID range: {start_id} - {end_id}")
    print(f"INSERT statements: {len(df)}")
    print(f"SQL file saved: {output_file.name}")


# --------------------------------------------------
# MAIN INSERT GENERATION PIPELINE
# --------------------------------------------------

def generate_all_sql_files():

    print("\n" + "=" * 60)
    print("JOB: WELLNESS WRAPPED SQL INSERT GENERATION")
    print("=" * 60)

    if not INPUT_DIR.exists():
        raise FileNotFoundError(
            f"Input directory not found: {INPUT_DIR}"
        )

    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    csv_files = sorted(
        INPUT_DIR.glob("yearly_report_*.csv")
    )

    if not csv_files:
        raise FileNotFoundError(
            f"No consolidated CSV files found in {INPUT_DIR}"
        )

    print(f"Consolidated CSV files found: {len(csv_files)}")

    total_records = 0

    for file_path in csv_files:

        generate_sql_file(file_path)

        total_records += len(
            pd.read_csv(file_path, usecols=["user_id"])
        )

    print("\n" + "=" * 60)
    print("SQL INSERT GENERATION SUMMARY")
    print("=" * 60)

    print(f"CSV files processed: {len(csv_files)}")
    print(f"Total INSERT records: {total_records}")
    print(f"SQL output directory: {OUTPUT_DIR}")

    print("\nSQL generation completed successfully.")

    print("=" * 60)


# --------------------------------------------------
# MAIN EXECUTION
# --------------------------------------------------

if __name__ == "__main__":

    generate_all_sql_files()
