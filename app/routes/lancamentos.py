"""Rotas para Entradas, Despesas Fixas e Lançamentos (Adicionais e Variáveis)."""

from __future__ import annotations

from datetime import datetime
from flask import Blueprint, flash, redirect, render_template, request, url_for

from app.models import Categoria, DespesaFixa, Entrada, Lancamento, db
from app.services.finance_engine import obter_ou_criar_config

lancamentos_bp = Blueprint("lancamentos", __name__)

PADROES_FIXAS: list[dict[str, object]] = [
    {"descricao": "Escola Enzo - Desconto", "valor": 658.90, "forma_pagamento": "Débito", "categoria": "Educação"},
    {"descricao": "Escola Enzo", "valor": 725.00, "forma_pagamento": "Débito", "categoria": "Educação"},
    {"descricao": "Escola Graziela", "valor": 500.00, "forma_pagamento": "Débito", "categoria": "Educação"},
    {"descricao": "Aluguel", "valor": 2500.00, "forma_pagamento": "Pix", "categoria": "Moradia"},
    {"descricao": "Celular VIVO", "valor": 130.00, "forma_pagamento": "Débito", "categoria": "Conectividade e Serviços"},
    {"descricao": "Internet Fibra Chegou", "valor": 80.00, "forma_pagamento": "Pix", "categoria": "Conectividade e Serviços"},
    {"descricao": "Internet TIM", "valor": 109.99, "forma_pagamento": "Débito", "categoria": "Conectividade e Serviços"},
    {"descricao": "Santander - Pacote administrativo", "valor": 66.97, "forma_pagamento": "Débito", "categoria": "Conectividade e Serviços"},
]

PADROES_VARIAVEIS: list[dict[str, object]] = [
    {"descricao": "Condomínio Gruvi - Itaquera", "valor": 0.0, "forma_pagamento": "Pix", "categoria": "Moradia"},
    {"descricao": "Luz", "valor": 0.0, "forma_pagamento": "Pix", "categoria": "Moradia"},
    {"descricao": "Água", "valor": 0.0, "forma_pagamento": "Pix", "categoria": "Moradia"},
    {"descricao": "Cartão de crédito - Bradesco", "valor": 0.0, "forma_pagamento": "Pix", "categoria": "Cartão de Crédito"},
    {"descricao": "Cartão de crédito - Santander", "valor": 0.0, "forma_pagamento": "Pix", "categoria": "Cartão de Crédito"},
    {"descricao": "Compra do mês (Mercado)", "valor": 0.0, "forma_pagamento": "Pix", "categoria": "Alimentação"},
]


def _parse_data(valor_str: str | None):
    if not valor_str:
        return datetime.today().date()
    for fmt in ("%Y-%m-%d", "%d/%m/%Y"):
        try:
            return datetime.strptime(valor_str.strip(), fmt).date()
        except ValueError:
            continue
    return datetime.today().date()


def _parse_valor(valor_str: str | None) -> float:
    if not valor_str:
        return 0.0
    limpo = valor_str.strip().replace("R$", "").replace(".", "").replace(",", ".")
    try:
        return float(limpo)
    except ValueError:
        return 0.0


def _garantir_categoria_existe(nome_cat: str | None) -> str | None:
    limpo = (nome_cat or "").strip()
    if not limpo:
        return None
    existente = Categoria.query.filter(db.func.lower(Categoria.nome) == limpo.lower()).first()
    if existente:
        if not existente.ativa:
            existente.ativa = True
        return existente.nome
    nova = Categoria(nome=limpo, ativa=True)
    db.session.add(nova)
    return limpo


def _montar_sugestoes_lancamentos(lancamentos_recentes: list[Lancamento]):
    presets: dict[str, dict[str, object]] = {}

    for item in PADROES_VARIAVEIS:
        desc = str(item["descricao"])
        presets[desc] = {
            "valor": float(item["valor"] or 0.0),
            "forma_pagamento": str(item["forma_pagamento"] or "Pix"),
            "categoria": str(item.get("categoria") or ""),
        }

    for l in lancamentos_recentes:
        desc = (l.descricao or "").strip()
        if not desc:
            continue
        if desc not in presets:
            presets[desc] = {
                "valor": float(l.valor or 0.0),
                "forma_pagamento": l.forma_pagamento or "Pix",
                "categoria": l.categoria or "",
            }
        else:
            if float(presets[desc]["valor"] or 0.0) == 0.0 and float(l.valor or 0.0) > 0.0:
                presets[desc]["valor"] = float(l.valor or 0.0)
            if l.categoria:
                presets[desc]["categoria"] = l.categoria

    sugestoes = sorted(presets.keys(), key=lambda s: s.lower())
    return sugestoes, presets


