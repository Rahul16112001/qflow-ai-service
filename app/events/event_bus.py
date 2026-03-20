"""
Event Bus — Phase 14.

queue.Queue-based async event bus. Daemon thread. Log-only.

🔒 DESIGN:
    - ENABLE_EVENT_BUS=false default — opt-in only
    - queue.Queue(maxsize=1000) — bounded, no unbounded memory growth
    - put_nowait + catch queue.Full — warn only, never block request path
    - Daemon thread — dies with process, no graceful shutdown needed
    - _bus_started guard with lock — double-start safe
    - Handlers called sequentially in worker thread — no handler parallelism
"""

import logging
import queue
import threading
from typing import Callable
from app.events.event_models import Event
from app.config import config

logger = logging.getLogger(__name__)

_queue: queue.Queue = queue.Queue(maxsize=1000)
_handlers: list[Callable[[Event], None]] = []
_bus_started: bool = False
_bus_lock: threading.Lock = threading.Lock()


def _worker() -> None:
    while True:
        event = None
        try:
            event = _queue.get()
            for handler in _handlers:
                try:
                    handler(event)
                except Exception as e:
                    logger.warning(
                        "Event handler %s failed: %s",
                        getattr(handler, "__name__", str(handler)),
                        e,
                    )
        except Exception as e:
            logger.warning("Event bus worker error: %s", e)
        finally:
            if event is not None:
                _queue.task_done()


def register_handler(handler: Callable[[Event], None]) -> None:
    if handler not in _handlers:
        _handlers.append(handler)


def publish(event: Event) -> None:
    """
    Put event on queue non-blocking.
    If queue is full — warn and drop. Never block the request path.
    """
    if not _is_enabled():
        return
    try:
        _queue.put_nowait(event)
    except queue.Full:
        logger.warning("Event bus full — dropping event: %s", event.event_type)


def start_bus() -> None:
    """
    Start daemon worker thread.
    Double-start safe via _bus_started guard and lock.
    No-op if ENABLE_EVENT_BUS=false.
    """
    global _bus_started
    if not _is_enabled():
        return
    with _bus_lock:
        if _bus_started:
            return
        thread = threading.Thread(target=_worker, daemon=True, name="event-bus-worker")
        thread.start()
        _bus_started = True
        logger.info("Event bus started")

def _is_enabled() -> bool:
    return config.ENABLE_EVENT_BUS

def wait_until_empty(timeout: float = 5.0) -> None:
    """Block until event queue is fully drained. Used for test synchronization only."""
    _queue.join()


def unsubscribe(handler: Callable[[Event], None]) -> None:
    """Remove a previously registered handler. Thread-safe. No-op if not found."""
    with _bus_lock:
        try:
            _handlers.remove(handler)
        except ValueError:
            pass

def saturate_queue_for_test() -> None:
    """Fill queue to maxsize with sentinel objects. Test isolation only."""
    from app.events.event_models import Event
    sentinel = Event(
        tenant_id="_test",
        user_id="_test",
        event_type="SENTINEL",
        payload={},
    )
    while True:
        try:
            _queue.put_nowait(sentinel)
        except queue.Full:
            break

def drain_queue_for_test() -> None:
    """Drain all items from queue without processing. Test isolation only."""
    while not _queue.empty():
        try:
            _queue.get_nowait()
            _queue.task_done()
        except queue.Empty:
            break
def reset_for_test() -> None:
    """
    Reset event bus global state.
    Test-only helper. Call in fixture teardown after chaos tests.
    """
    global _bus_started
    try:
        _queue.join()
    except Exception:
        pass
    while not _queue.empty():
        try:
            _queue.get_nowait()
            _queue.task_done()
        except queue.Empty:
            break
    _handlers.clear()
    _bus_started = False

