import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
SQL_ROOT = ROOT / "sql" if (ROOT / "sql").is_dir() else ROOT.parent / "sql"
load_dotenv(ROOT / ".env")


def warehouse_enabled():
    return os.getenv("HEALTH_USE_WAREHOUSE") == "1"


@dataclass(frozen=True)
class Settings:
    dsn: str
    user: str
    password: str
    pool_max: int

    @classmethod
    def from_env(cls, *, owner: bool = False) -> "Settings":
        prefix = "ORACLE" if owner else "ORACLE_APP"
        return cls(
            dsn=os.getenv("ORACLE_DSN", "localhost:1521/FREEPDB1"),
            user=os.getenv(f"{prefix}_USER", "health" if owner else "health_read"),
            password=os.getenv(f"{prefix}_PASSWORD", ""),
            pool_max=int(os.getenv("ORACLE_POOL_MAX", "4")),
        )