def _montar_sugestoes_fixas(fixas_atuais: list[DespesaFixa], mes_ref: int):
    presets: dict[str, dict[str, object]] = {}

    for item in PADROES_FIXAS:
        desc = str(item["descricao"])
        presets[desc] = {
            "valor": float(item["valor"] or 0.0),
            "forma_pagamento": str(item["forma_pagamento"] or "Débito"),
            "categoria": str(item.get("categoria") or ""),
        }

    for f in fixas_atuais:
        desc = (f.descricao or "").strip()
        if not desc:
            continue
        valor_mes = float(f.valor_mes(mes_ref) or 0.0)
        if valor_mes == 0.0:
            valor_mes = float(f.total_ano() / 12.0) if f.total_ano() > 0 else 0.0
        presets[desc] = {
            "valor": valor_mes,
            "forma_pagamento": f.forma_pagamento or "Débito",
            "categoria": f.categoria or str(presets.get(desc, {}).get("categoria") or ""),
        }

    sugestoes = sorted(presets.keys(), key=lambda s: s.lower())
    return sugestoes, presets


@lancamentos_bp.route("/")
def listar():
    config = obter_ou_criar_config()
    ano = request.args.get("ano", type=int) or config.ano_referencia
    mes_ref = config.mes_efetivo()

    categorias = Categoria.query.filter_by(ativa=True).order_by(Categoria.nome.asc()).all()
    entradas = Entrada.query.order_by(Entrada.data_recebimento.desc(), Entrada.id.desc()).limit(50).all()
    fixas = DespesaFixa.query.filter_by(ano=ano, ativa=True).order_by(DespesaFixa.dia_vencimento.asc(), DespesaFixa.id.asc()).all()
    lancamentos = Lancamento.query.order_by(Lancamento.data_pagamento.desc(), Lancamento.id.desc()).limit(100).all()

    sugestoes_descricao, presets_lancamentos = _montar_sugestoes_lancamentos(lancamentos)
    sugestoes_fixas, presets_fixas = _montar_sugestoes_fixas(fixas, mes_ref)

    return render_template(
        "lancamentos.html",
        ano=ano,
        categorias=categorias,
        entradas=entradas,
        fixas=fixas,
        lancamentos=lancamentos,
        sugestoes_descricao=sugestoes_descricao,
        presets_lancamentos=presets_lancamentos,
        sugestoes_fixas=sugestoes_fixas,
        presets_fixas=presets_fixas,
    )


@lancamentos_bp.route("/categoria", methods=["POST"])
def criar_categoria():
    nome = (request.form.get("nome") or "").strip()
    if not nome:
        flash("Informe um nome para a categoria.", "warning")
        return redirect(url_for("lancamentos.listar"))

    existente = Categoria.query.filter(db.func.lower(Categoria.nome) == nome.lower()).first()
    if existente:
        existente.ativa = True
        db.session.commit()
        flash(f"Categoria '{existente.nome}' já existia e foi ativada.", "info")
    else:
        db.session.add(Categoria(nome=nome, ativa=True))
        db.session.commit()
        flash(f"Categoria '{nome}' cadastrada.", "success")

    return redirect(url_for("lancamentos.listar"))


@lancamentos_bp.route("/entrada", methods=["POST"])
def criar_entrada():
    nova = Entrada(
        descricao=(request.form.get("descricao") or "Receita").strip(),
        origem=(request.form.get("origem") or "").strip() or None,
        tipo_renda=(request.form.get("tipo_renda") or "Renda Trabalho").strip(),
        data_recebimento=_parse_data(request.form.get("data_recebimento")),
        valor=_parse_valor(request.form.get("valor")),
        feito=request.form.get("feito") == "on",
    )
    db.session.add(nova)
    db.session.commit()
    flash("Entrada registrada.", "success")
    return redirect(url_for("lancamentos.listar"))


