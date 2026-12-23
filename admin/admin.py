
import os
import hmac
import sqlite3
from functools import wraps

from flask import (
    Blueprint,
    jsonify,
    redirect,
    render_template,
    request,
    session,
    url_for
)

from utils.algorithms import get_algo
from utils.auth_utils import DB_PATH, get_all_users
from utils.load_dataset import analyze_dataset
from utils.models import (
    ExistingModel,
    ProposedModel,
    ExtensionModel
)
from utils.preprocess_split import load_and_preprocess


admin_bp = Blueprint('admin', __name__, url_prefix='/admin')


def admin_page_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not session.get('admin_authenticated'):
            return redirect(url_for('admin.login'))

        return view(*args, **kwargs)

    return wrapped


def admin_api_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not session.get('admin_authenticated'):
            return jsonify({
                "status": "error",
                "message": "Admin login required."
            }), 401

        return view(*args, **kwargs)

    return wrapped


def get_model_data():
    exaccuracy, exprecision, exrecall, exfscore = ExistingModel()
    proaccuracy, proprecision, prorecall, profscore = ProposedModel()
    extaccuracy, extprecision, extrecall, extfscore = ExtensionModel()

    card_data = [
        {
            "title": get_algo("Existing"),
            "data": {
                "Accuracy": exaccuracy,
                "Precision": exprecision,
                "Recall": exrecall,
                "F1-Score": exfscore
            }
        },
        {
            "title": get_algo("Proposed"),
            "data": {
                "Accuracy": proaccuracy,
                "Precision": proprecision,
                "Recall": prorecall,
                "F1-Score": profscore
            }
        },
        {
            "title": get_algo("Extension"),
            "data": {
                "Accuracy": extaccuracy,
                "Precision": extprecision,
                "Recall": extrecall,
                "F1-Score": extfscore
            }
        }
    ]

    graph_data = [
        {
            "model": get_algo("Existing"),
            "Accuracy": exaccuracy,
            "Precision": exprecision,
            "Recall": exrecall,
            "F1 Score": exfscore
        },
        {
            "model": get_algo("Proposed"),
            "Accuracy": proaccuracy,
            "Precision": proprecision,
            "Recall": prorecall,
            "F1 Score": profscore
        },
        {
            "model": get_algo("Extension"),
            "Accuracy": extaccuracy,
            "Precision": extprecision,
            "Recall": extrecall,
            "F1 Score": extfscore
        }
    ]

    return card_data, graph_data


@admin_bp.route('/')
def admin_home():
    if session.get('admin_authenticated'):
        return redirect(url_for('admin.admin_dashboard'))

    return redirect(url_for('admin.login'))


@admin_bp.route('/login', methods=['GET', 'POST'])
def login():
    return render_template('admin/admin_login.html')


@admin_bp.route('/loginAction', methods=['POST'])
def loginAction():
    data = request.get_json(silent=True) or {}

    username = str(data.get("username", "")).strip()
    password = str(data.get("password", ""))

    # Credentials must be configured outside the source code
    valid_username = os.environ.get("ADMIN_USERNAME")
    valid_password = os.environ.get("ADMIN_PASSWORD")

    if not valid_username or not valid_password:
        return jsonify({
            "status": "error",
            "message": "Admin login is not configured."
        }), 503

    if (
        hmac.compare_digest(username, valid_username)
        and hmac.compare_digest(password, valid_password)
    ):
        session['admin_authenticated'] = True
        session['admin_username'] = username

        return jsonify({
            "status": "success",
            "message": "Admin login successful."
        })

    return jsonify({
        "status": "error",
        "message": "Invalid admin credentials."
    }), 401


@admin_bp.route('/logout')
def admin_logout():
    session.pop('admin_authenticated', None)
    session.pop('admin_username', None)

    return redirect(url_for('admin.login'))


@admin_bp.route('/dashboard')
@admin_page_required
def admin_dashboard():
    return render_template('admin/dashboard.html')


@admin_bp.route('/view_data')
@admin_page_required
def analyze():
    dataset_html, summary, column_info, numeric_data = analyze_dataset()

    return render_template(
        "admin/view_data.html",
        dataset_html=dataset_html,
        summary=summary,
        column_info=column_info
    )


@admin_bp.route("/preprocess")
@admin_page_required
def dataset_split():
    split_info, label_counts = load_and_preprocess()

    return render_template(
        "admin/preprocess.html",
        split_info=split_info,
        label_counts=label_counts
    )


@admin_bp.route('/models')
@admin_page_required
def models():
    card_data, graph_data = get_model_data()

    return render_template(
        "admin/models.html",
        card_data=card_data
    )


@admin_bp.route('/graph')
@admin_page_required
def graph():
    card_data, graph_data = get_model_data()

    return render_template(
        "admin/graph.html",
        graph_data=graph_data
    )


@admin_bp.route("/all_user_list")
@admin_api_required
def all_users():
    return get_all_users()


@admin_bp.route("/delete/<int:user_id>", methods=["DELETE"])
@admin_api_required
def delete_user(user_id):
    try:
        with sqlite3.connect(DB_PATH) as con:
            cur = con.cursor()

            cur.execute(
                "DELETE FROM info WHERE id = ?",
                (user_id,)
            )

            if cur.rowcount == 0:
                return jsonify({
                    "status": "error",
                    "message": "User not found."
                }), 404

            con.commit()

        return jsonify({
            "status": "success",
            "message": "User deleted successfully!"
        })

    except Exception:
        return jsonify({
            "status": "error",
            "message": "Unable to delete user."
        }), 500
