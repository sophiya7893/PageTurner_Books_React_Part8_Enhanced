"""PageTurner Books Part 5: steps 61-75 helpers and routes.

The functions in this file deliberately keep concurrency-sensitive work inside
SQLite transactions and keep money as integer paise.
"""

import base64
import hashlib
import hmac
import json
import secrets
import smtplib
import struct
import time

from datetime import date, datetime, timedelta, timezone
from email.message import EmailMessage
from functools import wraps
from security import (
    current_user,
    login_required,
    admin_required
)
from flask import (
    Blueprint,
    abort,
    current_app,
    flash,
    jsonify,
    redirect,
    render_template,
    request,
    session,
    url_for,
)

from db import get_db
from security import current_user, login_required

from dotenv import load_dotenv

load_dotenv()



advanced_bp = Blueprint(
    "advanced",
    __name__,
)


# ============================================================
# GENERAL HASH HELPER
# ============================================================

def _hash(value):
    return hashlib.sha256(
        str(value).encode("utf-8")
    ).hexdigest()


# ============================================================
# CHECKOUT TOKEN
# ============================================================

def issue_checkout_token(db, user_id):
    raw = secrets.token_urlsafe(32)

    db.execute(
        """
        INSERT INTO checkout_tokens
        (
            user_id,
            token_hash
        )
        VALUES (?, ?)
        """,
        (
            user_id,
            _hash(raw),
        ),
    )

    db.commit()

    return raw


def checkout_token_row(
    db,
    user_id,
    raw,
):
    if not raw:
        return None

    return db.execute(
        """
        SELECT *
        FROM checkout_tokens
        WHERE user_id = ?
          AND token_hash = ?
        """,
        (
            user_id,
            _hash(raw),
        ),
    ).fetchone()


def mark_checkout_token_used(
    db,
    token_id,
    order_id,
):
    changed = db.execute(
        """
        UPDATE checkout_tokens

        SET
            order_id = ?,
            used_at = CURRENT_TIMESTAMP

        WHERE id = ?
          AND used_at IS NULL
        """,
        (
            order_id,
            token_id,
        ),
    )

    if changed.rowcount != 1:
        raise ValueError(
            "This checkout was already submitted."
        )


# ============================================================
# PRICING RULES
# ============================================================

def apply_pricing_rules(db, items):
    """
    One pricing engine used by cart/checkout/order code.
    Rules run by priority.
    """

    result = [
        dict(item)
        for item in items
    ]

    for item in result:

        item[
            "pricing_adjustment_paise"
        ] = 0

        item[
            "applied_rules"
        ] = []

        item[
            "priced_subtotal_paise"
        ] = (
            int(item["price_paise"])
            * int(item["quantity"])
        )

    rules = db.execute(
        """
        SELECT *
        FROM pricing_rules
        WHERE active = 1
        ORDER BY priority ASC, id ASC
        """
    ).fetchall()

    for rule in rules:

        # ----------------------------------------------------
        # BUY X GET Y
        # ----------------------------------------------------

        if rule["type"] == "buy_x_get_y":

            try:

                target = int(
                    rule["book_or_category"]
                )

                buy, free = [
                    int(x)
                    for x in rule["value"].split(
                        ":",
                        1,
                    )
                ]

            except (
                ValueError,
                TypeError,
            ):
                continue

            if buy <= 0 or free <= 0:
                continue

            for item in result:

                if int(item["id"]) != target:
                    continue

                group = buy + free

                free_units = (
                    int(item["quantity"])
                    // group
                ) * free

                discount = min(
                    item[
                        "priced_subtotal_paise"
                    ],
                    free_units
                    * int(
                        item["price_paise"]
                    ),
                )

                if discount:

                    item[
                        "pricing_adjustment_paise"
                    ] += discount

                    item[
                        "priced_subtotal_paise"
                    ] -= discount

                    item[
                        "applied_rules"
                    ].append(
                        f"Buy {buy} get {free} free"
                    )

        # ----------------------------------------------------
        # CATEGORY PERCENT DISCOUNT
        # ----------------------------------------------------

        elif rule["type"] == "category_percent":

            try:
                percent = int(
                    rule["value"]
                )

            except (
                ValueError,
                TypeError,
            ):
                continue

            if not 0 < percent <= 100:
                continue

            category = str(
                rule["book_or_category"]
            ).casefold()

            for item in result:

                cats = item.get(
                    "categories",
                    [],
                )

                names = [
                    str(
                        c["name"]
                        if hasattr(c, "keys")
                        else c.get(
                            "name",
                            "",
                        )
                    ).casefold()
                    for c in cats
                ]

                if category not in names:
                    continue

                discount = (
                    item[
                        "priced_subtotal_paise"
                    ]
                    * percent
                    // 100
                )

                if discount:

                    item[
                        "pricing_adjustment_paise"
                    ] += discount

                    item[
                        "priced_subtotal_paise"
                    ] -= discount

                    item[
                        "applied_rules"
                    ].append(
                        f"{percent}% off "
                        f"{rule['book_or_category']}"
                    )

    return (
        result,
        sum(
            int(
                item[
                    "priced_subtotal_paise"
                ]
            )
            for item in result
        ),
    )


# ============================================================
# GIFT CARDS
# ============================================================

def gift_card_balance(
    db,
    gift_card_id,
):
    row = db.execute(
        """
        SELECT
            COALESCE(
                SUM(amount_paise),
                0
            ) AS balance

        FROM gift_card_ledger

        WHERE gift_card_id = ?
        """,
        (
            gift_card_id,
        ),
    ).fetchone()

    return int(
        row["balance"] or 0
    )


def redeem_gift_card(
    db,
    code,
    requested_paise,
    order_id=None,
):
    card = db.execute(
        """
        SELECT *
        FROM gift_cards
        WHERE code_hash = ?
        """,
        (
            _hash(
                code.strip().upper()
            ),
        ),
    ).fetchone()

    if card is None:
        raise ValueError(
            "Unknown gift card code."
        )

    if (
        card["expires_at"]
        and card["expires_at"]
        < datetime.now(
            timezone.utc
        ).strftime(
            "%Y-%m-%d %H:%M:%S"
        )
    ):
        raise ValueError(
            "This gift card has expired."
        )

    balance = gift_card_balance(
        db,
        card["id"],
    )

    if balance <= 0:
        raise ValueError(
            "This gift card has already "
            "been fully used."
        )

    used = min(
        balance,
        max(
            0,
            int(requested_paise),
        ),
    )

    db.execute(
        """
        INSERT INTO gift_card_ledger
        (
            gift_card_id,
            order_id,
            amount_paise,
            reason
        )
        VALUES (?, ?, ?, ?)
        """,
        (
            card["id"],
            order_id,
            -used,
            "checkout redemption",
        ),
    )

    return used


