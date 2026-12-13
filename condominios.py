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
import io
import json
import sqlite3
import zipfile
import unicodedata
from datetime import datetime
from pathlib import Path

from flask import Blueprint, jsonify, request, send_file, abort

from config import DATA_ROOT, ENVIRONMENT

bp = Blueprint("condominios", __name__, url_prefix="/api/condominios")
MAX_FILE_SIZE = 15 * 1024 * 1024
MAX_BACKUP_SIZE = 300 * 1024 * 1024
VALID_DECISIONS = {"Pago confirmado", "Não devido", "Em aberto confirmado", "Revisar", "Boleto recebido"}

def _money(amount):
    return round(float(amount or 0), 2)

def _summarize(items, bills):
    main = [r for r in items if not r["fora_controle"]]
    settled = [r for r in main if r["status"] in ("Pago confirmado", "Não devido")]
    paid = [r for r in main if r["status"] == "Pago confirmado"]
    unresolved = [r for r in main if r not in settled]
    payable = [r for r in unresolved if r["status"] == "Em aberto confirmado" and r["responsavel"] == "Construtora"]
    to_reconcile = [r for r in unresolved if r not in payable]
    ownership = [r for r in unresolved if r["responsavel"] == "Proprietário"]
    attention = [r for r in unresolved if r["alerta"]]
    return {
        "competencias": len(main),
        "quitados": len(paid),
        "nao_devidos": len([r for r in settled if r["status"] == "Não devido"]),
        "pendentes": len(unresolved),
        "a_conciliar": len(to_reconcile),
        "a_pagar_confirmado": len(payable),
        "responsabilidade_proprietario": len(ownership),
        "alertas": len(attention),
        "excecoes": len(items) - len(main),
        "valor_quitado": _money(sum(_money(r["valor"]) for r in paid)),
        "valor_pendente": _money(sum(_money(r["valor"]) for r in unresolved)),
        "valor_a_conciliar": _money(sum(_money(r["valor"]) for r in to_reconcile)),
        "valor_a_pagar_confirmado": _money(sum(_money(r["valor"]) for r in payable)),
        "valor_proprietario_sem_confirmacao": _money(sum(_money(r["valor"]) for r in ownership)),
        "boletos": len(bills),
        "aviso": "Valores de controle, não débitos bancários confirmados. Competências podem conter valores de responsabilidade do proprietário."
    }

