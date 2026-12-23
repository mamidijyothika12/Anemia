
import sqlite3
import hmac

from flask import (
    redirect,
    request,
    render_template,
    jsonify,
    session,
    url_for
)

from werkzeug.security import (
    generate_password_hash,
    check_password_hash
)


DB_PATH = 'signup.db'


def is_hashed_password(password):
    return (
        isinstance(password, str)
        and password.startswith(("scrypt:", "pbkdf2:"))
    )


def verify_password(stored_password, entered_password):
    if not isinstance(stored_password, str):
        return False

    if not isinstance(entered_password, str):
        return False

    if is_hashed_password(stored_password):
        try:
            return check_password_hash(
                stored_password,
                entered_password
            )
        except (ValueError, TypeError):
            return False

    # Backward compatibility for existing plain-text passwords
    return hmac.compare_digest(
        stored_password,
        entered_password
    )


def init_db():
    with sqlite3.connect(DB_PATH) as con:
        cur = con.cursor()

        cur.execute('''
            CREATE TABLE IF NOT EXISTS info (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                email TEXT NOT NULL,
                user TEXT NOT NULL UNIQUE,
                password TEXT NOT NULL
            )
        ''')

        con.commit()


init_db()


def signup():
    try:
        data = request.get_json(silent=True) or {}

        username = data.get("username", "").strip()
        name = data.get("name", "").strip()
        email = data.get("email", "").strip()
        password = data.get("password", "").strip()

        if not all([username, name, email, password]):
            return jsonify({
                "status": "error",
                "message": "All fields are required."
            }), 400

        hashed_password = generate_password_hash(password)

        with sqlite3.connect(DB_PATH) as con:
            cur = con.cursor()

            cur.execute(
                """
                INSERT INTO info (name, email, user, password)
                VALUES (?, ?, ?, ?)
                """,
                (
                    name,
                    email,
                    username,
                    hashed_password
                )
            )

            con.commit()

        return jsonify({
            "status": "success",
            "message": "Registration successful!"
        })

    except sqlite3.IntegrityError:
        return jsonify({
            "status": "error",
            "message": "Username already exists."
        }), 409

    except Exception:
        return jsonify({
            "status": "error",
            "message": "Unable to complete registration."
        }), 500


def signin():
    try:
        data = request.get_json(silent=True) or {}

        username = data.get("username", "").strip()
        password = data.get("password", "").strip()

        if not username or not password:
            return jsonify({
                "status": "error",
                "message": "Username and password are required."
            }), 400

        with sqlite3.connect(DB_PATH) as con:
            con.row_factory = sqlite3.Row
            cur = con.cursor()

            cur.execute(
                """
                SELECT id, user, name, email, password
                FROM info
                WHERE user = ?
                """,
                (username,)
            )

            user = cur.fetchone()

            if not user:
                return jsonify({
                    "status": "error",
                    "message": "Invalid credentials. Please try again."
                }), 401

            stored_password = user["password"]

            if not verify_password(stored_password, password):
                return jsonify({
                    "status": "error",
                    "message": "Invalid credentials. Please try again."
                }), 401

            # Upgrade an existing plain-text password after successful login
            if not is_hashed_password(stored_password):
                hashed_password = generate_password_hash(password)

                cur.execute(
                    """
                    UPDATE info
                    SET password = ?
                    WHERE id = ?
                    """,
                    (hashed_password, user["id"])
                )

                con.commit()

        user_data = {
            "username": user["user"],
            "name": user["name"],
            "email": user["email"],
            "role": "user"
        }

        session['user'] = user_data

        return jsonify({
            "status": "success",
            "message": "User login successful!",
            "user": user_data
        })

    except Exception:
        return jsonify({
            "status": "error",
            "message": "Unable to process login."
        }), 500


def edit_profile():
    if 'user' not in session:
        return jsonify({
            "status": "error",
            "message": "User not logged in."
        }), 401

    data = request.get_json(silent=True) or {}

    name = data.get('name', '').strip()
    email = data.get('email', '').strip()
    username = data.get('username', '').strip()

    if not all([name, email, username]):
        return jsonify({
            "status": "error",
            "message": "All fields are required."
        }), 400

    try:
        current_username = session['user']['username']

        with sqlite3.connect(DB_PATH) as con:
            cur = con.cursor()

            cur.execute(
                """
                UPDATE info
                SET name = ?, email = ?, user = ?
                WHERE user = ?
                """,
                (
                    name,
                    email,
                    username,
                    current_username
                )
            )

            if cur.rowcount == 0:
                return jsonify({
                    "status": "error",
                    "message": "User account not found."
                }), 404

            con.commit()

        session['user'].update({
            "username": username,
            "name": name,
            "email": email
        })

        return jsonify({
            "status": "success",
            "message": "Profile updated successfully!",
            "user_data": {
                "username": username,
                "name": name,
                "email": email
            }
        })

    except sqlite3.IntegrityError:
        return jsonify({
            "status": "error",
            "message": "Username already exists!"
        }), 409

    except Exception:
        return jsonify({
            "status": "error",
            "message": "Unable to update profile."
        }), 500


def get_all_users():
    try:
        with sqlite3.connect(DB_PATH) as con:
            con.row_factory = sqlite3.Row
            cur = con.cursor()

            cur.execute(
                """
                SELECT id, name, email, user AS username
                FROM info
                """
            )

            users = [
                dict(row)
                for row in cur.fetchall()
            ]

        return jsonify({
            "status": "success",
            "message": (
                "Users fetched successfully!"
                if users else "No users found."
            ),
            "users": users
        })

    except Exception:
        return jsonify({
            "status": "error",
            "message": "Unable to fetch users."
        }), 500


def change_password():
    if 'user' not in session:
        return jsonify({
            "status": "error",
            "message": "User not logged in."
        }), 401

    data = request.get_json(silent=True) or {}

    old_password = data.get('old_password', '').strip()
    new_password = data.get('new_password', '').strip()
    confirm_password = data.get('confirm_password', '').strip()

    if not all([
        old_password,
        new_password,
        confirm_password
    ]):
        return jsonify({
            "status": "error",
            "message": "All fields are required."
        }), 400

    if new_password != confirm_password:
        return jsonify({
            "status": "error",
            "message": "New passwords do not match."
        }), 400

    if old_password == new_password:
        return jsonify({
            "status": "error",
            "message": "New password must be different."
        }), 400

    try:
        username = session['user']['username']

        with sqlite3.connect(DB_PATH) as con:
            cur = con.cursor()

            cur.execute(
                """
                SELECT password
                FROM info
                WHERE user = ?
                """,
                (username,)
            )

            result = cur.fetchone()

            if not result:
                return jsonify({
                    "status": "error",
                    "message": "User account not found."
                }), 404

            if not verify_password(result[0], old_password):
                return jsonify({
                    "status": "error",
                    "message": "Old password is incorrect."
                }), 400

            hashed_password = generate_password_hash(new_password)

            cur.execute(
                """
                UPDATE info
                SET password = ?
                WHERE user = ?
                """,
                (hashed_password, username)
            )

            con.commit()

        return jsonify({
            "status": "success",
            "message": "Password updated successfully!"
        })

    except Exception:
        return jsonify({
            "status": "error",
            "message": "Unable to update password."
        }), 500


def logout():
    session.pop('user', None)

    return redirect(
        url_for('user.user_login')
    )
