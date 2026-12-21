from flask import Blueprint

bp = Blueprint("student", __name__)

from app.blueprints.student import routes