@lancamentos_bp.route("/entrada/<int:item_id>/toggle", methods=["POST"])
def toggle_entrada(item_id: int):
    item = Entrada.query.get_or_404(item_id)
    item.feito = not item.feito
    db.session.commit()
    return redirect(url_for("lancamentos.listar"))


@lancamentos_bp.route("/item", methods=["POST"])
def criar_lancamento():
    cat = (request.form.get("categoria_aba") or "VARIAVEL").strip().upper()
    if cat not in {"ADICIONAL", "VARIAVEL"}:
        cat = "VARIAVEL"

    categoria_nome = _garantir_categoria_existe(request.form.get("categoria"))

    novo = Lancamento(
        categoria_aba=cat,
        categoria=categoria_nome,
        descricao=(request.form.get("descricao") or "Despesa").strip(),
        destino=(request.form.get("destino") or "").strip() or None,
        forma_pagamento=(request.form.get("forma_pagamento") or "Pix").strip(),
        data_compra=_parse_data(request.form.get("data_compra")),
        data_pagamento=_parse_data(request.form.get("data_pagamento") or request.form.get("data_compra")),
        valor=_parse_valor(request.form.get("valor")),
        feito=request.form.get("feito") == "on",
    )
    db.session.add(novo)
    db.session.commit()
    flash(f"Lançamento ({cat.lower()}) adicionado.", "success")
    return redirect(url_for("lancamentos.listar"))


@lancamentos_bp.route("/item/<int:item_id>/toggle", methods=["POST"])
def toggle_lancamento(item_id: int):
    item = Lancamento.query.get_or_404(item_id)
    item.feito = not item.feito
    db.session.commit()
    return redirect(url_for("lancamentos.listar"))


@lancamentos_bp.route("/fixa", methods=["POST"])
def criar_fixa():
    config = obter_ou_criar_config()
    ano = request.form.get("ano", type=int) or config.ano_referencia
    valor_base = _parse_valor(request.form.get("valor_mensal"))
    dia = max(1, min(31, request.form.get("dia_vencimento", type=int) or 1))
    categoria_nome = _garantir_categoria_existe(request.form.get("categoria"))

    fixa = DespesaFixa(
        descricao=(request.form.get("descricao") or "Despesa Fixa").strip(),
        categoria=categoria_nome,
        dia_vencimento=dia,
        forma_pagamento=(request.form.get("forma_pagamento") or "Débito").strip(),
        feito=request.form.get("feito") == "on",
        ano=ano,
        m01=valor_base, m02=valor_base, m03=valor_base, m04=valor_base,
        m05=valor_base, m06=valor_base, m07=valor_base, m08=valor_base,
        m09=valor_base, m10=valor_base, m11=valor_base, m12=valor_base,
        ativa=True,
    )
    db.session.add(fixa)
    db.session.commit()
    flash("Despesa fixa criada para o ano.", "success")
    return redirect(url_for("lancamentos.listar", ano=ano))


@lancamentos_bp.route("/fixa/<int:fixa_id>/mes", methods=["POST"])
def atualizar_fixa_mes(fixa_id: int):
    fixa = DespesaFixa.query.get_or_404(fixa_id)
    mes = request.form.get("mes", type=int) or 1
    valor = _parse_valor(request.form.get("valor"))
    fixa.set_valor_mes(mes, valor)
    db.session.commit()
    flash(f"Valor de {fixa.descricao} atualizado para o mês {mes:02d}.", "success")
    return redirect(url_for("lancamentos.listar", ano=fixa.ano))


@lancamentos_bp.route("/fixa/<int:fixa_id>/toggle", methods=["POST"])
def toggle_fixa(fixa_id: int):
    fixa = DespesaFixa.query.get_or_404(fixa_id)
    fixa.feito = not fixa.feito
    db.session.commit()
    return redirect(url_for("lancamentos.listar", ano=fixa.ano))