# ============================================================
# BACKORDER FULFILMENT
# ============================================================

def fulfill_backorders(
    db,
    book_id,
):
    """
    Allocate available physical stock oldest-first.
    Caller owns transaction.
    """

    fulfilled = []

    rows = db.execute(
        """
        SELECT *
        FROM backorders

        WHERE book_id = ?
          AND status != 'fulfilled'

        ORDER BY
            created_at ASC,
            id ASC
        """,
        (
            book_id,
        ),
    ).fetchall()

    for row in rows:

        stock = db.execute(
            """
            SELECT stock
            FROM books
            WHERE id = ?
            """,
            (
                book_id,
            ),
        ).fetchone()

        available = (
            int(
                stock["stock"] or 0
            )
            if stock
            else 0
        )

        if available <= 0:
            break

        remaining = (
            int(row["quantity"])
            - int(
                row[
                    "fulfilled_quantity"
                ]
            )
        )

        take = min(
            available,
            remaining,
        )

        changed = db.execute(
            """
            UPDATE books

            SET stock = stock - ?

            WHERE id = ?
              AND stock >= ?
            """,
            (
                take,
                book_id,
                take,
            ),
        )

        if changed.rowcount != 1:
            break

        new_fulfilled = (
            int(
                row[
                    "fulfilled_quantity"
                ]
            )
            + take
        )

        status = (
            "fulfilled"
            if new_fulfilled
            >= int(row["quantity"])
            else "partial"
        )

        db.execute(
            """
            UPDATE backorders

            SET
                fulfilled_quantity = ?,
                status = ?

            WHERE id = ?
            """,
            (
                new_fulfilled,
                status,
                row["id"],
            ),
        )

        fulfilled.append(
            (
                row["id"],
                take,
            )
        )

    return fulfilled


# ============================================================
# ADMIN AUDIT LOG
# ============================================================

def audit_content(row):
    return "|".join(
        str(row[k] or "")
        for k in (
            "id",
            "user_id",
            "action",
            "target",
            "created_at",
        )
    )


def append_admin_log(
    db,
    user_id,
    action,
    target="",
):
    prev = db.execute(
        """
        SELECT row_hash
        FROM admin_log
        ORDER BY id DESC
        LIMIT 1
        """
    ).fetchone()

    previous_hash = (
        prev["row_hash"]
        if prev
        and prev["row_hash"]
        else ""
    )

    cur = db.execute(
        """
        INSERT INTO admin_log
        (
            user_id,
            action,
            target,
            previous_hash
        )
        VALUES (?, ?, ?, ?)
        """,
        (
            user_id,
            action,
            target,
            previous_hash,
        ),
    )

    row = db.execute(
        """
        SELECT *
        FROM admin_log
        WHERE id = ?
        """,
        (
            cur.lastrowid,
        ),
    ).fetchone()

    row_hash = _hash(
        previous_hash
        + audit_content(row)
    )

    db.execute(
        """
        UPDATE admin_log
        SET row_hash = ?
        WHERE id = ?
        """,
        (
            row_hash,
            row["id"],
        ),
    )

    return row["id"]


def verify_admin_log(db):

    rows = db.execute(
        """
        SELECT *
        FROM admin_log
        ORDER BY id ASC
        """
    ).fetchall()

    if (
        rows
        and all(
            not row["row_hash"]
            for row in rows
        )
    ):

        previous = ""

        for row in rows:

            row_hash = _hash(
                previous
                + audit_content(row)
            )

            db.execute(
                """
                UPDATE admin_log

                SET
                    previous_hash = ?,
                    row_hash = ?

                WHERE id = ?
                """,
                (
                    previous,
                    row_hash,
                    row["id"],
                ),
            )

            previous = row_hash

        db.commit()

        rows = db.execute(
            """
            SELECT *
            FROM admin_log
            ORDER BY id ASC
            """
        ).fetchall()

    previous = ""

    for row in rows:

        expected = _hash(
            previous
            + audit_content(row)
        )

        if (
            (row["previous_hash"] or "")
            != previous
            or
            (row["row_hash"] or "")
            != expected
        ):
            return (
                False,
                int(row["id"]),
            )

        previous = row["row_hash"]

    return True, None


# ============================================================
# OUTBOX
# ============================================================

def enqueue_outbox(
    db,
    event_type,
    payload,
):
    db.execute(
        """
        INSERT INTO outbox
        (
            event_type,
            payload
        )
        VALUES (?, ?)
        """,
        (
            event_type,
            json.dumps(
                payload,
                sort_keys=True,
            ),
        ),
    )


def send_pending_outbox(
    db,
    sender=print,
):
    rows = db.execute(
        """
        SELECT *
        FROM outbox

        WHERE status = 'pending'
          AND attempts < 3

        ORDER BY id
        """
    ).fetchall()

    for row in rows:

        try:

            sender(
                f"OUTBOX "
                f"{row['event_type']}: "
                f"{row['payload']}"
            )

            db.execute(
                """
                UPDATE outbox

                SET
                    status = 'sent',
                    attempts = attempts + 1,
                    sent_at = CURRENT_TIMESTAMP,
                    last_error = NULL

                WHERE id = ?
                  AND status = 'pending'
                """,
                (
                    row["id"],
                ),
            )

        except Exception as exc:

            attempts = (
                int(row["attempts"])
                + 1
            )

            status = (
                "failed"
                if attempts >= 3
                else "pending"
            )

            db.execute(
                """
                UPDATE outbox

                SET
                    attempts = ?,
                    status = ?,
                    last_error = ?

                WHERE id = ?
                """,
                (
                    attempts,
                    status,
                    str(exc)[:300],
                    row["id"],
                ),
            )

    db.commit()


# ============================================================
# ORIGINAL TOTP HELPERS
#
# Keep these because existing project tests may use them.
# ============================================================

def generate_totp_secret():
    return base64.b32encode(
        secrets.token_bytes(20)
    ).decode(
        "ascii"
    ).rstrip("=")


