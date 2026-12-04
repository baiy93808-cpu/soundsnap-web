"""启动入口：python run.py 后访问 http://127.0.0.1:5000"""

from app import create_app

app = create_app()

if __name__ == "__main__":
    # host=0.0.0.0 便于手机 App 在同一局域网内访问
    app.run(host="0.0.0.0", port=5000, debug=True)
