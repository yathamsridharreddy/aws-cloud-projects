"""Password hashing and session-based authentication helpers."""

import hashlib
import hmac
from functools import wraps

from flask import jsonify, session
from werkzeug.security import check_password_hash, generate_password_hash

ROLES = ('donor', 'receiver', 'hospital')


def hash_password(password):
    # Werkzeug's default is salted scrypt.
    return generate_password_hash(password)


def verify_password(stored_hash, password):
    """Return ``(is_valid, needs_rehash)``.

    Accounts created by the original app stored unsalted SHA-256 hex digests.
    Those still log in, and the caller should upgrade them to a modern hash.
    """
    if stored_hash.startswith(('scrypt:', 'pbkdf2:')):
        return check_password_hash(stored_hash, password), False
    legacy = hashlib.sha256(password.encode('utf-8')).hexdigest()
    if hmac.compare_digest(stored_hash, legacy):
        return True, True
    return False, False


def login_user(role, user_id):
    session.clear()
    session.permanent = True
    session['role'] = role
    session['user_id'] = user_id


def current_session():
    """``(role, user_id)`` for the logged-in user, or ``(None, None)``."""
    return session.get('role'), session.get('user_id')


def require_role(role):
    """Decorator: 401 when nobody is logged in, 403 when the wrong role is logged in."""

    def decorator(view):
        @wraps(view)
        def wrapper(*args, **kwargs):
            current_role, user_id = current_session()
            if user_id is None:
                return jsonify(error='Please log in first.'), 401
            if current_role != role:
                return jsonify(error=f'This area is only for {role} accounts.'), 403
            return view(*args, **kwargs)

        return wrapper

    return decorator