def totp_code(
    secret,
    counter=None,
):
    if counter is None:
        counter = (
            int(time.time())
            // 30
        )

    padded = (
        secret
        + "="
        * (
            (
                8
                - len(secret) % 8
            )
            % 8
        )
    )

    key = base64.b32decode(
        padded,
        casefold=True,
    )

    digest = hmac.new(
        key,
        struct.pack(
            ">Q",
            int(counter),
        ),
        hashlib.sha1,
    ).digest()

    offset = digest[-1] & 15

    number = (
        struct.unpack(
            ">I",
            digest[
                offset:
                offset + 4
            ],
        )[0]
        & 0x7fffffff
    ) % 1000000

    return f"{number:06d}"


def verify_totp(
    secret,
    code,
    last_counter=None,
    now=None,
):
    current = int(
        (
            time.time()
            if now is None
            else now
        )
        // 30
    )

    for counter in range(
        current - 1,
        current + 2,
    ):

        if (
            last_counter is not None
            and counter
            <= int(last_counter)
        ):
            continue

        if hmac.compare_digest(
            totp_code(
                secret,
                counter,
            ),
            str(code).zfill(6),
        ):
            return counter

    return None


def _secret_crypt(
    text,
    key_text,
):
    raw = text.encode()

    key = hashlib.sha256(
        key_text.encode()
    ).digest()

    return base64.urlsafe_b64encode(
        bytes(
            b
            ^ key[
                i % len(key)
            ]
            for i, b in enumerate(raw)
        )
    ).decode()


def _secret_decrypt(
    text,
    key_text,
):
    raw = base64.urlsafe_b64decode(
        text.encode()
    )

    key = hashlib.sha256(
        key_text.encode()
    ).digest()

    return bytes(
        b
        ^ key[
            i % len(key)
        ]
        for i, b in enumerate(raw)
    ).decode()


# ============================================================
# PERMISSIONS
# ============================================================

def permission_required(permission):

    def decorator(view):

        @wraps(view)
        def wrapped(
            *args,
            **kwargs,
        ):
            user = current_user()

            if user is None:

                return redirect(
                    url_for(
                        "auth.login",
                        next=request.url,
                    )
                )

            allowed = get_db().execute(
                """
                SELECT 1

                FROM role_permissions rp

                JOIN permissions p
                  ON p.id = rp.permission_id

                WHERE rp.role = ?
                  AND p.name = ?
                """,
                (
                    user["role"],
                    permission,
                ),
            ).fetchone()

            if allowed is None:
                abort(403)

            return view(
                *args,
                **kwargs,
            )

        return wrapped

    return decorator


# ============================================================
# API KEY AUTHENTICATION
# ============================================================

def api_key_required(scope):

    def decorator(view):

        @wraps(view)
        def wrapped(
            *args,
            **kwargs,
        ):
            raw = request.headers.get(
                "X-API-Key",
                "",
            ).strip()

            row = (
                get_db().execute(
                    """
                    SELECT *
                    FROM api_keys

                    WHERE key_hash = ?
                      AND active = 1
                    """,
                    (
                        _hash(raw),
                    ),
                ).fetchone()
                if raw
                else None
            )

            if row is None:

                return jsonify(
                    error="invalid_api_key"
                ), 401

            if row["scope"] != scope:

                return jsonify(
                    error="insufficient_scope",
                    required=scope,
                ), 403

            now = int(
                time.time()
            )

            db = get_db()

            db.execute(
                """
                DELETE FROM api_key_rate_limits
                WHERE requested_at < ?
                """,
                (
                    now - 60,
                ),
            )

            count = db.execute(
                """
                SELECT COUNT(*) AS c

                FROM api_key_rate_limits

                WHERE api_key_id = ?
                  AND requested_at >= ?
                """,
                (
                    row["id"],
                    now - 60,
                ),
            ).fetchone()["c"]

            if int(count) >= 30:

                db.commit()

                return jsonify(
                    error="rate_limit"
                ), 429

            db.execute(
                """
                INSERT INTO api_key_rate_limits
                (
                    api_key_id,
                    requested_at
                )
                VALUES (?, ?)
                """,
                (
                    row["id"],
                    now,
                ),
            )

            db.execute(
                """
                UPDATE api_keys
                SET last_used_at = CURRENT_TIMESTAMP
                WHERE id = ?
                """,
                (
                    row["id"],
                ),
            )

            db.commit()

            return view(
                *args,
                **kwargs,
            )

        return wrapped

    return decorator


# ============================================================
# API V2 BOOKS
# ============================================================

@advanced_bp.route(
    "/api/v2/books"
)
@api_key_required("read_books")
def api_v2_books():

    db = get_db()

    after = max(
        0,
        request.args.get(
            "after",
            0,
            type=int,
        )
        or 0,
    )

    limit = min(
        50,
        max(
            1,
            request.args.get(
                "limit",
                10,
                type=int,
            )
            or 10,
        ),
    )

    rows = db.execute(
        """
        SELECT
            id,
            title,
            author,
            price_paise,
            stock

        FROM books

        WHERE id > ?

        ORDER BY id

        LIMIT ?
        """,
        (
            after,
            limit + 1,
        ),
    ).fetchall()

    has_more = (
        len(rows) > limit
    )

    rows = rows[:limit]

    return jsonify(
        books=[
            dict(row)
            for row in rows
        ],
        next_cursor=(
            int(rows[-1]["id"])
            if rows
            and has_more
            else None
        ),
    )


# ============================================================
# API V2 ORDERS
# ============================================================

@advanced_bp.route(
    "/api/v2/orders"
)
@api_key_required("read_orders")
def api_v2_orders():

    user = current_user()

    if user is None:

        return jsonify(
            error="login_required"
        ), 401

    rows = get_db().execute(
        """
        SELECT
            id,
            status,
            total_paise,
            created_at

        FROM orders

        WHERE user_id = ?

        ORDER BY id DESC

        LIMIT 50
        """,
        (
            user["id"],
        ),
    ).fetchall()

    return jsonify(
        orders=[
            dict(row)
            for row in rows
        ]
    )


# ============================================================
# API KEYS PAGE
# ============================================================

