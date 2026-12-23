import re
import ast
import json
from pathlib import Path
import math
import pandas as pd


# --------------------------------------------------
# PATH CONFIGURATION
# --------------------------------------------------

BASE_DIR = Path(__file__).resolve().parent

INPUT_DIR = BASE_DIR / "output" / "sql_fetching_outputs"
OUTPUT_DIR = BASE_DIR / "output" / "consolidated_csv"

MASTER_DATASET = "user_details"
USER_ID_COLUMN = "user_id"

EXPECTED_OUTPUT_COLUMNS = [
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
    "sports_explored",
    "favourite_sport",
    "total_workout_time"
]

JSON_COLUMNS = [
    "heart_rate_zones",
    "favourite_multisport_activities",
    "sports_explored"
]
# --------------------------------------------------
# COLUMN CONFIGURATION
# --------------------------------------------------

STRING_COLUMNS = [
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
    "vo2_max",
    "vo2_max_category",
    "vo2_max_annual_change",
    "longest_sleep_duration",
    "average_sleep_duration",
    "best_sleep_score",
    "average_sleep_score",
    "sleep_schedule_status",
    "vitality_index_score",
    "vitality_index_band",
    "persona_name",
    "persona_code",
    "persona_description",
    "favourite_sport",
    "total_workout_time",

    # Raw metric columns
    "avg_steps",
    "most_active_day_steps",
    "total_distance",
    "consistency_avg",
    "hourly_mobility_avg",
    "sleep_quality_avg",
    "sleep_schedule_avg",
    "ai_score_avg"
]

# Columns that should be rounded to whole numbers.
# Zero values are converted to NULL.
INTEGER_STRING_COLUMNS = [
    "total_steps",
    "calories_burned",
    "hours_on_the_move",
    "average_steps_per_day",
    "biggest_movement_day_steps",
    "workouts_completed",
    "total_recoveries",
    "best_sleep_score",
    "average_sleep_score",
    "vitality_index_score",
    "activity_consistency_score",
    "sleep_quality_consistency_score",
    "sleep_schedule_consistency_score",
    "hourly_mobility_consistency_score",
    "cardio_fitness_check_score",
    "avg_steps",
    "most_active_day_steps",
    "total_distance"
]
def format_numeric_string(value):

    if pd.isna(value):
        return pd.NA

    value = str(value).strip()

    if not value:
        return pd.NA

    try:
        number = float(value.replace(",", ""))

        if not math.isfinite(number):
            return pd.NA

        # Remove decimal part when the value is a whole number
        if number.is_integer():
            return str(int(number))

        # Preserve actual decimal values
        return format(number, ".15g")

    except (ValueError, TypeError):
        return value
# --------------------------------------------------
# REPLACE ZERO VALUES WITH NULL
# --------------------------------------------------

def replace_zero_with_null(df):

    df = df.copy()

    zero_as_null_columns = [
        # Activity
        "total_steps",
        "avg_steps",
        "average_steps_per_day",
        "most_active_day_steps",
        "biggest_movement_day_steps",
        "total_distance",
        "distance_covered",
        "total_calories",
        "calories_burned",
        "total_entries",
        "hours_on_the_move",
        "workouts_completed",

        # Sleep
        "total_recoveries",
        "best_sleep_score",
        "average_sleep_score",

        # Wellness and consistency scores
        "consistency_avg",
        "activity_consistency_score",
        "hourly_mobility_avg",
        "hourly_mobility_consistency_score",
        "sleep_quality_avg",
        "sleep_quality_consistency_score",
        "sleep_schedule_avg",
        "sleep_schedule_consistency_score",
        "ai_score_avg",
        "cardio_fitness_check_score",
        "vitality_index_avg",
        "vitality_index_score"
    ]

    for col in zero_as_null_columns:

        if col not in df.columns:
            continue

        values = (
            df[col]
            .astype("string")
            .str.strip()
            .str.replace(",", "", regex=False)
            .str.replace(r"\s*KM\s*$", "", regex=True)
        )

        numeric_values = pd.to_numeric(
            values,
            errors="coerce"
        )

        zero_mask = numeric_values.eq(0)

        df.loc[zero_mask, col] = None

    return df

# --------------------------------------------------
# STRING AND INTEGER FORMATTING
# --------------------------------------------------

