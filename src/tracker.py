# src/tracker.py
import csv
from datetime import datetime
from typing import List, Optional
from uuid import UUID

import pandas as pd

from src.models import Student, RecordEvent, Action
from src import database as db
from src.exceptions import (
    StudentNotFoundError,
    RecordNotFoundError,
    DataValidationError,
    ConfigError,
    ConcurrencyError
)
from src.config import get_item_config, get_config
from src.utils import format_datetime

class Tracker:
    def __init__(self):
        self.config = get_config()

    def import_students_from_csv(self, file_path: str):
        """
        Imports student roster from a CSV file.
        De-duplication is based on student_id; duplicates in CSV are ignored with a warning.
        """
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                reader = csv.DictReader(f)
                imported_count = 0
                for row in reader:
                    student_id = row.get('student_id')
                    name = row.get('name')
                    class_name = row.get('class') # Use 'class' from CSV, pydantic alias handles it

                    if not all([student_id, name, class_name]):
                        print(f"Warning: Skipping row due to missing data: {row}")
                        continue

                    if db.get_student(student_id):
                        print(f"Warning: Student with ID {student_id} already exists. Skipping import for this entry.")
                        continue

                    try:
                        student = Student(student_id=student_id, name=name, class_name=class_name)
                        db.insert_student(student)
                        imported_count += 1
                    except Exception as e:
                        print(f"Error importing student {student_id}: {e}")
            print(f"Successfully imported {imported_count} new students.")
        except FileNotFoundError:
            raise DataValidationError(f"CSV file not found: {file_path}")
        except Exception as e:
            raise DataValidationError(f"Error importing students from CSV: {e}")

    def list_students(self) -> List[Student]:
        """Lists all students in the roster."""
        return db.list_all_students()

    def _validate_record_data(self, student_id: str, item: str, note: Optional[str] = None):
        """Internal helper to validate student_id, item, and note against configuration."""
        if not db.get_student(student_id):
            raise StudentNotFoundError(f"Student with ID '{student_id}' not found.")

        item_config = get_item_config(item) # This will raise ConfigError if item is invalid

        if note and note not in item_config.note_options:
            raise DataValidationError(f"Note '{note}' is not valid for item '{item}'. Valid notes: {item_config.note_options}")

    def add_record(self, student_id: str, item: str, score: float, operator: str, note: Optional[str] = None) -> RecordEvent:
        """Adds a new record event for a student."""
        self._validate_record_data(student_id, item, note)

        event = RecordEvent(
            student_id=student_id,
            item=item,
            score=score,
            operator=operator,
            note=note,
            action=Action.ADD,
            version=1
        )
        db.insert_record_event(event)
        print(f"Record added: {event.record_id} for {student_id} - {item} ({score})")
        return event

    def update_record(self, record_id: UUID, score: float, operator: str, note: Optional[str] = None) -> RecordEvent:
        """Updates an existing record by creating a new version event."""
        original_chain = db.get_record_chain(record_id)
        if not original_chain:
            raise RecordNotFoundError(f"No record chain found for record_id '{record_id}'.")

        # Get the latest event in the chain (which is the effective current state)
        latest_event = original_chain[-1]

        # Validate item and note against config
        self._validate_record_data(latest_event.student_id, latest_event.item, note)

        # Check for concurrency issues: ensure we are updating the very latest version
        # This is a simplified check; a more robust solution might involve optimistic locking with a version check on commit.
        # For this demo, we assume the latest_event is the one to be updated.
        if latest_event.action == Action.REVOKE:
            raise InvalidActionError(f"Cannot update a record chain that has been revoked (record_id: {record_id}).")

        new_version = latest_event.version + 1
        new_event = RecordEvent(
            student_id=latest_event.student_id,
            item=latest_event.item,
            score=score, # New score
            operator=operator,
            note=note, # New note
            action=Action.UPDATE,
            parent_id=latest_event.record_id, # Link to the previous version
            version=new_version
        )
        db.insert_record_event(new_event)
        print(f"Record {record_id} updated to new version {new_event.record_id}: {new_event.score} ({new_event.note})")
        return new_event

    def revoke_record(self, record_id: UUID, operator: str) -> RecordEvent:
        """Revokes an existing record chain by creating a revoke event."""
        original_chain = db.get_record_chain(record_id)
        if not original_chain:
            raise RecordNotFoundError(f"No record chain found for record_id '{record_id}'.")

        latest_event = original_chain[-1]

        if latest_event.action == Action.REVOKE:
            raise InvalidActionError(f"Record chain for record_id '{record_id}' is already revoked.")

        new_version = latest_event.version + 1
        revoke_event = RecordEvent(
            student_id=latest_event.student_id,
            item=latest_event.item,
            score=latest_event.score, # Score remains same, but action is revoke
            operator=operator,
            note=f"Revoked original record {latest_event.record_id}",
            action=Action.REVOKE,
            parent_id=latest_event.record_id, # Link to the version being revoked
            version=new_version
        )
        db.insert_record_event(revoke_event)
        print(f"Record chain for {record_id} revoked by event {revoke_event.record_id}.")
        return revoke_event

    def get_record_history(self, record_id: UUID) -> List[RecordEvent]:
        """Retrieves the full event chain for a given record_id."""
        return db.get_record_chain(record_id)

    def get_student_history(self, student_id: str) -> List[RecordEvent]:
        """Retrieves all historical events for a specific student, ordered chronologically."""
        if not db.get_student(student_id):
            raise StudentNotFoundError(f"Student with ID '{student_id}' not found.")
        return db.get_student_event_timeline(student_id)

    def get_student_report(self, student_id: str) -> pd.DataFrame:
        """Generates a summary report for a single student."""
        if not db.get_student(student_id):
            raise StudentNotFoundError(f"Student with ID '{student_id}' not found.")

        current_records = db.get_student_records_summary(student_id)
        if not current_records:
            return pd.DataFrame(columns=['student_id', 'item', 'score', 'note', 'timestamp', 'operator', 'action'])

        df = pd.DataFrame([r.dict(by_alias=True) for r in current_records])
        df['timestamp'] = df['timestamp'].apply(lambda x: format_datetime(x) if isinstance(x, datetime) else x)
        return df[['student_id', 'item', 'score', 'note', 'timestamp', 'operator', 'action']]

    def get_summary_data(self) -> pd.DataFrame:
        """
        Calculates and returns a summary DataFrame of current valid scores for all students.
        Applies the scoring strategy defined in config.
        """
        all_current_records = db.get_all_current_records()
        if not all_current_records:
            return pd.DataFrame(columns=['student_id', 'total_score']) # Default columns

        df = pd.DataFrame([r.dict(by_alias=True) for r in all_current_records])

        # Merge with student info
        students_df = pd.DataFrame([s.dict(by_alias=True) for s in db.list_all_students()])
        df = pd.merge(df, students_df[['student_id', 'name', 'class_name']], on='student_id', how='left')

        # Apply scoring strategy
        if self.config.scoring_strategy == 'sum':
            summary_df = df.groupby(['student_id', 'name', 'class_name'])['score'].sum().reset_index()
            summary_df = summary_df.rename(columns={'score': 'total_score'})
        # elif self.config.scoring_strategy == 'weighted':
        #    # TODO: Implement weighted scoring based on item config (e.g., weights in items.yaml)
        #    pass
        else:
            raise ConfigError(f"Unsupported scoring strategy: {self.config.scoring_strategy}")

        return summary_df

    def export_summary_to_csv(self, output_path: str):
        """Exports the summary data to a CSV file."""
        summary_df = self.get_summary_data()
        output_dir = Path(output_path).parent
        output_dir.mkdir(parents=True, exist_ok=True)
        summary_df.to_csv(output_path, index=False)
        print(f"Summary exported to {output_path}")
