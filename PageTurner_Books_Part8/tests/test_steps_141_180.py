from pathlib import Path
import sqlite3

from app import app as flask_app
from db import get_db
from shop import LOW_STOCK_LIMIT


def test_low_stock_threshold_is_five():
    assert LOW_STOCK_LIMIT == 5


def test_faq_page_loads(client):
    response = client.get('/faq')
    assert response.status_code == 200
    assert b'Frequently Asked Questions' in response.data
    assert response.data.count(b'<details') == 5


def test_book_summary_api_returns_public_data(client):
    with flask_app.app_context():
        database = get_db()
        book_id = database.execute(
            "INSERT INTO books(title,author,category,price_paise,stock,description) VALUES(?,?,?,?,?,?)",
            ('Recent Test Book', 'Test Author', 'Testing', 12500, 2, 'A recent book'),
        ).lastrowid
        database.commit()
    response = client.get(f'/api/book/{book_id}')
    assert response.status_code == 200
    payload = response.get_json()
    assert payload['id'] == book_id
    assert payload['title'] == 'Recent Test Book'
    assert payload['price_paise'] == 12500
    assert client.get('/api/book/999999').status_code == 404


def test_home_paginates_six_books(client):
    with flask_app.app_context():
        database = get_db()
        for number in range(8):
            database.execute(
                "INSERT INTO books(title,author,category,price_paise,stock,description) VALUES(?,?,?,?,?,?)",
                (f'Pagination Book {number}', 'Page Author', 'Testing', 10000 + number, 3, 'Test'),
            )
        database.commit()
    response = client.get('/')
    assert response.status_code == 200
    assert response.data.count(b'data-book-card') == 6
    assert b'Next' in response.data


def test_step_routes_are_registered():
    rules = {rule.rule for rule in flask_app.url_map.iter_rules()}
    assert '/faq' in rules
    assert '/api/book/<int:book_id>' in rules
    assert '/orders/<int:order_id>/cancel' in rules


def test_csrf_rejects_missing_token(client):
    response = client.post('/logout')
    assert response.status_code == 403


def test_lockout_columns_exist_after_migration(client):
    with flask_app.app_context():
        columns = {row['name'] for row in get_db().execute('PRAGMA table_info(users)').fetchall()}
    assert {'failed_attempts', 'locked_until'}.issubset(columns)


def test_all_templates_compile():
    with flask_app.app_context():
        for name in flask_app.jinja_env.list_templates():
            flask_app.jinja_env.get_template(name)


def test_customer_can_cancel_placed_order_once_and_stock_returns_once(client):
    from werkzeug.security import generate_password_hash
    with flask_app.app_context():
        database = get_db()
        user_id = database.execute(
            "INSERT INTO users(name,email,password_hash,role) VALUES(?,?,?,'customer')",
            ('Cancel Customer', 'cancel@example.test', generate_password_hash('CancelPassword!2026')),
        ).lastrowid
        book_id = database.execute(
            "INSERT INTO books(title,author,category,price_paise,stock,description) VALUES(?,?,?,?,?,?)",
            ('Cancel Test Book', 'Test Author', 'Testing', 20000, 3, 'Cancellation test'),
        ).lastrowid
        order_id = database.execute(
            "INSERT INTO orders(user_id,customer_name,email,phone,address_snapshot,total_paise,discount_paise,status) VALUES(?,?,?,?,?,?,?,'Placed')",
            (user_id, 'Cancel Customer', 'cancel@example.test', '9876543210', 'Test Address', 20000, 0),
        ).lastrowid
        database.execute(
            "INSERT INTO order_items(order_id,book_id,quantity,price_paise) VALUES(?,?,?,?)",
            (order_id, book_id, 2, 10000),
        )
        database.commit()
    with client.session_transaction() as session:
        session['user_id'] = user_id
        session['user_name'] = 'Cancel Customer'
        session['role'] = 'customer'
    page = client.get('/orders')
    assert page.status_code == 200
    with client.session_transaction() as session:
        token = session['_csrf_token']
    first = client.post(f'/orders/{order_id}/cancel', data={'_csrf_token': token})
    assert first.status_code == 302
    with flask_app.app_context():
        database = get_db()
        assert database.execute('SELECT stock FROM books WHERE id=?', (book_id,)).fetchone()['stock'] == 5
        assert database.execute('SELECT status FROM orders WHERE id=?', (order_id,)).fetchone()['status'] == 'Cancelled'
    second = client.post(f'/orders/{order_id}/cancel', data={'_csrf_token': token})
    assert second.status_code == 302
    with flask_app.app_context():
        database = get_db()
        assert database.execute('SELECT stock FROM books WHERE id=?', (book_id,)).fetchone()['stock'] == 5


def test_login_lockout_uses_five_attempts_and_fifteen_minutes(client):
    from werkzeug.security import generate_password_hash
    from auth import authenticate_account, login_blocked
    with flask_app.app_context():
        database = get_db()
        user_id = database.execute(
            "INSERT INTO users(name,email,password_hash,role) VALUES(?,?,?,'customer')",
            ('Lockout Customer', 'lockout@example.test', generate_password_hash('ValidPassword!2026')),
        ).lastrowid
        database.commit()
        for _ in range(5):
            user, error = authenticate_account('lockout@example.test', 'wrong-password', {'customer'})
            assert user is None and error == 'invalid'
        assert login_blocked(database, 'lockout@example.test') is True
        row = database.execute('SELECT failed_attempts, locked_until FROM users WHERE id=?', (user_id,)).fetchone()
        assert row['failed_attempts'] == 5
        assert row['locked_until']
