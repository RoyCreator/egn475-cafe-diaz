import pytest
from werkzeug.security import generate_password_hash
from db import init_db, get_db

TEST_PASSWORD = "test-pass-123"

@pytest.fixture
def app(tmp_path, monkeypatch):
    # app.py initializes its database on import, so set the path first.
    database = str(tmp_path / "test.sqlite")
    monkeypatch.setenv("CAFE_DATABASE", database)
    from app import app as flask_app
    monkeypatch.setitem(flask_app.config, "DATABASE", database)
    monkeypatch.setitem(flask_app.config, "TESTING", True)
    monkeypatch.setitem(flask_app.config, "SECRET_KEY", "pytest-only-key")
    with flask_app.app_context():
        init_db()
        db = get_db()
        db.executemany(
            "INSERT INTO users(username,password_hash,role) VALUES (?,?,?)",
            [(name, generate_password_hash(TEST_PASSWORD), role)
             for name, role in (("ana", "customer"), ("bob", "customer"), ("staff", "staff"))],
        )
        db.commit()
    yield flask_app

@pytest.fixture
def client(app):
    return app.test_client()

def login(client, username, password=TEST_PASSWORD):
    response = client.post("/login", data={"username": username, "password": password})
    assert response.status_code == 302
    with client.session_transaction() as session:
        assert session.get("user_id") is not None
    return response
