"""Motor de regras financeiras e cálculos analíticos (réplica e evolução da planilha)."""

from __future__ import annotations

from datetime import date
from typing import Any

from sqlalchemy import func

from app.models import (
    Aporte,
    ContaConfig,
    DespesaFixa,
    Entrada,
    Fatura,
    Lancamento,
    Resgate,
    db,
)

NOMES_MESES = {
    1: "Janeiro",
    2: "Fevereiro",
    3: "Março",
    4: "Abril",
    5: "Maio",
    6: "Junho",
    7: "Julho",
    8: "Agosto",
    9: "Setembro",
    10: "Outubro",
    11: "Novembro",
    12: "Dezembro",
}

TRIMESTRES = {
    "1º Trimestre": [1, 2, 3],
    "2º Trimestre": [4, 5, 6],
    "3º Trimestre": [7, 8, 9],
    "4º Trimestre": [10, 11, 12],
}

SEMESTRES = {
    "1º Semestre": [1, 2, 3, 4, 5, 6],
    "2º Semestre": [7, 8, 9, 10, 11, 12],
}


def obter_ou_criar_config() -> ContaConfig:
    """Retorna o registo de configuração global ou cria o padrão inicial."""
    config = ContaConfig.query.first()
    if not config:
        config = ContaConfig(
            saldo_inicial=0.0,
            reserva_inicial=0.0,
            ano_referencia=date.today().year,
            mes_override=0,
            multiplicador_reserva=6.0,
            base_reserva="saida",
        )
        db.session.add(config)
        db.session.commit()
    return config


def _eh_credito(forma_pagamento: str | None) -> bool:
    return (forma_pagamento or "").strip().lower() in {
        "crédito",
        "credito",
        "cartão de crédito",
        "cartao de credito",
    }


def _normalizar_categoria(nome: str | None) -> str:
    limpo = (nome or "").strip()
    return limpo if limpo else "Sem categoria"


def _resumo_categorias_mes(ano: int, mes: int, fixas: list[DespesaFixa], lancs: list[Lancamento]) -> dict[str, float]:
    totais: dict[str, float] = {}

    for f in fixas:
        valor_mes = float(f.valor_mes(mes) or 0.0)
        if valor_mes <= 0:
            continue
        cat = _normalizar_categoria(f.categoria)
        totais[cat] = round(totais.get(cat, 0.0) + valor_mes, 2)

    for l in lancs:
        valor = float(l.valor or 0.0)
        if valor <= 0:
            continue
        cat = _normalizar_categoria(l.categoria)
        totais[cat] = round(totais.get(cat, 0.0) + valor, 2)

    return totais


