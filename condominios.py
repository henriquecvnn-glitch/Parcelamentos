"""Condominium integration adapter.

The original condominium application is loaded from a separate local clone.
Its database, PDFs and control spreadsheets are never committed to Git.
"""
from __future__ import annotations

import hashlib
import importlib.util
import os
import re
import sys
from pathlib import Path

from flask import Blueprint, jsonify, request, send_file

from config import DATA_ROOT, ENVIRONMENT

bp = Blueprint("condominios", __name__, url_prefix="/api/condominios")
PROFILES = {
    "livus-oriente": "Livus Oriente",
    "livus-barena": "Livus Barena",
}
DATA_BASE = DATA_ROOT / ENVIRONMENT / "condominios"


def base_for(slug):
    if slug not in PROFILES:
        raise ValueError("Empresa não cadastrada")
    base = DATA_BASE / slug
    base.mkdir(parents=True, exist_ok=True)
    return base


def paths_for(slug):
    base = base_for(slug)
    received = base / "Recebidos"
    result = base / "Resultados"
    received.mkdir(exist_ok=True, parents=True)
    result.mkdir(exist_ok=True, parents=True)
    return base, received, result


def engine_module():
    source = os.environ.get("FISCALFLOW_CONDO_ENGINE_DIR")
    root = Path(source).expanduser().resolve() if source else DATA_ROOT / "components" / "gestao-condominial"
    if not (root / "app.py").is_file() or not (root / "legado.py").is_file():
        raise RuntimeError("Motor condominial não instalado. Execute instalar_fiscalflow_dev.bat novamente.")
    # The original engine uses absolute imports (legado, recebimento) and must
    # remain a separate module; never import it as 'app' (Flask's app.py).
    if str(root) not in sys.path:
        sys.path.insert(0, str(root))
    spec = importlib.util.spec_from_file_location("_fiscalflow_condominio_engine", root / "app.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def json_rows(rows):
    return [
        {
            "unidade": r[0], "competencia": r[1], "valor": r[2],
            "status": r[3], "acordos": r[4], "responsavel": r[5],
            "pago_origem": r[6], "alerta": r[7], "justificativa": r[8],
            "decidido_em": r[9], "entrega_chaves": r[10],
            "fora_controle": "Competência fora da planilha de controle" in (r[7] or ""),
        }
        for r in rows
    ]


def load_rows(slug, year):
    base, received, result = paths_for(slug)
    control = base / "controle.xlsx"
    if not control.is_file():
        return [], []
    engine = engine_module()
    status_file = base / "entregas.xlsx"
    return engine.painel(str(control), str(result), year, str(status_file) if status_file.exists() else None)


def failure(error, status=400):
    return jsonify({"error": str(error)}), status


@bp.get("")
def list_profiles():
    profiles = []
    for slug, name in PROFILES.items():
        base, received, result = paths_for(slug)
        profiles.append({"id": slug, "nome": name,
                         "controle": (base / "controle.xlsx").is_file(),
                         "entregas": (base / "entregas.xlsx").is_file(),
                         "boletos_recebidos": len(list((received / "Manual").glob("*.pdf"))) if (received / "Manual").exists() else 0})
    return jsonify({"environment": ENVIRONMENT, "profiles": profiles})


@bp.get("/<slug>/painel")
def dashboard(slug):
    try:
        year = int(request.args.get("ano", "2026"))
        if year < 2020 or year > 2100:
            raise ValueError("Ano inválido")
        rows, bills = load_rows(slug, year)
        items = json_rows(rows)
        controlled = [r for r in items if not r["fora_controle"]]
        paid = [r for r in controlled if r["status"] == "Pago confirmado"]
        pending = [r for r in controlled if r["status"] not in ("Pago confirmado", "Não devido")]
        return jsonify({
            "empresa": PROFILES[slug], "ano": year, "items": items,
            "totals": {
                "competencias": len(controlled),
                "quitados": len(paid),
                "pendentes": len(pending),
                "excecoes": len(items) - len(controlled),
                "valor_quitado": round(sum(float(r["valor"] or 0) for r in paid), 2),
                "valor_pendente": round(sum(float(r["valor"] or 0) for r in pending), 2),
                "boletos": len(bills),
            },
            "configurado": (base_for(slug) / "controle.xlsx").is_file()
        })
    except ValueError as error:
        return failure(error)
    except Exception as error:
        return failure(error, 422)


@bp.post("/<slug>/arquivo")
def upload(slug):
    try:
        base, received, result = paths_for(slug)
        kind = request.form.get("tipo")
        file = request.files.get("arquivo")
        if kind not in ("controle", "entregas", "boleto") or not file:
            raise ValueError("Informe tipo e arquivo")
        if kind in ("controle", "entregas"):
            if not file.filename.lower().endswith(".xlsx"):
                raise ValueError("A planilha deve estar em formato XLSX")
            blob = file.read(15 * 1024 * 1024 + 1)
            if len(blob) > 15 * 1024 * 1024 or not blob.startswith(b"PK\x03\x04"):
                raise ValueError("Planilha inválida ou maior que 15 MB")
            target = base / (kind + ".xlsx")
            if target.exists():
                raise ValueError("Já existe planilha configurada. Faça backup antes de substituí-la.")
        else:
            blob = file.read(15 * 1024 * 1024 + 1)
            if len(blob) > 15 * 1024 * 1024 or not blob.startswith(b"%PDF-"):
                raise ValueError("PDF inválido ou maior que 15 MB")
            folder = received / "Manual"
            folder.mkdir(exist_ok=True, parents=True)
            digest = hashlib.sha256(blob).hexdigest()
            target = folder / (digest + ".pdf")
            if target.exists():
                return jsonify({"ok": True, "duplicado": True, "mensagem": "Boleto já recebido"})
        # Never trust the filename supplied by the browser.
        with target.open("xb") as output:
            output.write(blob)
        return jsonify({"ok": True, "duplicado": False, "mensagem": "Arquivo armazenado localmente"})
    except FileExistsError:
        return failure("Arquivo já existe", 409)
    except ValueError as error:
        return failure(error)


@bp.post("/<slug>/importar")
def import_bills(slug):
    try:
        base, received, result = paths_for(slug)
        control = base / "controle.xlsx"
        if not control.exists():
            raise ValueError("Importe primeiro a planilha de controle")
        year = int((request.get_json(silent=True) or {}).get("ano", 2026))
        # The original parser validates 'Livus Oriente' in boleto_data.
        # Never claim Barena import support before the engine is adapted.
        if slug != "livus-oriente":
            raise ValueError("Importação de PDFs do Livus Barena depende da adaptação do leitor; não habilitada")
        engine = engine_module()
        path, count = engine.importar(str(received), str(control), str(result), year)
        return jsonify({"ok": True, "novos": count, "relatorio": Path(path).name})
    except (ValueError, RuntimeError) as error:
        return failure(error)
    except Exception as error:
        return failure(error, 422)


@bp.post("/<slug>/decisao")
def decision(slug):
    try:
        body = request.get_json(silent=True) or {}
        unit = str(body.get("unidade") or "").strip()
        period = str(body.get("competencia") or "").strip()
        status = str(body.get("status") or "").strip()
        note = str(body.get("justificativa") or "").strip()
        if not re.fullmatch(r"[A-Za-z0-9]{1,16}", unit) or not re.fullmatch(r"20\d\d-(0[1-9]|1[0-2])", period):
            raise ValueError("Unidade ou competência inválida")
        if status not in ("Pago confirmado", "Não devido", "Em aberto confirmado", "Revisar", "Boleto recebido"):
            raise ValueError("Situação inválida")
        if not note:
            raise ValueError("Informe a justificativa ou evidência")
        engine = engine_module()
        _, _, result = paths_for(slug)
        engine.decidir(str(result), unit, period, status, note)
        return jsonify({"ok": True})
    except (ValueError, RuntimeError) as error:
        return failure(error)
    except Exception as error:
        return failure(error, 422)


@bp.get("/<slug>/relatorio")
def report(slug):
    try:
        base, received, result = paths_for(slug)
        year = int(request.args.get("ano", "2026"))
        control = base / "controle.xlsx"
        if not control.exists():
            raise ValueError("Planilha de controle ausente")
        engine = engine_module()
        delivery = base / "entregas.xlsx"
        file = engine.exportar(str(control), str(result), year, str(delivery) if delivery.exists() else None)
        return send_file(file, as_attachment=True, download_name=Path(file).name)
    except (ValueError, RuntimeError) as error:
        return failure(error)
    except Exception as error:
        return failure(error, 422)


@bp.post("/<slug>/backup")
def backup(slug):
    try:
        _, received, result = paths_for(slug)
        engine = engine_module()
        file = engine.criar_backup(str(result), str(received))
        return jsonify({"ok": True, "mensagem": "Backup criado localmente", "arquivo": Path(file).name})
    except Exception as error:
        return failure(error, 422)