@advanced_bp.route(
    "/account/api-keys",
    methods=[
        "GET",
        "POST",
    ],
)
@login_required
def api_keys_page():

    db = get_db()

    uid = session[
        "user_id"
    ]

    shown = None

    if request.method == "POST":

        scope = request.form.get(
            "scope",
            "",
        )

        if scope not in (
            "read_books",
            "read_orders",
        ):
            abort(400)

        raw = (
            "pt_"
            + secrets.token_urlsafe(30)
        )

        db.execute(
            """
            INSERT INTO api_keys
            (
                user_id,
                key_hash,
                scope,
                label
            )
            VALUES (?, ?, ?, ?)
            """,
            (
                uid,
                _hash(raw),
                scope,
                request.form.get(
                    "label",
                    "",
                )[:60],
            ),
        )

        db.commit()

        shown = raw

    keys = db.execute(
        """
        SELECT
            id,
            scope,
            label,
            active,
            created_at,
            last_used_at

        FROM api_keys

        WHERE user_id = ?

        ORDER BY id DESC
        """,
        (
            uid,
        ),
    ).fetchall()

    return render_template(
        "advanced_api_keys.html",
        keys=keys,
        shown_key=shown,
    )


@advanced_bp.post(
    "/account/api-keys/<int:key_id>/delete"
)
@login_required
def delete_api_key(key_id):

    db = get_db()

    db.execute(
        """
        DELETE FROM api_keys
        WHERE id = ?
          AND user_id = ?
        """,
        (
            key_id,
            session["user_id"],
        ),
    )

    db.commit()

    flash(
        "API key deleted.",
        "success",
    )

    return redirect(
        url_for(
            "advanced.api_keys_page"
        )
    )


# ============================================================
# ADMIN AUDIT VERIFY
# ============================================================

@advanced_bp.route(
    "/admin/audit/verify"
)
@permission_required("audit.verify")
def verify_log_page():

    ok, broken = verify_admin_log(
        get_db()
    )

    return render_template(
        "advanced_audit_verify.html",
        ok=ok,
        broken=broken,
    )


# ============================================================
# GROWTH REPORT
# ============================================================

@advanced_bp.route(
    "/admin/growth-report"
)
@permission_required("reports.view")
def growth_report():

    rows = get_db().execute(
        """
        WITH monthly AS
        (
            SELECT
                substr(created_at, 1, 7) AS month,
                SUM(total_paise) AS revenue_paise

            FROM orders

            WHERE status != 'Cancelled'

            GROUP BY
                substr(created_at, 1, 7)
        ),

        x AS
        (
            SELECT
                month,
                revenue_paise,

                LAG(revenue_paise)
                OVER(
                    ORDER BY month
                ) AS previous_paise,

                SUM(revenue_paise)
                OVER(
                    ORDER BY month
                    ROWS UNBOUNDED PRECEDING
                ) AS running_paise

            FROM monthly
        )

        SELECT *
        FROM x
        ORDER BY month
        """
    ).fetchall()

    data = []

    for row in rows:

        item = dict(row)

        previous = item[
            "previous_paise"
        ]

        item[
            "change_percent"
        ] = (
            None
            if not previous
            else round(
                (
                    item[
                        "revenue_paise"
                    ]
                    - previous
                )
                * 100
                / previous,
                2,
            )
        )

        data.append(item)

    return render_template(
        "advanced_growth_report.html",
        rows=data,
    )


# ============================================================
# OUTBOX ADMIN
# ============================================================

@advanced_bp.route(
    "/admin/outbox"
)
@permission_required("orders.manage")
def outbox_page():

    rows = get_db().execute(
        """
        SELECT *
        FROM outbox
        ORDER BY id DESC
        LIMIT 200
        """
    ).fetchall()

    return render_template(
        "advanced_outbox.html",
        rows=rows,
    )


@advanced_bp.post(
    "/admin/outbox/send"
)
@permission_required("orders.manage")
def outbox_send():

    send_pending_outbox(
        get_db()
    )

    flash(
        "Pending outbox rows processed.",
        "success",
    )

    return redirect(
        url_for(
            "advanced.outbox_page"
        )
    )


# ============================================================
# PRICING RULE ADMIN
# ============================================================

@advanced_bp.route(
    "/admin/pricing-rules",
    methods=[
        "GET",
        "POST",
    ],
)
@permission_required("coupons.edit")
def pricing_rules_page():

    db = get_db()

    if request.method == "POST":

        typ = request.form.get(
            "type",
            "",
        )

        target = request.form.get(
            "book_or_category",
            "",
        ).strip()

        value = request.form.get(
            "value",
            "",
        ).strip()

        priority = request.form.get(
            "priority",
            100,
            type=int,
        )

        if (
            typ not in (
                "buy_x_get_y",
                "category_percent",
            )
            or not target
            or not value
        ):
            abort(400)

        db.execute(
            """
            INSERT INTO pricing_rules
            (
                type,
                book_or_category,
                value,
                priority
            )
            VALUES (?, ?, ?, ?)
            """,
            (
                typ,
                target,
                value,
                priority,
            ),
        )

        db.commit()

        flash(
            "Pricing rule added.",
            "success",
        )

    rows = db.execute(
        """
        SELECT *
        FROM pricing_rules
        ORDER BY priority, id
        """
    ).fetchall()

    return render_template(
        "advanced_pricing_rules.html",
        rows=rows,
    )



# ============================================================
# ADMIN SUBSCRIPTION MANAGEMENT DASHBOARD
# ============================================================

# ============================================================
# CUSTOMER: CREATE SUBSCRIPTION
# ============================================================

@advanced_bp.route("/subscribe", methods=["GET", "POST"])
@login_required
def subscribe():

    db = get_db()
    user = current_user()

    categories = db.execute("""
        SELECT id, name
        FROM categories
        ORDER BY name
    """).fetchall()

    if request.method == "POST":

        user_id = user["id"]
        category_id = request.form.get("category_id", type=int)

        if not category_id:
            flash("Please select a category.", "warning")
            return redirect(url_for("advanced.subscribe"))

        category = db.execute("""
            SELECT id
            FROM categories
            WHERE id = ?
        """, (category_id,)).fetchone()

        if not category:
            flash("Invalid category selected.", "danger")
            return redirect(url_for("advanced.subscribe"))

        existing = db.execute("""
            SELECT id
            FROM subscriptions
            WHERE user_id = ?
              AND category_id = ?
              AND active = 1
        """, (user_id, category_id)).fetchone()

        if existing:
            flash(
                "You already subscribed to this category.",
                "info"
            )
            return redirect(
                url_for("advanced.my_subscriptions")
            )

        next_due_date = (
            date.today() + timedelta(days=30)
        ).isoformat()

        db.execute("""
            INSERT INTO subscriptions (
                user_id,
                category_id,
                active,
                next_due_date
            )
            VALUES (?, ?, 1, ?)
        """, (
            user_id,
            category_id,
            next_due_date
        ))

        db.commit()

        flash(
            "Subscription created successfully!",
            "success"
        )

        return redirect(
            url_for("advanced.my_subscriptions")
        )

    return render_template(
        "subscribe.html",
        categories=categories
    )