def resumo_mes(ano: int, mes: int) -> dict[str, Any]:
    """Calcula Previsto, Realizado, Pendente, Aportes, Saldo e detalhamento por origem."""
    # 1. Entradas do mês/ano
    entradas_query = Entrada.query.filter(
        func.extract("year", Entrada.data_recebimento) == ano,
        func.extract("month", Entrada.data_recebimento) == mes,
    ).all()
    entrada_prevista = sum(float(e.valor or 0.0) for e in entradas_query)
    entrada_realizada = sum(float(e.valor or 0.0) for e in entradas_query if e.feito)
    entrada_pendente = max(entrada_prevista - entrada_realizada, 0.0)

    # 2. Despesas Fixas do mês/ano
    fixas = DespesaFixa.query.filter_by(ano=ano, ativa=True).all()
    fixa_total_mes = sum(f.valor_mes(mes) for f in fixas)
    fixa_sem_credito = sum(f.valor_mes(mes) for f in fixas if not _eh_credito(f.forma_pagamento))
    fixa_credito = sum(f.valor_mes(mes) for f in fixas if _eh_credito(f.forma_pagamento))
    fixa_realizada_caixa = sum(
        f.valor_mes(mes) for f in fixas if f.feito and not _eh_credito(f.forma_pagamento)
    )

    # 3. Lançamentos (ADICIONAL e VARIAVEL) filtrados por data_pagamento no mês/ano
    lancs = Lancamento.query.filter(
        func.extract("year", Lancamento.data_pagamento) == ano,
        func.extract("month", Lancamento.data_pagamento) == mes,
    ).all()

    adicionais = [l for l in lancs if (l.categoria_aba or "").upper() == "ADICIONAL"]
    variaveis = [l for l in lancs if (l.categoria_aba or "").upper() == "VARIAVEL"]

    adicional_total = sum(float(l.valor or 0.0) for l in adicionais)
    adicional_sem_credito = sum(float(l.valor or 0.0) for l in adicionais if not _eh_credito(l.forma_pagamento))
    adicional_credito = sum(float(l.valor or 0.0) for l in adicionais if _eh_credito(l.forma_pagamento))
    adicional_realizado_caixa = sum(
        float(l.valor or 0.0) for l in adicionais if l.feito and not _eh_credito(l.forma_pagamento)
    )

    variavel_total = sum(float(l.valor or 0.0) for l in variaveis)
    variavel_sem_credito = sum(float(l.valor or 0.0) for l in variaveis if not _eh_credito(l.forma_pagamento))
    variavel_credito = sum(float(l.valor or 0.0) for l in variaveis if _eh_credito(l.forma_pagamento))
    variavel_realizado_caixa = sum(
        float(l.valor or 0.0) for l in variaveis if l.feito and not _eh_credito(l.forma_pagamento)
    )

    # 4. Faturas do mês (vencimento no mês/ano)
    faturas = Fatura.query.filter(
        func.extract("year", Fatura.data_vencimento) == ano,
        func.extract("month", Fatura.data_vencimento) == mes,
    ).all()
    fatura_prevista = sum(float(ft.valor_fatura or 0.0) for ft in faturas)
    fatura_realizada = sum(float(ft.valor_fatura or 0.0) for ft in faturas if ft.feito)

    # Regra da planilha: saídas de caixa não duplicam itens pagos no crédito;
    # usam itens à vista + fatura (quando lançada) ou itens no crédito como referência.
    saidas_sem_credito_previstas = fixa_sem_credito + adicional_sem_credito + variavel_sem_credito
    saidas_no_credito_lancadas = fixa_credito + adicional_credito + variavel_credito

    saidas_previstas = saidas_sem_credito_previstas + (
        fatura_prevista if fatura_prevista > 0 else saidas_no_credito_lancadas
    )
    saidas_realizadas = fixa_realizada_caixa + adicional_realizado_caixa + variavel_realizado_caixa + fatura_realizada
    saidas_pendentes = max(saidas_previstas - saidas_realizadas, 0.0)

    # 5. Aportes do mês/ano
    aportes = Aporte.query.filter(
        func.extract("year", Aporte.data_investimento) == ano,
        func.extract("month", Aporte.data_investimento) == mes,
    ).all()
    aporte_previsto = sum(float(a.valor or 0.0) for a in aportes)
    aporte_realizado = sum(float(a.valor or 0.0) for a in aportes if a.feito)
    aporte_pendente = max(aporte_previsto - aporte_realizado, 0.0)

    # 6. Saldos
    saldo_previsto = entrada_prevista - (saidas_previstas + aporte_previsto)
    saldo_realizado = entrada_realizada - (saidas_realizadas + aporte_realizado)
    percentual_aporte = (aporte_realizado / entrada_realizada * 100.0) if entrada_realizada > 0 else 0.0

    # 7. Gastos por categoria no mês (fixas + lançamentos)
    categorias_mes_map = _resumo_categorias_mes(ano, mes, fixas, lancs)
    total_categorias_mes = round(sum(categorias_mes_map.values()), 2)
    categorias_mes_lista = [
        {
            "categoria": cat,
            "valor": round(val, 2),
            "pct": round((val / total_categorias_mes) * 100.0, 1) if total_categorias_mes > 0 else 0.0,
        }
        for cat, val in sorted(categorias_mes_map.items(), key=lambda item: item[1], reverse=True)
    ]

    return {
        "ano": ano,
        "mes": mes,
        "nome_mes": NOMES_MESES.get(mes, str(mes)),
        "entrada": {
            "previsto": round(entrada_prevista, 2),
            "realizado": round(entrada_realizada, 2),
            "pendente": round(entrada_pendente, 2),
        },
        "saida": {
            "previsto": round(saidas_previstas, 2),
            "realizado": round(saidas_realizadas, 2),
            "pendente": round(saidas_pendentes, 2),
            "por_tipo": {
                "fixa": round(fixa_total_mes, 2),
                "adicional": round(adicional_total, 2),
                "variavel": round(variavel_total, 2),
                "fatura": round(fatura_prevista, 2),
            },
            "credito_lancado": round(saidas_no_credito_lancadas, 2),
            "fatura_lancada": round(fatura_prevista, 2),
            "diferenca_fatura": round(fatura_prevista - saidas_no_credito_lancadas, 2),
        },
        "aporte": {
            "previsto": round(aporte_previsto, 2),
            "realizado": round(aporte_realizado, 2),
            "pendente": round(aporte_pendente, 2),
            "percentual_sobre_entrada": round(percentual_aporte, 2),
        },
        "saldo": {
            "previsto": round(saldo_previsto, 2),
            "realizado": round(saldo_realizado, 2),
        },
        "categorias": {
            "total": total_categorias_mes,
            "itens": categorias_mes_lista,
        },
    }


