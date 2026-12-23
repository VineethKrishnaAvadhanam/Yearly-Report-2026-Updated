
import ast
import json
import math
from pathlib import Path

import pandas as pd


# ============================================================
# PATH CONFIGURATION
# ============================================================

BASE_DIR = Path(__file__).resolve().parent

INPUT_DIR = BASE_DIR / "output" / "consolidated_csv"
OUTPUT_DIR = BASE_DIR / "output" / "insert_sql"


# ============================================================
# DATABASE CONFIGURATION
# ============================================================

TABLE_NAME = "wellness_wrapped_2026"


# ============================================================
# MYSQL INSERT COLUMN ORDER
# Must match the MySQL table schema exactly.
# created_time and last_modified_time are excluded because
# MySQL generates them automatically.
# ============================================================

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
    "best_sleep_duration",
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
    "favourite_sport",
    "total_workout_time"
]


# ============================================================
# CSV TO MYSQL COLUMN MAPPING
# ============================================================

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
    "ai_score_avg": "cardio_fitness_check_score",

    "wellness_personality": "persona_name",
    "personality_description": "persona_description",

    # Additional mappings
    "total_entries": "hours_on_the_move",
    "longest_sleep_duration": "best_sleep_duration"
}


# ============================================================
# JSON COLUMNS
# ============================================================

JSON_COLUMNS = {
    "favourite_multisport_activities",
    "heart_rate_zones",
}
COMMA_FORMAT_COLUMNS = {
    "total_steps",
    "calories_burned",
    "average_steps_per_day",
    "biggest_movement_day_steps",
}

# ============================================================
# NULL CHECK
# ============================================================

def is_null(value):

    if value is None:
        return True

    if isinstance(value, str) and not value.strip():
        return True

    if isinstance(value, (list, dict)):
        return False

    try:
        return bool(pd.isna(value))

    except (TypeError, ValueError):
        return False


# ============================================================
# NORMALIZE NUMERIC VALUES STORED AS STRINGS
# ============================================================

from decimal import Decimal, InvalidOperation


NUMERIC_STRING_COLUMNS = {
    "total_steps",
    "distance_covered",
    "calories_burned",
    "hours_on_the_move",
    "average_steps_per_day",
    "biggest_movement_day_steps",
    "workouts_completed",
    "vo2_max",
    "vo2_max_annual_change",
    "age",
    "total_recoveries",
    "best_sleep_score",
    "average_sleep_score",
    "vitality_index_score",
    "activity_consistency_score",
    "sleep_quality_consistency_score",
    "sleep_schedule_consistency_score",
    "hourly_mobility_consistency_score",
    "cardio_fitness_check_score"
}


def normalize_numeric_string(value):

    if is_null(value):
        return None

    value = str(value).strip()

    if not value:
        return None

    try:
        number = Decimal(value.replace(",", ""))

        if not number.is_finite():
            return value

        # Remove unnecessary decimal zeros
        return format(number.normalize(), "f")

    except (InvalidOperation, ValueError, TypeError):
        return value

# ============================================================
# INPUT CSV SELECTION
# Avoid processing the primary consolidated CSV together
# with its timestamped backup copy.
# ============================================================

def get_input_csv_files():

    primary_csv = (
        INPUT_DIR / "yearly_report_consolidated.csv"
    )

    # Prefer the primary consolidated file
    if primary_csv.exists():

        print(
            f"\nSelected primary CSV: {primary_csv.name}"
        )

        return [primary_csv]

    # If the primary file is unavailable, use one dated copy
    dated_files = sorted(
        INPUT_DIR.glob(
            "yearly_report_consolidated_*.csv"
        )
    )

    if len(dated_files) == 1:

        print(
            f"\nSelected dated CSV: {dated_files[0].name}"
        )

        return dated_files

    if len(dated_files) > 1:

        raise ValueError(
            "Multiple dated consolidated CSV files found, "
            "but the primary consolidated CSV is missing. "
            "Select the intended file before generating SQL."
        )

    # Fallback for a directory containing exactly one yearly report
    other_files = sorted(
        INPUT_DIR.glob("yearly_report_*.csv")
    )

    if len(other_files) == 1:
        return other_files

    if len(other_files) > 1:

        raise ValueError(
            "Multiple yearly report CSV files found. "
            "Cannot determine which file should be processed."
        )

    raise FileNotFoundError(
        f"No consolidated CSV files found in {INPUT_DIR}"
    )


# ============================================================
# COLUMN MAPPING
# ============================================================

def map_columns_to_mysql(df):

    df = df.copy()

    for source, target in COLUMN_MAPPING.items():

        if source not in df.columns:
            continue

        if target in df.columns:

            raise ValueError(
                f"Both source and target columns exist: "
                f"{source}, {target}. "
                "Please check the CSV column mapping."
            )

        df = df.rename(
            columns={
                source: target
            }
        )

        print(
            f"Column mapped: {source} -> {target}"
        )

    return df


