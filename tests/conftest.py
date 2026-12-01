import io
import re
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from vetsveikata import create_app  # noqa: E402
from vetsveikata.db import get_db, init_db  # noqa: E402
from vetsveikata.seed import DEMO_PASSWORD, seed  # noqa: E402

OWNER = "lina@demo.lt"          # augintiniai 1, 2, 3
OTHER_OWNER = "mantas@demo.lt"  # augintiniai 4, 5, 6
VET = "rasa.vet@vetsveikata.lt"  # vet_id 1; pacientai 1, 2, 4, 7
ADMIN = "admin@vetsveikata.lt"


@pytest.fixture
def app(tmp_path):
    app = create_app({
        "TESTING": True,
        "CSRF_ENABLED": False,
        "DATABASE": str(tmp_path / "test.sqlite"),
        "UPLOAD_FOLDER": str(tmp_path / "uploads"),
    })
    with app.app_context():
        init_db()
        seed(get_db(), date.today())
    return app


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def db(app):
    with app.app_context():
        yield get_db()


def login(client, email, password=DEMO_PASSWORD):
    client.post("/atsijungti")
    return client.post("/prisijungimas", data={"email": email, "password": password})


def text(resp):
    return resp.get_data(as_text=True)


def future_slot(days_ahead=8, hour=10):
    """Darbo dienos laikas ateityje (rezervacijos horizonto ribose)."""
    d = date.today() + timedelta(days=days_ahead)
    while d.weekday() >= 5:
        d += timedelta(days=1)
    return datetime(d.year, d.month, d.day, hour, 0).strftime("%Y-%m-%d %H:%M")


def png_file(name="foto.png"):
    # mažiausias galiojantis PNG
    data = bytes.fromhex(
        "89504e470d0a1a0a0000000d4948445200000001000000010806000000"
        "1f15c4890000000d49444154789c6360000002000001e221bc330000000049454e44ae426082"
    )
    return (io.BytesIO(data), name)


def count(db, sql, *args):
    return db.execute(sql, args).fetchone()[0]


__all__ = ["OWNER", "OTHER_OWNER", "VET", "ADMIN", "login", "text", "future_slot", "png_file", "count", "re"]
