"""Modelos de dados: ContaConfig, Categoria, Entrada, DespesaFixa, Lancamento,
Aporte, Fatura, Resgate e AnotacaoRapida.
"""

from datetime import date, datetime, timezone
from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()


class ContaConfig(db.Model):
    """Parâmetros globais e saldos base (equivalente às abas DADOS e INFO)."""

    __tablename__ = "conta_config"

    id = db.Column(db.Integer, primary_key=True)
    saldo_inicial = db.Column(db.Float, nullable=False, default=0.0)
    reserva_inicial = db.Column(db.Float, nullable=False, default=0.0)
    ano_referencia = db.Column(db.Integer, nullable=False, default=2026)
    # 0 = usa mês atual real; 1..12 = força um mês específico para simulação/análise
    mes_override = db.Column(db.Integer, nullable=False, default=0)
    multiplicador_reserva = db.Column(db.Float, nullable=False, default=6.0)
    base_reserva = db.Column(db.String(20), nullable=False, default="saida")  # 'saida' ou 'fixa'
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    def mes_efetivo(self) -> int:
        if self.mes_override and 1 <= self.mes_override <= 12:
            return self.mes_override
        return date.today().month


class Categoria(db.Model):
    """Categorias para organizar despesas fixas, variáveis e adicionais."""

    __tablename__ = "categorias"

    id = db.Column(db.Integer, primary_key=True)
    nome = db.Column(db.String(80), nullable=False, unique=True)
    ativa = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class Entrada(db.Model):
    """Receitas e proventos (aba ENTRADA)."""

    __tablename__ = "entradas"

    id = db.Column(db.Integer, primary_key=True)
    descricao = db.Column(db.String(150), nullable=False)
    origem = db.Column(db.String(100), nullable=True)
    tipo_renda = db.Column(
        db.String(50), nullable=False, default="Renda Trabalho"
    )  # Renda Trabalho, Renda Extra, Investimento, Proventos
    data_recebimento = db.Column(db.Date, nullable=False, default=date.today)
    valor = db.Column(db.Float, nullable=False, default=0.0)
    feito = db.Column(db.Boolean, nullable=False, default=False)  # True=Realizado, False=Pendente
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class DespesaFixa(db.Model):
    """Despesa recorrente mensal com valores por mês (aba FIXA)."""

    __tablename__ = "despesas_fixas"

    id = db.Column(db.Integer, primary_key=True)
    descricao = db.Column(db.String(150), nullable=False)
    categoria = db.Column(db.String(80), nullable=True)
    dia_vencimento = db.Column(db.Integer, nullable=False, default=1)
    forma_pagamento = db.Column(
        db.String(30), nullable=False, default="Débito"
    )  # Pix, Débito, Crédito, Dinheiro
    feito = db.Column(db.Boolean, nullable=False, default=False)
    ano = db.Column(db.Integer, nullable=False, default=2026)

    # Valores previstos/registrados por mês (1 a 12)
    m01 = db.Column(db.Float, nullable=False, default=0.0)
    m02 = db.Column(db.Float, nullable=False, default=0.0)
    m03 = db.Column(db.Float, nullable=False, default=0.0)
    m04 = db.Column(db.Float, nullable=False, default=0.0)
    m05 = db.Column(db.Float, nullable=False, default=0.0)
    m06 = db.Column(db.Float, nullable=False, default=0.0)
    m07 = db.Column(db.Float, nullable=False, default=0.0)
    m08 = db.Column(db.Float, nullable=False, default=0.0)
    m09 = db.Column(db.Float, nullable=False, default=0.0)
    m10 = db.Column(db.Float, nullable=False, default=0.0)
    m11 = db.Column(db.Float, nullable=False, default=0.0)
    m12 = db.Column(db.Float, nullable=False, default=0.0)

    ativa = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def valor_mes(self, mes: int) -> float:
        if 1 <= mes <= 12:
            return float(getattr(self, f"m{mes:02d}", 0.0) or 0.0)
        return 0.0

    def set_valor_mes(self, mes: int, valor: float) -> None:
        if 1 <= mes <= 12:
            setattr(self, f"m{mes:02d}", float(valor or 0.0))

    def total_ano(self) -> float:
        return sum(self.valor_mes(m) for m in range(1, 13))


class Lancamento(db.Model):
    """Despesas pontuais (ADICIONAL) e do dia a dia (VARIAVEL)."""

    __tablename__ = "lancamentos"

    id = db.Column(db.Integer, primary_key=True)
    categoria_aba = db.Column(
        db.String(20), nullable=False, default="VARIAVEL"
    )  # 'ADICIONAL' ou 'VARIAVEL'
    categoria = db.Column(db.String(80), nullable=True)
    descricao = db.Column(db.String(150), nullable=False)
    destino = db.Column(db.String(100), nullable=True)
    forma_pagamento = db.Column(
        db.String(30), nullable=False, default="Pix"
    )  # Pix, Débito, Crédito, Dinheiro
    data_compra = db.Column(db.Date, nullable=False, default=date.today)
    data_pagamento = db.Column(db.Date, nullable=False, default=date.today)
    valor = db.Column(db.Float, nullable=False, default=0.0)
    feito = db.Column(db.Boolean, nullable=False, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class Aporte(db.Model):
    """Investimentos e aportes na reserva (aba APORTE)."""

    __tablename__ = "aportes"

    id = db.Column(db.Integer, primary_key=True)
    descricao = db.Column(db.String(150), nullable=False)
    ativo = db.Column(
        db.String(50), nullable=False, default="Reserva"
    )  # CDB, Tesouro Selic, Ações, FIIs, Criptomoeda, Reserva, etc.
    data_investimento = db.Column(db.Date, nullable=False, default=date.today)
    valor = db.Column(db.Float, nullable=False, default=0.0)
    feito = db.Column(db.Boolean, nullable=False, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class Fatura(db.Model):
    """Controle e conciliação de faturas de cartão de crédito (aba FATURA)."""

    __tablename__ = "faturas"

    id = db.Column(db.Integer, primary_key=True)
    descricao = db.Column(db.String(150), nullable=False)
    destino = db.Column(db.String(100), nullable=True)
    data_fechamento = db.Column(db.Date, nullable=True)
    data_vencimento = db.Column(db.Date, nullable=False, default=date.today)
    data_pagamento = db.Column(db.Date, nullable=True)
    valor_fatura = db.Column(db.Float, nullable=False, default=0.0)
    feito = db.Column(db.Boolean, nullable=False, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class Resgate(db.Model):
    """Resgates de investimentos ou reserva de emergência (aba RESGATE)."""

    __tablename__ = "resgates"

    id = db.Column(db.Integer, primary_key=True)
    tipo = db.Column(db.String(30), nullable=False, default="Reserva")  # 'Reserva' ou 'Outros'
    data_resgate = db.Column(db.Date, nullable=False, default=date.today)
    valor = db.Column(db.Float, nullable=False, default=0.0)
    observacao = db.Column(db.String(200), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class AnotacaoRapida(db.Model):
    """Bloco de rascunho rápido persistido no SQLite."""

    __tablename__ = "anotacoes_rapidas"

    id = db.Column(db.Integer, primary_key=True)
    conteudo = db.Column(db.Text, nullable=False, default="")
    atualizado_em = db.Column(
        db.DateTime,
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )