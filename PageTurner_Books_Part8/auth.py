import hashlib
import secrets
from datetime import datetime, timedelta, timezone

from flask import (
    Blueprint,
    current_app,
    flash,
    redirect,
    render_template,
    request,
    session,
    url_for,
)

from werkzeug.security import (
    check_password_hash,
    generate_password_hash,
)

from db import get_db
from security import login_required

from dotenv import load_dotenv

load_dotenv()  




# ============================================================
# AUTH BLUEPRINT
# ============================================================

auth_bp = Blueprint(
    "auth",
    __name__,
)


# ============================================================
# TIME HELPERS
# ============================================================

def utc_now():
    return datetime.now(
        timezone.utc
    )


def db_timestamp(value):
    return value.astimezone(
        timezone.utc
    ).strftime(
        "%Y-%m-%d %H:%M:%S"
    )


# ============================================================
# PASSWORD RESET TOKEN HELPER
# ============================================================

def token_digest(token):
    return hashlib.sha256(
        token.encode("utf-8")
    ).hexdigest()


# 
# ============================================================
# LOGIN ATTEMPT HELPERS
# 5 WRONG ATTEMPTS = 5 MINUTE LOCKOUT
# ============================================================

MAX_LOGIN_ATTEMPTS = 5
LOCKOUT_DURATION_MINUTES = 5


def record_login_attempt(db, email, success):
    db.execute(
        """
        INSERT INTO login_attempts (email, success)
        VALUES (?, ?)
        """,
        (email.lower(), int(success)),
    )


def clear_login_attempts(db, email):
    db.execute(
        """
        DELETE FROM login_attempts
        WHERE LOWER(email) = LOWER(?)
        """,
        (email,),
    )


def get_locked_until_timestamp():
    return db_timestamp(
        utc_now() + timedelta(
            minutes=LOCKOUT_DURATION_MINUTES
        )
    )


def login_blocked(db, email):

    account = db.execute(
        """
        SELECT failed_attempts, locked_until
        FROM users
        WHERE LOWER(email) = LOWER(?)
        LIMIT 1
        """,
        (email,),
    ).fetchone()

    # Check account-specific lockout
    if account and account["locked_until"]:

        try:
            locked_until = datetime.strptime(
                account["locked_until"],
                "%Y-%m-%d %H:%M:%S",
            ).replace(tzinfo=timezone.utc)

        except (ValueError, TypeError):
            locked_until = None

        if locked_until and locked_until > utc_now():
            remaining = int(
                (locked_until - utc_now()).total_seconds()
            ) + 1

            return True, remaining

        # Previous lockout has expired.
        db.execute(
            """
            UPDATE users
            SET failed_attempts = 0,
                locked_until = NULL
            WHERE LOWER(email) = LOWER(?)
            """,
            (email,),
        )

        clear_login_attempts(db, email)
        db.commit()

    # Also protect attempts against unknown email addresses.
    cutoff = db_timestamp(
        utc_now() - timedelta(
            minutes=LOCKOUT_DURATION_MINUTES
        )
    )

    result = db.execute(
        """
        SELECT COUNT(*) AS total
        FROM login_attempts
        WHERE LOWER(email) = LOWER(?)
          AND success = 0
          AND attempted_at >= ?
        """,
        (email, cutoff),
    ).fetchone()

    total = int(result["total"] or 0) if result else 0

    if total >= MAX_LOGIN_ATTEMPTS:
        return True, 0

    return False, 0


# ============================================================
# SHARED LOGIN HELPER
# CUSTOMER + ADMIN
# ============================================================

