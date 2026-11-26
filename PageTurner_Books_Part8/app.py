import os
from datetime import datetime


from flask import (
    Flask,
    session,
    render_template,
)

import db

from config import Config

from admin import admin_bp
from auth import auth_bp
from shop import shop_bp, money, paise_decimal, LOW_STOCK_LIMIT
from api import api_bp
from extras import extras_bp, install_extras
from features_42_60 import features_bp
from advanced_features import advanced_bp
from part8_features import part8_bp
from security import (
    current_user,
    install_csrf_protection,
)


import os
from pathlib import Path
from pathlib import Path
from dotenv import load_dotenv
import os

BASE_DIR = Path(__file__).resolve().parent
ENV_FILE = BASE_DIR / ".env"

print("Project folder:", BASE_DIR)
print(".env exists:", ENV_FILE.is_file())

load_dotenv(ENV_FILE, override=False)

print("MAIL_USERNAME loaded:", bool(os.getenv("MAIL_USERNAME")))


# ============================================================
# BASE DIRECTORY
# ============================================================

BASE_DIR = os.path.abspath(
    os.path.dirname(__file__)
)


# ============================================================
# CREATE FLASK APPLICATION
# ============================================================

app = Flask(
    __name__
)


# ============================================================
# JINJA FILTERS
# ============================================================

# One money formatter shared by every Jinja template.
app.jinja_env.filters["money"] = money
app.jinja_env.filters["paise_decimal"] = paise_decimal

def display_date(value):
    """Format stored date/time values consistently for customer pages."""
    if not value:
        return ""
    if isinstance(value, (datetime,)):
        parsed = value
    else:
        raw = str(value).strip()
        parsed = None
        for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d", "%Y-%m-%dT%H:%M:%S"):
            try:
                parsed = datetime.strptime(raw[:19], fmt)
                break
            except ValueError:
                continue
        if parsed is None:
            return raw
    return parsed.strftime("%d %b %Y")

app.jinja_env.filters["display_date"] = display_date


# ============================================================
# APPLICATION CONFIGURATION
# ============================================================

app.config.from_mapping(

    # --------------------------------------------------------
    # SESSION / SECURITY
    # --------------------------------------------------------

    SECRET_KEY=os.environ.get(
        "SECRET_KEY",
        "pageturner-development-secret-key"
    ),

    # --------------------------------------------------------
    # DATABASE
    # --------------------------------------------------------

    DATABASE=os.environ.get(
        "PAGETURNER_DATABASE",
        os.path.join(
            BASE_DIR,
            "pageturner.db",
        ),
    ),

    # --------------------------------------------------------
    # FILE UPLOAD LIMIT
    # 5 MB
    # --------------------------------------------------------

    MAX_CONTENT_LENGTH=(
        5
        * 1024
        * 1024
    ),

    # --------------------------------------------------------
    # EMAIL / GMAIL SMTP
    # --------------------------------------------------------

    MAIL_SERVER=Config.MAIL_SERVER,

    MAIL_PORT=Config.MAIL_PORT,

    MAIL_USERNAME=Config.MAIL_USERNAME,

    MAIL_APP_PASSWORD=Config.MAIL_APP_PASSWORD,

    MAIL_USE_TLS=Config.MAIL_USE_TLS,

    # --------------------------------------------------------
    # EMAIL OTP
    # --------------------------------------------------------

    EMAIL_OTP_EXPIRY_MINUTES=(
        Config.EMAIL_OTP_EXPIRY_MINUTES
    ),
)


# ============================================================
# SESSION COOKIE SETTINGS
# ============================================================

app.config.update(

    SESSION_COOKIE_HTTPONLY=True,

    SESSION_COOKIE_SAMESITE="Lax",

    # Keep False while developing on:
    # http://127.0.0.1:5000
    #
    # Change to True only when using HTTPS.
    SESSION_COOKIE_SECURE=False,
)


# ============================================================
# DATABASE
# ============================================================

db.init_app(
    app
)


# ============================================================
# CSRF PROTECTION
# ============================================================

install_csrf_protection(
    app
)


# ============================================================
# REGISTER BLUEPRINTS
# ============================================================

app.register_blueprint(
    auth_bp
)

app.register_blueprint(
    shop_bp
)

app.register_blueprint(
    admin_bp
)

app.register_blueprint(
    api_bp
)

app.register_blueprint(
    extras_bp
)

app.register_blueprint(
    features_bp
)

app.register_blueprint(
    advanced_bp
)

app.register_blueprint(
    part8_bp
)


