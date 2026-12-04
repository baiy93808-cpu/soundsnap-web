"""用户端：声音识别工作台与我的识别记录"""

import json

from flask import (
    Blueprint, current_app, flash, g, redirect, render_template, request, url_for,
)

from .db import get_db
from .ml import LABELS
from .security import login_required

bp = Blueprint("user", __name__)


@bp.route("/")
def index():
    if g.user is None:
        return redirect(url_for("auth.login"))
    if g.user["role"] == "admin":
        return redirect(url_for("admin.dashboard"))
    return redirect(url_for("user.workspace"))


def _decorate(row):
    """把数据库行补充成模板好用的字典"""
    item = dict(row)
    meta = LABELS.get(item["predicted_label"], {})
    item["label_cn"] = meta.get("cn", item["predicted_label"])
    item["advice"] = meta.get("advice", "")
    item["level"] = meta.get("level", "中")
    item["urgent"] = bool(item["urgent"])
    item["top3"] = json.loads(item["top_json"])
    return item


@bp.route("/app")
@login_required
def workspace():
    db = get_db()
    rows = db.execute(
        "SELECT * FROM recognitions WHERE user_id = ? ORDER BY id DESC LIMIT 5",
        (g.user["id"],),
    ).fetchall()

    total = db.execute(
        "SELECT COUNT(*) AS c FROM recognitions WHERE user_id = ?", (g.user["id"],)
    ).fetchone()["c"]
    urgent = db.execute(
        "SELECT COUNT(*) AS c FROM recognitions WHERE user_id = ? AND urgent = 1",
        (g.user["id"],),
    ).fetchone()["c"]

    samples_dir = current_app.config["SAMPLES_DIR"]
    samples = sorted(p.name for p in samples_dir.glob("*.wav")) if samples_dir.exists() else []

    return render_template(
        "user/index.html",
        records=[_decorate(r) for r in rows],
        total=total,
        urgent=urgent,
        samples=samples,
    )


@bp.route("/app/history")
@login_required
def history():
    label = request.args.get("label", "").strip()
    sql = "SELECT * FROM recognitions WHERE user_id = ?"
    params = [g.user["id"]]
    if label in LABELS:
        sql += " AND predicted_label = ?"
        params.append(label)
    sql += " ORDER BY id DESC LIMIT 200"

    rows = get_db().execute(sql, params).fetchall()
    return render_template(
        "user/history.html",
        records=[_decorate(r) for r in rows],
        label=label,
        labels=LABELS,
    )


@bp.route("/app/feedback/<int:rid>", methods=("POST",))
@login_required
def feedback(rid):
    """用户对识别结果做正误反馈，管理员可据此评估模型在真实场景的表现"""
    value = request.form.get("value")
    if value not in ("0", "1"):
        flash("反馈内容不合法", "error")
        return redirect(request.referrer or url_for("user.history"))

    db = get_db()
    row = db.execute(
        "SELECT * FROM recognitions WHERE id = ? AND user_id = ?", (rid, g.user["id"])
    ).fetchone()
    if row is None:
        flash("找不到该条识别记录", "error")
    else:
        db.execute("UPDATE recognitions SET feedback = ? WHERE id = ?", (int(value), rid))
        db.commit()
        flash("反馈已提交，感谢你的帮助", "ok")
    return redirect(request.referrer or url_for("user.history"))
