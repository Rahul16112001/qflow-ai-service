import logging

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s"
)

def log_info(message: str, execution_id: str = None, **kwargs):
    prefix = f"[exec:{execution_id}]" if execution_id else ""
    logging.info(f"{prefix} {message} | {kwargs if kwargs else ''}")

def log_warn(message: str, execution_id: str = None, **kwargs):
    prefix = f"[exec:{execution_id}]" if execution_id else ""
    logging.warning(f"{prefix} {message} | {kwargs if kwargs else ''}")

def log_error(message: str, execution_id: str = None, **kwargs):
    prefix = f"[exec:{execution_id}]" if execution_id else ""
    logging.error(f"{prefix} {message} | {kwargs if kwargs else ''}")