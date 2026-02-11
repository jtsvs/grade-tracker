#!/bin/bash
set -e

PROJECT_DIR=$(dirname "$(dirname "$(readlink -f "$0")")")
cd "$PROJECT_DIR"

REPORT_FILE="SELFTEST_REPORT.md"
DB_PATH="data/grade_tracker.db" # Assuming database path

echo "--- Self-Test Script Started ---"

# Start fresh report
echo "# SELFTEST_REPORT.md" > "$REPORT_FILE"
echo "" >> "$REPORT_FILE"
echo "This report details the execution of the \`selftest.sh\` script for the Course Continuous Assessment Tracker project." >> "$REPORT_FILE"
echo "" >> "$REPORT_FILE"
echo "## Timestamp" >> "$REPORT_FILE"
echo "" >> "$REPORT_FILE"
echo "Generated on: $(date)" >> "$REPORT_FILE"
echo "" >> "$REPORT_FILE"

# 1. Run bootstrap script
echo "## Environment Setup & Dependency Installation" >> "$REPORT_FILE"
echo "" >> "$REPORT_FILE"
echo "### Bootstrap Script Output" >> "$REPORT_FILE"
echo "\`\`\`" >> "$REPORT_FILE"
./scripts/bootstrap.sh 2>&1 | tee -a "$REPORT_FILE"
echo "\`\`\`" >> "$REPORT_FILE"
echo "" >> "$REPORT_FILE"

# Activate virtual environment
source .venv/bin/activate
echo "Virtual environment activated for self-test."

echo "## Functional Tests & CLI Operations" >> "$REPORT_FILE"
echo "" >> "$REPORT_FILE"

# Clean up previous database for a fresh run
echo "--- Cleaning up old database ---"
rm -f "$DB_PATH"
echo "--- Old database removed ---"

# Re-initialize DB and import roster
echo "### Database Initialization" >> "$REPORT_FILE"
echo "\`\`\`" >> "$REPORT_FILE"
python -m grade_tracker init_db 2>&1 | tee -a "$REPORT_FILE"
echo "\`\`\`" >> "$REPORT_FILE"
echo "" >> "$REPORT_FILE"

echo "### Roster Import" >> "$REPORT_FILE"
echo "\`\`\`" >> "$REPORT_FILE"
python -m grade_tracker import-roster data/roster.sample.csv 2>&1 | tee -a "$REPORT_FILE"
echo "\`\`\`" >> "$REPORT_FILE"
echo "" >> "$REPORT_FILE"


echo "### Sample Record Operations" >> "$REPORT_FILE"
echo "" >> "$REPORT_FILE"

echo "#### Adding Records" >> "$REPORT_FILE"
echo "\`\`\`" >> "$REPORT_FILE"
# Add records for S001 (张三)
python -m grade_tracker add-record --student-id S001 --item 考勤 --score 1.0 --operator teacherA --note 正常 2>&1 | tee -a "$REPORT_FILE"
python -m grade_tracker add-record --student-id S001 --item 作业 --score 0.8 --operator teacherA --note 按时提交 2>&1 | tee -a "$REPORT_FILE"
python -m grade_tracker add-record --student-id S001 --item 课堂表现 --score 0.9 --operator teacherB --note 主动回答 2>&1 | tee -a "$REPORT_FILE"
# Add records for S002 (李四)
python -m grade_tracker add-record --student-id S002 --item 考勤 --score 0.5 --operator teacherC --note 迟到 2>&1 | tee -a "$REPORT_FILE"
python -m grade_tracker add-record --student-id S002 --item 作业 --score 0.5 --operator teacherC --note 补交 2>&1 | tee -a "$REPORT_FILE"
# Add records for S003 (王五)
python -m grade_tracker add-record --student-id S003 --item 考勤 --score 0.0 --operator teacherA --note 缺勤 2>&1 | tee -a "$REPORT_FILE"
python -m grade_tracker add-record --student-id S003 --item 课堂表现 --score 0.2 --operator teacherB --note 消极 2>&1 | tee -a "$REPORT_FILE"
echo "\`\`\`" >> "$REPORT_FILE"
echo "" >> "$REPORT_FILE"

