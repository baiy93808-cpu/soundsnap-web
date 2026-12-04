# 听声 · 环境声音识别系统（网页端）

面向听障人士的六类环境声音识别系统，含用户端与管理员端。模型为随机森林（ESC-6，44 维音频特征，五折准确率 82.92%）。

## 一、运行

```bash
pip install -r requirements.txt
python run.py
```

浏览器打开 http://127.0.0.1:5000

> 要发布到公网请见 [DEPLOY.md](DEPLOY.md)：已内置 `wsgi.py`、`Procfile`、`render.yaml`，可直接部署到 Render 或 Railway。Netlify 只托管静态文件，无法运行本项目的 Flask 后端。

若模型文件丢失（`models/esc6_rf.joblib`），需在实验工程目录重新执行 `python train_model.py`，再把生成的文件放回 `models/`。

## 二、内置账号

| 角色 | 账号 | 密码 |
|---|---|---|
| 普通用户 | demo | 123456 |
| 管理员 | admin | admin123 |

数据库为 SQLite，首次启动自动创建在 `instance/sound.db`。

## 三、功能

**用户端**
- 上传/拖拽音频识别，支持 wav、mp3、flac、ogg、m4a，单个不超过 16MB
- 内置六类示例音频，一点即测，便于现场演示
- 结果展示：声音类别（中英文）、置信度、提醒等级、处理建议、前三候选概率
- “我的记录”：按类别筛选，可对结果做“识别正确 / 识别有误”反馈

**管理员端**
- 数据看板：注册用户数、累计识别、今日识别、紧急提醒数、各类声音分布
- 用户管理：新建账号、调整角色、停用/启用、删除（不能操作自己）
- 识别日志：全站记录，按类别与用户名筛选
- 模型信息：五折准确率、Macro-F1、各类样本数、特征重要性前 10

**接口**（App 与网页共用）
| 方法 | 路径 | 说明 |
|---|---|---|
| POST | `/api/login` | JSON 登录，返回 token |
| GET | `/api/me` | 当前用户 |
| POST | `/api/predict` | 表单字段 `audio`，返回识别结果 |
| GET | `/api/recognitions` | 自己的识别历史 |

网页用 Session 鉴权，App 用 `Authorization: Bearer <token>`。

## 四、目录结构

```
sound_web/
├─ app/
│  ├─ __init__.py     应用工厂、配置、错误页
│  ├─ db.py           SQLite 建表与演示账号
│  ├─ security.py     登录态与角色权限
│  ├─ auth.py         登录/注册/退出
│  ├─ user.py         用户端页面
│  ├─ admin.py        管理员端页面
│  ├─ api.py          App 与前端共用接口
│  ├─ ml.py           44 维特征提取与模型推理
│  ├─ templates/      Jinja 模板
│  └─ static/         CSS、JS、示例音频
├─ models/esc6_rf.joblib
├─ run.py
└─ requirements.txt
```

## 五、注意事项

- 实验环境使用 HTTP 与固定 `SECRET_KEY`，正式部署请改 HTTPS 并更换密钥。
- 置信度低于 45% 时，结果会附带“建议人工确认”提示。
- 识别记录会持久化在 `instance/sound.db`，删除该文件即可重置全部数据。
