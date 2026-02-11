# src/cli.py
import typer
from typing_extensions import Annotated
from typing import Optional
from pathlib import Path
from uuid import UUID

from src import database as db
from src.tracker import Tracker
from src.exceptions import TrackerError, StudentNotFoundError, RecordNotFoundError, DataValidationError, ConfigError, InvalidActionError

app = typer.Typer(help="Course Continuous Assessment Tracker CLI")
tracker = Tracker()

@app.command()
def init_db():
    """Initializes the SQLite database (creates tables and views)."""
    try:
        db.initialize_db()
        print("Database initialized successfully.")
    except Exception as e:
        typer.echo(f"Error initializing database: {e}", err=True)
        raise typer.Exit(code=1)

@app.command()
def import_roster(
    file_path: Annotated[Path, typer.Argument(help="Path to the CSV file containing student roster.")]
):
    """Imports student roster from a CSV file."""
    try:
        tracker.import_students_from_csv(str(file_path))
        print("Student roster imported.")
    except FileNotFoundError:
        typer.echo(f"Error: CSV file not found at {file_path}", err=True)
        raise typer.Exit(code=1)
    except DataValidationError as e:
        typer.echo(f"Data validation error during import: {e}", err=True)
        raise typer.Exit(code=1)
    except Exception as e:
        typer.echo(f"An unexpected error occurred during import: {e}", err=True)
        raise typer.Exit(code=1)

@app.command()
def list_students():
    """Lists all registered students."""
    try:
        students = tracker.list_students()
        if not students:
            print("No students registered.")
            return

        print(f"{'ID':<10} {'Name':<15} {'Class':<15} {'Created At':<25}")
        print("-" * 65)
        for student in students:
            print(f"{student.student_id:<10} {student.name:<15} {student.class_name:<15} {student.created_at.isoformat():<25}")
    except Exception as e:
        typer.echo(f"Error listing students: {e}", err=True)
        raise typer.Exit(code=1)

@app.command()
def add_record(
    student_id: Annotated[str, typer.Option(help="ID of the student.")],
    item: Annotated[str, typer.Option(help="Grading item (e.g., '考勤', '作业').")],
    score: Annotated[float, typer.Option(help="Score for the item.")],
    operator: Annotated[str, typer.Option(help="Name of the operator/teacher.")],
    note: Annotated[Optional[str], typer.Option(help="Optional note for the record.")] = None,
):
    """Adds a new grade record event for a student."""
    try:
        tracker.add_record(student_id=student_id, item=item, score=score, operator=operator, note=note)
        print("Record added successfully.")
    except (StudentNotFoundError, DataValidationError, ConfigError) as e:
        typer.echo(f"Validation error: {e}", err=True)
        raise typer.Exit(code=1)
    except Exception as e:
        typer.echo(f"Error adding record: {e}", err=True)
        raise typer.Exit(code=1)

@app.command()
def update_record(
    record_id: Annotated[UUID, typer.Option(help="UUID of the record to update.")],
    score: Annotated[float, typer.Option(help="New score for the item.")],
    operator: Annotated[str, typer.Option(help="Name of the operator/teacher.")],
    note: Annotated[Optional[str], typer.Option(help="New note for the record.")] = None,
):
    """Updates an existing grade record by creating a new version event."""
    try:
        tracker.update_record(record_id=record_id, score=score, operator=operator, note=note)
        print("Record updated successfully.")
    except (RecordNotFoundError, InvalidActionError, DataValidationError, ConfigError) as e:
        typer.echo(f"Operation error: {e}", err=True)
        raise typer.Exit(code=1)
    except Exception as e:
        typer.echo(f"Error updating record: {e}", err=True)
        raise typer.Exit(code=1)

