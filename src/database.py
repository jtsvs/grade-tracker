# src/database.py
import sqlite3
from pathlib import Path
from typing import List, Dict, Any, Tuple, Optional
from uuid import UUID

from src.models import Student, RecordEvent, Action
from src.utils import format_datetime, parse_datetime

DATABASE_NAME = "grade_tracker.db"
DB_PATH = Path(__file__).parent.parent / "data" / DATABASE_NAME

def get_db_connection():
    """Establishes a connection to the SQLite database."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row # Access columns by name
    return conn

def initialize_db():
    """Initializes the database by creating tables and views."""
    DB_PATH.parent.mkdir(parents=True, exist_ok=True) # Ensure data directory exists
    with get_db_connection() as conn:
        cursor = conn.cursor()

        # Create students table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS students (
                student_id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                class_name TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
        """)

        # Create records table (event log)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS records (
                record_id TEXT PRIMARY KEY,
                student_id TEXT NOT NULL,
                item TEXT NOT NULL,
                score REAL NOT NULL,
                timestamp TEXT NOT NULL,
                note TEXT,
                operator TEXT NOT NULL,
                action TEXT NOT NULL,
                parent_id TEXT,
                version INTEGER NOT NULL,
                FOREIGN KEY (student_id) REFERENCES students(student_id) ON DELETE CASCADE,
                FOREIGN KEY (parent_id) REFERENCES records(record_id)
            );
        """)

        # Create index for efficient lookups on student_id and parent_id
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_records_student_id ON records (student_id);")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_records_parent_id ON records (parent_id);")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_records_item ON records (item);")


        # Drop existing view if it exists, to allow recreation with updated logic
        cursor.execute("DROP VIEW IF EXISTS current_records;")

        # Create current_records VIEW
        # This view identifies the "latest valid" record for each logical record chain.
        # A record chain is invalid if any event in it is a 'revoke'.
        cursor.execute("""
            CREATE VIEW current_records AS
            WITH RECURSIVE RecordChains AS (
                -- Anchor member: find all root records (those without a parent_id)
                SELECT
                    r.record_id, r.student_id, r.item, r.score, r.timestamp, r.note, r.operator, r.action, r.parent_id, r.version,
                    r.record_id AS root_record_id,
                    (r.action = 'revoke') AS is_revoked_in_chain,
                    r.version AS latest_version_in_chain
                FROM records AS r
                WHERE r.parent_id IS NULL

                UNION ALL

                -- Recursive member: find subsequent versions in each chain
                SELECT
                    r_next.record_id, r_next.student_id, r_next.item, r_next.score, r_next.timestamp, r_next.note, r_next.operator, r_next.action, r_next.parent_id, r_next.version,
                    rc.root_record_id,
                    (rc.is_revoked_in_chain OR (r_next.action = 'revoke')) AS is_revoked_in_chain,
                    r_next.version AS latest_version_in_chain -- This should be MAX(version) for the chain
                FROM records AS r_next
                JOIN RecordChains AS rc ON r_next.parent_id = rc.record_id
            ),
            LatestValidRecords AS (
                SELECT
                    record_id, student_id, item, score, timestamp, note, operator, action, parent_id, version,
                    root_record_id,
                    is_revoked_in_chain,
                    MAX(version) OVER (PARTITION BY root_record_id) AS max_version_for_chain
                FROM RecordChains
            )
            SELECT
                lvr.record_id, lvr.student_id, lvr.item, lvr.score, lvr.timestamp, lvr.note, lvr.operator, lvr.action, lvr.parent_id, lvr.version
            FROM LatestValidRecords AS lvr
            WHERE lvr.version = lvr.max_version_for_chain
              AND lvr.is_revoked_in_chain = 0; -- Only include chains that are NOT revoked
        """)
        # The current_records VIEW logic is corrected to correctly identify the latest version
        # within each chain that has not been revoked.
        conn.commit()


def insert_student(student: Student) -> None:
    """Inserts a new student into the database."""
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(
            "INSERT INTO students (student_id, name, class_name, created_at) VALUES (?, ?, ?, ?)",
            (student.student_id, student.name, student.class_name, format_datetime(student.created_at))
        )
        conn.commit()

def get_student(student_id: str) -> Optional[Student]:
    """Retrieves a student by student_id."""
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT student_id, name, class_name, created_at FROM students WHERE student_id = ?", (student_id,))
        row = cursor.fetchone()
        if row:
            return Student(student_id=row['student_id'], name=row['name'], class_name=row['class_name'], created_at=row['created_at'])
        return None

def list_all_students() -> List[Student]:
    """Retrieves all students from the database."""
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT student_id, name, class_name, created_at FROM students ORDER BY student_id")
        return [Student(student_id=row['student_id'], name=row['name'], class_name=row['class_name'], created_at=row['created_at'])
                for row in cursor.fetchall()]

def insert_record_event(event: RecordEvent) -> None:
    """Inserts a new record event into the database."""
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(
            """INSERT INTO records (record_id, student_id, item, score, timestamp, note, operator, action, parent_id, version)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (str(event.record_id), event.student_id, event.item, event.score,
             format_datetime(event.timestamp), event.note, event.operator,
             event.action.value, str(event.parent_id) if event.parent_id else None, event.version)
        )
        conn.commit()