@lancamentos_bp.route("/entrada/<int:item_id>/excluir", methods=["POST"])
def excluir_entrada(item_id: int):
    item = Entrada.query.get_or_404(item_id)
    db.session.delete(item)
    db.session.commit()
    flash("Entrada excluída.", "success")
    return redirect(url_for("lancamentos.listar"))


@lancamentos_bp.route("/item/<int:item_id>/excluir", methods=["POST"])
def excluir_lancamento(item_id: int):
    item = Lancamento.query.get_or_404(item_id)
    db.session.delete(item)
    db.session.commit()
    flash("Despesa excluída.", "success")
    return redirect(url_for("lancamentos.listar"))


@lancamentos_bp.route("/fixa/<int:fixa_id>/excluir", methods=["POST"])
def excluir_fixa(fixa_id: int):
    fixa = DespesaFixa.query.get_or_404(fixa_id)
    ano = fixa.ano
    db.session.delete(fixa)
    db.session.commit()
    flash("Despesa fixa excluída.", "success")
    return redirect(url_for("lancamentos.listar", ano=ano))

@lancamentos_bp.route("/entrada/<int:item_id>/editar", methods=["POST"])
def editar_entrada(item_id: int):
    item = Entrada.query.get_or_404(item_id)
    item.descricao = (request.form.get("descricao") or item.descricao or "Receita").strip()
    origem = (request.form.get("origem") or "").strip()
    item.origem = origem or None
    item.tipo_renda = (request.form.get("tipo_renda") or item.tipo_renda or "Renda Trabalho").strip()
    data_rec = _parse_data(request.form.get("data_recebimento"))
    if data_rec:
        item.data_recebimento = data_rec
    item.valor = _parse_valor(request.form.get("valor"))
    item.feito = request.form.get("feito") == "on"
    db.session.commit()
    flash("Entrada atualizada.", "success")
    return redirect(url_for("lancamentos.listar"))


@lancamentos_bp.route("/item/<int:item_id>/editar", methods=["POST"])
def editar_lancamento(item_id: int):
    item = Lancamento.query.get_or_404(item_id)
    cat_aba = (request.form.get("categoria_aba") or item.categoria_aba or "VARIAVEL").strip().upper()
    if cat_aba not in {"ADICIONAL", "VARIAVEL"}:
        cat_aba = "VARIAVEL"

    item.categoria_aba = cat_aba
    item.categoria = _garantir_categoria_existe(request.form.get("categoria"))
    item.descricao = (request.form.get("descricao") or item.descricao or "Despesa").strip()
    destino = (request.form.get("destino") or "").strip()
    item.destino = destino or None
    item.forma_pagamento = (request.form.get("forma_pagamento") or item.forma_pagamento or "Pix").strip()

    dt_compra = _parse_data(request.form.get("data_compra"))
    if dt_compra:
        item.data_compra = dt_compra
    dt_pag = _parse_data(request.form.get("data_pagamento") or request.form.get("data_compra"))
    if dt_pag:
        item.data_pagamento = dt_pag

    item.valor = _parse_valor(request.form.get("valor"))
    item.feito = request.form.get("feito") == "on"
    db.session.commit()
    flash("Despesa atualizada.", "success")
    return redirect(url_for("lancamentos.listar"))


@lancamentos_bp.route("/fixa/<int:fixa_id>/editar", methods=["POST"])
def editar_fixa(fixa_id: int):
    fixa = DespesaFixa.query.get_or_404(fixa_id)
    fixa.descricao = (request.form.get("descricao") or fixa.descricao or "Despesa Fixa").strip()
    fixa.categoria = _garantir_categoria_existe(request.form.get("categoria"))
    dia = request.form.get("dia_vencimento", type=int)
    if dia:
        fixa.dia_vencimento = max(1, min(31, dia))
    fixa.forma_pagamento = (request.form.get("forma_pagamento") or fixa.forma_pagamento or "Débito").strip()
    fixa.feito = request.form.get("feito") == "on"

    raw_valor = (request.form.get("valor_mensal") or "").strip()
    if raw_valor:
        novo_valor = _parse_valor(raw_valor)
        for m in range(1, 13):
            fixa.set_valor_mes(m, novo_valor)

    db.session.commit()
    flash("Despesa fixa atualizada.", "success")
    return redirect(url_for("lancamentos.listar", ano=fixa.ano))
