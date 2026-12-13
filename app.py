from __future__ import annotations

import json
import os
import sqlite3
import uuid
from datetime import date, datetime
from pathlib import Path
from typing import Any

from flask import Flask, jsonify, request, send_from_directory


from config import BASE_DIR, ENVIRONMENT

DB_PATH = Path(os.environ["PARCELAMENTOS_DB"])
app = Flask(__name__, static_folder=str(BASE_DIR), static_url_path="")
from condominios import bp as condominium_blueprint
app.register_blueprint(condominium_blueprint)


def get_db() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(DB_PATH)
    db.row_factory = sqlite3.Row
    return db


def init_db() -> None:
    with get_db() as db:
        db.executescript(
            """
            CREATE TABLE IF NOT EXISTS app_state (
                id INTEGER PRIMARY KEY CHECK (id = 1),
                payload TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS audit_log (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                action TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
            """
        )


def clean_state(raw: dict[str, Any]) -> dict[str, Any]:
    """Keep the browser's data contract while sanitizing values at the API boundary."""
    state = {
        "companies": raw.get("companies") or [],
        "obligations": raw.get("obligations") or [],
        "installments": raw.get("installments") or [],
        "audit": raw.get("audit") or [],
    }
    for collection in ("companies", "obligations", "installments"):
        for item in state[collection]:
            item.setdefault("id", f"{collection[:1]}-{uuid.uuid4().hex[:10]}")
    return state


def load_state() -> dict[str, Any] | None:
    with get_db() as db:
        row = db.execute("SELECT payload FROM app_state WHERE id = 1").fetchone()
    return json.loads(row["payload"]) if row else None


def save_state(state: dict[str, Any], action: str = "Estado atualizado") -> dict[str, Any]:
    state = clean_state(state)
    now = datetime.now().isoformat(timespec="seconds")
    with get_db() as db:
        db.execute(
            "INSERT INTO app_state(id, payload, updated_at) VALUES(1, ?, ?) "
            "ON CONFLICT(id) DO UPDATE SET payload=excluded.payload, updated_at=excluded.updated_at",
            (json.dumps(state, ensure_ascii=False), now),
        )
        db.execute("INSERT INTO audit_log(action, created_at) VALUES(?, ?)", (action, now))
    return state


def parse_number(value: Any) -> float:
    if value is None or value == "":
        return 0.0
    if isinstance(value, (int, float)):
        return float(value)
    text = str(value).strip().replace("R$", "").replace(" ", "")
    if "," in text and "." in text:
        text = text.replace(".", "").replace(",", ".")
    else:
        text = text.replace(",", ".")
    try:
        return float("".join(ch for ch in text if ch.isdigit() or ch in ".-"))
    except ValueError:
        return 0.0


def normalize_date(value: Any) -> str:
    if isinstance(value, datetime):
        return value.date().isoformat()
    if isinstance(value, date):
        return value.isoformat()
    text = str(value or "").strip()
    for fmt in ("%d/%m/%Y", "%Y-%m-%d", "%d-%m-%Y"):
        try:
            return datetime.strptime(text[:10], fmt).date().isoformat()
        except ValueError:
            pass
    return text[:10]


def row_value(row: dict[str, Any], *names: str) -> Any:
    lowered = {str(k).strip().lower(): v for k, v in row.items()}
    for name in names:
        if name.lower() in lowered and lowered[name.lower()] not in (None, ""):
            return lowered[name.lower()]
    return ""


def import_workbook(stream, filename: str, state: dict[str, Any]) -> int:
    try:
        from openpyxl import load_workbook
    except ImportError as exc:
        raise RuntimeError("Instale as dependências com: pip install -r requirements.txt") from exc

    workbook = load_workbook(stream, data_only=True, read_only=True)
    companies = {str(c.get("short") or c.get("name")): c for c in state["companies"]}
    added = 0
    for sheet in workbook.worksheets:
        rows = list(sheet.values)
        if not rows:
            continue
        headers = [str(v or "").strip() for v in rows[0]]
        if not any(headers):
            continue
        records = [dict(zip(headers, values)) for values in rows[1:] if any(v not in (None, "") for v in values)]
        for record in records:
            company_name = str(row_value(record, "Empresa", "Desc. empresa", "Razão social", "Empresa/obra") or "Importado").strip()
            short = company_name[:32] or "Importado"
            company = companies.get(short)
            if not company:
                company = {"id": f"c-{uuid.uuid4().hex[:10]}", "name": company_name, "short": short, "cnpj": str(row_value(record, "CNPJ/CPF", "CNPJ") or "Não informado"), "status": "Ativa"}
                state["companies"].append(company)
                companies[short] = company
            due = normalize_date(row_value(record, "Vencimento", "Data vencimento", "Vencimento da parcela"))
            value = parse_number(row_value(record, "Valor a pagar", "Valor parcela", "Valor", "Valor devido"))
            tax = str(row_value(record, "Tipo de imposto", "Tributo", "Imposto", "Descrição") or filename.rsplit(".", 1)[0])
            if not due and not value and not tax:
                continue
            competence = due[:7] if len(due) >= 7 else ""
            state["obligations"].append({
                "id": f"o-{uuid.uuid4().hex[:12]}",
                "company": company["id"],
                "tax": tax[:120],
                "type": "Importado",
                "authority": "Não informado",
                "competence": competence,
                "due": due,
                "value": value,
                "paid": 0,
                "status": "A vencer",
                "notes": f"Importado de {filename} / aba {sheet.title}",
            })
            added += 1
    return added


@app.get("/")
def index():
    return send_from_directory(BASE_DIR, "index.html")


@app.get("/api/health")
def health():
    return jsonify({"ok": True, "environment": ENVIRONMENT, "backend": "python"})


@app.get("/api/state")
def api_state():
    state = load_state()
    if state is None:
        return jsonify({"initialized": False, "environment": ENVIRONMENT, "state": None})
    return jsonify({"initialized": True, "environment": ENVIRONMENT, "state": state})


@app.put("/api/state")
def api_save_state():
    body = request.get_json(silent=True) or {}
    state = body.get("state", body)
    if not isinstance(state, dict):
        return jsonify({"error": "Formato de estado inválido"}), 400
    if ENVIRONMENT == "development" and request.headers.get("X-FiscalFlow-Environment") == "production":
        return jsonify({"error": "Ambiente de destino divergente"}), 409
    return jsonify({"ok": True, "state": save_state(state)})


@app.post("/api/import")
def api_import():
    files = request.files.getlist("files")
    if not files:
        return jsonify({"error": "Nenhum arquivo enviado"}), 400
    state = load_state() or {"companies": [], "obligations": [], "installments": [], "audit": []}
    total = 0
    try:
        for file in files:
            total += import_workbook(file.stream, file.filename or "planilha.xlsx", state)
    except Exception as exc:
        return jsonify({"error": str(exc)}), 400
    state["audit"].append({"at": datetime.now().isoformat(timespec="seconds"), "action": f"Importação Python: {total} registros"})
    save_state(state, f"Importação de {len(files)} planilha(s)")
    return jsonify({"ok": True, "count": total, "state": state})


@app.post("/api/reset")
def api_reset():
    if ENVIRONMENT == "production":
        return jsonify({"error": "Reset desabilitado em produção"}), 403
    with get_db() as db:
        db.execute("DELETE FROM app_state")
    return jsonify({"ok": True})


if __name__ == "__main__":
    init_db()
    app.run(host="127.0.0.1", port=int(os.environ.get("PORT", "5000")), debug=False, use_reloader=False)
