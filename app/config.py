"""Application configuration and GxP compliance thresholds."""
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DEFAULT_DB_PATH = Path(os.getenv("EQMS_DB_PATH", str(BASE_DIR / "eqms.db")))
SECRET_KEY = os.getenv("EQMS_SECRET_KEY", "dev-only-change-in-production-gxp-key")
TOKEN_TTL_SECONDS = int(os.getenv("EQMS_TOKEN_TTL_SECONDS", "3600"))
TARGET_RTO_SECONDS = float(os.getenv("EQMS_TARGET_RTO_SECONDS", "5.0"))
