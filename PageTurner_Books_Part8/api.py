from flask import (
    Blueprint,
    jsonify,
    request,
    session,
)

from db import get_db
from shop import get_cart, save_cart
from security import generate_csrf_token


# ============================================================
# API BLUEPRINT
# ============================================================

api_bp = Blueprint(
    "api",
    __name__,
    url_prefix="/api"
)


# ============================================================
# BOOK API
# ============================================================

@api_bp.route("/books")
def books():
    """Read-only JSON catalogue with ranked title/author/tag search."""
    conn = get_db()
    q = request.args.get("q", "").strip()
    if q:
        term = f"%{q}%"
        rows = conn.execute(
            """SELECT b.id, b.title, b.author, b.category, b.price_paise,
                      b.stock, b.cover_image, b.description,
                      COALESCE((SELECT ROUND(AVG(r.rating), 1) FROM reviews r WHERE r.book_id = b.id), 0) AS rating,
                      CASE WHEN b.title LIKE ? THEN 3
                           WHEN b.author LIKE ? THEN 2
                           WHEN EXISTS (
                               SELECT 1 FROM book_tags bt
                               JOIN tags t ON t.id = bt.tag_id
                               WHERE bt.book_id = b.id AND t.name LIKE ?
                           ) THEN 1 ELSE 0 END AS search_score
               FROM books b
               WHERE b.title LIKE ? OR b.author LIKE ? OR EXISTS (
                   SELECT 1 FROM book_tags bt JOIN tags t ON t.id = bt.tag_id
                   WHERE bt.book_id = b.id AND t.name LIKE ?
               )
               ORDER BY search_score DESC, b.title COLLATE NOCASE ASC
               LIMIT 100""",
            (term, term, term, term, term, term),
        ).fetchall()
    else:
        rows = conn.execute(
            """SELECT id, title, author, category, price_paise, stock, cover_image, description,
                      COALESCE((SELECT ROUND(AVG(r.rating), 1) FROM reviews r WHERE r.book_id = books.id), 0) AS rating,
                      0 AS search_score
               FROM books ORDER BY title COLLATE NOCASE ASC LIMIT 100"""
        ).fetchall()
    payload = []
    for row in rows:
        item = dict(row)
        paise = int(item.get("price_paise") or 0)
        item["price"] = f"{paise // 100}.{paise % 100:02d}"
        payload.append(item)
    return jsonify(payload)


# ============================================================
# ADD TO CART API
# ============================================================

@api_bp.route(
    "/cart/add/<int:book_id>",
    methods=["POST"]
)
def add_to_cart(book_id):
    """
    Add a book to the session cart using JSON.

    Example JSON:

        {
            "quantity": 1
        }

    CSRF protection still applies.

    The client should send:

        X-CSRF-Token
    """

    data = request.get_json(
        silent=True
    ) or {}

    try:
        quantity = int(
            data.get(
                "quantity",
                1
            )
        )

    except (ValueError, TypeError):
        quantity = 0

    if quantity <= 0:
        return jsonify(
            success=False,
            message=(
                "Quantity must be "
                "greater than zero."
            )
        ), 400

    db = get_db()

    book = db.execute(
        """
        SELECT
            id,
            title,
            stock
        FROM books
        WHERE id = ?
        """,
        (book_id,)
    ).fetchone()

    if book is None:
        return jsonify(
            success=False,
            message="Book not found."
        ), 404

    if int(book["stock"]) <= 0:
        return jsonify(
            success=False,
            message="Book is sold out."
        ), 400

    cart_data = get_cart()

    key = str(book_id)

    new_quantity = (
        cart_data.get(
            key,
            0
        )
        + quantity
    )

    if new_quantity > int(
        book["stock"]
    ):
        return jsonify(
            success=False,
            message=(
                f"Only {book['stock']} "
                "copies are available."
            )
        ), 400

    cart_data[key] = new_quantity

    save_cart(
        cart_data
    )

    return jsonify(
        success=True,
        message=(
            f"'{book['title']}' "
            "added to cart."
        ),
        cart_count=sum(
            cart_data.values()
        )
    )

