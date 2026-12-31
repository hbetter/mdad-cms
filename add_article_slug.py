"""Einmaliges Migrationsskript: Spalte article.slug (Adresse /stories/<slug>)
in einer bestehenden Datenbank nachtragen.

db.create_all() legt nur fehlende Tabellen an, keine neuen Spalten. Dieses
Skript ergaenzt die Spalte, erzeugt fuer vorhandene Beitraege einen Slug aus
dem Titel und legt den eindeutigen Index an. Mehrfaches Ausfuehren schadet
nicht. Loeschen, sobald alle Datenbanken aktuell sind.

Aufruf im web-Container:
    docker compose exec web python add_article_slug.py
"""

from sqlalchemy import inspect, text

from cms.models import db, slugify, unique_slug


def _has_unique_slug_index(connection):
    insp = inspect(connection)
    if any(c["column_names"] == ["slug"] for c in insp.get_unique_constraints("article")):
        return True
    return any(i["column_names"] == ["slug"] and i.get("unique") for i in insp.get_indexes("article"))


def migrate():
    """Liefert die Anzahl der Beitraege, die einen neuen Slug bekommen haben."""
    with db.engine.begin() as connection:
        columns = {c["name"] for c in inspect(connection).get_columns("article")}
        if "slug" not in columns:
            connection.execute(text("ALTER TABLE article ADD COLUMN slug VARCHAR(200)"))
        rows = connection.execute(text(
            "SELECT id, title FROM article WHERE slug IS NULL OR slug = '' ORDER BY id"
        )).all()
        taken = set()
        for article_id, title in rows:
            slug = unique_slug(connection, slugify(title), taken)
            taken.add(slug)
            connection.execute(text("UPDATE article SET slug = :slug WHERE id = :id"),
                               {"slug": slug, "id": article_id})
        if not _has_unique_slug_index(connection):
            connection.execute(text("CREATE UNIQUE INDEX uq_article_slug ON article (slug)"))
        if connection.dialect.name == "postgresql":
            connection.execute(text("ALTER TABLE article ALTER COLUMN slug SET NOT NULL"))
    return len(rows)


if __name__ == "__main__":
    from cms.views import app

    with app.app_context():
        count = migrate()
        print(f"Spalte article.slug ist da; {count} Beiträge haben einen Slug bekommen.")
