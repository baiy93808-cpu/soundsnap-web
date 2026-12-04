"""登录、注册、退出"""

from flask import (
    Blueprint, flash, g, redirect, render_template, request, session, url_for,
)
from werkzeug.security import check_password_hash, generate_password_hash

from .db import get_db, now_str
from .security import load_logged_in_user

bp = Blueprint("auth", __name__)


@bp.before_app_request
def before_request():
    load_logged_in_user()


def _home_for(user):
    return url_for("admin.dashboard") if user["role"] == "admin" else url_for("user.workspace")


@bp.route("/login", methods=("GET", "POST"))
def login():
    if g.user is not None:
        return redirect(_home_for(g.user))

    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        if not username or not password:
            flash("用户名和密码都不能为空", "error")
        else:
            user = get_db().execute(
                "SELECT * FROM users WHERE username = ?", (username,)
            ).fetchone()
            if user is None or not check_password_hash(user["password_hash"], password):
                flash("用户名或密码错误", "error")
            elif not user["is_active"]:
                flash("该账号已被管理员停用，请联系管理员", "error")
            else:
                session.clear()
                session["user_id"] = user["id"]
                flash(f"欢迎回来，{user['display_name']}", "ok")
                return redirect(_home_for(user))

    return render_template("auth/login.html")


@bp.route("/register", methods=("GET", "POST"))
def register():
    if g.user is not None:
        return redirect(_home_for(g.user))

    if request.method == "POST":
        username = request.form.get("username", "").strip()
        display_name = request.form.get("display_name", "").strip() or username
        password = request.form.get("password", "")
        confirm = request.form.get("confirm", "")

        # 输入检查：长度、字符、两次密码一致、用户名唯一
        if not (3 <= len(username) <= 20) or not username.isalnum():
            flash("用户名需为 3~20 位字母或数字", "error")
        elif len(password) < 6:
            flash("密码至少 6 位", "error")
        elif password != confirm:
            flash("两次输入的密码不一致", "error")
        elif get_db().execute(
            "SELECT 1 FROM users WHERE username = ?", (username,)
        ).fetchone():
            flash("该用户名已被注册，请换一个", "error")
        else:
            db = get_db()
            db.execute(
                "INSERT INTO users (username, password_hash, display_name, role, created_at)"
                " VALUES (?, ?, ?, 'user', ?)",
                (username, generate_password_hash(password), display_name, now_str()),
            )
            db.commit()
            flash("注册成功，请使用新账号登录", "ok")
            return redirect(url_for("auth.login"))

    return render_template("auth/register.html")


@bp.route("/logout")
def logout():
    session.clear()
    flash("已退出登录", "ok")
    return redirect(url_for("auth.login"))
