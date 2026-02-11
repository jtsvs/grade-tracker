# tests/test_tracker.py
import pytest
from pathlib import Path
from datetime import datetime, timedelta
from uuid import UUID

from src.models import Student, RecordEvent, Action
from src.tracker import Tracker
from src import database as db
from src.exceptions import (
    StudentNotFoundError,
    RecordNotFoundError,
    DataValidationError,
    ConfigError,
    InvalidActionError
)
from src.config import CONFIG_FILE_PATH, get_config, ItemConfig

# --- Fixtures ---

@pytest.fixture(scope="function")
def setup_db(tmp_path):
    """Sets up a temporary database for testing."""
    original_db_path = db.DB_PATH
    temp_db_dir = tmp_path / "data"
    temp_db_dir.mkdir()
    db.DB_PATH = temp_db_dir / "test_grade_tracker.db"

    db.initialize_db()
    yield
    db.DB_PATH = original_db_path # Restore original path

@pytest.fixture(scope="function")
def tracker_instance(setup_db):
    """Returns a Tracker instance with a clean database."""
    return Tracker()

@pytest.fixture(scope="function")
def sample_roster_path(tmp_path):
    """Creates a sample CSV roster file."""
    csv_content = """student_id,name,class
S001,张三,计科201
S002,李四,计科201
S003,王五,自动化202
S004,赵六,计科201
"""
    roster_file = tmp_path / "roster.csv"
    roster_file.write_text(csv_content)
    return roster_file

@pytest.fixture(scope="function")
def populated_tracker(tracker_instance, sample_roster_path):
    """Returns a Tracker instance with an imported sample roster."""
    tracker_instance.import_students_from_csv(str(sample_roster_path))
    return tracker_instance

# --- Tests ---

def test_config_loading():
    """Test if configuration loads correctly."""
    config = get_config()
    assert config.course_name == "Control Engineering Python Lab"
    assert "考勤" in config.items
    assert isinstance(config.items["考勤"], ItemConfig)
    assert config.items["考勤"].default_score == 0.0

def test_init_db(setup_db):
    """Test if database tables are created."""
    conn = db.get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='students';")
    assert cursor.fetchone() is not None
    cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='records';")
    assert cursor.fetchone() is not None
    cursor.execute("SELECT name FROM sqlite_master WHERE type='view' AND name='current_records';")
    assert cursor.fetchone() is not None
    conn.close()

def test_import_students_from_csv(tracker_instance, sample_roster_path):
    """Test importing students from a CSV."""
    tracker_instance.import_students_from_csv(str(sample_roster_path))
    students = tracker_instance.list_students()
    assert len(students) == 4
    assert any(s.student_id == "S001" for s in students)
    assert db.get_student("S001").name == "张三"

def test_import_students_from_csv_duplicate_id(tracker_instance, sample_roster_path, capsys):
    """Test handling of duplicate student IDs during import."""
    tracker_instance.import_students_from_csv(str(sample_roster_path))
    # Import again, should show warning
    tracker_instance.import_students_from_csv(str(sample_roster_path))
    captured = capsys.readouterr()
    assert "Warning: Student with ID S001 already exists. Skipping import for this entry." in captured.out

def test_list_students(populated_tracker):
    """Test listing all students."""
    students = populated_tracker.list_students()
    assert len(students) == 4
    assert all(isinstance(s, Student) for s in students)

def test_add_record(populated_tracker):
    """Test adding a new record event."""
    event = populated_tracker.add_record(
        student_id="S001",
        item="考勤",
        score=1.0,
        operator="teacherA",
        note="正常"
    )
    assert event.action == Action.ADD
    assert event.version == 1
    assert db.get_record_event(event.record_id) is not None
    assert db.get_student_records_summary("S001")[0].score == 1.0

def test_add_record_invalid_student(populated_tracker):
    """Test adding a record for a non-existent student."""
    with pytest.raises(StudentNotFoundError):
        populated_tracker.add_record(
            student_id="S999", item="考勤", score=1.0, operator="teacherA", note="正常"
        )

def test_add_record_invalid_item(populated_tracker):
    """Test adding a record with an invalid item."""
    with pytest.raises(ConfigError):
        populated_tracker.add_record(
            student_id="S001", item="不存在的项", score=1.0, operator="teacherA", note="正常"
        )

def test_add_record_invalid_note(populated_tracker):
    """Test adding a record with an invalid note for the item."""
    with pytest.raises(DataValidationError):
        populated_tracker.add_record(
            student_id="S001", item="考勤", score=1.0, operator="teacherA", note="这是一个无效的备注"
        )

def test_update_record(populated_tracker):
    """Test updating an existing record."""
    original_event = populated_tracker.add_record(
        student_id="S002", item="作业", score=0.5, operator="teacherB", note="补交"
    )
    updated_event = populated_tracker.update_record(
        record_id=original_event.record_id, score=0.8, operator="teacherC", note="按时提交"
    )

    assert updated_event.action == Action.UPDATE
    assert updated_event.version == 2
    assert updated_event.parent_id == original_event.record_id
    assert updated_event.score == 0.8
    assert updated_event.note == "按时提交"

    # Check if the original event is still in the DB
    assert db.get_record_event(original_event.record_id) is not None

    # Check current summary reflects the update
    summary = db.get_student_records_summary("S002")
    assert len(summary) == 1
    assert summary[0].record_id == updated_event.record_id
    assert summary[0].score == 0.8

    # Check history
    history = populated_tracker.get_record_history(original_event.record_id)
    assert len(history) == 2
    assert history[0].version == 1
    assert history[1].version == 2
    assert history[1].score == 0.8

