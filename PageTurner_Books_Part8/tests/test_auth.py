
import pytest
from app import app as flask_app


@pytest.fixture
def client(tmp_path):
    from migrate import migrate
    database = tmp_path / "auth-test.db"
    migrate(database)
    flask_app.config.update(
        TESTING=True,
        SECRET_KEY="test-secret-key",
        DATABASE=str(database),
    )
    with flask_app.test_client() as client:
        yield client


def test_login_page_opens(client):
    response = client.get("/login")
    assert response.status_code == 200


def test_forgot_password_page_opens(client):
    response = client.get("/forgot-password")
    assert response.status_code == 200


def test_invalid_reset_token_redirects(client):
    response = client.get(
        "/reset-password/invalid-test-token",
        follow_redirects=False,
    )

    assert response.status_code == 302
    assert "/forgot-password" in response.headers["Location"]



def test_logout_clears_session(client):
    from db import get_db
    from werkzeug.security import generate_password_hash
    with flask_app.app_context():
        database = get_db()
        user_id = database.execute(
            "INSERT INTO users(name,email,password_hash,role) VALUES(?,?,?,?)",
            ("Test User", "logout@example.test", generate_password_hash("TestPassword!2026"), "customer"),
        ).lastrowid
        database.commit()
    # Set up a real customer session so the request keeps its CSRF token.
    with client.session_transaction() as session:
        session["user_id"] = user_id
        session["user_name"] = "Test User"
        session["role"] = "customer"

    # Fetch a page to obtain a CSRF token, if your app exposes one
    page = client.get("/")
    assert page.status_code == 200

    with client.session_transaction() as session:
        csrf_token = session.get("_csrf_token")

    # Submit logout with the CSRF token
    headers = {}
    if csrf_token:
        headers["X-CSRF-Token"] = csrf_token

    response = client.post(
        "/logout",
        headers=headers,
        follow_redirects=False,
    )

    assert response.status_code == 302

    with client.session_transaction() as session:
        assert "user_id" not in session
        assert "user_name" not in session
        assert "role" not in session
