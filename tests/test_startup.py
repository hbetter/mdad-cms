"""Start der App: SECRET_KEY-Pflicht und Einstiegspunkt app.py."""

import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def import_views(**env):
    environment = {k: v for k, v in os.environ.items() if k not in ("SECRET_KEY", "FLASK_DEBUG")}
    environment.update(env)
    return subprocess.run([sys.executable, "-c", "import views; print(views.app.config['SECRET_KEY'])"],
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
    import views
    assert entry_point.app is views.app
