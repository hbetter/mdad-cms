"""Einmalige Schemaaenderung fuer Artikel aus der Community (Dezember 2026).

Fuegt der Tabelle article die Spalten status, submitted_at und published_at
hinzu (alle bestehenden Beitraege werden "published", die Website bleibt
also unveraendert) und legt die neue Tabelle article_message an.
Mehrfaches Ausfuehren schadet nicht.

    docker compose exec web python migrate_article_status.py
"""

from sqlalchemy import inspect, text

from cms.views import app
from cms.models import db

COLUMNS = {
    "status": "VARCHAR(20) NOT NULL DEFAULT 'published'",
    "submitted_at": "TIMESTAMP",
    "published_at": "TIMESTAMP",
}


def migrate():
    with app.app_context():
        existing = {column["name"] for column in inspect(db.engine).get_columns("article")}
        with db.engine.begin() as connection:
            for name, definition in COLUMNS.items():
                if name in existing:
                    print(f"article.{name} gibt es schon.")
                else:
                    connection.execute(text(f"ALTER TABLE article ADD COLUMN {name} {definition}"))
                    print(f"article.{name} hinzugefügt.")
        db.create_all()  # legt nur fehlende Tabellen an (article_message)
        print("Tabelle article_message vorhanden.")


if __name__ == "__main__":
    migrate()