# ============================================================
# SQL STRING ESCAPING
# ============================================================

def escape_sql_string(value):

    value = str(value)

    value = value.replace("\\", "\\\\")
    value = value.replace("'", "''")

    return f"'{value}'"

def format_integer_string(value):
    """Format integer values using Indian comma separators."""
    if is_null(value):
        return None

    try:
        number = float(str(value).replace(",", "").strip())

        if not math.isfinite(number):
            return None

        return f"{int(round(number)):,}".replace(",", "TEMP").replace(
            "TEMP", ","
        ) if False else format_indian_integer(int(round(number)))

    except (ValueError, TypeError, OverflowError):
        return str(value).strip()


def format_indian_integer(number):
    """Format an integer using Indian numbering: 1,00,000."""
    number = str(abs(number))

    if len(number) <= 3:
        return number

    last_three = number[-3:]
    remaining = number[:-3]

    groups = []
    while remaining:
        groups.insert(0, remaining[-2:])
        remaining = remaining[:-2]

    return ",".join(groups + [last_three])
# ============================================================
# JSON CONVERSION
# ============================================================

def convert_json_value(value, column_name):

    if is_null(value):
        return "NULL"

    if isinstance(value, (dict, list)):

        parsed_value = value

    else:

        try:

            parsed_value = json.loads(
                str(value)
            )

        except (ValueError, TypeError):

            try:

                parsed_value = ast.literal_eval(
                    str(value)
                )

            except (ValueError, SyntaxError):

                raise ValueError(
                    f"Invalid JSON in column "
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


# ============================================================
# SQL VALUE CONVERSION
# ============================================================

def convert_sql_value(value, column_name):

    if is_null(value):
        return "NULL"

    if column_name == "user_id":
        return str(int(value))

    if column_name in JSON_COLUMNS:
        return convert_json_value(value, column_name)

    # Format VO2 Max values
    if column_name in {"vo2_max", "vo2_max_annual_change"}:
        try:
            number = float(str(value).replace(",", "").strip())

            if not math.isfinite(number):
                return "NULL"

            # Convert zero to SQL NULL only for annual change
            if column_name == "vo2_max_annual_change" and number == 0:
                return "NULL"

            value = f"{number:g}"

        except (ValueError, TypeError):
            value = str(value).strip()

    # Format columns with Indian comma separators
    if column_name in COMMA_FORMAT_COLUMNS:
        value = format_integer_string(value)

        if value is None:
            return "NULL"

    return escape_sql_string(value)


# ============================================================
# DATAFRAME VALIDATION
# ============================================================

def validate_dataframe(df, file_path):

    required_columns = [
        "user_id",
        "user_code"
    ]

    for column in required_columns:

        if column not in df.columns:

            raise ValueError(
                f"Required column '{column}' missing "
                f"in {file_path.name}"
            )

    # Validate user_id
    numeric_ids = pd.to_numeric(
        df["user_id"],
        errors="coerce"
    )

    if numeric_ids.isna().any():

        raise ValueError(
            f"Invalid or NULL user_id found in {file_path.name}"
        )

    if not numeric_ids.apply(
        lambda value: math.isfinite(float(value))
    ).all():

        raise ValueError(
            f"Non-finite user_id found in {file_path.name}"
        )

    if not numeric_ids.apply(
        lambda value: float(value).is_integer()
    ).all():

        raise ValueError(
            f"Non-integer user_id found in {file_path.name}"
        )

    if (
        (numeric_ids < 0).any()
        or (numeric_ids > 4294967295).any()
    ):

        raise ValueError(
            f"user_id outside MySQL INT UNSIGNED range "
            f"in {file_path.name}"
        )

    df["user_id"] = numeric_ids.astype("int64")

    # Validate user_code
    df["user_code"] = (
        df["user_code"]
        .astype("string")
        .str.strip()
    )

    if df["user_code"].isna().any():

        raise ValueError(
            f"NULL user_code found in {file_path.name}"
        )

    if df["user_code"].eq("").any():

        raise ValueError(
            f"Empty user_code found in {file_path.name}"
        )

    # Validate duplicate user IDs
    if df["user_id"].duplicated().any():

        duplicate_ids = (
            df.loc[
                df["user_id"].duplicated(keep=False),
                "user_id"
            ]
            .unique()
            .tolist()
        )

        raise ValueError(
            f"Duplicate user_id found in {file_path.name}: "
            f"{duplicate_ids[:10]}"
        )

    # Validate duplicate user codes
    if df["user_code"].duplicated().any():

        raise ValueError(
            f"Duplicate user_code found in {file_path.name}"
        )

    # Check MySQL columns
    missing_columns = [
        column
        for column in INSERT_COLUMNS
        if column not in df.columns
    ]

    if missing_columns:

        print(
            f"\nWARNING: Missing columns in {file_path.name}:"
        )

        for column in missing_columns:
            print(f"  - {column}")

        print(
            "\nMissing columns will be inserted as SQL NULL."
        )

    # Report columns that are available
    print("\nColumn validation:")

    available_count = sum(
        col in df.columns
        for col in INSERT_COLUMNS
    )

    print(
        f"Available columns: "
        f"{available_count}/{len(INSERT_COLUMNS)}"
    )


# ============================================================
# SOURCE COLUMN DIAGNOSTICS
# ============================================================

def print_source_column_diagnostics(df):

    keywords = [
        "persona",
        "personality",
        "sport",
        "workout",
        "duration"
    ]

    matching_columns = [
        col
        for col in df.columns
        if any(
            keyword in col.lower()
            for keyword in keywords
        )
    ]

    print("\nAvailable persona / sport / workout columns:")

    if matching_columns:

        for col in matching_columns:
            print(f"  - {col}")

    else:

        print("  No matching columns found.")


# ============================================================
# GENERATE INSERT STATEMENT
# ============================================================

def generate_insert_statement(row):

    values = []

    for column_name in INSERT_COLUMNS:

        value = (
            row[column_name]
            if column_name in row.index
            else None
        )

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

    return (
        f"INSERT INTO `{TABLE_NAME}` "
        f"({columns_string}) "
        f"VALUES ({values_string});"
    )


# ============================================================
# GENERATE SQL FILE
# ============================================================

def generate_sql_file(file_path):

    print("\n" + "=" * 60)
    print(f"Processing: {file_path.name}")
    print("=" * 60)

    # Read CSV and interpret \N as NULL
    df = pd.read_csv(
        file_path,
        dtype=str,
        keep_default_na=False,
        na_values=["", r"\N"]
    )
    print(f"Records loaded: {len(df)}")

    if df.empty:

        raise ValueError(
            f"Empty CSV file: {file_path.name}"
        )

    # Print available source columns for debugging
    print_source_column_diagnostics(df)

    # Map source CSV names to MySQL names
    df = map_columns_to_mysql(df)

    # Validate data
    validate_dataframe(
        df,
        file_path
    )

    # Sort users numerically
    df = df.sort_values(
        by="user_id"
    ).reset_index(drop=True)

    # Identify user ID range
    start_id = int(df["user_id"].min())
    end_id = int(df["user_id"].max())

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

            insert_statement = generate_insert_statement(
                row
            )

            sql_file.write(
                insert_statement + "\n"
            )

    print(f"\nUser ID range: {start_id} - {end_id}")
    print(f"INSERT statements: {len(df)}")
    print(f"SQL file saved: {output_file.name}")

    return df[
        ["user_id", "user_code"]
    ].copy()


# ============================================================
# MAIN SQL GENERATION PIPELINE
# ============================================================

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

    # Select the intended consolidated CSV
    csv_files = get_input_csv_files()

    print(f"\nCSV files selected: {len(csv_files)}")

    total_records = 0

    # Cross-file duplicate tracking
    seen_user_ids = set()
    seen_user_codes = set()

    for file_path in csv_files:

        user_data = generate_sql_file(
            file_path
        )

        duplicate_ids = (
            set(user_data["user_id"])
            & seen_user_ids
        )

        duplicate_codes = (
            set(user_data["user_code"])
            & seen_user_codes
        )

        if duplicate_ids:

            raise ValueError(
                f"Duplicate user IDs across CSV files: "
                f"{sorted(duplicate_ids)[:10]}"
            )

        if duplicate_codes:

            raise ValueError(
                f"Duplicate user codes across CSV files: "
                f"{sorted(duplicate_codes)[:10]}"
            )

        seen_user_ids.update(
            user_data["user_id"]
        )

        seen_user_codes.update(
            user_data["user_code"]
        )

        total_records += len(user_data)

    print("\n" + "=" * 60)
    print("SQL GENERATION SUMMARY")
    print("=" * 60)

    print(f"CSV files processed: {len(csv_files)}")
    print(f"Total INSERT records: {total_records}")
    print(f"Unique user IDs: {len(seen_user_ids)}")
    print(f"Unique user codes: {len(seen_user_codes)}")
    print(f"SQL output directory: {OUTPUT_DIR}")

    print("\nSQL generation completed successfully.")
    print("=" * 60)


# ============================================================
# MAIN EXECUTION
# ============================================================

if __name__ == "__main__":

    generate_all_sql_files()
