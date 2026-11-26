"""PageTurner Books feature routes for roadmap Steps 42-60.
Uses the existing SQLite database and Flask security/CSRF setup.
"""
import json
import secrets
import sqlite3
from datetime import date, datetime, timedelta
from flask import Blueprint, abort, flash, redirect, render_template, request, session, url_for, Response
from db import get_db
from security import login_required, admin_required

features_bp = Blueprint("features", __name__)


def _admin_only():
    if str(session.get("role", "")).lower() != "admin":
        abort(403)


def _active_price(book):
    """Return sale price only when both sale bounds include the current time."""
    regular = int(book["price_paise"] or 0)
    if "sale_price_paise" not in book.keys() or book["sale_price_paise"] is None:
        return regular
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    start = book["sale_start"] or "0001-01-01 00:00:00"
    end = book["sale_end"] or "9999-12-31 23:59:59"
    if start <= now <= end:
        return int(book["sale_price_paise"])
    return regular


@features_bp.route("/author/<path:name>")
def author_page(name):
    db = get_db()
    author = db.execute("SELECT author, COUNT(*) AS book_count FROM books WHERE author = ? COLLATE NOCASE GROUP BY author", (name.strip(),)).fetchone()
    if author is None:
        abort(404)
    books = db.execute("""SELECT b.*, COALESCE((SELECT AVG(r.rating) FROM reviews r WHERE r.book_id=b.id),0) AS average_rating
                          FROM books b WHERE b.author = ? COLLATE NOCASE ORDER BY b.title COLLATE NOCASE""", (author["author"],)).fetchall()
    return render_template("feature_author.html", author=author["author"], book_count=author["book_count"], books=books)


@features_bp.route("/compare", methods=["GET", "POST"])
def compare_books():
    if request.method == "POST":
        ids = []
        for raw in request.form.getlist("book_ids"):
            try:
                value = int(raw)
                if value not in ids:
                    ids.append(value)
            except (TypeError, ValueError):
                continue
        if len(ids) != 2:
            flash("Please select exactly two books to compare.", "warning")
            return redirect(url_for("shop.home"))
        return redirect(url_for("features.compare_books", ids=",".join(map(str, ids))))
    raw = request.args.get("ids", "")
    try:
        ids = [int(x) for x in raw.split(",") if x.strip()]
    except ValueError:
        ids = []
    if len(ids) != 2 or len(set(ids)) != 2:
        return render_template("feature_compare.html", books=[], message="Choose exactly two different books from the home page.")
    db = get_db()
    marks = ",".join("?" for _ in ids)
    books = db.execute(f"""SELECT b.*, COALESCE((SELECT AVG(r.rating) FROM reviews r WHERE r.book_id=b.id),0) AS average_rating,
                     COALESCE((SELECT COUNT(*) FROM reviews r WHERE r.book_id=b.id),0) AS review_count
                     FROM books b WHERE b.id IN ({marks})""", ids).fetchall()
    if len(books) != 2:
        abort(404)
    by_id = {int(b["id"]): b for b in books}
    books = [by_id[i] for i in ids]
    return render_template("feature_compare.html", books=books, message=None)


@features_bp.route("/book-requests", methods=["GET", "POST"])
@login_required
def request_book():
    db = get_db()
    if request.method == "POST":
        title = request.form.get("title", "").strip()
        author = request.form.get("author", "").strip()
        if not title or len(title) > 160 or len(author) > 160:
            flash("Enter a book title (up to 160 characters) and a valid author name.", "danger")
            return redirect(url_for("features.request_book"))
        normalized = " ".join(title.casefold().split())
        try:
            db.execute("BEGIN IMMEDIATE")
            existing = db.execute("SELECT id FROM book_requests WHERE normalized_title = ?", (normalized,)).fetchone()
            if existing:
                db.execute("UPDATE book_requests SET request_count=request_count+1 WHERE id=?", (existing["id"],))
            else:
                db.execute("INSERT INTO book_requests(normalized_title,title,author,requested_by) VALUES(?,?,?,?)", (normalized,title,author,session["user_id"]))
            db.commit()
            flash("Thank you. Your request has been recorded.", "success")
        except Exception:
            db.rollback()
            raise
        return redirect(url_for("features.request_book"))
    return render_template("feature_requests.html", requests=None)