def authenticate_account(
    email,
    password,
    allowed_roles,
):

    db = get_db()

    blocked, remaining = login_blocked(
        db,
        email,
    )

    if blocked:
        return None, "blocked"

    user = db.execute(
        """
        SELECT
            id,
            name,
            email,
            password_hash,
            role,
            failed_attempts,
            locked_until
        FROM users
        WHERE LOWER(email) = LOWER(?)
        LIMIT 1
        """,
        (email,),
    ).fetchone()

    password_ok = False

    if user is not None and user["password_hash"]:
        try:
            password_ok = check_password_hash(
                user["password_hash"],
                password,
            )
        except (ValueError, TypeError):
            password_ok = False

    role_ok = (
        user is not None
        and user["role"] in allowed_roles
    )

    # INVALID LOGIN
    if not password_ok or not role_ok:

        record_login_attempt(
            db,
            email,
            False,
        )

        if user is not None:

            attempts = (
                int(user["failed_attempts"] or 0) + 1
            )

            if attempts >= MAX_LOGIN_ATTEMPTS:

                locked_until = get_locked_until_timestamp()

                db.execute(
                    """
                    UPDATE users
                    SET failed_attempts = ?,
                        locked_until = ?
                    WHERE id = ?
                    """,
                    (
                        attempts,
                        locked_until,
                        user["id"],
                    ),
                )

            else:

                db.execute(
                    """
                    UPDATE users
                    SET failed_attempts = ?
                    WHERE id = ?
                    """,
                    (
                        attempts,
                        user["id"],
                    ),
                )

        db.commit()

        # Check whether the fifth attempt triggered lockout.
        blocked, remaining = login_blocked(
            db,
            email,
        )

        if blocked:
            return None, "blocked"

        return None, "invalid"

    # SUCCESSFUL LOGIN
    clear_login_attempts(
        db,
        email,
    )

    db.execute(
        """
        UPDATE users
        SET failed_attempts = 0,
            locked_until = NULL
        WHERE id = ?
        """,
        (user["id"],),
    )

    db.commit()

    return user, None


# ============================================================
# CREATE LOGIN SESSION
# ============================================================

def create_login_session(user):
    session.clear()

    session["user_id"] = (
        user["id"]
    )

    session["user_name"] = (
        user["name"]
    )

    session["user_email"] = (
        user["email"]
    )

    session["user_role"] = (
        user["role"]
    )

    session["_csrf_token"] = (
        secrets.token_urlsafe(32)
    )


# ============================================================
# EMAIL 2FA HELPERS
# ============================================================

