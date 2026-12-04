"""声音识别系统 —— Flask 应用工厂"""

import os
from pathlib import Path

from flask import Flask, jsonify, render_template, request

BASE_DIR = Path(__file__).resolve().parent.parent


def create_app():
    app = Flask(__name__, instance_relative_config=True)
    data_dir = Path(os.environ.get("DATA_DIR", str(BASE_DIR / "instance")))
    app.config.update(
        # 线上通过环境变量注入 SECRET_KEY，本地缺省用固定值便于演示
        SECRET_KEY=os.environ.get("SECRET_KEY", "esc6-sound-classify-demo"),
        DATABASE=str(data_dir / "sound.db"),
        UPLOAD_FOLDER=str(data_dir / "uploads"),
        MAX_CONTENT_LENGTH=16 * 1024 * 1024,  # 单次上传上限 16MB
        ALLOWED_EXT={"wav", "mp3", "flac", "ogg", "m4a"},
        SAMPLES_DIR=BASE_DIR / "app" / "static" / "samples",
    )

    Path(app.config["UPLOAD_FOLDER"]).mkdir(parents=True, exist_ok=True)
    Path(app.config["DATABASE"]).parent.mkdir(parents=True, exist_ok=True)

    from . import admin, api, auth, db, user

    db.init_app(app)
    app.register_blueprint(auth.bp)
    app.register_blueprint(user.bp)
    app.register_blueprint(admin.bp)
    app.register_blueprint(api.bp)

    # 文件过大时给出友好提示，而不是直接抛 413
    @app.errorhandler(413)
    def too_large(_):
        if request.path.startswith("/api/"):
            return jsonify({"ok": False, "error": "文件太大，请上传 16MB 以内的音频"}), 413
        return render_template("error.html", message="文件太大，请上传 16MB 以内的音频"), 413

    @app.errorhandler(404)
    def not_found(_):
        if request.path.startswith("/api/"):
            return jsonify({"ok": False, "error": "接口不存在"}), 404
        return render_template("error.html", message="页面不存在"), 404

    return app