def test_update_record_non_existent(populated_tracker):
    """Test updating a non-existent record."""
    with pytest.raises(RecordNotFoundError):
        populated_tracker.update_record(
            record_id=UUID("12345678-1234-5678-1234-567812345678"), score=1.0, operator="test"
        )

def test_update_revoked_record(populated_tracker):
    """Test attempting to update a revoked record chain."""
    event = populated_tracker.add_record(
        student_id="S001", item="考勤", score=1.0, operator="teacherA", note="正常"
    )
    populated_tracker.revoke_record(event.record_id, "teacherA")
    with pytest.raises(InvalidActionError):
        populated_tracker.update_record(event.record_id, 0.5, "teacherA", "迟到")

def test_revoke_record(populated_tracker):
    """Test revoking a record."""
    event = populated_tracker.add_record(
        student_id="S003", item="课堂表现", score=0.7, operator="teacherD", note="参与讨论"
    )
    revoked_event = populated_tracker.revoke_record(event.record_id, "teacherD")

    assert revoked_event.action == Action.REVOKE
    assert revoked_event.version == 2
    assert revoked_event.parent_id == event.record_id

    # Check current summary; should not include the revoked record
    summary = db.get_student_records_summary("S003")
    assert len(summary) == 0

    # Check history
    history = populated_tracker.get_record_history(event.record_id)
    assert len(history) == 2
    assert history[0].action == Action.ADD
    assert history[1].action == Action.REVOKE

def test_revoke_already_revoked_record(populated_tracker):
    """Test attempting to revoke an already revoked record."""
    event = populated_tracker.add_record(
        student_id="S004", item="作业", score=1.0, operator="teacherE", note="按时提交"
    )
    populated_tracker.revoke_record(event.record_id, "teacherE")
    with pytest.raises(InvalidActionError):
        populated_tracker.revoke_record(event.record_id, "teacherE")

def test_get_record_history(populated_tracker):
    """Test retrieving a record's full event history."""
    event1 = populated_tracker.add_record("S001", "考勤", 1.0, "teacherA", "正常")
    event2 = populated_tracker.update_record(event1.record_id, 0.5, "teacherA", "迟到")
    event3 = populated_tracker.update_record(event1.record_id, 0.0, "teacherA", "缺勤")

    history = populated_tracker.get_record_history(event1.record_id)
    assert len(history) == 3
    assert history[0].record_id == event1.record_id
    assert history[1].record_id == event2.record_id
    assert history[2].record_id == event3.record_id
    assert history[2].score == 0.0

def test_get_student_history(populated_tracker):
    """Test retrieving a student's full chronological event history."""
    populated_tracker.add_record("S001", "考勤", 1.0, "teacherA", "正常")
    populated_tracker.add_record("S001", "作业", 0.9, "teacherA", "按时提交")
    history = populated_tracker.get_student_history("S001")
    assert len(history) == 2
    assert history[0].item == "考勤" # Ordered chronologically
    assert history[1].item == "作业"

def test_get_student_report(populated_tracker):
    """Test generating a student report."""
    populated_tracker.add_record("S001", "考勤", 1.0, "teacherA", "正常")
    populated_tracker.add_record("S001", "作业", 0.9, "teacherA", "按时提交")
    df = populated_tracker.get_student_report("S001")
    assert not df.empty
    assert len(df) == 2
    assert df['student_id'].iloc[0] == "S001"
    assert df['score'].sum() == 1.9

def test_get_student_report_empty(populated_tracker):
    """Test student report for a student with no active records."""
    df = populated_tracker.get_student_report("S001")
    assert df.empty

def test_get_summary_data(populated_tracker):
    """Test generating overall summary data."""
    populated_tracker.add_record("S001", "考勤", 1.0, "teacherA", "正常")
    populated_tracker.add_record("S001", "作业", 0.9, "teacherA", "按时提交")
    populated_tracker.add_record("S002", "考勤", 0.5, "teacherB", "迟到")

    summary_df = populated_tracker.get_summary_data()
    assert not summary_df.empty
    assert len(summary_df) == 2 # S001 and S002
    assert summary_df[summary_df['student_id'] == "S001"]['total_score'].iloc[0] == 1.9
    assert summary_df[summary_df['student_id'] == "S002"]['total_score'].iloc[0] == 0.5

def test_export_summary_to_csv(populated_tracker, tmp_path):
    """Test exporting summary data to a CSV file."""
    populated_tracker.add_record("S001", "考勤", 1.0, "teacherA", "正常")
    populated_tracker.add_record("S002", "作业", 0.9, "teacherB", "按时提交")

    output_file = tmp_path / "exports" / "summary.csv"
    output_file.parent.mkdir(exist_ok=True) # Ensure exports directory exists
    populated_tracker.export_summary_to_csv(str(output_file))

    assert output_file.exists()
    exported_df = pd.read_csv(output_file)
    assert not exported_df.empty
    assert len(exported_df) == 2
    assert "total_score" in exported_df.columns
