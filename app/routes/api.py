# --- app/routes/api.py ---
from __future__ import annotations

from datetime import date
from flask import Blueprint, jsonify, request

from app.models import Lancamento, db
from app.services.finance_engine import consolidado_anual, obter_ou_criar_config

api_bp = Blueprint("api", __name__)


@api_bp.get("/health")
def health():
    return jsonify({"status": "ok", "service": "financas-pi"})


@api_bp.get("/resumo")
def resumo_json():
    config = obter_ou_criar_config()
    ano = request.args.get("ano", type=int) or config.ano_referencia or date.today().year
    dados = consolidado_anual(ano)
    return jsonify(dados)


@api_bp.post("/lancamento")
def api_criar_lancamento():
    """Endpoint simples para automações (ex.: n8n / Telegram) lançarem gastos."""
    payload = request.get_json(silent=True) or {}
    cat = str(payload.get("categoria_aba") or "VARIAVEL").upper()
    if cat not in {"ADICIONAL", "VARIAVEL"}:
        cat = "VARIAVEL"

    try:
        valor = float(payload.get("valor", 0))
    except (ValueError, TypeError):
        return jsonify({"error": "Valor inválido"}), 400

    novo = Lancamento(
        categoria_aba=cat,
        descricao=str(payload.get("descricao") or "Lançamento via API").strip(),
        destino=payload.get("destino"),
        forma_pagamento=str(payload.get("forma_pagamento") or "Pix").strip(),
        data_compra=date.today(),
        data_pagamento=date.today(),
        valor=valor,
        feito=bool(payload.get("feito", True)),
    )
    db.session.add(novo)
    db.session.commit()
    return jsonify({"id": novo.id, "descricao": novo.descricao, "valor": novo.valor}), 201