@app.command()
def revoke_record(
    record_id: Annotated[UUID, typer.Option(help="UUID of the record chain to revoke.")],
    operator: Annotated[str, typer.Option(help="Name of the operator/teacher.")]
):
    """Revokes a record chain, marking it as invalid."""
    try:
        tracker.revoke_record(record_id=record_id, operator=operator)
        print("Record chain revoked successfully.")
    except (RecordNotFoundError, InvalidActionError) as e:
        typer.echo(f"Operation error: {e}", err=True)
        raise typer.Exit(code=1)
    except Exception as e:
        typer.echo(f"Error revoking record: {e}", err=True)
        raise typer.Exit(code=1)

@app.command()
def record_history(
    record_id: Annotated[UUID, typer.Argument(help="UUID of any record event in the chain.")]
):
    """Shows the full event history for a specific record chain."""
    try:
        history = tracker.get_record_history(record_id)
        if not history:
            typer.echo(f"No history found for record ID: {record_id}", err=True)
            raise typer.Exit(code=1)

        print(f"--- History for Record Chain (Root ID: {history[0].record_id}) ---")
        for event in history:
            parent_info = f" (Parent: {event.parent_id})" if event.parent_id else ""
            print(f"[{event.timestamp.isoformat()}] v{event.version} {event.action.value.upper()}: "
                  f"Item='{event.item}', Score={event.score}, Note='{event.note or ''}', "
                  f"Operator='{event.operator}'{parent_info} (Event ID: {event.record_id})")
    except RecordNotFoundError as e:
        typer.echo(f"Error: {e}", err=True)
        raise typer.Exit(code=1)
    except Exception as e:
        typer.echo(f"Error retrieving record history: {e}", err=True)
        raise typer.Exit(code=1)

@app.command()
def student_history(
    student_id: Annotated[str, typer.Argument(help="ID of the student.")]
):
    """Shows the full chronological event history for a specific student."""
    try:
        history = tracker.get_student_history(student_id)
        if not history:
            typer.echo(f"No event history found for student ID: {student_id}", err=True)
            raise typer.Exit(code=1)

        print(f"--- Full Event History for Student {student_id} ---")
        for event in history:
            parent_info = f" (Parent: {event.parent_id})" if event.parent_id else ""
            print(f"[{event.timestamp.isoformat()}] v{event.version} {event.action.value.upper()}: "
                  f"Item='{event.item}', Score={event.score}, Note='{event.note or ''}', "
                  f"Operator='{event.operator}'{parent_info} (Event ID: {event.record_id})")
    except StudentNotFoundError as e:
        typer.echo(f"Error: {e}", err=True)
        raise typer.Exit(code=1)
    except Exception as e:
        typer.echo(f"Error retrieving student history: {e}", err=True)
        raise typer.Exit(code=1)

@app.command()
def student_report(
    student_id: Annotated[str, typer.Argument(help="ID of the student to generate report for.")],
):
    """Generates a current summary report for a specific student."""
    try:
        student = db.get_student(student_id)
        if not student:
            raise StudentNotFoundError(f"Student with ID '{student_id}' not found.")

        df = tracker.get_student_report(student_id)
        print(f"--- Student Report for {student.name} ({student.student_id}, {student.class_name}) ---")
        if df.empty:
            print("No active records found for this student.")
        else:
            print(df.to_markdown(index=False))
            total_score = df['score'].sum()
            print(f"\nTotal Score: {total_score:.2f}")

    except StudentNotFoundError as e:
        typer.echo(f"Error: {e}", err=True)
        raise typer.Exit(code=1)
    except Exception as e:
        typer.echo(f"Error generating student report: {e}", err=True)
        raise typer.Exit(code=1)

@app.command()
def export_summary(
    output_path: Annotated[Path, typer.Argument(help="Path to the output CSV file.")]
):
    """Exports the overall summary of all students' scores to a CSV file."""
    try:
        tracker.export_summary_to_csv(str(output_path))
        print(f"Summary data exported to {output_path}")
    except ConfigError as e:
        typer.echo(f"Configuration error: {e}", err=True)
        raise typer.Exit(code=1)
    except Exception as e:
        typer.echo(f"Error exporting summary: {e}", err=True)
        raise typer.Exit(code=1)

def main():
    app()

if __name__ == "__main__":
    main()