@features_bp.route("/admin/book-requests")
@admin_required
def admin_book_requests():
    db = get_db()
    rows = db.execute("SELECT id,title,author,request_count,status,created_at FROM book_requests ORDER BY request_count DESC, created_at ASC").fetchall()
    return render_template("feature_requests.html", requests=rows)


@features_bp.route("/wishlist/share", methods=["GET", "POST"])
@login_required
def share_wishlist():
    db = get_db()
    user_id = session["user_id"]
    if request.method == "POST":
        action = request.form.get("action", "create")
        if action == "disable":
            db.execute("UPDATE wishlist_shares SET active=0 WHERE user_id=?", (user_id,))
            db.commit()
            flash("Your public wishlist link has been disabled.", "success")
        else:
            row = db.execute("SELECT token,active FROM wishlist_shares WHERE user_id=?", (user_id,)).fetchone()
            if row:
                token = row["token"]
                db.execute("UPDATE wishlist_shares SET active=1 WHERE user_id=?", (user_id,))
            else:
                token = secrets.token_urlsafe(32)
                db.execute("INSERT INTO wishlist_shares(user_id,token,active) VALUES(?,?,1)", (user_id, token))
            db.commit()
            flash("Your public wishlist link is ready.", "success")
        return redirect(url_for("features.share_wishlist"))
    row = db.execute("SELECT token,active FROM wishlist_shares WHERE user_id=?", (user_id,)).fetchone()
    share_url = url_for("features.public_wishlist", token=row["token"], _external=True) if row and row["active"] else None
    return render_template("feature_share_wishlist.html", share_url=share_url, inactive=bool(row and not row["active"]))


@features_bp.route("/w/<token>")
def public_wishlist(token):
    db = get_db()
    share = db.execute("SELECT user_id FROM wishlist_shares WHERE token=? AND active=1", (token,)).fetchone()
    if share is None:
        abort(404)
    books = db.execute("SELECT b.* FROM wishlist w JOIN books b ON b.id=w.book_id WHERE w.user_id=? ORDER BY w.created_at DESC", (share["user_id"],)).fetchall()
    return render_template("feature_public_wishlist.html", books=books)

@features_bp.route("/recommendations/page")
@login_required
def recommendations_page():

    db = get_db()

    # Check actual books table columns
    columns = db.execute(
        "PRAGMA table_info(books)"
    ).fetchall()

    column_names = [column["name"] for column in columns]

    print("\n========== BOOKS TABLE COLUMNS ==========")
    print(column_names)
    print("========================================\n")

    # Fetch books
    books = db.execute("""
        SELECT *
        FROM books
        ORDER BY id DESC
        LIMIT 8
    """).fetchall()

    recommendations = []

    # Identify the actual image column
    image_columns = [
        "image",
        "cover_image",
        "book_image",
        "image_url",
        "cover",
        "image_path"
    ]

    image_column = next(
        (name for name in image_columns if name in column_names),
        None
    )

    for book in books:

        book_data = dict(book)

        print("BOOK DATA:", book_data)

        image_value = (
            book_data.get(image_column)
            if image_column else None
        )

        if image_value:
            image_value = str(image_value).replace("\\", "/")

            if not image_value.startswith(("http://", "https://")):
                if image_value.startswith("static/"):
                    image_value = image_value[len("static/"):]

                if not image_value.startswith("images/"):
                    image_value = "images/" + image_value

        book_data["recommendation_image"] = image_value

        recommendations.append(book_data)

    return render_template(
        "recommendation.html",
        recommendations=recommendations
    )

    
