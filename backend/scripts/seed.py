from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app import create_app
from app.extensions import db
from app.models import User
from app.ml.seed_data import seed_demo

app = create_app()

with app.app_context():
    admin = User.query.filter_by(email=app.config["ADMIN_EMAIL"].lower()).first()
    if not admin:
        admin = User(name="Canteen Admin", email=app.config["ADMIN_EMAIL"].lower(), role="admin")
        admin.set_password(app.config["ADMIN_PASSWORD"])
        db.session.add(admin)
        db.session.commit()
    seed_demo()
    print(f"Demo data ready. Admin: {admin.email}")
