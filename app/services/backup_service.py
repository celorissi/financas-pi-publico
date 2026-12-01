"""Serviço de backup (exportação e restauração em JSON) do banco financeiro."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any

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


def _fmt_date(d: date | None) -> str | None:
    return d.isoformat() if d else None


def _parse_date(val: str | None) -> date | None:
    if not val:
        return None
    if isinstance(val, date) and not isinstance(val, datetime):
        return val
    try:
        return date.fromisoformat(str(val)[:10])
    except ValueError:
        return None


def exportar_dados_dict() -> dict[str, Any]:
    """Exporta configurações e todos os registros das tabelas para um dicionário."""
    config = ContaConfig.query.first()
    config_data = None
    if config:
        config_data = {
            "saldo_inicial": float(config.saldo_inicial or 0.0),
            "reserva_inicial": float(config.reserva_inicial or 0.0),
            "ano_referencia": int(config.ano_referencia or date.today().year),
            "mes_override": int(config.mes_override or 0),
            "multiplicador_reserva": float(config.multiplicador_reserva or 6.0),
            "base_reserva": config.base_reserva or "saida",
        }

    entradas = [
        {
            "descricao": e.descricao,
            "origem": e.origem,
            "tipo_renda": e.tipo_renda,
            "data_recebimento": _fmt_date(e.data_recebimento),
            "valor": float(e.valor or 0.0),
            "feito": bool(e.feito),
        }
        for e in Entrada.query.order_by(Entrada.id.asc()).all()
    ]

    fixas = [
        {
            "descricao": f.descricao,
            "dia_vencimento": int(f.dia_vencimento or 1),
            "forma_pagamento": f.forma_pagamento,
            "feito": bool(f.feito),
            "ano": int(f.ano or date.today().year),
            "meses": [float(f.valor_mes(m)) for m in range(1, 13)],
            "ativa": bool(f.ativa),
        }
        for f in DespesaFixa.query.order_by(DespesaFixa.id.asc()).all()
    ]

    lancamentos = [
        {
            "categoria_aba": l.categoria_aba,
            "descricao": l.descricao,
            "destino": l.destino,
            "forma_pagamento": l.forma_pagamento,
            "data_compra": _fmt_date(l.data_compra),
            "data_pagamento": _fmt_date(l.data_pagamento),
            "valor": float(l.valor or 0.0),
            "feito": bool(l.feito),
        }
        for l in Lancamento.query.order_by(Lancamento.id.asc()).all()
    ]

    aportes = [
        {
            "descricao": a.descricao,
            "ativo": a.ativo,
            "data_investimento": _fmt_date(a.data_investimento),
            "valor": float(a.valor or 0.0),
            "feito": bool(a.feito),
        }
        for a in Aporte.query.order_by(Aporte.id.asc()).all()
    ]

    faturas = [
        {
            "descricao": ft.descricao,
            "destino": ft.destino,
            "data_fechamento": _fmt_date(ft.data_fechamento),
            "data_vencimento": _fmt_date(ft.data_vencimento),
            "data_pagamento": _fmt_date(ft.data_pagamento),
            "valor_fatura": float(ft.valor_fatura or 0.0),
            "feito": bool(ft.feito),
        }
        for ft in Fatura.query.order_by(Fatura.id.asc()).all()
    ]

    resgates = [
        {
            "tipo": r.tipo,
            "data_resgate": _fmt_date(r.data_resgate),
            "valor": float(r.valor or 0.0),
            "observacao": r.observacao,
        }
        for r in Resgate.query.order_by(Resgate.id.asc()).all()
    ]

    return {
        "schema_version": 1,
        "exported_at": datetime.now().isoformat(timespec="seconds"),
        "config": config_data,
        "entradas": entradas,
        "despesas_fixas": fixas,
        "lancamentos": lancamentos,
        "aportes": aportes,
        "faturas": faturas,
        "resgates": resgates,
    }


def importar_dados_dict(payload: dict[str, Any], substituir: bool = False) -> dict[str, int]:
    """Restaura dados de um dicionário JSON. Se substituir=True, limpa tabelas antes."""
    if not isinstance(payload, dict) or "schema_version" not in payload:
        raise ValueError("Arquivo de backup inválido ou sem schema_version.")

    if substituir:
        Resgate.query.delete()
        Fatura.query.delete()
        Aporte.query.delete()
        Lancamento.query.delete()
        DespesaFixa.query.delete()
        Entrada.query.delete()
        ContaConfig.query.delete()
        db.session.flush()

    cfg_raw = payload.get("config")
    if isinstance(cfg_raw, dict):
        config = ContaConfig.query.first()
        if not config:
            config = ContaConfig()
            db.session.add(config)
        config.saldo_inicial = float(cfg_raw.get("saldo_inicial", 0.0) or 0.0)
        config.reserva_inicial = float(cfg_raw.get("reserva_inicial", 0.0) or 0.0)
        config.ano_referencia = int(cfg_raw.get("ano_referencia", date.today().year) or date.today().year)
        config.mes_override = int(cfg_raw.get("mes_override", 0) or 0)
        config.multiplicador_reserva = float(cfg_raw.get("multiplicador_reserva", 6.0) or 6.0)
        config.base_reserva = str(cfg_raw.get("base_reserva") or "saida")

    contadores = {
        "entradas": 0,
        "despesas_fixas": 0,
        "lancamentos": 0,
        "aportes": 0,
        "faturas": 0,
        "resgates": 0,
    }

    for item in payload.get("entradas") or []:
        db.session.add(
            Entrada(
                descricao=str(item.get("descricao") or "Receita").strip(),
                origem=item.get("origem"),
                tipo_renda=str(item.get("tipo_renda") or "Renda Trabalho"),
                data_recebimento=_parse_date(item.get("data_recebimento")) or date.today(),
                valor=float(item.get("valor", 0.0) or 0.0),
                feito=bool(item.get("feito", False)),
            )
        )
        contadores["entradas"] += 1

    for item in payload.get("despesas_fixas") or []:
        meses_vals = item.get("meses") or [0.0] * 12
        fixa = DespesaFixa(
            descricao=str(item.get("descricao") or "Despesa Fixa").strip(),
            dia_vencimento=int(item.get("dia_vencimento", 1) or 1),
            forma_pagamento=str(item.get("forma_pagamento") or "Débito"),
            feito=bool(item.get("feito", False)),
            ano=int(item.get("ano", date.today().year) or date.today().year),
            ativa=bool(item.get("ativa", True)),
        )
        for idx in range(12):
            val = float(meses_vals[idx] if idx < len(meses_vals) else 0.0)
            fixa.set_valor_mes(idx + 1, val)
        db.session.add(fixa)
        contadores["despesas_fixas"] += 1

    for item in payload.get("lancamentos") or []:
        cat = str(item.get("categoria_aba") or "VARIAVEL").upper()
        if cat not in {"ADICIONAL", "VARIAVEL"}:
            cat = "VARIAVEL"
        db.session.add(
            Lancamento(
                categoria_aba=cat,
                descricao=str(item.get("descricao") or "Despesa").strip(),
                destino=item.get("destino"),
                forma_pagamento=str(item.get("forma_pagamento") or "Pix"),
                data_compra=_parse_date(item.get("data_compra")) or date.today(),
                data_pagamento=_parse_date(item.get("data_pagamento")) or date.today(),
                valor=float(item.get("valor", 0.0) or 0.0),
                feito=bool(item.get("feito", False)),
            )
        )
        contadores["lancamentos"] += 1

    for item in payload.get("aportes") or []:
        db.session.add(
            Aporte(
                descricao=str(item.get("descricao") or "Aporte").strip(),
                ativo=str(item.get("ativo") or "Reserva"),
                data_investimento=_parse_date(item.get("data_investimento")) or date.today(),
                valor=float(item.get("valor", 0.0) or 0.0),
                feito=bool(item.get("feito", False)),
            )
        )
        contadores["aportes"] += 1

    for item in payload.get("faturas") or []:
        db.session.add(
            Fatura(
                descricao=str(item.get("descricao") or "Fatura").strip(),
                destino=item.get("destino"),
                data_fechamento=_parse_date(item.get("data_fechamento")),
                data_vencimento=_parse_date(item.get("data_vencimento")) or date.today(),
                data_pagamento=_parse_date(item.get("data_pagamento")),
                valor_fatura=float(item.get("valor_fatura", 0.0) or 0.0),
                feito=bool(item.get("feito", False)),
            )
        )
        contadores["faturas"] += 1

    for item in payload.get("resgates") or []:
        db.session.add(
            Resgate(
                tipo=str(item.get("tipo") or "Reserva"),
                data_resgate=_parse_date(item.get("data_resgate")) or date.today(),
                valor=float(item.get("valor", 0.0) or 0.0),
                observacao=item.get("observacao"),
            )
        )
        contadores["resgates"] += 1

    db.session.commit()
    return contadores

def zerar_dados_financeiros() -> dict[str, int]:
    """Apaga todos os registros financeiros e restaura a configuração inicial zerada."""
    try:
        totais = {
            "resgates": Resgate.query.delete(),
            "faturas": Fatura.query.delete(),
            "aportes": Aporte.query.delete(),
            "lancamentos": Lancamento.query.delete(),
            "despesas_fixas": DespesaFixa.query.delete(),
            "entradas": Entrada.query.delete(),
            "conta_config": ContaConfig.query.delete(),
        }
        db.session.flush()
        db.session.add(
            ContaConfig(
                saldo_inicial=0.0,
                reserva_inicial=0.0,
                ano_referencia=date.today().year,
                mes_override=0,
                multiplicador_reserva=6.0,
                base_reserva="saida",
            )
        )
        db.session.commit()
        return totais
    except Exception:
        db.session.rollback()
        raise