# ============================================================
# CUSTOMER: MY SUBSCRIPTIONS
# ============================================================

@advanced_bp.route("/my-subscriptions")
@login_required
def my_subscriptions():

    db = get_db()
    user = current_user()

    subscriptions = db.execute("""
        SELECT
            s.*,
            c.name AS category_name
        FROM subscriptions s
        JOIN categories c
            ON c.id = s.category_id
        WHERE s.user_id = ?
        ORDER BY s.id DESC
    """, (user["id"],)).fetchall()

    return render_template(
        "user_subscriptions.html",
        subscriptions=subscriptions
    )


# ============================================================
# CUSTOMER: CANCEL SUBSCRIPTION
# ============================================================

@advanced_bp.route(
    "/my-subscriptions/cancel/<int:subscription_id>",
    methods=["POST"]
)
@login_required
def cancel_subscription(subscription_id):

    db = get_db()
    user = current_user()

    subscription = db.execute("""
        SELECT id
        FROM subscriptions
        WHERE id = ?
          AND user_id = ?
          AND active = 1
    """, (
        subscription_id,
        user["id"]
    )).fetchone()

    if not subscription:
        flash("Subscription not found.", "warning")
        return redirect(
            url_for("advanced.my_subscriptions")
        )

    db.execute("""
        UPDATE subscriptions
        SET active = 0
        WHERE id = ?
          AND user_id = ?
    """, (
        subscription_id,
        user["id"]
    ))

    db.commit()

    flash(
        "Subscription cancelled successfully.",
        "success"
    )

    return redirect(
        url_for("advanced.my_subscriptions")
    )


# ============================================================
# ADMIN: VIEW ALL SUBSCRIPTIONS
# ============================================================

@advanced_bp.route("/admin/subscriptions", methods=["GET"])
@permission_required("subscriptions.run")
def admin_subscriptions():

    db = get_db()

    today = date.today().isoformat()

    # All subscriptions
    subscriptions = db.execute("""
        SELECT
            s.*,
            u.name AS customer_name,
            u.email AS email,
            c.name AS category_name
        FROM subscriptions s
        JOIN users u
            ON u.id = s.user_id
        JOIN categories c
            ON c.id = s.category_id
        ORDER BY s.id DESC
    """).fetchall()

    # Active subscriptions
    active_count = db.execute("""
        SELECT COUNT(*)
        FROM subscriptions
        WHERE active = 1
    """).fetchone()[0]

    # Due subscriptions
    due_today_count = db.execute("""
        SELECT COUNT(*)
        FROM subscriptions
        WHERE active = 1
          AND next_due_date <= ?
    """, (today,)).fetchone()[0]

    # Successfully processed subscriptions
    completed_count = db.execute("""
        SELECT COUNT(*)
        FROM subscription_runs
        WHERE status = 'created'
    """).fetchone()[0]

    # Recent subscription processing history
    recent_runs = db.execute("""
        SELECT *
        FROM subscription_runs
        ORDER BY id DESC
        LIMIT 10
    """).fetchall()

    return render_template(
        "subscriptions.html",
        subscriptions=subscriptions,
        active_count=active_count,
        due_today_count=due_today_count,
        completed_count=completed_count,
        recent_runs=recent_runs
    )


# ============================================================
# ADMIN: PROCESS SUBSCRIPTIONS
# ============================================================

@advanced_bp.route("/admin/subscriptions/run", methods=["POST"])
@admin_required
def run_subscriptions():
    flash(
        "Subscription processing is not configured yet.",
        "warning"
    )
    return redirect(url_for("advanced.admin_subscriptions"))
# ============================================================
# GIFT CARDS PAGE
# ============================================================

@advanced_bp.route(
    "/gift-cards",
    methods=[
        "GET",
        "POST",
    ],
)
@login_required
def gift_cards_page():

    db = get_db()

    shown = None

    if request.method == "POST":

        amount = (
            request.form.get(
                "amount_paise",
                type=int,
            )
            or 0
        )

        if amount < 10000:

            flash(
                (
                    "Gift card minimum "
                    "is ₹100.00."
                ),
                "danger",
            )

        else:

            shown = (
                "PTG-"
                + secrets.token_hex(
                    8
                ).upper()
            )

            cur = db.execute(
                """
                INSERT INTO gift_cards
                (
                    code_hash,
                    purchaser_user_id,
                    initial_paise
                )
                VALUES (?, ?, ?)
                """,
                (
                    _hash(shown),
                    session["user_id"],
                    amount,
                ),
            )

            db.execute(
                """
                INSERT INTO gift_card_ledger
                (
                    gift_card_id,
                    amount_paise,
                    reason
                )
                VALUES (
                    ?, ?,
                    'purchase'
                )
                """,
                (
                    cur.lastrowid,
                    amount,
                ),
            )

            db.commit()

    cards = db.execute(
        """
        SELECT
            g.id,
            g.initial_paise,
            g.expires_at,
            g.created_at,
            COALESCE(
                SUM(l.amount_paise),
                0
            ) AS balance_paise

        FROM gift_cards g

        LEFT JOIN gift_card_ledger l
          ON l.gift_card_id = g.id

        WHERE g.purchaser_user_id = ?

        GROUP BY g.id

        ORDER BY g.id DESC
        """,
        (
            session["user_id"],
        ),
    ).fetchall()

    return render_template(
        "advanced_gift_cards.html",
        cards=cards,
        shown_code=shown,
    )


# ============================================================
# RESTOCK
# ============================================================

