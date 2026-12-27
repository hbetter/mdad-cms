from cms.views import app, bcrypt
from cms.models import db, User, Article

with app.app_context():
    db.create_all()
    print("Datenbank-Tabellen wurden erfolgreich erstellt!")

    password_hash = bcrypt.generate_password_hash("pw").decode("utf-8")
    admin = User(username="admin", role="admin", password_hash=password_hash)
    db.session.add(admin)
    db.session.commit()
    print(f"Nutzer angelegt mit ID: {admin.id}")