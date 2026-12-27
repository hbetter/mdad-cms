"""Bildverarbeitung: images.py (Beitragsbilder) und die Zuschnitt-Hilfen
in views.py (Sektionsbilder)."""

import io
import os

import pytest
from PIL import Image

from cms import images
from cms import views
from conftest import image_bytes, photo_bytes


def open_image(buffer):
    return Image.open(buffer)


def test_classify_photo_and_logo():
    assert images.classify_image(open_image(photo_bytes())) == "photo"
    assert images.classify_image(open_image(image_bytes())) == "logo"  # einfarbig
    assert images.classify_image(open_image(photo_bytes()), "award-2024.jpg") == "logo"


def test_transparent_image_is_logo():
    img = Image.new("RGBA", (100, 100), (0, 0, 0, 0))
    img.paste((255, 0, 0, 255), (30, 30, 70, 70))
    assert images._has_transparency(img) is True
    assert images.classify_image(img) == "logo"


def test_choose_fit():
    assert images.choose_fit(open_image(image_bytes())) == "contain"
    assert images.choose_fit(open_image(photo_bytes(1280, 715))) == "cover"
    assert images.choose_fit(open_image(photo_bytes(600, 1000))) == "blur"  # Hochkant


def test_crop_loss():
    assert images.crop_loss(1280, 715) == pytest.approx(0)
    assert images.crop_loss(715, 1280) > 0.6


def test_trim_background_on_uniform_border():
    img = Image.new("RGB", (400, 400), "white")
    img.paste((0, 0, 0), (150, 150, 250, 250))
    trimmed = images.trim_background(img)
    assert trimmed.size[0] < 200
    # ohne einheitlichen Rand bleibt das Bild unveraendert
    photo = open_image(photo_bytes(200, 200)).convert("RGB")
    assert images.trim_background(photo) is photo
    # komplett einfarbig: nichts zu beschneiden
    plain = Image.new("RGB", (50, 50), "white")
    assert images.trim_background(plain) is plain


def test_trim_background_on_transparency():
    img = Image.new("RGBA", (400, 400), (0, 0, 0, 0))
    img.paste((255, 0, 0, 255), (100, 100, 300, 300))
    assert images.trim_background(img).size[0] < 300


def test_save_article_image(tmp_path):
    name, fit = images.save_article_image(photo_bytes(3200, 1600), "foto.jpg", str(tmp_path / "neu"))
    assert fit == "cover" and name.endswith(".webp")
    with Image.open(tmp_path / "neu" / name) as img:
        assert img.size == (1600, 800)


def test_save_article_image_keeps_transparency(tmp_path):
    buffer = io.BytesIO()
    img = Image.new("RGBA", (300, 300), (0, 0, 0, 0))
    img.paste((0, 0, 255, 255), (50, 50, 250, 250))
    img.save(buffer, "PNG")
    buffer.seek(0)
    name, fit = images.save_article_image(buffer, "logo.png", str(tmp_path))
    assert fit == "contain"
    with Image.open(tmp_path / name) as saved:
        assert saved.mode == "RGBA"


def test_save_article_image_rejects_non_images(tmp_path):
    with pytest.raises(ValueError):
        images.save_article_image(io.BytesIO(b"kein bild"), "x.png", str(tmp_path))


def test_fit_for_stored_image(tmp_path):
    path = tmp_path / "logo.png"
    Image.new("RGB", (100, 100), "white").save(path)
    assert images.fit_for_stored_image(str(path)) == "contain"
    assert images.fit_for_stored_image(str(tmp_path / "fehlt.png")) == "cover"


@pytest.mark.parametrize("size,target", [((2000, 500), (1280, 715)), ((500, 2000), (900, 1200))])
def test_crop_to_aspect_ratio(size, target):
    cropped = views.crop_to_aspect_ratio(Image.new("RGB", size), *target)
    assert cropped.width / cropped.height == pytest.approx(target[0] / target[1], rel=0.01)


def test_resize_and_save_image_edge_cases(app, tmp_path):
    from werkzeug.datastructures import FileStorage
    with app.app_context():
        assert views.resize_and_save_image(None, str(tmp_path)) is None
        assert views.resize_and_save_image(FileStorage(filename=""), str(tmp_path)) is None
        bad = FileStorage(stream=image_bytes(), filename="bild.bmp")
        assert views.resize_and_save_image(bad, str(tmp_path)) is None
        good = FileStorage(stream=image_bytes(), filename="bild.png")
        name = views.resize_and_save_image(good, str(tmp_path))
        assert os.path.isfile(tmp_path / name)


def test_delete_uploaded_image_ignores_missing(app):
    with app.app_context():
        views.delete_uploaded_image(None)
        views.delete_uploaded_image("gibt-es-nicht.webp")
