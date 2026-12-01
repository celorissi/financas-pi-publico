from datetime import datetime, timezone
from flask import Blueprint, jsonify, request
from app import db
from app.models import AnotacaoRapida

anotacoes_bp = Blueprint("anotacoes", __name__, url_prefix="/api/anotacoes")


def _obter_ou_criar_nota() -> AnotacaoRapida:
    nota = AnotacaoRapida.query.order_by(AnotacaoRapida.id.asc()).first()
    if not nota:
        nota = AnotacaoRapida(conteudo="")
        db.session.add(nota)
        db.session.commit()
    return nota


@anotacoes_bp.get("")
def obter_anotacoes():
    nota = _obter_ou_criar_nota()
    return jsonify({
        "conteudo": nota.conteudo or "",
        "atualizado_em": nota.atualizado_em.isoformat() if nota.atualizado_em else None,
    })


@anotacoes_bp.post("")
def salvar_anotacoes():
    dados = request.get_json(silent=True) or {}
    conteudo = dados.get("conteudo", "")
    if not isinstance(conteudo, str):
        return jsonify({"erro": "Conteúdo inválido"}), 400

    nota = _obter_ou_criar_nota()
    nota.conteudo = conteudo
    nota.atualizado_em = datetime.now(timezone.utc)
    db.session.commit()

    return jsonify({
        "ok": True,
        "conteudo": nota.conteudo,
        "atualizado_em": nota.atualizado_em.isoformat(),
    })