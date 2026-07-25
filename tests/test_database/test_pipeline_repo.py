import pytest
import sqlite3
from apoapsis.database.repositories.pipeline import PipelineRunRepository

def test_pipeline_repo_flow(db_connection: sqlite3.Connection):
    repo = PipelineRunRepository(db_connection)

    # Start
    run_id = repo.start_run()
    assert run_id > 0

    runs = repo.get_recent_runs()
    assert len(runs) == 1
    assert runs[0]["status"] == "running"

    # Log error
    repo.log_source_error(run_id, "Test Source", "Timeout", "Took too long")

    # Check errors
    errors = db_connection.execute("SELECT * FROM pipeline_errors").fetchall()
    assert len(errors) == 1
    assert errors[0]["source_name"] == "Test Source"

    # Complete
    repo.complete_run(run_id, fetched=100, new=20, classified=15, duration_ms=1200)
    runs = repo.get_recent_runs()
    assert runs[0]["status"] == "completed"
    assert runs[0]["articles_fetched"] == 100

def test_pipeline_repo_fail(db_connection: sqlite3.Connection):
    repo = PipelineRunRepository(db_connection)

    run_id = repo.start_run()
    repo.fail_run(run_id)

    runs = repo.get_recent_runs()
    assert runs[0]["status"] == "failed"
