"""Rotas principais do dashboard e configurações globais."""

from __future__ import annotations

from datetime import date
from flask import Blueprint, flash, redirect, render_template, request, url_for

from app.models import db
from app.services.finance_engine import consolidado_anual, obter_ou_criar_config

dashboard_bp = Blueprint("dashboard", __name__)


@dashboard_bp.route("/")
def index():
    config = obter_ou_criar_config()
    ano = request.args.get("ano", type=int) or config.ano_referencia or date.today().year
    mes_param = request.args.get("mes", type=int)

    if mes_param is not None and 0 <= mes_param <= 12:
        config.mes_override = mes_param
        db.session.commit()

    dados = consolidado_anual(ano)
    cats_mes = dados.get("categorias_mes", {}).get("itens", [])

    grafico = {
        "labels": [m["nome_mes"] for m in dados["meses"]],
        "entradas": [m["entrada"]["realizado"] for m in dados["meses"]],
        "saidas": [m["saida"]["realizado"] for m in dados["meses"]],
        "aportes": [m["aporte"]["realizado"] for m in dados["meses"]],
        "categorias_mes_labels": [item["categoria"] for item in cats_mes],
        "categorias_mes_valores": [item["valor"] for item in cats_mes],
    }
    return render_template("dashboard.html", dados=dados, config=config, grafico=grafico)


@dashboard_bp.route("/config", methods=["POST"])
def atualizar_config():
    config = obter_ou_criar_config()

    def _float(campo: str, atual: float) -> float:
        raw = (request.form.get(campo) or "").strip().replace(",", ".")
        if not raw:
            return atual
        try:
            return float(raw)
        except ValueError:
            return atual

    def _int(campo: str, atual: int) -> int:
        raw = (request.form.get(campo) or "").strip()
        if not raw:
            return atual
        try:
            return int(raw)
        except ValueError:
            return atual

    config.saldo_inicial = _float("saldo_inicial", config.saldo_inicial)
    config.reserva_inicial = _float("reserva_inicial", config.reserva_inicial)
    config.ano_referencia = _int("ano_referencia", config.ano_referencia)
    mes_ov = _int("mes_override", config.mes_override)
    config.mes_override = mes_ov if 0 <= mes_ov <= 12 else 0
    config.multiplicador_reserva = max(0.5, _float("multiplicador_reserva", config.multiplicador_reserva))
    base = (request.form.get("base_reserva") or config.base_reserva).strip().lower()
    config.base_reserva = base if base in {"saida", "fixa"} else "saida"

    db.session.commit()
    flash("Configurações atualizadas com sucesso.", "success")
    return redirect(url_for("dashboard.index", ano=config.ano_referencia))