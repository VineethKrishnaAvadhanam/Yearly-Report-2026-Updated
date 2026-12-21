
import argparse
from pathlib import Path

from utils.db_utils import get_db_connection
from utils.data_utils import run_data_extraction


# --------------------------------------------------
# PATH CONFIGURATION
# --------------------------------------------------

MAPPING_FILE = Path(
    "output/user_activity_mapping/user_activity_availability.csv"
)

OUTPUT_DIR = Path(
    "output/sql_fetching_outputs"
)


# --------------------------------------------------
# MAIN EXECUTION
# --------------------------------------------------

def main():

    parser = argparse.ArgumentParser(
        description="Yearly Report Data Extraction"
    )

    parser.add_argument("--start_id", type=int, required=True)
    parser.add_argument("--end_id", type=int, required=True)
    parser.add_argument("--chunk", type=int, default=5000)

    args = parser.parse_args()

    connection = get_db_connection()

    try:
        run_data_extraction(
            mapping_file=MAPPING_FILE,
            connection=connection,
            output_dir=OUTPUT_DIR,
            start_user_id=args.start_id,
            end_user_id=args.end_id,
            chunk_size=args.chunk
        )

    finally:
        connection.close()


if __name__ == "__main__":
    main()
