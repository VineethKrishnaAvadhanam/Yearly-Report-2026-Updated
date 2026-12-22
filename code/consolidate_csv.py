
import re
import ast
import json
from pathlib import Path

import pandas as pd


# --------------------------------------------------
# PATH CONFIGURATION
# --------------------------------------------------

BASE_DIR = Path(__file__).resolve().parent

INPUT_DIR = BASE_DIR / "output" / "sql_fetching_outputs"

OUTPUT_DIR = BASE_DIR / "output" / "consolidated_csv"

MASTER_DATASET = "user_details"

USER_ID_COLUMN = "user_id"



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
    "total_workout_time"
]

INTEGER_STRING_COLUMNS = [
    "workouts_completed",
    "total_recoveries",
    "best_sleep_score",
    "average_sleep_score",
    "activity_consistency_score",
    "sleep_quality_consistency_score",
    "sleep_schedule_consistency_score",
    "hourly_mobility_consistency_score",
    "cardio_fitness_check_score"
]


def convert_string_columns(df):

    for col in STRING_COLUMNS:
        if col in df.columns:
            df[col] = df[col].apply(
                lambda x: None if pd.isna(x) else str(x)
            )

    for col in INTEGER_STRING_COLUMNS:
        if col in df.columns:

            def format_integer(value):
                if pd.isna(value):
                    return None

                try:
                    number = float(value)

                    if number.is_integer():
                        return str(int(number))

                    return str(number)

                except (ValueError, TypeError):
                    return str(value)

            df[col] = df[col].apply(format_integer)

    return df
