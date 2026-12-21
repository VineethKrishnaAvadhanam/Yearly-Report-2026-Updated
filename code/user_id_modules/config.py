import os

# ============================================================
# PROJECT PATHS
# ============================================================

# Move one level up from user_id_modules to project root
PROJECT_ROOT = os.path.dirname(
    os.path.dirname(os.path.abspath(__file__))
)

OUTPUT_PATH = os.path.join(
    PROJECT_ROOT, "output", "user_ids"
)

CONSOLIDATED_PATH = os.path.join(
    OUTPUT_PATH, "consolidated"
)

MAPPING_PATH = os.path.join(
    PROJECT_ROOT, "output", "user_activity_mapping"
)

# ============================================================
# DATABASE TABLE CONFIGURATION
# ============================================================

TABLES = {
    "steps": {
        "table_name": "steps",
        "date_column": "day"
    },
    "sleep": {
        "table_name": "sleep",
        "date_column": "day"
    },
    "multisport": {
        "table_name": "multi_sport",
        "date_column": "day"
    },
    "vitality": {
        "table_name": "vitality_score_metric_save",
        "date_column": "score_date"
    }
}


# ============================================================
# CREATE OUTPUT DIRECTORIES
# ============================================================

def create_output_directories():

    for folder_name in TABLES:
        os.makedirs(
            os.path.join(OUTPUT_PATH, folder_name),
            exist_ok=True
        )

    os.makedirs(CONSOLIDATED_PATH, exist_ok=True)
    os.makedirs(MAPPING_PATH, exist_ok=True)