@advanced_bp.post(
    "/admin/books/<int:book_id>/restock"
)
@permission_required("books.edit")
def restock_book(book_id):

    qty = (
        request.form.get(
            "quantity",
            type=int,
        )
        or 0
    )

    if qty <= 0:
        abort(400)

    db = get_db()

    try:

        db.execute(
            "BEGIN IMMEDIATE"
        )

        db.execute(
            """
            UPDATE books

            SET stock = stock + ?

            WHERE id = ?
            """,
            (
                qty,
                book_id,
            ),
        )

        fulfilled = fulfill_backorders(
            db,
            book_id,
        )

        db.commit()

    except Exception:

        db.rollback()
        raise

    flash(
        (
            f"Restocked {qty}; allocated "
            f"{sum(x[1] for x in fulfilled)} "
            "copy/copies to the oldest "
            "backorders."
        ),
        "success",
    )

    return redirect(
        request.referrer
        or url_for(
            "admin.admin_home"
        )
    )


# ============================================================
# LOCKED BOOK EDIT
# ============================================================

@advanced_bp.route(
    "/admin/books/<int:book_id>/locked-edit",
    methods=[
        "GET",
        "POST",
    ],
)
@permission_required("books.edit")
def locked_book_edit(book_id):

    db = get_db()

    book = db.execute(
        """
        SELECT *
        FROM books
        WHERE id = ?
        """,
        (
            book_id,
        ),
    ).fetchone()

    if book is None:
        abort(404)

    if request.method == "POST":

        version = request.form.get(
            "version",
            type=int,
        )

        title = request.form.get(
            "title",
            "",
        ).strip()

        stock = request.form.get(
            "stock",
            type=int,
        )

        if (
            not title
            or stock is None
            or stock < 0
        ):
            abort(400)

        changed = db.execute(
            """
            UPDATE books

            SET
                title = ?,
                stock = ?,
                version = version + 1

            WHERE id = ?
              AND version = ?
            """,
            (
                title,
                stock,
                book_id,
                version,
            ),
        )

        if changed.rowcount != 1:

            db.rollback()

            flash(
                (
                    "This book was changed by "
                    "another admin. Reload before "
                    "saving again."
                ),
                "danger",
            )

            return redirect(
                url_for(
                    "advanced.locked_book_edit",
                    book_id=book_id,
                )
            )

        db.commit()

        flash(
            "Book saved.",
            "success",
        )

        return redirect(
            url_for(
                "advanced.locked_book_edit",
                book_id=book_id,
            )
        )

    return render_template(
        "advanced_locked_book_edit.html",
        book=book,
    )


# ============================================================
# EMAIL OTP HELPERS
# ============================================================

def generate_email_otp():
    """
    Generate a cryptographically secure 6-digit OTP.
    """

    return (
        f"{secrets.randbelow(1_000_000):06d}"
    )


def email_otp_digest(
    user_id,
    code,
):
    """
    Hash the OTP using HMAC + SECRET_KEY.

    The raw 6-digit code is never stored.
    """

    key = current_app.config[
        "SECRET_KEY"
    ].encode(
        "utf-8"
    )

    message = (
        f"{user_id}:{code}"
    ).encode(
        "utf-8"
    )

    return hmac.new(
        key,
        message,
        hashlib.sha256,
    ).hexdigest()


def send_otp_email(
    recipient_email,
    code,
):
    """
    Send a PageTurner Books OTP through SMTP.
    """

    username = current_app.config.get(
        "MAIL_USERNAME",
        "",
    ).strip()

    app_password = (
        current_app.config.get(
            "MAIL_APP_PASSWORD",
            "",
        ).strip()
    )

    mail_server = (
        current_app.config.get(
            "MAIL_SERVER",
            "smtp.gmail.com",
        )
    )

    mail_port = int(
        current_app.config.get(
            "MAIL_PORT",
            587,
        )
    )

    if not username:

        raise RuntimeError(
            (
                "MAIL_USERNAME environment "
                "variable is not configured."
            )
        )

    if not app_password:

        raise RuntimeError(
            (
                "MAIL_APP_PASSWORD environment "
                "variable is not configured."
            )
        )

    message = EmailMessage()

    message[
        "Subject"
    ] = (
        "Your PageTurner Books "
        "authentication code"
    )

    message["From"] = username

    message[
        "To"
    ] = recipient_email

    message.set_content(
        f"""Hello,

Your PageTurner Books authentication code is:

{code}

This code expires in 5 minutes.

If you did not request this code, you can ignore this email.

PageTurner Books
"""
    )

    with smtplib.SMTP(
        mail_server,
        mail_port,
        timeout=20,
    ) as smtp:

        smtp.ehlo()

        if current_app.config.get(
            "MAIL_USE_TLS",
            True,
        ):
            smtp.starttls()
            smtp.ehlo()

        smtp.login(
            username,
            app_password,
        )

        smtp.send_message(
            message
        )


def create_email_otp(
    db,
    user_id,
    recipient_email,
):
    """
    Create and email a fresh OTP.
    Previous unused OTPs are invalidated.
    """

    code = generate_email_otp()

    expiry_minutes = int(
        current_app.config.get(
            "EMAIL_OTP_EXPIRY_MINUTES",
            5,
        )
    )

    expires_at = (
        datetime.now(
            timezone.utc
        )
        + timedelta(
            minutes=expiry_minutes
        )
    ).strftime(
        "%Y-%m-%d %H:%M:%S"
    )

    try:

        db.execute(
            "BEGIN IMMEDIATE"
        )

        db.execute(
            """
            UPDATE email_otp_codes

            SET used_at = CURRENT_TIMESTAMP

            WHERE user_id = ?
              AND used_at IS NULL
            """,
            (
                user_id,
            ),
        )

        cursor = db.execute(
            """
            INSERT INTO email_otp_codes
            (
                user_id,
                code_hash,
                expires_at
            )
            VALUES (?, ?, ?)
            """,
            (
                user_id,
                email_otp_digest(
                    user_id,
                    code,
                ),
                expires_at,
            ),
        )

        otp_id = (
            cursor.lastrowid
        )

        db.commit()

    except Exception:

        db.rollback()
        raise

    try:

        send_otp_email(
            recipient_email,
            code,
        )

    except Exception:

        # If delivery fails, invalidate the
        # code so it can never be verified.
        db.execute(
            """
            UPDATE email_otp_codes

            SET used_at = CURRENT_TIMESTAMP

            WHERE id = ?
            """,
            (
                otp_id,
            ),
        )

        db.commit()

        raise

    return otp_id