def consolidado_anual(ano: int) -> dict[str, Any]:
    """Gera a matriz mensal (Jan–Dez), totais, médias, trimestres, semestres e reserva."""
    config = obter_ou_criar_config()
    mes_foco = config.mes_efetivo()

    meses = [resumo_mes(ano, m) for m in range(1, 13)]

    total_entrada = round(sum(m["entrada"]["realizado"] for m in meses), 2)
    total_saida = round(sum(m["saida"]["realizado"] for m in meses), 2)
    total_aporte = round(sum(m["aporte"]["realizado"] for m in meses), 2)

    total_entrada_prev = round(sum(m["entrada"]["previsto"] for m in meses), 2)
    total_saida_prev = round(sum(m["saida"]["previsto"] for m in meses), 2)
    total_aporte_prev = round(sum(m["aporte"]["previsto"] for m in meses), 2)

    # Saldo acumulado de conta disponível e reserva de emergência
    aportes_reserva = (
        db.session.query(func.coalesce(func.sum(Aporte.valor), 0.0))
        .filter(Aporte.feito.is_(True), func.lower(Aporte.ativo) == "reserva")
        .scalar()
    )
    resgates_reserva = (
        db.session.query(func.coalesce(func.sum(Resgate.valor), 0.0))
        .filter(func.lower(Resgate.tipo) == "reserva")
        .scalar()
    )
    resgates_outros = (
        db.session.query(func.coalesce(func.sum(Resgate.valor), 0.0))
        .filter(func.lower(Resgate.tipo) != "reserva")
        .scalar()
    )

    reserva_atual = round(
        float(config.reserva_inicial or 0.0) + float(aportes_reserva or 0.0) - float(resgates_reserva or 0.0),
        2,
    )
    saldo_disponivel = round(
        float(config.saldo_inicial or 0.0)
        + total_entrada
        - total_saida
        - total_aporte
        + float(resgates_reserva or 0.0)
        + float(resgates_outros or 0.0),
        2,
    )

    # Médias mensais (considerando meses com movimentação ou 12 meses)
    meses_ativos = [m for m in meses if m["saida"]["realizado"] > 0 or m["entrada"]["realizado"] > 0]
    divisor = len(meses_ativos) if meses_ativos else 12

    media_saida = round(total_saida / divisor, 2)
    media_fixa = round(sum(m["saida"]["por_tipo"]["fixa"] for m in meses) / divisor, 2)
    media_entrada = round(total_entrada / divisor, 2)
    media_aporte = round(total_aporte / divisor, 2)

    base_valor = media_fixa if (config.base_reserva or "").lower() == "fixa" else media_saida
    objetivo_reserva = round(base_valor * float(config.multiplicador_reserva or 6.0), 2)
    falta_reserva = round(max(objetivo_reserva - reserva_atual, 0.0), 2)
    progresso_reserva_pct = round(
        min((reserva_atual / objetivo_reserva) * 100.0, 100.0), 2
    ) if objetivo_reserva > 0 else 0.0

    # Consolidado anual por categoria
    cat_ano_map: dict[str, float] = {}
    for m in meses:
        for item in m.get("categorias", {}).get("itens", []):
            cat_nome = item["categoria"]
            cat_ano_map[cat_nome] = round(cat_ano_map.get(cat_nome, 0.0) + float(item["valor"] or 0.0), 2)

    total_categorias_ano = round(sum(cat_ano_map.values()), 2)
    categorias_ano_lista = [
        {
            "categoria": cat,
            "valor": round(val, 2),
            "pct": round((val / total_categorias_ano) * 100.0, 1) if total_categorias_ano > 0 else 0.0,
        }
        for cat, val in sorted(cat_ano_map.items(), key=lambda item: item[1], reverse=True)
    ]

    # Trimestres e Semestres
    trimestres_resumo = {}
    for nome, lista_meses in TRIMESTRES.items():
        subset = [meses[idx - 1] for idx in lista_meses]
        trimestres_resumo[nome] = {
            "entrada": round(sum(x["entrada"]["realizado"] for x in subset), 2),
            "saida": round(sum(x["saida"]["realizado"] for x in subset), 2),
            "aporte": round(sum(x["aporte"]["realizado"] for x in subset), 2),
        }

    semestres_resumo = {}
    for nome, lista_meses in SEMESTRES.items():
        subset = [meses[idx - 1] for idx in lista_meses]
        semestres_resumo[nome] = {
            "entrada": round(sum(x["entrada"]["realizado"] for x in subset), 2),
            "saida": round(sum(x["saida"]["realizado"] for x in subset), 2),
            "aporte": round(sum(x["aporte"]["realizado"] for x in subset), 2),
        }

    mes_atual_dados = meses[mes_foco - 1]

    return {
        "ano": ano,
        "mes_foco": mes_foco,
        "nome_mes_foco": NOMES_MESES.get(mes_foco, str(mes_foco)),
        "mes_atual": mes_atual_dados,
        "meses": meses,
        "categorias_mes": mes_atual_dados.get("categorias", {"total": 0.0, "itens": []}),
        "categorias_ano": {
            "total": total_categorias_ano,
            "itens": categorias_ano_lista,
        },
        "totais_realizados": {
            "entrada": total_entrada,
            "saida": total_saida,
            "aporte": total_aporte,
            "saldo_anual": round(total_entrada - (total_saida + total_aporte), 2),
        },
        "totais_previstos": {
            "entrada": total_entrada_prev,
            "saida": total_saida_prev,
            "aporte": total_aporte_prev,
            "saldo_anual": round(total_entrada_prev - (total_saida_prev + total_aporte_prev), 2),
        },
        "saldos": {
            "saldo_disponivel": saldo_disponivel,
            "reserva_atual": reserva_atual,
            "patrimonio_liquido_visivel": round(saldo_disponivel + reserva_atual, 2),
        },
        "medias": {
            "entrada": media_entrada,
            "saida": media_saida,
            "fixa": media_fixa,
            "aporte": media_aporte,
        },
        "reserva_emergencia": {
            "base": config.base_reserva,
            "multiplicador": float(config.multiplicador_reserva or 6.0),
            "valor_base_mensal": base_valor,
            "objetivo": objetivo_reserva,
            "atual": reserva_atual,
            "falta": falta_reserva,
            "progresso_pct": progresso_reserva_pct,
        },
        "trimestres": trimestres_resumo,
        "semestres": semestres_resumo,
    }