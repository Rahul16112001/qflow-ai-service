"""
app/core/delivery/dispatch_worker.py

Phase 11 — DispatchWorker

Background thread — polls delivery_dispatch_jobs every 30s.
Atomically claims jobs, runs DeliverySelector, assigns rider,
creates DeliveryRecord, handles failures.

🔒 RULES:
- Never raises — all exceptions caught and logged
- Atomic job claim — skips if another worker claimed it
- DeliverySelector runs at dispatch time — not at scheduling time
- DeliveryRecord created only after rider assigned
- Retries up to RIDER_MAX_ASSIGNMENT_ATTEMPTS before FAILED
- Daemon thread — dies with main process
- DeliveryFailureHandler only called after DeliveryRecord exists
"""

import json
import time
import logging
import threading

from app.config import config
from app.core.delivery.delivery_dispatch_repository import DeliveryDispatchRepository
from app.core.delivery.delivery_selector import select_delivery_option
from app.core.delivery.rider_assignment_service import RiderAssignmentService
from app.core.delivery.delivery_state_adapter import DeliveryStateAdapter
from app.core.delivery.delivery_failure_handler import DeliveryFailureHandler
from app.core.observability.execution_trace_service import execution_trace_service as trace_service

logger = logging.getLogger("dispatch_worker")