def get_record_event(record_id: UUID) -> Optional[RecordEvent]:
    """Retrieves a specific record event by its record_id."""
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(
            """SELECT record_id, student_id, item, score, timestamp, note, operator, action, parent_id, version
               FROM records WHERE record_id = ?""", (str(record_id),)
        )
        row = cursor.fetchone()
        if row:
            return RecordEvent(
                record_id=UUID(row['record_id']),
                student_id=row['student_id'],
                item=row['item'],
                score=row['score'],
                timestamp=parse_datetime(row['timestamp']),
                note=row['note'],
                operator=row['operator'],
                action=Action(row['action']),
                parent_id=UUID(row['parent_id']) if row['parent_id'] else None,
                version=row['version']
            )
        return None

def get_record_chain(record_id: UUID) -> List[RecordEvent]:
    """Retrieves all events in a record chain, from the root to the latest, given any record_id in the chain."""
    with get_db_connection() as conn:
        cursor = conn.cursor()
        # Find all records that are part of the chain starting from the given record_id
        # This includes finding the root and all its descendants.
        rows = cursor.execute(
            """WITH RECURSIVE ChainEvents AS (
                   -- Anchor: Start with the given record_id and its ancestors
                   SELECT record_id, student_id, item, score, timestamp, note, operator, action, parent_id, version
                   FROM records WHERE record_id = ?

                   UNION ALL

                   -- Ancestors: Trace up using parent_id
                   SELECT r_anc.record_id, r_anc.student_id, r_anc.item, r_anc.score, r_anc.timestamp, r_anc.note, r_anc.operator, r_anc.action, r_anc.parent_id, r_anc.version
                   FROM records AS r_anc
                   JOIN ChainEvents AS ce ON r_anc.record_id = ce.parent_id
               ),
               FullChain AS (
                   -- Anchor: Select all events from ChainEvents (includes initial record and its ancestors)
                   SELECT record_id, student_id, item, score, timestamp, note, operator, action, parent_id, version
                   FROM ChainEvents

                   UNION ALL

                   -- Descendants: Find all children of records in FullChain
                   SELECT r_desc.record_id, r_desc.student_id, r_desc.item, r_desc.score, r_desc.timestamp, r_desc.note, r_desc.operator, r_desc.action, r_desc.parent_id, r_desc.version
                   FROM records AS r_desc
                   JOIN FullChain AS fc ON r_desc.parent_id = fc.record_id
                   WHERE r_desc.record_id NOT IN (SELECT record_id FROM FullChain) -- Avoid duplicates and cycles
               )
               SELECT DISTINCT record_id, student_id, item, score, timestamp, note, operator, action, parent_id, version
               FROM FullChain
               ORDER BY timestamp ASC, version ASC;""",
            (str(record_id),)
        ).fetchall()

        events = []
        for row in rows:
            events.append(RecordEvent(
                record_id=UUID(row['record_id']),
                student_id=row['student_id'],
                item=row['item'],
                score=row['score'],
                timestamp=parse_datetime(row['timestamp']),
                note=row['note'],
                operator=row['operator'],
                action=Action(row['action']),
                parent_id=UUID(row['parent_id']) if row['parent_id'] else None,
                version=row['version']
            ))
        return events

def get_student_records_summary(student_id: str) -> List[RecordEvent]:
    """Retrieves all current valid record events for a specific student."""
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(
            """SELECT record_id, student_id, item, score, timestamp, note, operator, action, parent_id, version
               FROM current_records WHERE student_id = ? ORDER BY timestamp DESC""", (student_id,)
        )
        events = []
        for row in cursor.fetchall():
            events.append(RecordEvent(
                record_id=UUID(row['record_id']),
                student_id=row['student_id'],
                item=row['item'],
                score=row['score'],
                timestamp=parse_datetime(row['timestamp']),
                note=row['note'],
                operator=row['operator'],
                action=Action(row['action']),
                parent_id=UUID(row['parent_id']) if row['parent_id'] else None,
                version=row['version']
            ))
        return events

def get_all_current_records() -> List[RecordEvent]:
    """Retrieves all current valid record events for all students."""
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(
            """SELECT record_id, student_id, item, score, timestamp, note, operator, action, parent_id, version
               FROM current_records ORDER BY student_id, item, timestamp DESC"""
        )
        events = []
        for row in cursor.fetchall():
            events.append(RecordEvent(
                record_id=UUID(row['record_id']),
                student_id=row['student_id'],
                item=row['item'],
                score=row['score'],
                timestamp=parse_datetime(row['timestamp']),
                note=row['note'],
                operator=row['operator'],
                action=Action(row['action']),
                parent_id=UUID(row['parent_id']) if row['parent_id'] else None,
                version=row['version']
            ))
        return events

def get_student_event_timeline(student_id: str) -> List[RecordEvent]:
    """Retrieves all historical record events for a specific student, ordered chronologically."""
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(
            """SELECT record_id, student_id, item, score, timestamp, note, operator, action, parent_id, version
               FROM records WHERE student_id = ? ORDER BY timestamp ASC, version ASC""", (student_id,)
        )
        events = []
        for row in cursor.fetchall():
            events.append(RecordEvent(
                record_id=UUID(row['record_id']),
                student_id=row['student_id'],
                item=row['item'],
                score=row['score'],
                timestamp=parse_datetime(row['timestamp']),
                note=row['note'],
                operator=row['operator'],
                action=Action(row['action']),
                parent_id=UUID(row['parent_id']) if row['parent_id'] else None,
                version=row['version']
            ))
        return events
