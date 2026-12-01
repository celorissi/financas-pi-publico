"""Script de carga inicial usando openpyxl (leve para Raspberry Pi)."""

from __future__ import annotations

import argparse
from datetime import date
from pathlib import Path

from openpyxl import load_workbook

from app import create_app
from app.models import ContaConfig, DespesaFixa, db


def _to_float(val) -> float:
    if val is None:
        return 0.0
    if isinstance(val, (int, float)):
        return float(val)
    texto = str(val).strip().replace("R$", "").replace(".", "").replace(",", ".")
    try:
        return float(texto) if texto else 0.0
    except ValueError:
        return 0.0


def _to_int(val, default: int = 1) -> int:
    if val is None:
        return default
    try:
        return int(float(val))
    except (ValueError, TypeError):
        return default


def _to_bool(val) -> bool:
    if val is None:
        return False
    return str(val).strip().lower() in {"sim", "s", "yes", "y", "true", "1", "pago"}


def importar_config_e_fixas(xlsx_path: Path, ano_alvo: int = 2026) -> dict[str, int]:
    wb = load_workbook(xlsx_path, data_only=True)

    # 1. Parâmetros da aba DADOS (1-based: D8, D9, D14)
    saldo_inicial = 0.0
    reserva_inicial = 0.0
    mes_override = 0

    if "DADOS" in wb.sheetnames:
        ws_dados = wb["DADOS"]
        saldo_inicial = _to_float(ws_dados["D8"].value)
        reserva_inicial = _to_float(ws_dados["D9"].value)
        mes_override = _to_int(ws_dados["D14"].value, default=0)

    config = ContaConfig.query.first()
    if not config:
        config = ContaConfig(
            saldo_inicial=saldo_inicial,
            reserva_inicial=reserva_inicial,
            ano_referencia=ano_alvo,
            mes_override=mes_override if 0 <= mes_override <= 12 else 0,
            multiplicador_reserva=6.0,
            base_reserva="saida",
        )
        db.session.add(config)
    else:
        config.saldo_inicial = saldo_inicial
        config.reserva_inicial = reserva_inicial
        config.ano_referencia = ano_alvo

    # 2. Despesas Fixas da aba FIXA (linha 9 em diante; col B=2 desc, C=3 dia, D=4 pag, E=5 feito, F..Q=6..17 jan..dez)
    fixas_criadas = 0
    fixas_existentes = 0

    if "FIXA" in wb.sheetnames:
        ws_fixa = wb["FIXA"]
        for row_idx in range(9, ws_fixa.max_row + 1):
            desc_raw = ws_fixa.cell(row=row_idx, column=2).value
            if desc_raw is None or not str(desc_raw).strip():
                continue

            descricao = str(desc_raw).strip()
            dia = max(1, min(31, _to_int(ws_fixa.cell(row=row_idx, column=3).value, default=1)))
            pag_raw = ws_fixa.cell(row=row_idx, column=4).value
            pagamento = str(pag_raw).strip() if pag_raw else "Débito"
            feito = _to_bool(ws_fixa.cell(row=row_idx, column=5).value)

            valores_meses = [
                _to_float(ws_fixa.cell(row=row_idx, column=col_idx).value)
                for col_idx in range(6, 18)
            ]

            existente = DespesaFixa.query.filter_by(descricao=descricao, ano=ano_alvo).first()
            if existente:
                fixas_existentes += 1
                continue

            nova_fixa = DespesaFixa(
                descricao=descricao,
                dia_vencimento=dia,
                forma_pagamento=pagamento,
                feito=feito,
                ano=ano_alvo,
                m01=valores_meses[0],
                m02=valores_meses[1],
                m03=valores_meses[2],
                m04=valores_meses[3],
                m05=valores_meses[4],
                m06=valores_meses[5],
                m07=valores_meses[6],
                m08=valores_meses[7],
                m09=valores_meses[8],
                m10=valores_meses[9],
                m11=valores_meses[10],
                m12=valores_meses[11],
                ativa=True,
            )
            db.session.add(nova_fixa)
            fixas_criadas += 1

    db.session.commit()
    return {
        "fixas_criadas": fixas_criadas,
        "fixas_existentes": fixas_existentes,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Importa dados iniciais da planilha para o SQLite.")
    parser.add_argument(
        "--arquivo",
        type=Path,
        default=Path("Controle Financeiro - Modelo.xlsx"),
        help="Caminho para o arquivo .xlsx",
    )
    parser.add_argument(
        "--ano",
        type=int,
        default=date.today().year,
        help="Ano de referência para as despesas fixas",
    )
    args = parser.parse_args()

    if not args.arquivo.exists():
        raise FileNotFoundError(f"Planilha não encontrada em: {args.arquivo.resolve()}")

    app = create_app()
    with app.app_context():
        db.create_all()
        res = importar_config_e_fixas(args.arquivo, ano_alvo=args.ano)
        print(
            f"Importação concluída ({args.ano}): "
            f"{res['fixas_criadas']} despesas fixas criadas, "
            f"{res['fixas_existentes']} já existentes."
        )


if __name__ == "__main__":
    main()