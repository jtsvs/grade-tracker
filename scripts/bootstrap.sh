#!/bin/bash
set -e

PROJECT_DIR=$(dirname "$(dirname "$(readlink -f "$0")")")
cd "$PROJECT_DIR"

echo "--- Bootstrap Script Started ---"

# 1. Create Python virtual environment
if [ ! -d ".venv" ]; then
    echo "Creating Python virtual environment..."
    python3 -m venv .venv
    echo "Virtual environment created."
else
    echo "Virtual environment already exists."
fi

# 2. Activate virtual environment
source .venv/bin/activate
echo "Virtual environment activated."

# 3. Install Python dependencies
echo "Installing Python dependencies..."
pip install --upgrade pip setuptools wheel
pip install -r requirements.txt
echo "Python dependencies installed."

# 4. Initialize the database
echo "Initializing database..."
python -m grade_tracker init_db
echo "Database initialized."

# 5. Import sample roster
echo "Importing sample roster..."
python -m grade_tracker import-roster data/roster.sample.csv
echo "Sample roster imported."

echo "--- Bootstrap Script Finished ---"
echo "You can now activate the environment with 'source .venv/bin/activate' and run commands."