def verify_email_otp(
    db,
    user_id,
    submitted_code,
):
    """
    Verify newest unused email OTP.

    Returns:
        (True, None)
        (False, "missing")
        (False, "expired")
        (False, "invalid")
        (False, "attempts")
    """

    code = str(
        submitted_code or ""
    ).strip()

    if (
        len(code) != 6
        or not code.isdigit()
    ):
        return (
            False,
            "invalid",
        )

    otp = db.execute(
        """
        SELECT *
        FROM email_otp_codes

        WHERE user_id = ?
          AND used_at IS NULL

        ORDER BY id DESC

        LIMIT 1
        """,
        (
            user_id,
        ),
    ).fetchone()

    if otp is None:

        return (
            False,
            "missing",
        )

    now_text = datetime.now(
        timezone.utc
    ).strftime(
        "%Y-%m-%d %H:%M:%S"
    )

    if (
        otp["expires_at"]
        <= now_text
    ):

        db.execute(
            """
            UPDATE email_otp_codes

            SET used_at = CURRENT_TIMESTAMP

            WHERE id = ?
            """,
            (
                otp["id"],
            ),
        )

        db.commit()

        return (
            False,
            "expired",
        )

    # Check whether the optional attempts
    # column has been added.
    table_info = db.execute(
        """
        PRAGMA table_info(
            email_otp_codes
        )
        """
    ).fetchall()

    column_names = {
        row["name"]
        for row in table_info
    }

    has_attempts = (
        "attempts"
        in column_names
    )

    if has_attempts:

        attempts = int(
            otp["attempts"]
            or 0
        )

        if attempts >= 5:

            db.execute(
                """
                UPDATE email_otp_codes

                SET used_at =
                    CURRENT_TIMESTAMP

                WHERE id = ?
                """,
                (
                    otp["id"],
                ),
            )

            db.commit()

            return (
                False,
                "attempts",
            )

    expected_hash = (
        email_otp_digest(
            user_id,
            code,
        )
    )

    correct = (
        hmac.compare_digest(
            otp["code_hash"],
            expected_hash,
        )
    )

    if not correct:

        if has_attempts:

            db.execute(
                """
                UPDATE email_otp_codes

                SET attempts =
                    attempts + 1

                WHERE id = ?
                """,
                (
                    otp["id"],
                ),
            )

            db.commit()

        return (
            False,
            "invalid",
        )

    result = db.execute(
        """
        UPDATE email_otp_codes

        SET used_at = CURRENT_TIMESTAMP

        WHERE id = ?
          AND used_at IS NULL
        """,
        (
            otp["id"],
        ),
    )

    db.commit()

    if result.rowcount != 1:

        return (
            False,
            "invalid",
        )

    return (
        True,
        None,
    )


def email_two_factor_enabled(
    db,
    user_id,
):
    """
    Check whether EMAIL 2FA is enabled.

    EMAIL_OTP distinguishes email 2FA from
    the older authenticator-app implementation.
    """

    credential = db.execute(
        """
        SELECT
            enabled,
            secret_encrypted

        FROM totp_credentials

        WHERE user_id = ?
        """,
        (
            user_id,
        ),
    ).fetchone()

    return bool(
        credential
        and int(
            credential["enabled"]
            or 0
        ) == 1
        and credential[
            "secret_encrypted"
        ] == "EMAIL_OTP"
    )


# ============================================================
# EMAIL 2FA SETUP
# ============================================================

