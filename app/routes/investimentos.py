# --- app/routes/investimentos.py ---
from __future__ import annotations

from datetime import datetime
from flask import Blueprint, flash, redirect, render_template, request, url_for

from app.models import Aporte, Resgate, db
from app.services.finance_engine import consolidado_anual, obter_ou_criar_config

investimentos_bp = Blueprint("investimentos", __name__)


def _parse_data(val: str | None):
    if not val:
        return datetime.today().date()
    for fmt in ("%Y-%m-%d", "%d/%m/%Y"):
        try:
            return datetime.strptime(val.strip(), fmt).date()
        except ValueError:
            continue
    return datetime.today().date()


def _parse_valor(val: str | None) -> float:
    if not val:
        return 0.0
    limpo = val.strip().replace("R$", "").replace(".", "").replace(",", ".")
    try:
        return float(limpo)
    except ValueError:
        return 0.0


@investimentos_bp.route("/")
def index():
    config = obter_ou_criar_config()
    ano = request.args.get("ano", type=int) or config.ano_referencia
    dados = consolidado_anual(ano)
    aportes = Aporte.query.order_by(Aporte.data_investimento.desc(), Aporte.id.desc()).limit(50).all()
    resgates = Resgate.query.order_by(Resgate.data_resgate.desc(), Resgate.id.desc()).limit(50).all()
    return render_template("investimentos.html", dados=dados, aportes=aportes, resgates=resgates)


@investimentos_bp.route("/aporte", methods=["POST"])
def criar_aporte():
    aporte = Aporte(
        descricao=(request.form.get("descricao") or "Aporte").strip(),
        ativo=(request.form.get("ativo") or "Reserva").strip(),
        data_investimento=_parse_data(request.form.get("data_investimento")),
        valor=_parse_valor(request.form.get("valor")),
        feito=request.form.get("feito") == "on",
    )
    db.session.add(aporte)
    db.session.commit()
    flash("Aporte registrado.", "success")
    return redirect(url_for("investimentos.index"))


@investimentos_bp.route("/aporte/<int:aporte_id>/toggle", methods=["POST"])
def toggle_aporte(aporte_id: int):
    aporte = Aporte.query.get_or_404(aporte_id)
    aporte.feito = not aporte.feito
    db.session.commit()
    return redirect(url_for("investimentos.index"))


@investimentos_bp.route("/resgate", methods=["POST"])
def criar_resgate():
    resgate = Resgate(
        tipo=(request.form.get("tipo") or "Reserva").strip(),
        data_resgate=_parse_data(request.form.get("data_resgate")),
        valor=_parse_valor(request.form.get("valor")),
        observacao=(request.form.get("observacao") or "").strip() or None,
    )
    db.session.add(resgate)
    db.session.commit()
    flash("Resgate registrado.", "success")
    return redirect(url_for("investimentos.index"))


@investimentos_bp.route("/aporte/<int:aporte_id>/excluir", methods=["POST"])
def excluir_aporte(aporte_id: int):
    aporte = Aporte.query.get_or_404(aporte_id)
    db.session.delete(aporte)
    db.session.commit()
    flash("Aporte excluído.", "success")
    return redirect(url_for("investimentos.index"))


@investimentos_bp.route("/resgate/<int:resgate_id>/excluir", methods=["POST"])
def excluir_resgate(resgate_id: int):
    resgate = Resgate.query.get_or_404(resgate_id)
    db.session.delete(resgate)
    db.session.commit()
    flash("Resgate excluído.", "success")
    return redirect(url_for("investimentos.index"))