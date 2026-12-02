from flask import Blueprint, render_template

planejamento_bp = Blueprint("planejamento", __name__, url_prefix="/planejamento")


@planejamento_bp.get("/")
def index():
    return render_template("planejamento.html")
