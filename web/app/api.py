"""对外接口：安卓 App 与网页前端共用同一套识别能力"""

import os
import secrets
import uuid
from pathlib import Path

from flask import Blueprint, current_app, g, jsonify, request
from werkzeug.security import check_password_hash

from .db import get_db, now_str
from .ml import LABELS, predict_file
from .security import api_login_required

bp = Blueprint("api", __name__, url_prefix="/api")

LOW_CONFIDENCE = 0.45  # 低于该置信度时提示用户人工确认


@bp.post("/login")
def login():
    """App 登录：校验账号后返回 Token，后续请求用它鉴权"""
    data = request.get_json(silent=True) or request.form
    username = (data.get("username") or "").strip()
    password = data.get("password") or ""

    if not username or not password:
        return jsonify({"ok": False, "error": "用户名和密码不能为空"}), 400

    db = get_db()
    user = db.execute("SELECT * FROM users WHERE username = ?", (username,)).fetchone()
    if user is None or not check_password_hash(user["password_hash"], password):
        return jsonify({"ok": False, "error": "用户名或密码错误"}), 401
    if not user["is_active"]:
        return jsonify({"ok": False, "error": "账号已被停用，请联系管理员"}), 403

    token = secrets.token_hex(16)
    db.execute("UPDATE users SET api_token = ? WHERE id = ?", (token, user["id"]))
    db.commit()
    return jsonify({
        "ok": True,
        "token": token,
        "user": {
            "id": user["id"],
            "username": user["username"],
            "display_name": user["display_name"],
            "role": user["role"],
        },
    })


@bp.get("/me")
@api_login_required
def me():
    user = g.api_user
    return jsonify({
        "ok": True,
        "user": {
            "id": user["id"],
            "username": user["username"],
            "display_name": user["display_name"],
            "role": user["role"],
        },
    })


@bp.post("/predict")
@api_login_required
def predict():
    """上传音频 -> 返回识别结果，并写入识别记录"""
    user = g.api_user
    file = request.files.get("audio")
    if file is None or not file.filename:
        return jsonify({"ok": False, "error": "请选择要识别的音频文件"}), 400

    ext = Path(file.filename).suffix.lower().lstrip(".")
    if ext not in current_app.config["ALLOWED_EXT"]:
        return jsonify({
            "ok": False,
            "error": f"不支持的格式 .{ext}，请上传 wav / mp3 / flac / ogg / m4a",
        }), 400

    temp_path = os.path.join(
        current_app.config["UPLOAD_FOLDER"], f"{uuid.uuid4().hex}.{ext}"
    )
    file.save(temp_path)
    try:
        result = predict_file(temp_path)
    except Exception as exc:  # 音频损坏、格式异常等
        return jsonify({"ok": False, "error": f"无法解析该音频：{exc}"}), 400
    finally:
        if os.path.exists(temp_path):
            os.remove(temp_path)

    result["low_confidence"] = result["confidence"] < LOW_CONFIDENCE
    if result["low_confidence"]:
        result["advice"] += "（本次置信度较低，建议结合现场声音确认）"

    db = get_db()
    cursor = db.execute(
        "INSERT INTO recognitions (user_id, filename, predicted_label, confidence,"
        " top_json, urgent, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
        (
            user["id"], file.filename, result["label"], result["confidence"],
            str(result["top3"]).replace("'", '"'), int(result["urgent"]), now_str(),
        ),
    )
    db.commit()

    return jsonify({"ok": True, "id": cursor.lastrowid, "result": result})


@bp.get("/recognitions")
@api_login_required
def recognitions():
    """App 拉取自己的识别历史"""
    user = g.api_user
    limit = min(int(request.args.get("limit", 20)), 100)
    rows = get_db().execute(
        "SELECT id, filename, predicted_label, confidence, urgent, created_at"
        " FROM recognitions WHERE user_id = ? ORDER BY id DESC LIMIT ?",
        (user["id"], limit),
    ).fetchall()
    return jsonify({
        "ok": True,
        "items": [
            {
                **dict(r),
                "label_cn": LABELS.get(r["predicted_label"], {}).get("cn", r["predicted_label"]),
            }
            for r in rows
        ],
    })
