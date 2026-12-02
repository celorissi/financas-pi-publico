"""Factory da aplicação Flask para o controle financeiro no Raspberry Pi."""

from __future__ import annotations

import os
from pathlib import Path
from flask import Flask
from sqlalchemy import inspect, text

from app.models import Categoria, db

CATEGORIAS_PADRAO = [
    "Moradia",
    "Educação",
    "Conectividade e Serviços",
    "Alimentação",
    "Cartão de Crédito",
    "Saúde",
    "Transporte",
    "Lazer",
    "Outros",
]


def _garantir_schema_e_seed() -> None:
    db.create_all()

    inspector = inspect(db.engine)
    for tabela in ("lancamentos", "despesas_fixas"):
        if inspector.has_table(tabela):
            colunas = {col["name"] for col in inspector.get_columns(tabela)}
            if "categoria" not in colunas:
                db.session.execute(text(f"ALTER TABLE {tabela} ADD COLUMN categoria VARCHAR(80)"))

    existentes = {c.nome.strip().lower() for c in Categoria.query.all()}
    adicionou = False
    for nome in CATEGORIAS_PADRAO:
        if nome.lower() not in existentes:
            db.session.add(Categoria(nome=nome, ativa=True))
            adicionou = True

    if adicionou:
        db.session.commit()
    else:
        db.session.commit()


def create_app() -> Flask:
    base_dir = Path(__file__).resolve().parent.parent
    instance_dir = base_dir / "instance"
    instance_dir.mkdir(parents=True, exist_ok=True)

    app = Flask(
        __name__,
        instance_path=str(instance_dir),
        instance_relative_config=True,
    )

    default_db_uri = f"sqlite:///{instance_dir / 'financas.db'}"
    app.config["SQLALCHEMY_DATABASE_URI"] = os.getenv("DATABASE_URL", default_db_uri)
    app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
    app.config["SECRET_KEY"] = os.getenv("SECRET_KEY", "dev-secret-change-in-prod")

    db.init_app(app)

    from app.routes.dashboard import dashboard_bp
    from app.routes.lancamentos import lancamentos_bp
    from app.routes.cartao import cartao_bp
    from app.routes.investimentos import investimentos_bp
    from app.routes.api import api_bp
    from app.routes.backup import backup_bp
    from app.routes.anotacoes import anotacoes_bp
    from app.routes.planejamento import planejamento_bp

    app.register_blueprint(dashboard_bp)
    app.register_blueprint(lancamentos_bp, url_prefix="/lancamentos")
    app.register_blueprint(cartao_bp, url_prefix="/cartao")
    app.register_blueprint(investimentos_bp, url_prefix="/investimentos")
    app.register_blueprint(api_bp, url_prefix="/api")
    app.register_blueprint(backup_bp, url_prefix="/backup")
    app.register_blueprint(anotacoes_bp)
    app.register_blueprint(planejamento_bp)

    with app.app_context():
        _garantir_schema_e_seed()

    return app