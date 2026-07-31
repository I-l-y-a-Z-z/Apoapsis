import datetime
import logging
from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks
from fastapi.responses import JSONResponse

from apoapsis.database.connection import Database
from apoapsis.database.repositories.daily_report import DailyReportRepository
from apoapsis.services.report_service import ReportService
from apoapsis.web.dependencies import get_db

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/report", tags=["report"])


@router.get("/today", response_class=JSONResponse)
async def get_today_report(db: Database = Depends(get_db)):
    """
    Returns today's daily report as JSON.
    - 200: report found
    - 404: no report generated yet for today
    """
    with db.session() as conn:
        repo = DailyReportRepository(conn)
        report = repo.get_today()

    if not report:
        raise HTTPException(
            status_code=404,
            detail="No daily report has been generated yet for today."
        )

    return report


def build_report_background_task(db: Database, date_str: str):
    """Background task function to build the report."""
    logger.info(f"Background task starting: build daily report for {date_str}")
    try:
        service = ReportService(db)
        service.build_daily_report(date_str)
        logger.info(f"Background task completed: daily report for {date_str}")
    except Exception as e:
        logger.error(f"Failed to build daily report in background: {e}", exc_info=True)


@router.post("/generate", response_class=JSONResponse)
async def generate_report(background_tasks: BackgroundTasks, db: Database = Depends(get_db)):
    """
    Triggers report generation for today.
    Runs asynchronously and returns 202 immediately.
    """
    date_str = datetime.date.today().isoformat()

    # Kick off generation
    background_tasks.add_task(build_report_background_task, db, date_str)

    return JSONResponse(
        status_code=202,
        content={
            "status": "generating",
            "report_date": date_str,
            "message": "Report generation started in the background. Poll GET /api/report/today to check status."
        }
    )