echo "#### Updating Records" >> "$REPORT_FILE"
echo "\`\`\`" >> "$REPORT_FILE"
# Get the record_id for S001's first attendance record to update it
S001_ATTENDANCE_RECORD_ID=$(python -m grade_tracker student-history --student-id S001 | grep "考勤" | head -n 1 | awk '{print $1}')
echo "Attempting to update record ID: $S001_ATTENDANCE_RECORD_ID" 2>&1 | tee -a "$REPORT_FILE"
python -m grade_tracker update-record --record-id "$S001_ATTENDANCE_RECORD_ID" --score 0.7 --operator teacherA --note 迟到 2>&1 | tee -a "$REPORT_FILE"
echo "\`\`\`" >> "$REPORT_FILE"
echo "" >> "$REPORT_FILE"

echo "#### Revoking Records" >> "$REPORT_FILE"
echo "\`\`\`" >> "$REPORT_FILE"
# Get the record_id for S002's attendance record to revoke it
S002_ATTENDANCE_RECORD_ID=$(python -m grade_tracker student-history --student-id S002 | grep "考勤" | head -n 1 | awk '{print $1}')
echo "Attempting to revoke record ID: $S002_ATTENDANCE_RECORD_ID" 2>&1 | tee -a "$REPORT_FILE"
python -m grade_tracker revoke-record --record-id "$S002_ATTENDANCE_RECORD_ID" --operator teacherC 2>&1 | tee -a "$REPORT_FILE"
echo "\`\`\`" >> "$REPORT_FILE"
echo "" >> "$REPORT_FILE"


echo "### Audit and History Queries" >> "$REPORT_FILE"
echo "" >> "$REPORT_FILE"

echo "#### Record History (for S001's updated attendance)" >> "$REPORT_FILE"
echo "\`\`\`" >> "$REPORT_FILE"
python -m grade_tracker record-history --record-id "$S001_ATTENDANCE_RECORD_ID" 2>&1 | tee -a "$REPORT_FILE"
echo "\`\`\`" >> "$REPORT_FILE"
echo "" >> "$REPORT_FILE"

echo "#### Student History (for S001)" >> "$REPORT_FILE"
echo "\`\`\`" >> "$REPORT_FILE"
python -m grade_tracker student-history --student-id S001 2>&1 | tee -a "$REPORT_FILE"
echo "\`\`\`" >> "$REPORT_FILE"
echo "" >> "$REPORT_FILE"


echo "### Summary & Statistics" >> "$REPORT_FILE"
echo "" >> "$REPORT_FILE"

echo "#### List Students" >> "$REPORT_FILE"
echo "\`\`\`" >> "$REPORT_FILE"
python -m grade_tracker list-students 2>&1 | tee -a "$REPORT_FILE"
echo "\`\`\`" >> "$REPORT_FILE"
echo "" >> "$REPORT_FILE"

echo "#### Student Report (for S001)" >> "$REPORT_FILE"
echo "\`\`\`" >> "$REPORT_FILE"
python -m grade_tracker student-report --student-id S001 2>&1 | tee -a "$REPORT_FILE"
echo "\`\`\`" >> "$REPORT_FILE"
echo "" >> "$REPORT_FILE"

echo "#### Export Summary" >> "$REPORT_FILE"
echo "\`\`\`" >> "$REPORT_FILE"
python -m grade_tracker export-summary exports/summary.csv 2>&1 | tee -a "$REPORT_FILE"
echo "\`\`\`" >> "$REPORT_FILE"
echo "" >> "$REPORT_FILE"


echo "## Automated Tests (pytest)" >> "$REPORT_FILE"
echo "" >> "$REPORT_FILE"
echo "### Pytest Output" >> "$REPORT_FILE"
echo "\`\`\`" >> "$REPORT_FILE"
if pytest -q tests/ 2>&1 | tee -a "$REPORT_FILE"; then
    TEST_RESULT="PASS"
else
    TEST_RESULT="FAIL"
fi
echo "\`\`\`" >> "$REPORT_FILE"
echo "" >> "$REPORT_FILE"

echo "## Conclusion" >> "$REPORT_FILE"
echo "" >> "$REPORT_FILE"
echo "\`\`\`" >> "$REPORT_FILE"
echo "Self-test result: $TEST_RESULT" 2>&1 | tee -a "$REPORT_FILE"
echo "\`\`\`" >> "$REPORT_FILE"

echo "--- Self-Test Script Finished ---"
echo "Report generated in $REPORT_FILE"
