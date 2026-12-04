"""管理员端：数据看板、用户管理、识别日志、模型信息"""

from flask import (
    Blueprint, flash, g, redirect, render_template, request, url_for,
)
from werkzeug.security import generate_password_hash

from .db import get_db, now_str
from .ml import LABELS, model_info
from .security import admin_required

bp = Blueprint("admin", __name__, url_prefix="/admin")


@bp.before_request
@admin_required
def guard():
    """整个蓝图统一做管理员校验"""
    return None


@bp.route("/")
def dashboard():
    db = get_db()
    stat = {
        "users": db.execute("SELECT COUNT(*) AS c FROM users WHERE role = 'user'").fetchone()["c"],
        "records": db.execute("SELECT COUNT(*) AS c FROM recognitions").fetchone()["c"],
        "today": db.execute(
            "SELECT COUNT(*) AS c FROM recognitions WHERE date(created_at) = date('now', 'localtime')"
        ).fetchone()["c"],
        "urgent": db.execute(
            "SELECT COUNT(*) AS c FROM recognitions WHERE urgent = 1"
        ).fetchone()["c"],
    }

    # 各类别识别次数（用于看板柱状图）
    rows = db.execute(
        "SELECT predicted_label AS label, COUNT(*) AS c FROM recognitions"
        " GROUP BY predicted_label ORDER BY c DESC"
    ).fetchall()
    max_c = max([r["c"] for r in rows], default=1)
    distribution = [
        {
            "label": r["label"],
            "cn": LABELS.get(r["label"], {}).get("cn", r["label"]),
            "count": r["c"],
            "percent": round(r["c"] / max_c * 100),
        }
        for r in rows
    ]

    recent = db.execute(
        "SELECT r.*, u.display_name, u.username FROM recognitions r"
        " JOIN users u ON u.id = r.user_id ORDER BY r.id DESC LIMIT 6"
    ).fetchall()

    return render_template(
        "admin/index.html", stat=stat, distribution=distribution, recent=recent
    )


@bp.route("/users", methods=("GET", "POST"))
def users():
    db = get_db()
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        display_name = request.form.get("display_name", "").strip() or username
        password = request.form.get("password", "")
        role = request.form.get("role", "user")

        if not (3 <= len(username) <= 20) or not username.isalnum():
            flash("用户名需为 3~20 位字母或数字", "error")
        elif len(password) < 6:
            flash("初始密码至少 6 位", "error")
        elif role not in ("user", "admin"):
            flash("角色不合法", "error")
        elif db.execute("SELECT 1 FROM users WHERE username = ?", (username,)).fetchone():
            flash("该用户名已存在", "error")
        else:
            db.execute(
                "INSERT INTO users (username, password_hash, display_name, role, created_at)"
                " VALUES (?, ?, ?, ?, ?)",
                (username, generate_password_hash(password), display_name, role, now_str()),
            )
            db.commit()
            flash(f"已创建账号 {username}", "ok")
        return redirect(url_for("admin.users"))

    rows = db.execute(
        "SELECT u.*, (SELECT COUNT(*) FROM recognitions r WHERE r.user_id = u.id) AS rec_count"
        " FROM users u ORDER BY u.id"
    ).fetchall()
    return render_template("admin/users.html", users=rows)


@bp.route("/users/<int:uid>/toggle", methods=("POST",))
def toggle_user(uid):
    db = get_db()
    user = db.execute("SELECT * FROM users WHERE id = ?", (uid,)).fetchone()
    if user is None:
        flash("用户不存在", "error")
    elif user["id"] == g.user["id"]:
        flash("不能停用自己的账号", "error")
    else:
        db.execute("UPDATE users SET is_active = 1 - is_active WHERE id = ?", (uid,))
        db.commit()
        flash(f"已{'停用' if user['is_active'] else '启用'}账号 {user['username']}", "ok")
    return redirect(url_for("admin.users"))


@bp.route("/users/<int:uid>/role", methods=("POST",))
def change_role(uid):
    db = get_db()
    user = db.execute("SELECT * FROM users WHERE id = ?", (uid,)).fetchone()
    new_role = "admin" if request.form.get("role") == "admin" else "user"
    if user is None:
        flash("用户不存在", "error")
    elif user["id"] == g.user["id"]:
        flash("不能修改自己的角色", "error")
    else:
        db.execute("UPDATE users SET role = ? WHERE id = ?", (new_role, uid))
        db.commit()
        flash(f"已将 {user['username']} 设为{'管理员' if new_role == 'admin' else '普通用户'}", "ok")
    return redirect(url_for("admin.users"))


@bp.route("/users/<int:uid>/delete", methods=("POST",))
def delete_user(uid):
    db = get_db()
    user = db.execute("SELECT * FROM users WHERE id = ?", (uid,)).fetchone()
    if user is None:
        flash("用户不存在", "error")
    elif user["id"] == g.user["id"]:
        flash("不能删除自己的账号", "error")
    else:
        db.execute("DELETE FROM users WHERE id = ?", (uid,))
        db.commit()
        flash(f"已删除账号 {user['username']} 及其识别记录", "ok")
    return redirect(url_for("admin.users"))


@bp.route("/logs")
def logs():
    db = get_db()
    label = request.args.get("label", "").strip()
    username = request.args.get("username", "").strip()

    sql = ("SELECT r.*, u.username, u.display_name FROM recognitions r"
           " JOIN users u ON u.id = r.user_id WHERE 1 = 1")
    params = []
    if label in LABELS:
        sql += " AND r.predicted_label = ?"
        params.append(label)
    if username:
        sql += " AND u.username LIKE ?"
        params.append(f"%{username}%")
    sql += " ORDER BY r.id DESC LIMIT 300"

    rows = db.execute(sql, params).fetchall()
    return render_template(
        "admin/logs.html",
        records=[
            {**dict(r), "label_cn": LABELS.get(r["predicted_label"], {}).get("cn", r["predicted_label"])}
            for r in rows
        ],
        label=label,
        username=username,
        labels=LABELS,
    )


@bp.route("/model")
def model_page():
    return render_template("admin/model.html", info=model_info(), labels=LABELS)