# --------------------------------------------------
# Indian FOrmat Number 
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
        crores = number / 10000000
        formatted = f"{crores:.1f}".rstrip("0").rstrip(".")
        return f"{sign}{formatted}Cr+"

    # Lakhs: 1 lakh to below 1 crore
    elif number >= 100000:
        lakhs = int(number // 100000)
        return f"{sign}{lakhs}L+"

    # Below 1 lakh: Indian comma formatting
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
# FORMAT 1 Lakh and 1 Cr 
# --------------------------------------------------

def format_total_steps(value):

    if pd.isna(value):
        return None

    try:
        steps = float(value)
    except (ValueError, TypeError):
        return value

    if steps < 100000:
        return str(int(steps)) if steps.is_integer() else str(steps)

    elif steps < 10000000:
        lakhs = int(steps // 100000)
        return f"{lakhs}L+"

    else:
        crores = steps / 10000000
        formatted = f"{crores:.1f}".rstrip("0").rstrip(".")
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
        metric_df["heart_rate_zones"].apply(parse_heart_rate_zones)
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

        if total_duration <= 0:
            percentages = [0, 0, 0, 0, 0]

        else:
            # Calculate percentages
            raw_percentages = [
                (duration / total_duration) * 100
                for duration in totals
            ]

            # Largest remainder method ensures total = 100%
            percentages = [
                int(value) for value in raw_percentages
            ]

            remaining = 100 - sum(percentages)

            remainder_order = sorted(
                range(5),
                key=lambda i: raw_percentages[i] - percentages[i],
                reverse=True
            )

            for i in remainder_order[:remaining]:
                percentages[i] += 1

        # Generate new JSON structure
        result = []

        for i, zone_name in enumerate(zone_names):

            result.append({
                "zone": zone_name,
                "duration": format_duration(totals[i]),
                "percentage": f"{percentages[i]}%"
            })

        return json.dumps(result, ensure_ascii=False)

    # IMPORTANT: Create the heart_rate_zones column
    zone_totals["heart_rate_zones"] = (
        zone_totals["zone_totals"].apply(create_summary)
    )

    # Return only required columns
    result = zone_totals[
        ["user_id", "heart_rate_zones"]
    ].copy()

    print(f"Heart-rate users processed: {len(result)}")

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
# Columns Rename
# --------------------------------------------------

def rename_final_columns(final_df):

    column_mapping = {
        "user_id": "user_id",
    }

    final_df = final_df.rename(
        columns=column_mapping
    )

    return final_df

## Top 5 activities 


def format_top_5_activities(value):

    if pd.isna(value):
        return value

    try:
        activities = json.loads(value)

        if not isinstance(activities, list):
            return value

        for activity in activities:

            # Convert activity name to Title Case
            if activity.get("activity_type"):
                activity["activity_type"] = (
                    str(activity["activity_type"]).title()
                )

            # Remove 0h from duration
            if activity.get("duration"):
                activity["duration"] = re.sub(
                    r"^0h\s+",
                    "",
                    str(activity["duration"]).strip()
                )

        return json.dumps(activities, ensure_ascii=False)

    except (ValueError, TypeError, AttributeError):
        return value




# --------------------------------------------------
# VO2 MAX CATEGORY
# --------------------------------------------------

def get_vo2_max_category(age, gender, latest_vo2_max):

    if pd.isna(age) or pd.isna(gender) or pd.isna(latest_vo2_max):
        return None

    age = int(age)
    gender = str(gender).strip().lower()

    if age < 20 or age > 89:
        return None

    # Age group
    age_group = (age // 10) * 10
    age_group = f"{age_group}-{age_group + 9}"

    # Thresholds: Superior, Excellent, Good, Fair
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

    # Normalize gender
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
# MERGE DATASETS FOR ONE USER ID RANGE
# --------------------------------------------------


def merge_user_range(
    metric_data,
    start_id,
    end_id
):

    master_df = metric_data[MASTER_DATASET]

    # Select master users within original range
    final_df = master_df[
        (master_df[USER_ID_COLUMN] >= start_id) &
        (master_df[USER_ID_COLUMN] <= end_id)
    ].copy()

    print(
        f"\nProcessing user range: {start_id} - {end_id}"
    )

    print(f"Master users: {len(final_df)}")

    # LEFT JOIN all other metrics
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

    # Rename final columns after all merges
    final_df = rename_final_columns(final_df)

    # --------------------------------------------------
    # GENERATE AGE GROUP AND VO2 MAX CATEGORY
    # --------------------------------------------------

    required_columns = ["age", "gender", "latest_vo2_max"]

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

        # Generate age group
        final_df["age_group"] = final_df["age"].apply(
            lambda age: (
                f"{(int(age) // 10) * 10}-{(int(age) // 10) * 10 + 9}"
                if pd.notna(age) and 20 <= age <= 89
                else None
            )
        )

        # Generate VO2 max category
        final_df["vo2_max_category"] = final_df.apply(
            lambda row: get_vo2_max_category(
                row["age"],
                row["gender"],
                row["latest_vo2_max"]
            ),
            axis=1
        )

        print("VO2 max category generated successfully.")

    else:
        print(
            f"WARNING: Missing columns for VO2 calculation: "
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
        "most_active_day_steps"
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

    if "total_distance" in final_df.columns:

        final_df["total_distance"] = (
            pd.to_numeric(
                final_df["total_distance"],
                errors="coerce"
            ) / 1000
        ).round(2)

        final_df["total_distance"] = (
            final_df["total_distance"].apply(
                lambda x: f"{x:g} KM" if pd.notna(x) else None
            )
        )

    # --------------------------------------------------
    # DROP UNNECESSARY COLUMNS
    # --------------------------------------------------

    cols_to_drop = [
        "max_month_steps",
        "average_sleep_consistency_pct",
        "average_sleep_consistency_score",
        "total_records",
        "total_records_vitality_index",
        "first_vo2_max",
        "vo2_max_unit", "age" ,"gender" ,"age_group"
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

    final_df = convert_string_columns(final_df)
    # --------------------------------------------------
    # VO2 CATEGORY VALIDATION
    # --------------------------------------------------

    # print("\nVO2 category validation:")

    # validation_columns = [
    #     "user_id",
    #     "age",
    #     "gender",
    #     "latest_vo2_max",
    #     "age_group",
    #     "vo2_max_category"
    # ]

    # available_columns = [
    #     col for col in validation_columns
    #     if col in final_df.columns
    # ]

    # print(final_df[available_columns].head(10))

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
        index=False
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

    # Step 1: Load all metric datasets
    metric_data = load_all_metrics()

    # Step 2: Identify original extraction ranges
    original_ranges = get_original_ranges()

    # Step 3: Process each original range
    total_users = 0

    for start_id, end_id in original_ranges:

        final_df = merge_user_range(
            metric_data,
            start_id,
            end_id
        )

        save_range_csv(
            final_df,
            start_id,
            end_id
        )

        total_users += len(final_df)

    # Step 4: Final summary
    print("\n" + "=" * 60)
    print("CONSOLIDATION SUMMARY")
    print("=" * 60)

    print(f"Original ranges processed: {len(original_ranges)}")
    print(f"Total master users processed: {total_users}")
    print(f"Output directory: {OUTPUT_DIR}")

    print("\nConsolidation completed successfully.")

    print("=" * 60)


# --------------------------------------------------
# MAIN EXECUTION
# --------------------------------------------------

if __name__ == "__main__":

    run_consolidation()
