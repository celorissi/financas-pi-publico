"""Rotas para exportar backup JSON, importar/restaurar dados e zerar o banco."""

from __future__ import annotations

import json
from datetime import datetime
from flask import Blueprint, Response, flash, redirect, request, url_for

from app.models import Categoria, db
from app.services.backup_service import (
    exportar_dados_dict,
    importar_dados_dict,
    zerar_dados_financeiros,
)

backup_bp = Blueprint("backup", __name__)


@backup_bp.get("/exportar")
def exportar_json():
    dados = exportar_dados_dict()
    if isinstance(dados, dict) and "categorias" not in dados:
        cats = Categoria.query.filter_by(ativa=True).order_by(Categoria.nome.asc()).all()
        dados["categorias"] = [c.nome for c in cats]

    nome_arquivo = f"financas-pi-backup-{datetime.now().strftime('%Y%m%d-%H%M%S')}.json"
    conteudo = json.dumps(dados, ensure_ascii=False, indent=2)
    return Response(
        conteudo,
        mimetype="application/json; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{nome_arquivo}"'},
    )


@backup_bp.post("/importar")
def importar_json():
    arquivo = request.files.get("arquivo_json")
    if not arquivo or not arquivo.filename:
        flash("Selecione um arquivo .json de backup antes de importar.", "warning")
        return redirect(url_for("dashboard.index"))

    substituir = request.form.get("substituir") == "on"

    try:
        raw_text = arquivo.read().decode("utf-8")
        payload = json.loads(raw_text)
        resumo = importar_dados_dict(payload, substituir=substituir)

        if isinstance(payload, dict) and isinstance(payload.get("categorias"), list):
            existentes = {c.nome.strip().lower(): c for c in Categoria.query.all()}
            for item in payload["categorias"]:
                nome = str(item or "").strip()
                if not nome:
                    continue
                chave = nome.lower()
                if chave not in existentes:
                    db.session.add(Categoria(nome=nome, ativa=True))
                else:
                    existentes[chave].ativa = True
            db.session.commit()
    except Exception as exc:
        flash(f"Falha ao importar backup: {exc}", "warning")
        return redirect(url_for("dashboard.index"))

    modo = "substituindo os dados anteriores" if substituir else "adicionando aos dados atuais"
    flash(
        f"Backup importado ({modo}): "
        f"{resumo['entradas']} entradas, {resumo['despesas_fixas']} fixas, "
        f"{resumo['lancamentos']} lançamentos, {resumo['aportes']} aportes, "
        f"{resumo['faturas']} faturas e {resumo['resgates']} resgates.",
        "success",
    )
    return redirect(url_for("dashboard.index"))


@backup_bp.post("/zerar")
def zerar_dados():
    confirmacao = (request.form.get("confirmacao") or "").strip().upper()
    if confirmacao != "ZERAR":
        flash("Digite ZERAR no campo de confirmação para apagar os dados financeiros.", "warning")
        return redirect(url_for("dashboard.index"))

    try:
        zerar_dados_financeiros()
    except Exception as exc:
        flash(f"Falha ao zerar os dados: {exc}", "warning")
        return redirect(url_for("dashboard.index"))

    flash("Todos os dados financeiros foram apagados e a conta voltou ao estado inicial.", "success")
    return redirect(url_for("dashboard.index"))
