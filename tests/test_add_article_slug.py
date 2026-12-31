"""Einmaliges Migrationsskript add_article_slug.py: Spalte article.slug in
einer bestehenden Datenbank nachtragen (mehrfach ausfuehrbar)."""

from sqlalchemy import inspect, text

import add_article_slug
from cms.models import db


def test_migration_adds_slugs_and_index(app):
    with app.app_context():
        # Tabelle im alten Zustand: ohne Spalte slug
        with db.engine.begin() as connection:
            connection.execute(text("DROP TABLE article_message"))
            connection.execute(text("DROP TABLE article"))
            connection.execute(text("CREATE TABLE article (id INTEGER PRIMARY KEY, title VARCHAR(200) NOT NULL)"))
            for title in ("Playfulness vs. Gamification", "Zurück zum Spiel", "Zurück zum Spiel"):
                connection.execute(text("INSERT INTO article (title) VALUES (:t)"), {"t": title})

        assert add_article_slug.migrate() == 3
        assert add_article_slug.migrate() == 0  # zweiter Lauf aendert nichts

        with db.engine.connect() as connection:
            slugs = [row[0] for row in connection.execute(text("SELECT slug FROM article ORDER BY id"))]
            indexes = inspect(connection).get_indexes("article")
        assert slugs == ["playfulness-vs-gamification", "zurueck-zum-spiel", "zurueck-zum-spiel-2"]
        assert any(i["column_names"] == ["slug"] and i["unique"] for i in indexes)


def test_migration_on_current_database_changes_nothing(app):
    with app.app_context():
        assert add_article_slug.migrate() == 0
        with db.engine.connect() as connection:
            indexes = inspect(connection).get_indexes("article")
            constraints = inspect(connection).get_unique_constraints("article")
        # Kein zweiter Index neben dem eindeutigen Constraint aus create_all()
        assert not any(i["name"] == "uq_article_slug" for i in indexes)
        assert any(c["column_names"] == ["slug"] for c in constraints) or any(
            i["column_names"] == ["slug"] and i["unique"] for i in indexes)