def convert_string_columns(df):

    df = df.copy()

    # Convert configured columns to strings
    for col in STRING_COLUMNS:

        if col in df.columns:

            df[col] = df[col].apply(
                lambda x: None if pd.isna(x) else str(x)
            )

    # Round integer columns and convert zero to NULL
    for col in INTEGER_STRING_COLUMNS:

        if col not in df.columns:
            continue

        def format_integer(value):

            if pd.isna(value):
                return None

            try:
                number = float(str(value).strip())

                if not pd.notna(number):
                    return None

                rounded_number = int(round(number))

                # Replace zero with NULL
                if rounded_number == 0:
                    return None

                return str(rounded_number)

            except (ValueError, TypeError, OverflowError):

                return str(value)

        df[col] = df[col].apply(format_integer)

    return df

# --------------------------------------------------
# FINAL OUTPUT DATA TYPE VALIDATION
# --------------------------------------------------

def ensure_final_output_types(df):

    df = df.copy()

    # Remove database-generated columns
    df.drop(
        columns=[
            "created_time",
            "last_modified_time"
        ],
        errors="ignore",
        inplace=True
    )

    # Validate mandatory columns
    for col in ["user_id", "user_code"]:

        if col not in df.columns:
            raise ValueError(
                f"Required column missing: {col}"
            )

    # Validate user_id
    df["user_id"] = pd.to_numeric(
        df["user_id"],
        errors="raise"
    )

    if df["user_id"].isna().any():
        raise ValueError("user_id contains NULL values.")

    if (df["user_id"] < 0).any():
        raise ValueError("user_id cannot be negative.")

    if (df["user_id"] > 4294967295).any():
        raise ValueError("user_id exceeds MySQL INT UNSIGNED range.")

    df["user_id"] = df["user_id"].astype("uint32")

    # Validate user_code
    if (
        df["user_code"].isna().any()
        or df["user_code"].astype(str).str.strip().eq("").any()
    ):
        raise ValueError("user_code contains NULL or empty values.")

    # Add missing nullable schema columns
    missing_columns = [
        col for col in EXPECTED_OUTPUT_COLUMNS
        if col not in df.columns
    ]

    if missing_columns:
        print(
            "WARNING: Missing schema columns; setting them to NULL:",
            missing_columns
        )

        for col in missing_columns:
            df[col] = None

    # Convert JSON columns to valid JSON strings
    for col in JSON_COLUMNS:

        def format_json(value):

            if value is None or pd.isna(value):
                return None

            if isinstance(value, str):

                value = value.strip()

                if not value:
                    return None

                try:
                    value = json.loads(value)

                except json.JSONDecodeError as exc:
                    raise ValueError(
                        f"Invalid JSON in {col}: {value}"
                    ) from exc

            return json.dumps(
                value,
                ensure_ascii=False
            )

        df[col] = df[col].apply(format_json)

    # Convert every other data column to string
    for col in EXPECTED_OUTPUT_COLUMNS:

        if col == "user_id" or col in JSON_COLUMNS:
            continue

        df[col] = df[col].apply(
            lambda value: (
                None
                if value is None or pd.isna(value)
                else str(value)
            )
        )

    # Keep exact MySQL schema column order
    df = df[EXPECTED_OUTPUT_COLUMNS]

    return df
# --------------------------------------------------
# INDIAN FORMAT NUMBER
# --------------------------------------------------