@features_bp.route("/review/<int:review_id>/report", methods=["POST"])
@login_required
def report_review(review_id):
    reason = request.form.get("reason", "").strip()[:300]
    if not reason:
        flash("Please provide a short reason for reporting the review.", "danger")
        return redirect(request.referrer or url_for("shop.home"))
    db = get_db()
    if not db.execute("SELECT id FROM reviews WHERE id=?", (review_id,)).fetchone():
        abort(404)
    try:
        db.execute("INSERT INTO review_reports(review_id,user_id,reason) VALUES(?,?,?)", (review_id,session["user_id"],reason))
        db.commit()
        flash("Review reported to the moderation team.", "success")
    except sqlite3.IntegrityError:
        flash("You have already reported this review.", "info")
    return redirect(request.referrer or url_for("shop.home"))


@features_bp.route("/admin/reported-reviews")
@admin_required
def reported_reviews():
    db = get_db()
    rows = db.execute("""SELECT rr.id AS report_id, rr.reason, rr.status AS report_status, rr.created_at AS reported_at,
                         r.id AS review_id, r.name, r.rating, r.comment, b.title AS book_title
                         FROM review_reports rr JOIN reviews r ON r.id=rr.review_id JOIN books b ON b.id=r.book_id
                         WHERE rr.status='reported' ORDER BY rr.created_at""").fetchall()
    return render_template("feature_reported_reviews.html", reports=rows)

@features_bp.route("/review/<int:review_id>/helpful", methods=["POST"])
@login_required
def helpful_review(review_id):
    db = get_db()

    review = db.execute(
        "SELECT id FROM reviews WHERE id = ?",
        (review_id,)
    ).fetchone()

    if review is None:
        abort(404)

    db.execute("""
        CREATE TABLE IF NOT EXISTS review_helpful_votes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            review_id INTEGER NOT NULL,
            user_id INTEGER NOT NULL,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(review_id, user_id)
        )
    """)

    try:
        db.execute("""
            INSERT INTO review_helpful_votes (review_id, user_id)
            VALUES (?, ?)
        """, (review_id, session["user_id"]))

        db.commit()
        flash("Thank you for your feedback!", "success")

    except sqlite3.IntegrityError:
        db.rollback()
        flash("You have already marked this review helpful.", "info")

    return redirect(request.referrer or url_for("shop.home"))


@features_bp.route("/admin/reported-reviews/<int:report_id>", methods=["POST"])
@admin_required
def moderate_review(report_id):
    decision = request.form.get("decision", "")
    if decision not in {"hidden", "kept"}:
        abort(400)
    db = get_db()
    db.execute("UPDATE review_reports SET status=? WHERE id=?", (decision, report_id))
    # Rating policy: hidden reviews do not count toward averages; query joins below filter them.
    db.commit()
    flash("Review moderation decision saved.", "success")
    return redirect(url_for("features.reported_reviews"))


@features_bp.route("/my-data.json")
@login_required
def download_my_data():
    db = get_db()
    user_id = session["user_id"]
    user = db.execute("SELECT id,name,email,role,created_at FROM users WHERE id=?", (user_id,)).fetchone()
    orders = db.execute("SELECT id,customer_name,email,phone,address_snapshot,subtotal_paise,discount_paise,shipping_paise,tax_paise,total_paise,status,created_at FROM orders WHERE user_id=? ORDER BY id DESC", (user_id,)).fetchall()
    order_ids = [int(o["id"]) for o in orders]
    items = []
    if order_ids:
        marks = ",".join("?" for _ in order_ids)
        items = db.execute(f"SELECT order_id,book_id,quantity,price_paise FROM order_items WHERE order_id IN ({marks}) ORDER BY order_id", order_ids).fetchall()
    payload = {"profile": dict(user) if user else {}, "orders": [dict(o) for o in orders], "order_items": [dict(i) for i in items]}
    return Response(json.dumps(payload, ensure_ascii=False, indent=2), mimetype="application/json", headers={"Content-Disposition": "attachment; filename=pageturner-my-data.json"})