@advanced_bp.route(
    "/account/2fa",
    methods=[
        "GET",
        "POST",
    ],
)
@login_required
def two_factor_setup():

    db = get_db()

    uid = session[
        "user_id"
    ]

    user = db.execute(
        """
        SELECT
            id,
            name,
            email

        FROM users

        WHERE id = ?

        LIMIT 1
        """,
        (
            uid,
        ),
    ).fetchone()

    if user is None:
        abort(404)

    credential = db.execute(
        """
        SELECT *
        FROM totp_credentials
        WHERE user_id = ?
        """,
        (
            uid,
        ),
    ).fetchone()

    enabled = email_two_factor_enabled(
        db,
        uid,
    )

    # --------------------------------------------------------
    # HANDLE FORM
    # --------------------------------------------------------

    if request.method == "POST":

        action = request.form.get(
            "action",
            "",
        ).strip()

        # ----------------------------------------------------
        # SEND SETUP CODE
        # ----------------------------------------------------

        if action == "send_code":

            if enabled:

                flash(
                    (
                        "Email two-factor "
                        "authentication is already "
                        "enabled."
                    ),
                    "info",
                )

                return redirect(
                    url_for(
                        "advanced.two_factor_setup"
                    )
                )

            try:

                create_email_otp(
                    db,
                    uid,
                    user["email"],
                )

            except Exception as exc:

                current_app.logger.exception(
                    (
                        "Unable to send email "
                        "2FA code: %s"
                    ),
                    exc,
                )

                flash(
                    (
                        "The authentication code "
                        "could not be sent. Check "
                        "your email configuration."
                    ),
                    "danger",
                )

                return redirect(
                    url_for(
                        "advanced.two_factor_setup"
                    )
                )

            session[
                "email_otp_pending"
            ] = True

            flash(
                (
                    "A 6-digit authentication "
                    f"code was sent to "
                    f"{user['email']}."
                ),
                "success",
            )

            return redirect(
                url_for(
                    "advanced.two_factor_setup"
                )
            )

        # ----------------------------------------------------
        # VERIFY SETUP CODE
        # ----------------------------------------------------

        if action == "verify_code":

            success, error = (
                verify_email_otp(
                    db,
                    uid,
                    request.form.get(
                        "code",
                        "",
                    ),
                )
            )

            if not success:

                if error == "expired":

                    message = (
                        "The authentication code "
                        "has expired. Send a new code."
                    )

                elif error == "missing":

                    message = (
                        "No active authentication "
                        "code was found. Send a new "
                        "code."
                    )

                elif error == "attempts":

                    message = (
                        "Too many incorrect attempts. "
                        "Send a new authentication "
                        "code."
                    )

                else:

                    message = (
                        "Invalid authentication code."
                    )

                flash(
                    message,
                    "danger",
                )

                return redirect(
                    url_for(
                        "advanced.two_factor_setup"
                    )
                )

            # -----------------------------------------------
            # ENABLE EMAIL 2FA
            # -----------------------------------------------

            if credential is None:

                placeholder = (
                    "EMAIL-2FA-"
                    + secrets.token_urlsafe(
                        32
                    )
                )

                db.execute(
                    """
                    INSERT INTO totp_credentials
                    (
                        user_id,
                        secret_hash,
                        secret_encrypted,
                        enabled,
                        last_counter
                    )

                    VALUES (
                        ?, ?, 'EMAIL_OTP',
                        1, NULL
                    )
                    """,
                    (
                        uid,
                        _hash(
                            placeholder
                        ),
                    ),
                )

            else:

                db.execute(
                    """
                    UPDATE totp_credentials

                    SET
                        secret_hash = ?,
                        secret_encrypted =
                            'EMAIL_OTP',
                        enabled = 1,
                        last_counter = NULL

                    WHERE user_id = ?
                    """,
                    (
                        _hash(
                            (
                                "EMAIL-2FA-"
                                + secrets.token_urlsafe(
                                    32
                                )
                            )
                        ),
                        uid,
                    ),
                )

            db.commit()

            session.pop(
                "email_otp_pending",
                None,
            )

            flash(
                (
                    "Email two-factor "
                    "authentication has been "
                    "enabled successfully."
                ),
                "success",
            )

            return redirect(
                url_for(
                    "advanced.two_factor_setup"
                )
            )

        # ----------------------------------------------------
        # DISABLE EMAIL 2FA
        # ----------------------------------------------------

        if action == "disable":

            if not enabled:

                flash(
                    (
                        "Email two-factor "
                        "authentication is not "
                        "enabled."
                    ),
                    "info",
                )

                return redirect(
                    url_for(
                        "advanced.two_factor_setup"
                    )
                )

            db.execute(
                """
                UPDATE totp_credentials

                SET
                    enabled = 0,
                    last_counter = NULL

                WHERE user_id = ?
                  AND secret_encrypted =
                      'EMAIL_OTP'
                """,
                (
                    uid,
                ),
            )

            db.execute(
                """
                UPDATE email_otp_codes

                SET used_at = CURRENT_TIMESTAMP

                WHERE user_id = ?
                  AND used_at IS NULL
                """,
                (
                    uid,
                ),
            )

            db.commit()

            session.pop(
                "email_otp_pending",
                None,
            )

            flash(
                (
                    "Email two-factor "
                    "authentication has been "
                    "disabled."
                ),
                "success",
            )

            return redirect(
                url_for(
                    "advanced.two_factor_setup"
                )
            )

        abort(400)

    # --------------------------------------------------------
    # CHECK WHETHER A LIVE SETUP CODE EXISTS
    # --------------------------------------------------------

    now_text = datetime.now(
        timezone.utc
    ).strftime(
        "%Y-%m-%d %H:%M:%S"
    )

    pending_otp = db.execute(
        """
        SELECT id

        FROM email_otp_codes

        WHERE user_id = ?
          AND used_at IS NULL
          AND expires_at > ?

        ORDER BY id DESC

        LIMIT 1
        """,
        (
            uid,
            now_text,
        ),
    ).fetchone()

    otp_pending = bool(
        pending_otp
    )

    if not otp_pending:

        session.pop(
            "email_otp_pending",
            None,
        )

    return render_template(
        "advanced_2fa.html",
        credential=credential,
        email=user["email"],
        enabled=enabled,
        otp_pending=otp_pending,
    )


# ============================================================
# CREATE BACKORDER
# ============================================================

@advanced_bp.post(
    "/backorder/<int:book_id>"
)
@login_required
def create_backorder(book_id):

    qty = max(
        1,
        request.form.get(
            "quantity",
            1,
            type=int,
        )
        or 1,
    )

    db = get_db()

    uid = session[
        "user_id"
    ]

    try:

        db.execute(
            "BEGIN IMMEDIATE"
        )

        book = db.execute(
            """
            SELECT *
            FROM books
            WHERE id = ?
            """,
            (
                book_id,
            ),
        ).fetchone()

        user = db.execute(
            """
            SELECT *
            FROM users
            WHERE id = ?
            """,
            (
                uid,
            ),
        ).fetchone()

        address = db.execute(
            """
            SELECT *
            FROM addresses

            WHERE user_id = ?

            ORDER BY
                is_default DESC,
                id DESC

            LIMIT 1
            """,
            (
                uid,
            ),
        ).fetchone()

        if not book:
            abort(404)

        if not address:

            raise ValueError(
                (
                    "Add a delivery address "
                    "before joining a "
                    "backorder queue."
                )
            )

        price = int(
            book["price_paise"]
        )

        total = price * qty

        cur = db.execute(
            """
            INSERT INTO orders
            (
                user_id,
                customer_name,
                email,
                address_snapshot,
                subtotal_paise,
                total_paise,
                status,
                backorder
            )

            VALUES (
                ?, ?, ?, ?, ?, ?,
                'Placed',
                1
            )
            """,
            (
                uid,
                user["name"],
                user["email"],
                (
                    f"{address['line1']}, "
                    f"{address['city']} "
                    f"{address['pincode']}"
                ),
                total,
                total,
            ),
        )

        order_id = (
            cur.lastrowid
        )

        db.execute(
            """
            INSERT INTO order_items
            (
                order_id,
                book_id,
                quantity,
                price_paise
            )
            VALUES (?, ?, ?, ?)
            """,
            (
                order_id,
                book_id,
                qty,
                price,
            ),
        )

        db.execute(
            """
            INSERT INTO backorders
            (
                order_id,
                book_id,
                quantity
            )
            VALUES (?, ?, ?)
            """,
            (
                order_id,
                book_id,
                qty,
            ),
        )

        enqueue_outbox(
            db,
            "backorder_joined",
            {
                "order_id":
                    order_id,
                "book_id":
                    book_id,
                "quantity":
                    qty,
            },
        )

        db.commit()

    except ValueError as exc:

        db.rollback()

        flash(
            str(exc),
            "danger",
        )

        return redirect(
            url_for(
                "shop.book_detail",
                book_id=book_id,
            )
        )

    except Exception:

        db.rollback()
        raise

    flash(
        (
            f"Backorder #{order_id} created. "
            "Stock will be allocated "
            "oldest first."
        ),
        "success",
    )

    return redirect(
        url_for(
            "shop.order_confirmation",
            order_id=order_id,
        )
    )