def format_indian_number(value):

    if pd.isna(value):
        return None

    try:
        number = float(value)

    except (ValueError, TypeError):
        return value

    sign = "-" if number < 0 else ""
    number = abs(number)

    # Crores: 1 crore and above
    if number >= 10000000:

        crores = int(number // 1000000) / 10

        return f"{sign}{crores:g}Cr+"

    # Lakhs: 1 lakh to below 1 crore
    elif number >= 100000:

        rounded = int(number // 10000) * 10000

        return f"{sign}{rounded:,}"

    # Below 1 lakh
    else:

        return sign + f"{int(round(number)):,}"


# --------------------------------------------------
# HEART RATE CONFIGURATION
# --------------------------------------------------

zone_names = [
    "Zone 1 (Warm Up)",
    "Zone 2 (Fat Burning)",
    "Zone 3 (Aerobic)",
    "Zone 4 (Anaerobic)",
    "Zone 5 (Extreme)"
]


# --------------------------------------------------
# LOAD METRIC CSV FILES
# --------------------------------------------------

def load_metric_csv(metric_folder):

    metric_name = metric_folder.name

    csv_files = sorted(metric_folder.glob("*.csv"))

    if not csv_files:

        print(f"No CSV files found for {metric_name}")

        return None

    dataframes = []

    print(f"\nLoading metric: {metric_name}")

    for file_path in csv_files:

        df = pd.read_csv(file_path)

        if df.empty:

            print(f"Skipping empty file: {file_path.name}")

            continue

        if USER_ID_COLUMN not in df.columns:

            raise ValueError(
                f"user_id column missing in {file_path}"
            )

        dataframes.append(df)

        print(
            f"Loaded {file_path.name}: "
            f"{len(df)} records"
        )

    if not dataframes:
        return None

    metric_df = pd.concat(
        dataframes,
        ignore_index=True
    )

    metric_df[USER_ID_COLUMN] = pd.to_numeric(
        metric_df[USER_ID_COLUMN],
        errors="coerce"
    )

    metric_df = metric_df.dropna(
        subset=[USER_ID_COLUMN]
    )

    metric_df[USER_ID_COLUMN] = (
        metric_df[USER_ID_COLUMN].astype("int64")
    )

    print(
        f"{metric_name}: {len(metric_df)} total records"
    )

    return metric_df


# --------------------------------------------------
# HEART RATE: PARSE ZONE DURATIONS
# --------------------------------------------------

def parse_heart_rate_zones(value):

    if value is None:
        return [0, 0, 0, 0, 0]

    if isinstance(value, (list, tuple)):
        values = value

    elif pd.isna(value):
        return [0, 0, 0, 0, 0]

    else:

        try:
            values = json.loads(value)

        except (ValueError, TypeError):

            try:
                values = ast.literal_eval(value)

            except (ValueError, SyntaxError):
                return [0, 0, 0, 0, 0]

    if not isinstance(values, (list, tuple)):
        return [0, 0, 0, 0, 0]

    if len(values) != 5:
        return [0, 0, 0, 0, 0]

    try:
        values = [float(v) for v in values]

    except (ValueError, TypeError):
        return [0, 0, 0, 0, 0]

    if any(v < 0 for v in values):
        return [0, 0, 0, 0, 0]

    return values


# --------------------------------------------------
# FORMAT DURATION
# --------------------------------------------------

def format_duration(seconds):

    seconds = int(round(seconds))

    hours = seconds // 3600
    minutes = (seconds % 3600) // 60

    if hours > 0:
        return f"{hours}h {minutes:02d}m"

    return f"{minutes}m"


# --------------------------------------------------
# FORMAT 1 LAKH AND 1 CR
# --------------------------------------------------

def format_total_steps(value):

    if pd.isna(value):
        return None

    try:
        steps = float(value)

    except (ValueError, TypeError):
        return value

    if steps < 100000:

        return (
            str(int(steps))
            if steps.is_integer()
            else str(steps)
        )

    elif steps < 10000000:

        lakhs = int(steps // 100000)

        return f"{lakhs}L+"

    else:

        crores = steps / 10000000

        formatted = (
            f"{crores:.1f}"
            .rstrip("0")
            .rstrip(".")
        )

        return f"{formatted}Cr+"


# --------------------------------------------------
# PROCESS AND AGGREGATE HEART RATE
# --------------------------------------------------

def process_heart_rate(metric_df):

    print("\nProcessing aggregated heart-rate data...")

    if "heart_rate_zones" not in metric_df.columns:

        raise ValueError(
            "heart_rate_zones column missing from heart-rate CSV"
        )

    metric_df = metric_df.copy()

    # Parse zone durations for every activity
    metric_df["zone_details"] = (
        metric_df["heart_rate_zones"].apply(
            parse_heart_rate_zones
        )
    )

    # Aggregate all five zones per user
    zone_totals = (
        metric_df.groupby("user_id")["zone_details"]
        .apply(
            lambda rows: [
                sum(values[i] for values in rows)
                for i in range(5)
            ]
        )
        .reset_index(name="zone_totals")
    )

    def create_summary(totals):

        total_duration = sum(totals)

        # No heart-rate activity: return NULL
        if total_duration <= 0:
            return None

        raw_percentages = [
            (duration / total_duration) * 100
            for duration in totals
        ]

        percentages = [
            int(value)
            for value in raw_percentages
        ]

        remaining = 100 - sum(percentages)

        remainder_order = sorted(
            range(5),
            key=lambda i: (
                raw_percentages[i] - percentages[i]
            ),
            reverse=True
        )

        for i in remainder_order[:remaining]:
            percentages[i] += 1

        # Include only zones with duration greater than zero
        result = []

        for i, zone_name in enumerate(zone_names):

            if totals[i] <= 0:
                continue

            result.append({
                "zone": zone_name,
                "duration": format_duration(totals[i]),
                "percentage": f"{percentages[i]}%"
            })

        return json.dumps(
            result,
            ensure_ascii=False
        )

    zone_totals["heart_rate_zones"] = (
        zone_totals["zone_totals"].apply(
            create_summary
        )
    )

    result = zone_totals[
        ["user_id", "heart_rate_zones"]
    ].copy()

    print(
        f"Heart-rate users processed: {len(result)}"
    )

    return result


# --------------------------------------------------
# DUPLICATE USER ID VALIDATION
# --------------------------------------------------

def validate_unique_users(metric_name, metric_df):

    duplicate_count = (
        metric_df[USER_ID_COLUMN].duplicated().sum()
    )

    if duplicate_count > 0:

        raise ValueError(
            f"{metric_name} contains {duplicate_count} "
            "duplicate user_id records after processing."
        )

    print(
        f"{metric_name}: Unique user IDs validated "
        f"({len(metric_df)} users)"
    )


# --------------------------------------------------
# LOAD ALL METRIC DATASETS
# --------------------------------------------------

def load_all_metrics():

    if not INPUT_DIR.exists():

        raise FileNotFoundError(
            f"Input directory not found: {INPUT_DIR}"
        )

    metric_data = {}

    metric_folders = sorted(
        folder for folder in INPUT_DIR.iterdir()
        if folder.is_dir()
    )

    if not metric_folders:

        raise FileNotFoundError(
            f"No metric folders found in {INPUT_DIR}"
        )

    for metric_folder in metric_folders:

        metric_name = metric_folder.name

        metric_df = load_metric_csv(metric_folder)

        if metric_df is None:
            continue

        # Heart rate requires aggregation before merging
        if metric_name == "heart_rate_processed":

            metric_df = process_heart_rate(metric_df)

        # Validate after heart-rate aggregation
        validate_unique_users(
            metric_name,
            metric_df
        )

        metric_data[metric_name] = metric_df

    if MASTER_DATASET not in metric_data:

        raise ValueError(
            f"Master dataset '{MASTER_DATASET}' not found."
        )

    return metric_data


# --------------------------------------------------
# EXTRACT ORIGINAL USER ID RANGES
# --------------------------------------------------

def get_original_ranges():

    master_folder = INPUT_DIR / MASTER_DATASET

    pattern = re.compile(
        r"^user_details_(\d+)_(\d+)\.csv$"
    )

    ranges = []

    for file_path in sorted(master_folder.glob("*.csv")):

        match = pattern.match(file_path.name)

        if match:

            start_id = int(match.group(1))
            end_id = int(match.group(2))

            ranges.append((start_id, end_id))

    if not ranges:

        raise ValueError(
            "No user_details ID ranges found."
        )

    return ranges


# --------------------------------------------------
# COLUMN RENAME
# --------------------------------------------------

def rename_final_columns(final_df):

    column_mapping = {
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
        "total_entries": "hours_on_the_move",
        "longest_sleep_duration": "best_sleep_duration"
    }

    return final_df.rename(columns=column_mapping)


# --------------------------------------------------
# FORMAT TOP 5 ACTIVITIES
# --------------------------------------------------

def format_top_5_activities(value):

    if pd.isna(value):
        return value

    try:

        activities = json.loads(value)

        if not isinstance(activities, list):
            return value

        for activity in activities:

            if activity.get("activity_type"):

                activity["activity_type"] = (
                    str(activity["activity_type"]).title()
                )

            if activity.get("duration"):

                activity["duration"] = re.sub(
                    r"^0h\s+",
                    "",
                    str(activity["duration"]).strip()
                )

        return json.dumps(
            activities,
            ensure_ascii=False
        )

    except (
        ValueError,
        TypeError,
        AttributeError
    ):
        return value


# --------------------------------------------------
# VO2 MAX CATEGORY
# --------------------------------------------------

def get_vo2_max_category(age, gender, latest_vo2_max):

    if (
        pd.isna(age) or
        pd.isna(gender) or
        pd.isna(latest_vo2_max)
    ):
        return None

    age = int(age)
    gender = str(gender).strip().lower()

    if age < 20 or age > 89:
        return None

    age_group = (age // 10) * 10
    age_group = f"{age_group}-{age_group + 9}"

    vo2_thresholds = {
        "male": {
            "20-29": [63.5, 54.5, 49.0, 43.6],
            "30-39": [58.8, 50.0, 43.4, 37.0],
            "40-49": [54.6, 45.2, 37.9, 32.4],
            "50-59": [47.6, 38.3, 31.8, 26.9],
            "60-69": [40.6, 32.0, 26.5, 22.8],
            "70-79": [34.0, 25.9, 22.2, 19.1],
            "80-89": [24.1, 21.4, 18.4, 16.6]
        },
        "female": {
            "20-29": [52.1, 44.8, 39.0, 34.0],
            "30-39": [45.9, 37.0, 31.0, 26.4],
            "40-49": [41.1, 33.0, 27.7, 23.9],
            "50-59": [36.0, 28.4, 24.6, 21.5],
            "60-69": [30.0, 24.3, 20.9, 18.3],
            "70-79": [24.3, 20.8, 18.3, 16.2],
            "80-89": [22.7, 18.4, 16.0, 14.7]
        }
    }

    if gender in ("1", "1.0", "m", "male"):
        gender = "male"

    elif gender in ("0", "0.0", "f", "female"):
        gender = "female"

    elif gender in ("2", "2.0", "other"):
        return None

    else:
        return None

    thresholds = vo2_thresholds[gender][age_group]

    superior, excellent, good, fair = thresholds

    vo2 = float(latest_vo2_max)

    if vo2 >= superior:
        return "Superior"

    elif vo2 >= excellent:
        return "Excellent"

    elif vo2 >= good:
        return "Good"

    elif vo2 >= fair:
        return "Fair"

    else:
        return "Poor"


# --------------------------------------------------
# ANNUAL STEP CALORIE VALIDATION
# --------------------------------------------------

def correct_annual_step_calories(df):

    df = df.copy()

    required_columns = [
        "total_steps",
        "total_calories"
    ]

    missing = [
        col for col in required_columns
        if col not in df.columns
    ]

    if missing:

        raise ValueError(
            f"Missing columns for calorie correction: {missing}"
        )

    df["total_steps"] = pd.to_numeric(
        df["total_steps"],
        errors="coerce"
    )

    df["total_calories"] = pd.to_numeric(
        df["total_calories"],
        errors="coerce"
    )

    steps = df["total_steps"]
    calories = df["total_calories"]

    min_calories = steps * 0.02
    max_calories = steps * 0.06

    invalid = (
        steps.isna() |
        calories.isna() |
        (steps < 0) |
        (calories < 0)
    )

    low = (
        ~invalid &
        (calories < min_calories)
    )

    high = (
        ~invalid &
        (calories > max_calories)
    )

    normal = ~invalid & ~low & ~high

    df["calorie_validation_status"] = "Normal"

    df.loc[
        invalid,
        "calorie_validation_status"
    ] = "Invalid Data"

    df.loc[
        low,
        "calorie_validation_status"
    ] = "Abnormally Low"

    df.loc[
        high,
        "calorie_validation_status"
    ] = "Abnormally High"

    df["corrected_calories"] = calories.copy()

    df.loc[
        invalid,
        "corrected_calories"
    ] = None

    df.loc[
        low,
        "corrected_calories"
    ] = min_calories[low]

    df.loc[
        high,
        "corrected_calories"
    ] = max_calories[high]

    df["corrected_calories"] = (
        df["corrected_calories"].round(0)
    )

    # Retain corrected annual step calories
    df["total_calories"] = df["corrected_calories"]

    print("\nAnnual Step Calorie Validation")
    print("-" * 45)
    print(f"Normal records: {normal.sum()}")
    print(f"Abnormally low: {low.sum()}")
    print(f"Abnormally high: {high.sum()}")
    print(f"Invalid records: {invalid.sum()}")

    return df


# --------------------------------------------------
# MERGE DATASETS FOR ONE USER ID RANGE
# --------------------------------------------------

def merge_user_range(
    metric_data,
    start_id,
    end_id
):

    master_df = metric_data[MASTER_DATASET]

    final_df = master_df[
        (master_df[USER_ID_COLUMN] >= start_id) &
        (master_df[USER_ID_COLUMN] <= end_id)
    ].copy()

    print(
        f"\nProcessing user range: {start_id} - {end_id}"
    )

    print(f"Master users: {len(final_df)}")

    # LEFT JOIN ALL OTHER METRICS
    for metric_name, metric_df in metric_data.items():

        if metric_name == MASTER_DATASET:
            continue

        print(f"Merging: {metric_name}")

        before_count = len(final_df)

        final_df = final_df.merge(
            metric_df,
            on=USER_ID_COLUMN,
            how="left",
            validate="one_to_one",
            suffixes=("", f"_{metric_name}")
        )

        after_count = len(final_df)

        if before_count != after_count:

            raise ValueError(
                f"Row count changed during {metric_name} merge: "
                f"{before_count} -> {after_count}"
            )

    # --------------------------------------------------
    # ANNUAL STEP CALORIE CORRECTION
    # --------------------------------------------------

    print("\nApplying annual step calorie correction...")

    final_df = correct_annual_step_calories(final_df)

    # Drop original total_calories
    final_df.drop(
        columns=["total_calories"],
        errors="ignore",
        inplace=True
    )

    # Rename corrected_calories to calories_burned
    final_df.rename(
        columns={
            "corrected_calories": "calories_burned"
        },
        inplace=True
    )

    # Remove validation status
    final_df.drop(
        columns=["calorie_validation_status"],
        errors="ignore",
        inplace=True
    )

    print("Corrected calories assigned to calories_burned.")

    # --------------------------------------------------
    # GENERATE AGE GROUP AND VO2 MAX CATEGORY
    # --------------------------------------------------

    required_columns = [
        "age",
        "gender",
        "latest_vo2_max"
    ]

    missing_columns = [
        col for col in required_columns
        if col not in final_df.columns
    ]

    if not missing_columns:

        final_df["age"] = pd.to_numeric(
            final_df["age"],
            errors="coerce"
        )

        final_df["latest_vo2_max"] = pd.to_numeric(
            final_df["latest_vo2_max"],
            errors="coerce"
        )

        final_df["age_group"] = final_df["age"].apply(
            lambda age: (
                f"{(int(age) // 10) * 10}-"
                f"{(int(age) // 10) * 10 + 9}"
                if pd.notna(age) and 20 <= age <= 89
                else None
            )
        )

        # VO2 max category generation remains disabled
        # as in your original code.

    else:

        print(
            "WARNING: Missing columns for VO2 calculation: "
            f"{missing_columns}"
        )

    # --------------------------------------------------
    # INDIAN NUMBER FORMATTING
    # --------------------------------------------------

    columns_to_format = [
        "total_steps",
        "total_calories",
        "avg_steps",
        "total_entries",
        "most_active_day_steps",
        "calories_burned",
        "biggest_movement_day_steps",
        "distance_covered"
    ]

    for column in columns_to_format:

        if column in final_df.columns:

            final_df[column] = (
                pd.to_numeric(
                    final_df[column],
                    errors="coerce"
                )
                .round(0)
                .apply(format_indian_number)
            )

    # --------------------------------------------------
    # TOTAL DISTANCE CONVERSION TO KM
    # --------------------------------------------------

# --------------------------------------------------
# TOTAL DISTANCE CONVERSION TO KM
# --------------------------------------------------

    if "total_distance" in final_df.columns:

        # Convert meters to kilometers and round to whole numbers
        final_df["total_distance"] = (
            pd.to_numeric(
                final_df["total_distance"],
                errors="coerce"
            ) / 1000
        ).round(0)

        # Apply Indian number formatting without KM suffix
        final_df["total_distance"] = (
            final_df["total_distance"].apply(
                format_indian_number
            )
        )

    # --------------------------------------------------
    # DROP UNNECESSARY COLUMNS
    # --------------------------------------------------

    cols_to_drop = [
        "max_month_steps",
        "calorie_validation_status",
        "corrected_calories",
        "average_sleep_consistency_pct",
        "average_sleep_consistency_score",
        "total_records",
        "total_records_vitality_index",
        "first_vo2_max",
        "vo2_max_unit",
        
        "gender",
        
        "age_vo2_max",
        "gender_vo2_max",
        "total_activity_calories_2026"
    ]

    final_df = final_df.drop(
        columns=cols_to_drop,
        errors="ignore"
    )

    # --------------------------------------------------
    # FORMAT TOP 5 ACTIVITY NAMES
    # --------------------------------------------------

    if "top_5_activities" in final_df.columns:

        final_df["top_5_activities"] = (
            final_df["top_5_activities"].apply(
                format_top_5_activities
            )
        )

    # --------------------------------------------------
    # FINAL INTEGER AND STRING FORMATTING
    # --------------------------------------------------

    final_df = convert_string_columns(final_df)

    final_df = replace_zero_with_null(final_df)

    # Final schema alignment and data type conversion
        #final_df = ensure_final_output_types(final_df)

    cols = [
        "age",
        "workouts_completed",
        "total_recoveries",
        "best_sleep_score",
        "average_sleep_score",
        "vitality_index_avg",
        "consistency_avg",
        "hourly_mobility_avg",
        "sleep_quality_avg",
        "sleep_schedule_avg",
        "ai_score_avg",
        "vo2_max",
        "vo2_max_annual_change"
    ]

    for col in cols:

        if col in final_df.columns:

            final_df[col] = (
                final_df[col]
                .apply(format_numeric_string)
                .astype("string")
            )

    return final_df


# --------------------------------------------------
# SAVE RANGE-BASED CONSOLIDATED CSV
# --------------------------------------------------

def save_range_csv(
    final_df,
    start_id,
    end_id
):

    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    output_file = (
        OUTPUT_DIR /
        f"yearly_report_{start_id}_{end_id}.csv"
    )

    final_df.to_csv(
        output_file,
        index=False,
        na_rep="\\N"
    )

    print(
        f"Saved: {output_file.name} "
        f"({len(final_df)} records)"
    )


# --------------------------------------------------
# MAIN CONSOLIDATION PIPELINE
# --------------------------------------------------

def run_consolidation():

    print("\n" + "=" * 60)
    print("JOB: CSV CONSOLIDATION AND USER ID MERGING")
    print("=" * 60)

    # STEP 1: Load all metric datasets
    metric_data = load_all_metrics()

    # STEP 2: Get all distinct master users
    master_df = metric_data[MASTER_DATASET]

    all_user_ids = sorted(
        master_df[USER_ID_COLUMN].dropna().unique()
    )

    if not all_user_ids:

        raise ValueError(
            "No valid user IDs found in master dataset."
        )

    print(
        f"\nTotal master users: {len(all_user_ids)}"
    )

    # STEP 3: Merge all metrics
    final_df = merge_user_range(
        metric_data=metric_data,
        start_id=min(all_user_ids),
        end_id=max(all_user_ids)
    )
    # STEP 4: Validate and print final columns
    print("\nFinal CSV columns:")

    for col in final_df.columns:
        print(col)

    print(f"\nTotal columns: {len(final_df.columns)}")

    # STEP 5: Save consolidated CSV
    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    # STEP 4: Save one consolidated CSV
    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    output_file = (
        OUTPUT_DIR /
        "yearly_report_consolidated.csv"
    )

    final_df.to_csv(
        output_file,
        index=False
    )

    # STEP 5: Final summary
    print("\n" + "=" * 60)
    print("CONSOLIDATION SUMMARY")
    print("=" * 60)

    print(f"Total master users: {len(master_df)}")
    print(f"Total consolidated users: {len(final_df)}")
    print(f"Total columns: {len(final_df.columns)}")
    print(f"Output file: {output_file}")
    print(
        f"File size: {output_file.stat().st_size} bytes"
    )

    print("\nConsolidation completed successfully.")
    print("=" * 60)


# --------------------------------------------------
# MAIN EXECUTION
# --------------------------------------------------

if __name__ == "__main__":

    run_consolidation()