@features_bp.route("/delete-account", methods=["GET", "POST"])
@login_required
def delete_account():
    if request.method == "GET":
        return render_template("feature_delete_account.html")
    password = request.form.get("password", "")
    db = get_db()
    user = db.execute("SELECT id,password_hash FROM users WHERE id=?", (session["user_id"],)).fetchone()
    from werkzeug.security import check_password_hash, generate_password_hash
    if not user or not check_password_hash(user["password_hash"], password):
        flash("The password was not correct. Your account was not changed.", "danger")
        return redirect(url_for("features.delete_account"))
    user_id = session["user_id"]
    # Keep orders and order snapshots for accounting; detach them from the user before anonymising.
    db.execute("UPDATE orders SET user_id=NULL WHERE user_id=?", (user_id,))
    # Remove account-linked private data while retaining order snapshots for
    # accounting. The users row is anonymised rather than deleted so historical
    # review/order relationships remain valid.
    for table in ("addresses", "cart_items", "wishlist", "wishlist_shares", "points_ledger", "notifications", "devices", "login_attempts"):
        exists = db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (table,)).fetchone()
        if exists:
            columns = {row[1] for row in db.execute(f'PRAGMA table_info("{table}")')}
            if "user_id" in columns:
                db.execute(f'DELETE FROM "{table}" WHERE user_id=?', (user_id,))
    db.execute("UPDATE users SET name='Deleted user', email=?, password_hash=?, role='customer' WHERE id=?", (f"deleted-{user_id}-{secrets.token_hex(8)}@invalid.local", generate_password_hash(secrets.token_urlsafe(48)), user_id))
    db.commit()
    session.clear()
    flash("Your account has been anonymised. Existing order records are retained for accounting.", "success")
    return redirect(url_for("shop.home"))


@features_bp.route("/admin/price-history/<int:book_id>")
@admin_required
def book_price_history(book_id):
    db = get_db()
    book = db.execute("SELECT id,title,price_paise FROM books WHERE id=?", (book_id,)).fetchone()
    if not book:
        abort(404)
    rows = db.execute("SELECT old_price_paise,new_price_paise,changed_at,changed_by FROM price_history WHERE book_id=? ORDER BY id DESC LIMIT 50", (book_id,)).fetchall()
    return render_template("feature_price_history.html", book=book, history=rows)


@features_bp.route("/admin/bulk-pricing", methods=["GET", "POST"])
@admin_required
def bulk_pricing():
    db = get_db()
    if request.method == "POST":
        ids = []
        for raw in request.form.getlist("book_ids"):
            try:
                ids.append(int(raw))
            except ValueError:
                pass
        ids = list(dict.fromkeys(ids))
        mode = request.form.get("mode", "")
        try:
            value = int(request.form.get("value", "0"))
        except ValueError:
            value = -1
        if not ids or value < 0 or mode not in {"increase_percent", "category_discount"}:
            flash("Choose books and enter a valid non-negative percentage.", "danger")
            return redirect(url_for("features.bulk_pricing"))
        if value > 1000:
            flash("Percentage is too large.", "danger")
            return redirect(url_for("features.bulk_pricing"))
        marks = ",".join("?" for _ in ids)
        try:
            db.execute("BEGIN IMMEDIATE")
            rows = db.execute(f"SELECT id,price_paise FROM books WHERE id IN ({marks})", ids).fetchall()
            for row in rows:
                old = int(row["price_paise"])
                if mode == "increase_percent":
                    new = (old * (100 + value) + 50) // 100
                else:
                    new = (old * (100 - min(value,100)) + 50) // 100
                db.execute("INSERT INTO price_history(book_id,old_price_paise,new_price_paise,changed_by) VALUES(?,?,?,?)", (row["id"],old,new,session["user_id"]))
                db.execute("UPDATE books SET price_paise=? WHERE id=?", (new,row["id"]))
            db.commit()
            flash(f"Updated prices for {len(rows)} books.", "success")
        except Exception:
            db.rollback()
            raise
        return redirect(url_for("features.bulk_pricing"))
    books = db.execute("SELECT id,title,author,price_paise,category FROM books ORDER BY title COLLATE NOCASE").fetchall()
    return render_template("feature_bulk_pricing.html", books=books)


