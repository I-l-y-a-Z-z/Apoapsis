"""Background thread worker for pipeline execution."""

import threading
import time
import logging

from apoapsis.services.pipeline_service import PipelineService

logger = logging.getLogger(__name__)


class AsyncPipeline:
    """
    Runs the PipelineService in a background thread continuously.
    """
    def __init__(self, service: PipelineService, interval: int = 300):
        self.service = service
        self.interval = interval
        self._stop_event = threading.Event()
        self._thread = None
        self.next_run_timestamp = 0.0

    def start(self) -> None:
        if self._thread is not None and self._thread.is_alive():
            logger.warning("Pipeline thread is already running.")
            return

        self._stop_event.clear()
        self._thread = threading.Thread(target=self._run_loop, daemon=True, name="PipelineThread")
        self._thread.start()
        logger.info(f"Pipeline background thread started (interval={self.interval}s).")

    def stop(self) -> None:
        if self._thread is None or not self._thread.is_alive():
            return

        logger.info("Stopping pipeline thread...")
        self._stop_event.set()
        self._thread.join(timeout=10.0)
        logger.info("Pipeline thread stopped.")

    def _run_loop(self) -> None:
        # Run immediately on stratup
        self._run_cycle_safe()

        while not self._stop_event.is_set():
            # Update expected next timestamp for frontend UI
            self.next_run_timestamp = time.time() + self.interval

            # Wait for interval, break early if stopped
            if self._stop_event.wait(self.interval):
                break

            self._run_cycle_safe()

    def _run_cycle_safe(self) -> None:
        try:
            self.service.run_cycle()
        except Exception as e:
            logger.exception(f"Unhandled exception in pipeline cycle: {e}")
