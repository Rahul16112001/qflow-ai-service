#app/e2e/tests/conftest.py

import os

# Set before any imports — belt and suspenders
os.environ["USE_HTTP_CATALOG"] = "false"

# Patch config singleton directly — config is loaded at import time
# os.environ alone is too late after first import
from app.config import config
config.USE_HTTP_CATALOG = False