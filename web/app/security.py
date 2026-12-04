"""登录态与角色权限控制"""

from functools import wraps

from flask import flash, g, jsonify, redirect, request, session, url_for

from .db import get_db


def load_logged_in_user():
    """每次请求前把当前用户放进 g，禁用账号视为未登录"""
    user_id = session.get("user_id")
    g.user = None
    if user_id is not None:
        g.user = get_db().execute(
            "SELECT * FROM users WHERE id = ? AND is_active = 1", (user_id,)
        ).fetchone()


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if g.user is None:
            flash("请先登录后再使用该功能", "error")
            return redirect(url_for("auth.login", next=request.path))
        return view(*args, **kwargs)

    return wrapped


def admin_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if g.user is None:
            flash("请先登录", "error")
            return redirect(url_for("auth.login"))
        if g.user["role"] != "admin":
            flash("该页面仅管理员可访问", "error")
            return redirect(url_for("user.workspace"))
        return view(*args, **kwargs)

    return wrapped


def api_login_required(view):
    """接口鉴权：支持网页会话，也支持安卓 App 的 Bearer Token"""

    @wraps(view)
    def wrapped(*args, **kwargs):
        user = g.user
        if user is None:
            auth_header = request.headers.get("Authorization", "")
            if auth_header.startswith("Bearer "):
                token = auth_header[7:].strip()
                user = get_db().execute(
                    "SELECT * FROM users WHERE api_token = ? AND is_active = 1", (token,)
                ).fetchone()
        if user is None:
            return jsonify({"ok": False, "error": "未登录或登录已失效"}), 401
        g.api_user = user
        return view(*args, **kwargs)

    return wrapped
