# 部署说明（Render / Railway）

> 为什么不能放 Netlify：Netlify Drop 只能托管静态文件，不执行 Python。本项目是 Flask 服务端渲染（登录、上传识别、SQLite 数据库、模型推理都在后端），必须部署到支持 Python 的平台。

## 一、Render 部署（推荐，免费额度够演示）

### 1. 准备 GitHub 仓库

1. 新建一个空仓库（Private 也可以）。
2. 把本目录（`sound_web`）里的文件全部上传，**不要**上传 `instance/` 目录（数据库里有测试账号和记录）。
3. `models/esc6_rf.joblib`（约 1MB）必须上传，线上靠它推理。

### 2. 在 Render 创建服务

1. 注册并登录 <https://render.com>，用 GitHub 账号授权。
2. 点 **New → Blueprint**，选中刚才的仓库，Render 会自动读取 `render.yaml` 并创建 `soundsnap-web` 服务。
   - 若没有自动识别，改为 **New → Web Service**，手动填：
     - Runtime：`Python`
     - Build Command：`pip install --upgrade pip && pip install -r requirements.txt`
     - Start Command：`gunicorn wsgi:app --workers 1 --threads 4 --timeout 180 --bind 0.0.0.0:$PORT`
3. 环境变量（Blueprint 会自动生成 `SECRET_KEY`；手动创建时自己填一个随机串，例如 32 位字母数字）。
4. 点 **Deploy**，首次构建约 5~10 分钟（要装 librosa、scikit-learn 等）。

### 3. 访问

部署成功后得到形如 `https://soundsnap-web.onrender.com` 的地址，直接打开即可。首次访问会自动建库并写入账号：

- 普通用户：`demo / 123456`
- 管理员：`admin / admin123`

上线后请第一时间登录管理员账号，进「用户管理」改掉密码，或先在 `app/db.py` 里改掉 `SEED_USERS` 再部署。

## 二、Railway 部署（备选）

1. 把同一份代码推到 GitHub。
2. <https://railway.app> → New Project → Deploy from GitHub repo。
3. Railway 会自动识别 `Procfile` 并用 gunicorn 启动；若需手动指定启动命令，填 `gunicorn wsgi:app --workers 1 --threads 4 --timeout 180 --bind 0.0.0.0:$PORT`。
4. 在 Variables 里加 `SECRET_KEY`（随机串），`PORT` 由平台自动注入，不要自己写死。

## 三、线上运行的注意事项

| 事项 | 说明 |
|---|---|
| 冷启动 | Render 免费实例 15 分钟无访问会休眠，再次打开需等 20~60 秒，答辩前先点一次预热 |
| 内存 | 免费实例 512MB，librosa + scikit-learn 加载模型约需 300MB，不要在服务里跑训练；若频繁 OOM，升级到 1GB 或改用 Railway |
| 数据持久化 | 默认 SQLite 存放在容器内 `instance/sound.db`，**重新部署会被清空**；需要长期保存请挂载 Render Disk 并把 `DATA_DIR` 指到挂载路径 |
| 上传体积 | 代码限制单个音频 16MB，平台侧一般也有限制，建议手机录音 10 秒以内 |
| 音频格式 | 线上服务器没有 ffmpeg，`m4a/mp3` 可能解析失败，演示优先用 `wav`（安卓 App 录的就是 wav） |
| 端口 | 必须用 `$PORT` 变量，平台会随机分配端口，不要写死 5000 |

## 四、本地验证部署配置是否可用

```bash
pip install -r requirements.txt
python -c "import wsgi; print('WSGI 入口正常:', wsgi.app.name)"
```

在 Windows 上 gunicorn 无法运行（依赖 fcntl），本地调试请用 `python run.py`；部署配置是否正确，以平台构建日志为准。