# ============================================================
# REACT STORE SUPPORT API
# ============================================================

@api_bp.get("/csrf-token")
def csrf_token():
    return jsonify(csrf_token=generate_csrf_token())


@api_bp.get("/cart")
def cart_summary():
    cart = get_cart()
    return jsonify(items=cart, cart_count=sum(int(q) for q in cart.values()))


@api_bp.post("/cart/remove/<int:book_id>")
def remove_from_cart(book_id):
    cart = get_cart()
    cart.pop(str(book_id), None)
    save_cart(cart)
    return jsonify(success=True, cart_count=sum(int(q) for q in cart.values()))


@api_bp.get("/books/<int:book_id>/reviews")
def book_reviews(book_id):
    db = get_db()
    exists = db.execute("SELECT id FROM books WHERE id = ?", (book_id,)).fetchone()
    if not exists:
        return jsonify(message="Book not found"), 404
    rows = db.execute(
        "SELECT id, name, rating, comment, created_at FROM reviews WHERE book_id = ? ORDER BY id DESC",
        (book_id,),
    ).fetchall()
    return jsonify([dict(row) for row in rows])


@api_bp.post("/books/<int:book_id>/reviews")
def create_book_review(book_id):
    user_id = session.get("user_id")
    if not user_id:
        return jsonify(message="Please log in to add a review."), 401
    data = request.get_json(silent=True) or {}
    comment = str(data.get("comment", "")).strip()
    try:
        rating = int(data.get("rating", 0))
    except (TypeError, ValueError):
        rating = 0
    if not comment:
        return jsonify(message="Review cannot be empty."), 400
    if len(comment) > 200 or rating not in range(1, 6):
        return jsonify(message="Enter a rating from 1 to 5 and a review up to 200 characters."), 400
    db = get_db()
    book = db.execute("SELECT id FROM books WHERE id = ?", (book_id,)).fetchone()
    if not book:
        return jsonify(message="Book not found."), 404
    bought = db.execute(
        "SELECT 1 FROM orders o JOIN order_items oi ON oi.order_id=o.id WHERE o.user_id=? AND oi.book_id=? AND o.status != 'Cancelled' LIMIT 1",
        (user_id, book_id),
    ).fetchone()
    if not bought:
        return jsonify(message="You can review this book after purchasing it."), 403
    user = db.execute("SELECT name FROM users WHERE id = ?", (user_id,)).fetchone()
    try:
        db.execute("INSERT INTO reviews (book_id, user_id, name, rating, comment) VALUES (?, ?, ?, ?, ?)",
                   (book_id, user_id, user["name"], rating, comment))
        db.commit()
    except Exception:
        db.rollback()
        return jsonify(message="You may have already reviewed this book."), 409
    return jsonify(success=True, message="Review added successfully."), 201

@api_bp.post("/cart/quantity/<int:book_id>")
def change_cart_quantity(book_id):
    data = request.get_json(silent=True) or {}
    try:
        delta = int(data.get("delta", 0))
    except (TypeError, ValueError):
        delta = 0
    cart = get_cart()
    key = str(book_id)
    if key not in cart:
        return jsonify(message="Book is not in the cart."), 404
    new_quantity = int(cart[key]) + delta
    if new_quantity <= 0:
        cart.pop(key, None)
    else:
        book = get_db().execute("SELECT stock FROM books WHERE id = ?", (book_id,)).fetchone()
        if not book or new_quantity > int(book["stock"]):
            return jsonify(message="Requested quantity is not available."), 400
        cart[key] = new_quantity
    save_cart(cart)
    return jsonify(success=True, items=cart, cart_count=sum(int(q) for q in cart.values()))