def email_two_factor_enabled(
    db,
    user_id,
):
    """
    Email 2FA is enabled only when the credential
    is explicitly marked EMAIL_OTP.

    This keeps old authenticator-app credentials
    separate from email 2FA.
    """

    credential = db.execute(
        """
        SELECT
            enabled,
            secret_encrypted

        FROM totp_credentials

        WHERE user_id = ?

        LIMIT 1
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


def start_two_factor_login(
    user,
    destination,
    guest_cart=None,
):
    """
    Send an OTP and create a temporary pending-login session.

    The real authenticated session is NOT created here.
    """

    # Import lazily to avoid circular imports.
    from advanced_features import (
        create_email_otp,
    )

    db = get_db()

    try:
        create_email_otp(
            db,
            user["id"],
            user["email"],
        )

    except Exception as exc:
        current_app.logger.exception(
            "Unable to send login OTP: %s",
            exc,
        )

        flash(
            (
                "We could not send your "
                "authentication code. "
                "Check the email configuration "
                "and try again."
            ),
            "danger",
        )

        return None

    # Preserve only the information required to
    # finish the login.
    session.clear()

    session[
        "pending_2fa_user_id"
    ] = user["id"]

    session[
        "pending_2fa_destination"
    ] = destination

    session[
        "pending_2fa_started_at"
    ] = db_timestamp(
        utc_now()
    )

    if (
        guest_cart
        and isinstance(
            guest_cart,
            dict,
        )
    ):
        session[
            "pending_2fa_guest_cart"
        ] = guest_cart

    session["_csrf_token"] = (
        secrets.token_urlsafe(32)
    )

    flash(
        (
            "A 6-digit authentication code "
            f"was sent to {user['email']}."
        ),
        "success",
    )

    return redirect(
        url_for(
            "auth.login_two_factor"
        )
    )


def pending_two_factor_user():
    """
    Return the user waiting for 2FA verification.
    """

    user_id = session.get(
        "pending_2fa_user_id"
    )

    if not user_id:
        return None

    return get_db().execute(
        """
        SELECT
            id,
            name,
            email,
            role

        FROM users

        WHERE id = ?

        LIMIT 1
        """,
        (
            user_id,
        ),
    ).fetchone()


def pending_login_expired():
    """
    Pending 2FA login may remain active for 10 minutes.
    """

    started_at = session.get(
        "pending_2fa_started_at",
        "",
    )

    if not started_at:
        return True

    try:
        started = datetime.strptime(
            started_at,
            "%Y-%m-%d %H:%M:%S",
        ).replace(
            tzinfo=timezone.utc
        )

    except (
        ValueError,
        TypeError,
    ):
        return True

    return (
        utc_now()
        > started
        + timedelta(minutes=10)
    )


def clear_pending_two_factor():
    session.pop(
        "pending_2fa_user_id",
        None,
    )

    session.pop(
        "pending_2fa_destination",
        None,
    )

    session.pop(
        "pending_2fa_started_at",
        None,
    )

    session.pop(
        "pending_2fa_guest_cart",
        None,
    )


# ============================================================
# USER LOGIN
# ============================================================

@auth_bp.route(
    "/login",
    methods=[
        "GET",
        "POST",
    ],
)
def login():

    if request.method == "GET":
        return render_template(
            "login.html"
        )

    email = request.form.get(
        "email",
        "",
    ).strip().lower()

    password = request.form.get(
        "password",
        "",
    )

    if (
        not email
        or not password
    ):
        flash(
            (
                "Please enter your "
                "email and password."
            ),
            "danger",
        )

        return render_template(
            "login.html"
        ), 400

    user, error = authenticate_account(
        email,
        password,
        {
            "customer",
            "user",
        },
    )

    if error == "blocked":
        blocked_now, remaining = login_blocked(get_db(), email)
        flash("Too many tries. Please wait before trying again.", "danger")
        return render_template("login.html", lock_remaining=max(1, remaining)), 429

    if error == "invalid":
        flash(
            "Invalid user email or password.",
            "danger",
        )

        return render_template(
            "403.html"
        ), 403

    # --------------------------------------------------------
    # PRESERVE GUEST CART
    # --------------------------------------------------------

    guest_cart = session.get(
        "cart",
        {},
    )

    if not isinstance(
        guest_cart,
        dict,
    ):
        guest_cart = {}

    # --------------------------------------------------------
    # SAFE NEXT URL
    # --------------------------------------------------------

    next_url = request.args.get(
        "next",
        "",
    )

    if not (
        next_url.startswith("/")
        and not next_url.startswith("//")
    ):
        next_url = ""

    # --------------------------------------------------------
    # EMAIL 2FA REQUIRED
    # --------------------------------------------------------

    db = get_db()

    if email_two_factor_enabled(
        db,
        user["id"],
    ):
        result = start_two_factor_login(
            user,
            destination=(
                next_url
                or url_for(
                    "shop.home"
                )
            ),
            guest_cart=guest_cart,
        )

        if result is not None:
            return result

        return render_template(
            "login.html"
        ), 503

    # --------------------------------------------------------
    # NORMAL LOGIN WITHOUT 2FA
    # --------------------------------------------------------

    create_login_session(
        user
    )

    if guest_cart:
        session["cart"] = (
            guest_cart
        )

        session.modified = True

        from shop import (
            merge_guest_cart,
        )

        merge_guest_cart(
            user["id"]
        )

    flash(
        "Welcome back",
        "success",
    )

    if next_url:
        return redirect(
            next_url
        )

    return redirect(
        url_for(
            "shop.home"
        )
    )


# ============================================================
# ADMIN LOGIN SUBMISSION
# ============================================================

@auth_bp.route(
    "/admin/login",
    methods=["POST"],
    endpoint="admin_login_submit",
)
def admin_login_submit():

    email = request.form.get(
        "email",
        "",
    ).strip().lower()

    password = request.form.get(
        "password",
        "",
    )

    if (
        not email
        or not password
    ):
        flash(
            (
                "Please enter your admin "
                "email and password."
            ),
            "danger",
        )

        return render_template(
            "403.html"
        ), 403

    user, error = authenticate_account(
        email,
        password,
        {
            "admin",
        },
    )

    if error == "blocked":
        blocked_now, remaining = login_blocked(get_db(), email)
        flash("Too many tries. Please wait before trying again.", "danger")
        return render_template("login.html", lock_remaining=max(1, remaining)), 429

    if error == "invalid":
        flash(
            "Invalid admin email or password.",
            "danger",
        )

        return render_template(
            "403.html"
        ), 403

    # --------------------------------------------------------
    # EMAIL 2FA REQUIRED
    # --------------------------------------------------------

    db = get_db()

    if email_two_factor_enabled(
        db,
        user["id"],
    ):
        result = start_two_factor_login(
            user,
            destination=url_for(
                "admin.admin_dashboard"
            ),
        )

        if result is not None:
            return result

        return render_template(
            "403.html"
        ), 503

    # --------------------------------------------------------
    # ADMIN LOGIN WITHOUT 2FA
    # --------------------------------------------------------

    create_login_session(
        user
    )

    flash(
        "Admin login successful.",
        "success",
    )

    return redirect(
        url_for(
            "admin.admin_dashboard"
        )
    )


# ============================================================
# LOGIN EMAIL 2FA
# ============================================================

@auth_bp.route(
    "/login/2fa",
    methods=[
        "GET",
        "POST",
    ],
)
def login_two_factor():

    user = pending_two_factor_user()

    if user is None:
        flash(
            (
                "Your authentication session "
                "is not active. Please log in again."
            ),
            "warning",
        )

        return redirect(
            url_for(
                "auth.login"
            )
        )

    if pending_login_expired():
        clear_pending_two_factor()

        flash(
            (
                "Your authentication session "
                "expired. Please log in again."
            ),
            "warning",
        )

        return redirect(
            url_for(
                "auth.login"
            )
        )

    if request.method == "GET":
        return render_template(
            "login_2fa.html",
            email=user["email"],
        )

    code = request.form.get(
        "code",
        "",
    ).strip()

    from advanced_features import (
        verify_email_otp,
    )

    db = get_db()

    success, error = (
        verify_email_otp(
            db,
            user["id"],
            code,
        )
    )

    if not success:

        if error == "expired":
            message = (
                "That authentication code "
                "has expired. Send a new code."
            )

        elif error == "missing":
            message = (
                "No active authentication "
                "code was found. Send a new code."
            )

        elif error == "attempts":
            message = (
                "Too many incorrect attempts. "
                "Send a new authentication code."
            )

        else:
            message = (
                "Invalid authentication code."
            )

        flash(
            message,
            "danger",
        )

        return render_template(
            "login_2fa.html",
            email=user["email"],
        ), 400

    # --------------------------------------------------------
    # SAVE PENDING DATA BEFORE SESSION CLEAR
    # --------------------------------------------------------

    destination = session.get(
        "pending_2fa_destination",
        "",
    )

    guest_cart = session.get(
        "pending_2fa_guest_cart",
        {},
    )

    # --------------------------------------------------------
    # OTP SUCCESS - CREATE REAL LOGIN SESSION
    # --------------------------------------------------------

    create_login_session(
        user
    )

    # --------------------------------------------------------
    # RESTORE / MERGE GUEST CART
    # --------------------------------------------------------

    if (
        guest_cart
        and isinstance(
            guest_cart,
            dict,
        )
    ):
        session["cart"] = (
            guest_cart
        )

        session.modified = True

        from shop import (
            merge_guest_cart,
        )

        merge_guest_cart(
            user["id"]
        )

    if user["role"] == "admin":
        flash(
            (
                "Authentication successful. "
                "Admin login complete."
            ),
            "success",
        )

    else:
        flash(
            (
                "Authentication successful. "
                "Welcome back."
            ),
            "success",
        )

    if (
        destination.startswith("/")
        and not destination.startswith("//")
    ):
        return redirect(
            destination
        )

    if user["role"] == "admin":
        return redirect(
            url_for(
                "admin.admin_dashboard"
            )
        )

    return redirect(
        url_for(
            "shop.home"
        )
    )


# ============================================================
# RESEND LOGIN EMAIL 2FA CODE
# ============================================================

@auth_bp.post(
    "/login/2fa/resend"
)
def resend_login_two_factor():

    user = pending_two_factor_user()

    if user is None:
        flash(
            (
                "Your authentication session "
                "is not active. Please log in again."
            ),
            "warning",
        )

        return redirect(
            url_for(
                "auth.login"
            )
        )

    if pending_login_expired():
        clear_pending_two_factor()

        flash(
            (
                "Your authentication session "
                "expired. Please log in again."
            ),
            "warning",
        )

        return redirect(
            url_for(
                "auth.login"
            )
        )

    from advanced_features import (
        create_email_otp,
    )

    try:
        create_email_otp(
            get_db(),
            user["id"],
            user["email"],
        )

    except Exception as exc:
        current_app.logger.exception(
            "Unable to resend login OTP: %s",
            exc,
        )

        flash(
            (
                "The authentication code "
                "could not be sent. "
                "Check the email configuration."
            ),
            "danger",
        )

        return redirect(
            url_for(
                "auth.login_two_factor"
            )
        )

    # Restart the pending-login timeout.
    session[
        "pending_2fa_started_at"
    ] = db_timestamp(
        utc_now()
    )

    flash(
        (
            "A new 6-digit authentication "
            f"code was sent to {user['email']}."
        ),
        "success",
    )

    return redirect(
        url_for(
            "auth.login_two_factor"
        )
    )


# ============================================================
# CANCEL PENDING 2FA LOGIN
# ============================================================

@auth_bp.post(
    "/login/2fa/cancel"
)
def cancel_login_two_factor():

    clear_pending_two_factor()

    session.clear()

    flash(
        (
            "Authentication cancelled. "
            "Please log in again."
        ),
        "info",
    )

    return redirect(
        url_for(
            "auth.login"
        )
    )


# ============================================================
# LOGOUT
# ============================================================

@auth_bp.route(
    "/logout",
    methods=["POST"],
)
def logout():

    session.clear()

    flash(
        "You have logged out",
        "success",
    )

    return redirect(
        url_for(
            "shop.home"
        )
    )


# ============================================================
# FORGOT PASSWORD
# ============================================================

@auth_bp.route(
    "/forgot-password",
    methods=[
        "GET",
        "POST",
    ],
)
def forgot_password():

    if request.method == "GET":
        return render_template(
            "forgot_password.html"
        )

    email = request.form.get(
        "email",
        "",
    ).strip().lower()

    if not email:
        flash(
            "Please enter your email.",
            "danger",
        )

        return render_template(
            "forgot_password.html"
        ), 400

    db = get_db()

    user = db.execute(
        """
        SELECT
            id,
            email

        FROM users

        WHERE LOWER(email) = LOWER(?)

        LIMIT 1
        """,
        (
            email,
        ),
    ).fetchone()

    if user is not None:

        raw_token = (
            secrets.token_urlsafe(32)
        )

        digest = token_digest(
            raw_token
        )

        expires_at = db_timestamp(
            utc_now()
            + timedelta(minutes=15)
        )

        try:
            db.execute(
                "BEGIN IMMEDIATE"
            )

            db.execute(
                """
                UPDATE reset_tokens

                SET used = 1

                WHERE user_id = ?
                  AND used = 0
                """,
                (
                    user["id"],
                ),
            )

            db.execute(
                """
                INSERT INTO reset_tokens
                (
                    user_id,
                    token_hash,
                    expires_at,
                    used
                )

                VALUES (?, ?, ?, 0)
                """,
                (
                    user["id"],
                    digest,
                    expires_at,
                ),
            )

            db.commit()

        except Exception:
            db.rollback()
            raise

        reset_url = url_for(
            "auth.reset_password",
            token=raw_token,
            _external=True,
        )

        current_app.logger.warning(
            "Password reset link for %s: %s",
            email,
            reset_url,
        )

    flash(
        (
            "If an account exists for that email, "
            "a reset link has been generated. "
            "Check the Flask terminal."
        ),
        "info",
    )

    return redirect(
        url_for(
            "auth.forgot_password"
        )
    )


# ============================================================
# RESET PASSWORD
# ============================================================

@auth_bp.route(
    "/reset-password/<token>",
    methods=[
        "GET",
        "POST",
    ],
)
def reset_password(token):

    digest = token_digest(
        token
    )

    now = db_timestamp(
        utc_now()
    )

    db = get_db()

    reset_record = db.execute(
        """
        SELECT
            id,
            user_id,
            expires_at,
            used

        FROM reset_tokens

        WHERE token_hash = ?

        LIMIT 1
        """,
        (
            digest,
        ),
    ).fetchone()

    if reset_record is None:
        flash(
            (
                "This password reset "
                "link is invalid."
            ),
            "danger",
        )

        return redirect(
            url_for(
                "auth.forgot_password"
            )
        )

    if reset_record["used"]:
        flash(
            (
                "This password reset link "
                "has already been used."
            ),
            "danger",
        )

        return redirect(
            url_for(
                "auth.forgot_password"
            )
        )

    if (
        reset_record[
            "expires_at"
        ]
        <= now
    ):
        flash(
            (
                "This password reset "
                "link has expired."
            ),
            "danger",
        )

        return redirect(
            url_for(
                "auth.forgot_password"
            )
        )

    if request.method == "GET":
        return render_template(
            "reset_password.html",
            token=token,
        )

    password = request.form.get(
        "password",
        "",
    )

    confirm_password = (
        request.form.get(
            "confirm_password",
            "",
        )
    )

    if len(password) < 8:
        flash(
            (
                "Password must contain "
                "at least 8 characters."
            ),
            "danger",
        )

        return render_template(
            "reset_password.html",
            token=token,
        ), 400

    if (
        password
        != confirm_password
    ):
        flash(
            "Passwords do not match.",
            "danger",
        )

        return render_template(
            "reset_password.html",
            token=token,
        ), 400

    try:
        db.execute(
            "BEGIN IMMEDIATE"
        )

        result = db.execute(
            """
            UPDATE reset_tokens

            SET used = 1

            WHERE id = ?
              AND used = 0
              AND expires_at > ?
            """,
            (
                reset_record["id"],
                now,
            ),
        )

        if result.rowcount != 1:
            db.rollback()

            flash(
                (
                    "This password reset link is "
                    "invalid, expired, or already used."
                ),
                "danger",
            )

            return redirect(
                url_for(
                    "auth.forgot_password"
                )
            )

        new_password_hash = (
            generate_password_hash(
                password
            )
        )

        db.execute(
            """
            UPDATE users

            SET password_hash = ?

            WHERE id = ?
            """,
            (
                new_password_hash,
                reset_record[
                    "user_id"
                ],
            ),
        )

        db.execute(
            """
            DELETE FROM login_attempts

            WHERE LOWER(email) = LOWER(
                (
                    SELECT email
                    FROM users
                    WHERE id = ?
                )
            )
            """,
            (
                reset_record[
                    "user_id"
                ],
            ),
        )

        db.commit()

    except Exception:
        db.rollback()
        raise

    session.clear()

    flash(
        (
            "Your password has been reset. "
            "Please log in with your new password."
        ),
        "success",
    )

    return redirect(
        url_for(
            "auth.login"
        )
    )


# ============================================================
# CHANGE PASSWORD
# ============================================================

@auth_bp.route(
    "/change-password",
    methods=[
        "GET",
        "POST",
    ],
)
@login_required
def change_password():

    user_id = session.get(
        "user_id"
    )

    db = get_db()

    user = db.execute(
        """
        SELECT
            id,
            name,
            email,
            password_hash

        FROM users

        WHERE id = ?

        LIMIT 1
        """,
        (
            user_id,
        ),
    ).fetchone()

    if user is None:
        session.clear()

        flash(
            (
                "Your account could not be found. "
                "Please log in again."
            ),
            "danger",
        )

        return redirect(
            url_for(
                "auth.login"
            )
        )

    if request.method == "GET":
        return render_template(
            "change_password.html"
        )

    current_password = (
        request.form.get(
            "current_password",
            "",
        )
    )

    new_password = request.form.get(
        "new_password",
        "",
    )

    confirm_password = (
        request.form.get(
            "confirm_password",
            "",
        )
    )

    if (
        not current_password
        or not new_password
        or not confirm_password
    ):
        flash(
            (
                "Please complete every "
                "password field."
            ),
            "danger",
        )

        return render_template(
            "change_password.html"
        ), 400

    current_password_correct = False

    if user["password_hash"]:
        try:
            current_password_correct = (
                check_password_hash(
                    user[
                        "password_hash"
                    ],
                    current_password,
                )
            )
        except (
            ValueError,
            TypeError,
        ):
            current_password_correct = False

    if not current_password_correct:
        flash(
            (
                "Current password "
                "is incorrect."
            ),
            "danger",
        )

        return render_template(
            "change_password.html"
        ), 400

    if len(new_password) < 8:
        flash(
            (
                "New password must be "
                "at least 8 characters."
            ),
            "danger",
        )

        return render_template(
            "change_password.html"
        ), 400

    if (
        new_password
        != confirm_password
    ):
        flash(
            (
                "New password and confirmation "
                "do not match."
            ),
            "danger",
        )

        return render_template(
            "change_password.html"
        ), 400

    try:
        same_password = (
            check_password_hash(
                user[
                    "password_hash"
                ],
                new_password,
            )
        )
    except (
        ValueError,
        TypeError,
    ):
        same_password = False

    if same_password:
        flash(
            (
                "Your new password must be "
                "different from your current password."
            ),
            "danger",
        )

        return render_template(
            "change_password.html"
        ), 400

    new_password_hash = (
        generate_password_hash(
            new_password
        )
    )

    try:
        db.execute(
            "BEGIN IMMEDIATE"
        )

        db.execute(
            """
            UPDATE users

            SET password_hash = ?

            WHERE id = ?
            """,
            (
                new_password_hash,
                user_id,
            ),
        )

        db.execute(
            """
            DELETE FROM login_attempts

            WHERE LOWER(email) = LOWER(?)
            """,
            (
                user["email"],
            ),
        )

        db.commit()

    except Exception:
        db.rollback()
        raise

    flash(
        (
            "Your password was "
            "changed successfully."
        ),
        "success",
    )

    return redirect(
        url_for(
            "shop.profile"
        )
    )