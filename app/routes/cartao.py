# --- app/routes/cartao.py ---
from __future__ import annotations

from datetime import datetime
from flask import Blueprint, flash, redirect, render_template, request, url_for

from app.models import Fatura, db
from app.services.finance_engine import obter_ou_criar_config, resumo_mes

cartao_bp = Blueprint("cartao", __name__)


def _parse_data(val: str | None, obrigatoria: bool = False):
    if not val:
        return datetime.today().date() if obrigatoria else None
    for fmt in ("%Y-%m-%d", "%d/%m/%Y"):
        try:
            return datetime.strptime(val.strip(), fmt).date()
        except ValueError:
            continue
    return datetime.today().date() if obrigatoria else None


def _parse_valor(val: str | None) -> float:
    if not val:
        return 0.0
    limpo = val.strip().replace("R$", "").replace(".", "").replace(",", ".")
    try:
        return float(limpo)
    except ValueError:
        return 0.0


@cartao_bp.route("/")
def index():
    config = obter_ou_criar_config()
    ano = request.args.get("ano", type=int) or config.ano_referencia
    mes = request.args.get("mes", type=int) or config.mes_efetivo()

    resumo = resumo_mes(ano, mes)
    faturas = Fatura.query.order_by(Fatura.data_vencimento.desc(), Fatura.id.desc()).limit(50).all()
    return render_template("cartao.html", ano=ano, mes=mes, resumo=resumo, faturas=faturas)


@cartao_bp.route("/nova", methods=["POST"])
def criar_fatura():
    fatura = Fatura(
        descricao=(request.form.get("descricao") or "Fatura Cartão").strip(),
        destino=(request.form.get("destino") or "").strip() or None,
        data_fechamento=_parse_data(request.form.get("data_fechamento"), obrigatoria=False),
        data_vencimento=_parse_data(request.form.get("data_vencimento"), obrigatoria=True),
        data_pagamento=_parse_data(request.form.get("data_pagamento"), obrigatoria=False),
        valor_fatura=_parse_valor(request.form.get("valor_fatura")),
        feito=request.form.get("feito") == "on",
    )
    db.session.add(fatura)
    db.session.commit()
    flash("Fatura registrada.", "success")
    return redirect(url_for("cartao.index"))


@cartao_bp.route("/<int:fatura_id>/toggle", methods=["POST"])
def toggle_fatura(fatura_id: int):
    fatura = Fatura.query.get_or_404(fatura_id)
    fatura.feito = not fatura.feito
    db.session.commit()
    return redirect(url_for("cartao.index"))

@cartao_bp.route("/<int:fatura_id>/excluir", methods=["POST"])
def excluir_fatura(fatura_id: int):
    fatura = Fatura.query.get_or_404(fatura_id)
    db.session.delete(fatura)
    db.session.commit()
    flash("Fatura excluída.", "success")
    return redirect(url_for("cartao.index"))