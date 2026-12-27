"""Start der App: SECRET_KEY-Pflicht und Einstiegspunkt app.py."""

import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def import_views(**env):
    environment = {k: v for k, v in os.environ.items() if k not in ("SECRET_KEY", "FLASK_DEBUG")}
    environment.update(env)
    return subprocess.run([sys.executable, "-c", "from cms import views; print(views.app.config['SECRET_KEY'])"],
                          cwd=ROOT, env=environment, capture_output=True, text=True)


def test_production_refuses_to_start_without_secret_key():
    result = import_views()
    assert result.returncode != 0
    assert "SECRET_KEY ist nicht gesetzt." in result.stderr


def test_development_uses_fallback_key():
    result = import_views(FLASK_DEBUG="1")
    assert result.returncode == 0
    assert result.stdout.strip() == "entwicklungs-schluessel-123"


def test_app_module_exposes_app():
    import app as entry_point
    from cms import views
    assert entry_point.app is views.app


def test_folders_are_in_project_root(tmp_path):
    """Seit dem Umzug des Codes nach cms/: Uploads, Templates und static/ liegen
    weiter im Projektordner, egal aus welchem Verzeichnis gestartet wird. Die
    Fixture `app` ersetzt UPLOAD_FOLDER, deshalb hier ein eigener Prozess."""
    code = ("from cms import csv_transfer, views\n"
            "app = views.app\n"
            "with app.app_context():\n"
            "    print(csv_transfer._upload_folder())\n"
            "print(app.config['UPLOAD_FOLDER'])\n"
            "print(app.static_folder)\n"
            "print(app.jinja_loader.searchpath[0])\n")
    result = subprocess.run([sys.executable, "-c", code], cwd=tmp_path, capture_output=True, text=True,
                            env={**os.environ, "PYTHONPATH": ROOT})
    assert result.returncode == 0, result.stderr
    uploads = os.path.join(ROOT, "data", "uploads")
    assert result.stdout.splitlines() == [
        uploads, uploads, os.path.join(ROOT, "static"), os.path.join(ROOT, "templates")]
