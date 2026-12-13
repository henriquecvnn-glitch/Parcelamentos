from __future__ import annotations

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
ENVIRONMENT = os.environ.get("FISCALFLOW_ENV", "development").strip().lower()
if ENVIRONMENT not in {"development", "production"}:
    raise RuntimeError("FISCALFLOW_ENV deve ser development ou production")

DATA_ROOT = Path(os.environ.get("FISCALFLOW_DATA_DIR", Path.home() / "FiscalFlow" / "dados")).expanduser().resolve()
DB_PATH = DATA_ROOT / ENVIRONMENT / "parcelamentos.sqlite3"

def configure_database() -> None:
    # The old PARCELAMENTOS_DB setting is supported only in production, to
    # facilitate explicit migrations from older installations.
    old_path = os.environ.get("PARCELAMENTOS_DB")
    if old_path:
        path = Path(old_path).expanduser().resolve()
        if ENVIRONMENT != "production" and path != DB_PATH:
            raise RuntimeError("Em development, o SQLite deve permanecer no diretório isolado")
    else:
        path = DB_PATH
    # Keep SQLite outside the source tree, including when run from a Git checkout.
    if path == BASE_DIR or BASE_DIR in path.parents:
        raise RuntimeError("O banco de dados deve ficar fora da pasta do repositório")
    os.environ["PARCELAMENTOS_DB"] = str(path)

configure_database()