# React bookstore page (Part 7). Existing Flask pages and authentication remain unchanged.
@app.route("/react-store")
@app.route("/react-store/<path:react_path>")
def react_store(react_path=""):
    return render_template("react_store.html")

install_extras(
    app
)


# ============================================================
# TEMPLATE CONTEXT
# ============================================================

@app.context_processor
def inject_global_template_values():
    """
    Values automatically available in every Jinja template.

    Templates can use:

        current_user
        cart_count
        notification_count
        recent_books
        current_year
        store_name
    """

    user = current_user()

    cart_count = 0
    notification_count = 0

    user_id = session.get(
        "user_id"
    )


    # --------------------------------------------------------
    # LOGGED-IN CUSTOMER CART
    # --------------------------------------------------------

    if user_id:

        try:

            database = db.get_db()

            row = database.execute(
                """
                SELECT
                    COALESCE(
                        SUM(quantity),
                        0
                    ) AS total

                FROM cart_items

                WHERE user_id = ?
                """,
                (
                    user_id,
                ),
            ).fetchone()

            if row is not None:

                cart_count = int(
                    row["total"]
                    or 0
                )

        except Exception:

            # Do not prevent the whole website from loading
            # if cart_items has not been created yet.
            cart_count = 0


    # --------------------------------------------------------
    # GUEST SESSION CART
    # --------------------------------------------------------

    else:

        cart = session.get(
            "cart",
            {},
        )

        if isinstance(
            cart,
            dict,
        ):

            for quantity in cart.values():

                try:

                    quantity = int(
                        quantity
                    )

                except (
                    ValueError,
                    TypeError,
                ):

                    continue

                if quantity > 0:

                    cart_count += (
                        quantity
                    )


    # --------------------------------------------------------
    # UNREAD NOTIFICATION COUNT
    # --------------------------------------------------------

    if user_id:

        try:

            row = db.get_db().execute(
                """
                SELECT
                    COUNT(*) AS total

                FROM notifications

                WHERE user_id = ?
                  AND is_read = 0
                """,
                (
                    user_id,
                ),
            ).fetchone()

            notification_count = (
                int(
                    row["total"]
                    or 0
                )
                if row
                else 0
            )

        except Exception:

            notification_count = 0


    # --------------------------------------------------------
    # RECENTLY VIEWED BOOKS
    # --------------------------------------------------------

    recent_books = []

    recent_ids = session.get(
        "recently_viewed_books",
        [],
    )

    if recent_ids:

        try:

            clean_ids = [
                int(value)
                for value in recent_ids
                if str(value).isdigit()
            ][:5]

            if clean_ids:

                marks = ",".join(
                    "?"
                    for _ in clean_ids
                )

                found = db.get_db().execute(
                    f"""
                    SELECT
                        id,
                        title,
                        author,
                        price_paise,
                        cover_image

                    FROM books

                    WHERE id IN ({marks})
                    """,
                    clean_ids,
                ).fetchall()

                found_by_id = {
                    int(row["id"]): row
                    for row in found
                }

                recent_books = [
                    found_by_id[value]
                    for value in clean_ids
                    if value in found_by_id
                ]

        except Exception:

            recent_books = []


    # --------------------------------------------------------
    # GLOBAL TEMPLATE VALUES
    # --------------------------------------------------------

    return {

        "current_user": user,

        "cart_count": cart_count,

        "notification_count": (
            notification_count
        ),

        "recent_books": (
            recent_books
        ),

        "current_year": (
            datetime.now().year
        ),

        "store_name": (
            "PageTurner Books"
        ),
        "low_stock_limit": LOW_STOCK_LIMIT,
    }


# ============================================================
# 413 - FILE TOO LARGE
# ============================================================

@app.errorhandler(413)
def file_too_large(error):

    return render_template(
        "error.html",
        code=413,
        heading="File Too Large",
        message=(
            "The uploaded file is too large. "
            "Please choose a smaller file "
            "and try again."
        ),
    ), 413


# ============================================================
# 404 - PAGE NOT FOUND
# ============================================================

@app.errorhandler(404)
def page_not_found(error):

    return render_template(
        "404.html"
    ), 404


# ============================================================
# 403 - FORBIDDEN
# ============================================================

@app.errorhandler(403)
def forbidden(error):

    return render_template(
        "403.html"
    ), 403


# ============================================================
# 500 - INTERNAL SERVER ERROR
# ============================================================

@app.errorhandler(500)
def internal_server_error(error):

    return render_template(
        "500.html"
    ), 500


# ============================================================
# START APPLICATION
# ============================================================

if __name__ == "__main__":

    app.run(
        host="127.0.0.1",
        port=5000,
        debug=True,
    )