class DispatchWorker:
    """
    Background worker — processes due delivery dispatch jobs.

    Injected at bootstrap with all delivery services.
    start() launches daemon thread.
    """

    def __init__(
        self,
        delivery_dispatch_repository: DeliveryDispatchRepository,
        rider_assignment_service: RiderAssignmentService,
        delivery_state_adapter: DeliveryStateAdapter,
        delivery_failure_handler: DeliveryFailureHandler,
    ):
        self._repository = delivery_dispatch_repository
        self._rider_assignment_service = rider_assignment_service
        self._delivery_state_adapter = delivery_state_adapter
        self._delivery_failure_handler = delivery_failure_handler
        self._stop_event = threading.Event()
        self._thread = None

    def start(self) -> None:
        """Launch daemon thread. Dies with main process."""
        if self._thread and self._thread.is_alive():
            return
        self._thread = threading.Thread(
            target=self._run,
            name="dispatch-worker",
            daemon=True,
        )
        self._thread.start()
        logger.info("dispatch_worker: started — interval=%ds", config.DISPATCH_WORKER_INTERVAL_SECONDS)

    def stop(self) -> None:
        """Signal worker to stop. Used in tests."""
        self._stop_event.set()
        if self._thread:
            self._thread.join(timeout=5)

    def _run(self) -> None:
        """Main loop — polls at configured interval."""
        while not self._stop_event.is_set():
            try:
                self._process_due_jobs()
            except Exception as e:
                logger.warning("dispatch_worker: run loop error: %s", str(e))
            self._stop_event.wait(config.DISPATCH_WORKER_INTERVAL_SECONDS)

    def _process_due_jobs(self) -> None:
        """Load and process all due WAITING jobs."""
        now = time.time()
        jobs = self._repository.load_due(now, config.DISPATCH_WORKER_LOOKAHEAD_SECONDS)

        if not jobs:
            return

        logger.info("dispatch_worker: processing %d due jobs", len(jobs))

        for job in jobs:
            try:
                claimed = self._repository.claim(job["execution_id"])
                if not claimed:
                    # Another worker claimed it — skip
                    continue
                if trace_service is not None:
                    trace_service.log_step(
                        execution_id=job["execution_id"],
                        step="dispatch_job_claimed",
                        data={"dispatch_time": job.get("dispatch_time")}
                    )
                self._process_single_job(job)
            except Exception as e:
                logger.warning(
                    "dispatch_worker: job processing error execution_id=%s: %s",
                    job.get("execution_id"), str(e)
                )

    def _process_single_job(self, job: dict) -> None:
        """
        Process one claimed dispatch job.

        Flow:
        1. Parse and validate delivery_options from JSON
        2. Run DeliverySelector
        3. Extract geolocation from selected option
        4. Assign rider via RiderAssignmentService
        5. On success: create DeliveryRecord, mark COMPLETED
        6. On failure: increment attempt, retry or mark FAILED
        
        Note: DeliveryFailureHandler only called after DeliveryRecord exists.
        Pre-record failures just mark FAILED and log.
        """
        execution_id = job["execution_id"]
        shop_id = job["shop_id"]
        dispatch_time = job["dispatch_time"]
        attempt_count = job.get("attempt_count", 0)

        # ── 1. Parse and validate delivery_options ───────────────────────────
        options_raw = job.get("delivery_options")
        if not options_raw:
            logger.warning(
                "dispatch_worker: missing delivery_options execution_id=%s",
                execution_id
            )
            self._repository.update_status(execution_id, "FAILED")
            # No DeliveryRecord exists yet — skip failure handler
            return
        
        if not isinstance(options_raw, str):
            logger.warning(
                "dispatch_worker: delivery_options not string execution_id=%s",
                execution_id
            )
            self._repository.update_status(execution_id, "FAILED")
            return

        try:
            delivery_options = json.loads(options_raw)
        except Exception:
            logger.warning(
                "dispatch_worker: invalid delivery_options JSON execution_id=%s",
                execution_id
            )
            self._repository.update_status(execution_id, "FAILED")
            # No DeliveryRecord exists yet — skip failure handler
            return
        
        

        if not isinstance(delivery_options, list) or not delivery_options:
            logger.warning(
                "dispatch_worker: invalid delivery_options execution_id=%s",
                execution_id
            )
            self._repository.update_status(execution_id, "FAILED")
            # No DeliveryRecord exists yet — skip failure handler
            return

        # ── 2. Run DeliverySelector ───────────────────────────────────────────
        selected = select_delivery_option(delivery_options)
        if not selected:
            logger.warning(
                "dispatch_worker: no delivery option selected execution_id=%s",
                execution_id
            )
            self._repository.update_status(execution_id, "FAILED")
            # No DeliveryRecord exists yet — skip failure handler
            return

        delivery_type = selected.get("type")
        if not delivery_type:
            logger.warning(
                "dispatch_worker: missing delivery_type execution_id=%s",
                execution_id
            )
            self._repository.update_status(execution_id, "FAILED")
            # No DeliveryRecord exists yet — skip failure handler
            return

        # ── 3. Extract geolocation from selected option ──────────────────────
        service_zone = selected.get("service_zone")
        shop_lat = selected.get("shop_lat")
        shop_lng = selected.get("shop_lng")

        # ── 4. Assign rider ───────────────────────────────────────────────────
        rider = self._rider_assignment_service.assign(
            shop_id=shop_id,
            service_zone=service_zone,
            delivery_type=delivery_type,
            shop_lat=shop_lat,
            shop_lng=shop_lng,
        )

        if not rider:
            attempt_count += 1
            max_attempts = getattr(config, "RIDER_MAX_ASSIGNMENT_ATTEMPTS", 5)

            if attempt_count >= max_attempts:
                logger.warning(
                    "dispatch_worker: max attempts reached execution_id=%s",
                    execution_id
                )
                self._repository.update_status(execution_id, "FAILED")
                # No DeliveryRecord exists yet — skip failure handler
            else:
                # Retry with configured delay
                retry_delay = getattr(config, "DISPATCH_RETRY_DELAY_SECONDS", 60)
                next_dispatch_time = time.time() + retry_delay
                self._repository.update_attempt(
                    execution_id, attempt_count, next_dispatch_time
                )
                logger.info(
                    "dispatch_worker: retry scheduled execution_id=%s attempt=%d",
                    execution_id, attempt_count
                )
            return

        rider_id = rider.get("rider_id")
        if not rider_id:
            logger.warning(
                "dispatch_worker: rider missing id execution_id=%s",
                execution_id
            )
            self._repository.update_status(execution_id, "FAILED")
            # No DeliveryRecord exists yet — skip failure handler
            return

        # ── 5. Create DeliveryRecord ──────────────────────────────────────────
        delivery_record = self._delivery_state_adapter.create(
            execution_id=execution_id,
            shop_id=shop_id,
            dispatch_time=dispatch_time,
            rider_id=rider_id,
        )

        if not delivery_record:
            logger.warning(
                "dispatch_worker: delivery record creation failed execution_id=%s",
                execution_id
            )
            self._repository.update_status(execution_id, "FAILED")
            # DeliveryRecord creation failed — call failure handler
            self._delivery_failure_handler.handle(
                execution_id, reason="delivery record creation failed"
            )
            return

        # ── 6. Mark COMPLETED ─────────────────────────────────────────────────
        if trace_service is not None:
            trace_service.log_step(
                execution_id=execution_id,
                step="delivery_record_created",
                data={"rider_id": rider_id}
            )
        self._repository.update_status(execution_id, "COMPLETED")
        logger.info(
            "dispatch_worker: dispatch completed execution_id=%s rider_id=%s",
            execution_id, rider_id
        )