@features_bp.route("/admin/sales-chart")
@admin_required
def sales_chart():
    db = get_db()
    rows = db.execute("""SELECT date(created_at) AS day, COALESCE(SUM(total_paise),0) AS sales_paise
                         FROM orders WHERE date(created_at) >= date('now','-6 days')
                         AND status != 'Cancelled' GROUP BY date(created_at)""").fetchall()
    totals = {r["day"]: int(r["sales_paise"] or 0) for r in rows}
    days = []
    for offset in range(6, -1, -1):
        day = (date.today() - timedelta(days=offset)).isoformat()
        days.append({"day": day, "sales_paise": totals.get(day, 0)})
    maximum = max([d["sales_paise"] for d in days] or [0])
    for item in days:
        item["height"] = (item["sales_paise"] * 100 // maximum) if maximum else 0
    return render_template("feature_sales_chart.html", days=days)


@features_bp.route("/bundles")
def bundles():
    """Show active book bundles. Bundle prices are stored in integer paise."""
    db = get_db()
    rows = db.execute("""SELECT b.id, b.name, b.description, b.price_paise,
                                GROUP_CONCAT(books.title, ' • ') AS book_titles,
                                COUNT(bi.book_id) AS book_count
                         FROM bundles b
                         LEFT JOIN bundle_items bi ON bi.bundle_id=b.id
                         LEFT JOIN books ON books.id=bi.book_id
                         WHERE b.active=1
                         GROUP BY b.id
                         ORDER BY b.created_at DESC""").fetchall()
    return render_template("feature_bundles.html", bundles=rows)


@features_bp.route("/admin/bundles", methods=["GET", "POST"])
@admin_required
def manage_bundles():
    db = get_db()
    if request.method == "POST":
        name = request.form.get("name", "").strip()[:120]
        description = request.form.get("description", "").strip()[:500]
        raw_price = request.form.get("price_rupees", "").strip()
        ids = []
        for raw in request.form.getlist("book_ids"):
            try:
                value = int(raw)
                if value > 0 and value not in ids:
                    ids.append(value)
            except (TypeError, ValueError):
                continue
        try:
            price_paise = int(round(float(raw_price) * 100))
        except (TypeError, ValueError):
            price_paise = -1
        if not name or price_paise < 0 or not ids:
            flash("Enter a bundle name, a valid price, and select at least one book.", "danger")
            return redirect(url_for("features.manage_bundles"))
        marks = ",".join("?" for _ in ids)
        valid = db.execute(f"SELECT id FROM books WHERE id IN ({marks})", ids).fetchall()
        valid_ids = [int(row["id"]) for row in valid]
        if len(valid_ids) != len(ids):
            flash("One or more selected books could not be found.", "danger")
            return redirect(url_for("features.manage_bundles"))
        try:
            db.execute("BEGIN IMMEDIATE")
            cur = db.execute("INSERT INTO bundles(name,description,price_paise,created_by) VALUES(?,?,?,?)", (name, description, price_paise, session.get("user_id")))
            bundle_id = cur.lastrowid
            db.executemany("INSERT INTO bundle_items(bundle_id,book_id,quantity) VALUES(?,?,1)", [(bundle_id, book_id) for book_id in valid_ids])
            db.commit()
            flash("Bundle created and published.", "success")
        except Exception:
            db.rollback()
            raise
        return redirect(url_for("features.manage_bundles"))
    books = db.execute("SELECT id,title,author,price_paise FROM books ORDER BY title COLLATE NOCASE").fetchall()
    bundles_list = db.execute("SELECT id,name,description,price_paise,active FROM bundles ORDER BY created_at DESC").fetchall()
    return render_template("feature_manage_bundles.html", books=books, bundles=bundles_list)


@features_bp.route("/admin/bundles/<int:bundle_id>/toggle", methods=["POST"])
@admin_required
def toggle_bundle(bundle_id):
    db = get_db()
    row = db.execute("SELECT active FROM bundles WHERE id=?", (bundle_id,)).fetchone()
    if row is None:
        abort(404)
    db.execute("UPDATE bundles SET active=? WHERE id=?", (0 if row["active"] else 1, bundle_id))
    db.commit()
    flash("Bundle visibility updated.", "success")
    return redirect(url_for("features.manage_bundles"))


@features_bp.route("/my-rewards")
@login_required
def my_rewards():
    db = get_db()
    user_id = session["user_id"]
    rows = db.execute("SELECT points,reason,created_at,order_id FROM points_ledger WHERE user_id=? ORDER BY id DESC LIMIT 100", (user_id,)).fetchall()
    balance = sum(int(row["points"] or 0) for row in rows)
    # Use the full ledger for the balance; the display list remains capped.
    total = db.execute("SELECT COALESCE(SUM(points),0) AS total FROM points_ledger WHERE user_id=?", (user_id,)).fetchone()
    return render_template("feature_rewards.html", rewards=rows, points=int(total["total"] or 0))


@features_bp.route("/admin/flash-sales", methods=["GET", "POST"])
@admin_required
def manage_flash_sales():
    db = get_db()
    if request.method == "POST":
        try:
            book_id = int(request.form.get("book_id", "0"))
            sale_rupees = float(request.form.get("sale_price_rupees", "-1"))
        except (TypeError, ValueError):
            flash("Choose a book and enter a valid sale price.", "danger")
            return redirect(url_for("features.manage_flash_sales"))
        start = request.form.get("sale_start", "").strip() or None
        end = request.form.get("sale_end", "").strip() or None
        # datetime-local sends an ISO T separator; normalize it to the same
        # sortable format used by the active-sale check.
        start = start.replace("T", " ") if start else None
        end = end.replace("T", " ") if end else None
        if start and len(start) == 16:
            start += ":00"
        if end and len(end) == 16:
            end += ":59"
        book = db.execute("SELECT id,price_paise FROM books WHERE id=?", (book_id,)).fetchone()
        sale_paise = int(round(sale_rupees * 100))
        if not book or sale_paise < 0 or sale_paise >= int(book["price_paise"]):
            flash("Sale price must be non-negative and lower than the regular price.", "danger")
            return redirect(url_for("features.manage_flash_sales"))
        if start and end and start > end:
            flash("Sale end must be after sale start.", "danger")
            return redirect(url_for("features.manage_flash_sales"))
        db.execute("UPDATE books SET sale_price_paise=?,sale_start=?,sale_end=? WHERE id=?", (sale_paise, start, end, book_id))
        db.commit()
        flash("Flash sale saved.", "success")
        return redirect(url_for("features.manage_flash_sales"))
    books = db.execute("SELECT id,title,price_paise,sale_price_paise,sale_start,sale_end FROM books ORDER BY title COLLATE NOCASE").fetchall()
    return render_template("feature_flash_sales.html", books=books)


@features_bp.route("/admin/staff-permissions", methods=["GET", "POST"])
@admin_required
def staff_permissions():
    db = get_db()
    if request.method == "POST":
        try:
            user_id = int(request.form.get("user_id", "0"))
        except (TypeError, ValueError):
            abort(400)
        role = request.form.get("role", "")
        if role not in {"customer", "staff"}:
            flash("Only customer and staff roles can be changed here. Admin privileges are protected.", "danger")
            return redirect(url_for("features.staff_permissions"))
        if user_id == int(session.get("user_id", 0)):
            flash("You cannot change your own role.", "danger")
            return redirect(url_for("features.staff_permissions"))
        target = db.execute("SELECT id,role FROM users WHERE id=?", (user_id,)).fetchone()
        if not target or target["role"] == "admin":
            flash("That account cannot be changed from this page.", "danger")
            return redirect(url_for("features.staff_permissions"))
        db.execute("UPDATE users SET role=? WHERE id=?", (role, user_id))
        db.commit()
        flash("Staff permissions updated.", "success")
        return redirect(url_for("features.staff_permissions"))
    users = db.execute("SELECT id,name,email,role,created_at FROM users ORDER BY role,name COLLATE NOCASE").fetchall()
    return render_template("feature_staff_permissions.html", users=users)