def _snapshot(slug):
    """Consistent SQLite backup plus original spreadsheets/PDFs, entirely outside Git."""
    base, received, result = paths_for(slug)
    target_dir = base / "Backups"
    target_dir.mkdir(exist_ok=True)
    name = "FiscalFlow_" + slug + "_" + datetime.now().strftime("%Y%m%d_%H%M%S_%f") + ".zip"
    destination = target_dir / name
    manifest = {"sistema":"FiscalFlow","empreendimento":slug,"ambiente":ENVIRONMENT,"criado_em":datetime.now().isoformat(),"arquivos":[]}
    sources = []
    for path in (base / "controle.xlsx", base / "entregas.xlsx"):
        if path.is_file():
            sources.append((path, path.name))
    for folder in (received, result):
        if folder.is_dir():
            for path in folder.rglob("*"):
                if path.is_file() and "Backups" not in path.parts and path.suffix.lower() not in {".sqlite", ".sqlite3", ".db", ".wal", ".shm"}:
                    sources.append((path, str(path.relative_to(base))))
    # SQLite online-backup API avoids torn database files while app is running.
    db = result / "Historico.sqlite"
    total_bytes = sum(p.stat().st_size for p,_ in sources) + (db.stat().st_size if db.exists() else 0)
    if total_bytes > MAX_BACKUP_SIZE:
        raise ValueError("Dados acima de 300 MB: faça backup externo da pasta do empreendimento")
    try:
        with zipfile.ZipFile(destination,"w",zipfile.ZIP_DEFLATED) as archive:
            for file, relative in sources:
                data = file.read_bytes()
                archive.writestr(relative,data)
                manifest["arquivos"].append({"nome":relative,"sha256":hashlib.sha256(data).hexdigest(),"bytes":len(data)})
            if db.exists():
                buffer = io.BytesIO()
                import tempfile
                with tempfile.TemporaryDirectory() as temp:
                    tmp = Path(temp) / "Historico.sqlite"
                    with sqlite3.connect(db) as source, sqlite3.connect(tmp) as dest:
                        source.backup(dest)
                    content = tmp.read_bytes()
                archive.writestr("Resultados/Historico.sqlite",content)
                manifest["arquivos"].append({"nome":"Resultados/Historico.sqlite","sha256":hashlib.sha256(content).hexdigest(),"bytes":len(content)})
            archive.writestr("manifest.json",json.dumps(manifest,ensure_ascii=False,indent=2))
    except Exception:
        destination.unlink(missing_ok=True)
        raise
    # Local-only limited retention; do not delete the last backup of a different project.
    backups = sorted(target_dir.glob("FiscalFlow_*.zip"),key=lambda p:p.stat().st_mtime,reverse=True)
    for old in backups[12:]:
        old.unlink(missing_ok=True)
    return destination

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
        summary = _summarize(items, bills)
        return jsonify({
            "empresa": PROFILES[slug], "ano": year, "items": items,
            "totals": summary,
            "configurado": (base_for(slug) / "controle.xlsx").is_file(),
            "entregas_configuradas": (base_for(slug) / "entregas.xlsx").is_file(),
            "environment": ENVIRONMENT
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
            try:
                from openpyxl import load_workbook
                with io.BytesIO(blob) as stream:
                    workbook = load_workbook(stream, read_only=True, data_only=True)
                    sheet = next((sh for sh in workbook.worksheets if "taxa condominial" in sh.title.casefold()), workbook.worksheets[0])
                    first_rows = list(sheet.iter_rows(min_row=1, max_row=35, values_only=True))
                    normalized = [
                        [unicodedata.normalize("NFKD", str(cell or "").lower()).encode("ascii", "ignore").decode("ascii").strip() for cell in row]
                        for row in first_rows
                    ]
                    workbook.close()
                if kind == "controle" and not any("unidades" in row for row in normalized):
                    raise ValueError("Controle incompatível: coluna Unidades não encontrada")
                if kind == "entregas" and not any(any("chave" in cell for cell in row) for row in normalized):
                    raise ValueError("Planilha de entregas incompatível: coluna de entrega de chaves não encontrada")
            except ValueError:
                raise
            except Exception as exc:
                raise ValueError("Arquivo Excel não pôde ser lido. Confira o formato XLSX.") from exc
            target = base / (kind + ".xlsx")
            if target.exists():
                if request.form.get("substituir") != "sim":
                    raise ValueError("Já existe planilha. Use 'Substituir com backup' para atualizar.")
                _snapshot(slug)
                temporary = base / (kind + ".novo.xlsx")
                with temporary.open("wb") as output:
                    output.write(blob)
                temporary.replace(target)
                return jsonify({"ok":True,"duplicado":False,"mensagem":"Planilha atualizada com backup anterior preservado."})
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
        _snapshot(slug)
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
        if status not in VALID_DECISIONS:
            raise ValueError("Situação inválida")
        if not note:
            raise ValueError("Informe a justificativa ou evidência")
        registered, _ = load_rows(slug, int(period[:4]))
        if not any(r[0] == unit and r[1] == period for r in registered):
            raise ValueError("Competência não encontrada no controle. Atualize a planilha antes de registrar.")
        if status == "Pago confirmado" and len(note.strip()) < 8:
            raise ValueError("Para confirmar pagamento, informe comprovante, referência ou evidência detalhada.")
        engine = engine_module()
        _snapshot(slug)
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
        file = _snapshot(slug)
        return jsonify({"ok": True, "mensagem": "Backup completo criado localmente", "arquivo": file.name, "local": True})
    except Exception as error:
        return failure(error, 422)

@bp.get("/<slug>/backups/<filename>")
def download_backup(slug, filename):
    try:
        if not re.fullmatch(r"FiscalFlow_[a-z-]+_\d{8}_\d{6}_\d{6}\.zip", filename):
            abort(404)
        directory = base_for(slug) / "Backups"
        path = directory / filename
        if not path.is_file():
            abort(404)
        return send_file(path, as_attachment=True, download_name=filename)
    except ValueError as error:
        return failure(error)


@bp.get("/<slug>/backups")
def list_backups(slug):
    try:
        folder = base_for(slug) / "Backups"
        entries = sorted(folder.glob("FiscalFlow_*.zip"), reverse=True)[:12] if folder.exists() else []
        return jsonify({"arquivos":[{"arquivo":p.name,"bytes":p.stat().st_size} for p in entries]})
    except ValueError as error:
        return failure(error)
