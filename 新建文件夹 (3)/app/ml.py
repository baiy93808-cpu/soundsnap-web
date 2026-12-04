"""模型加载与推理：与实验步骤3 完全一致的特征提取"""

from pathlib import Path

import joblib
import librosa
import numpy as np

MODEL_PATH = Path(__file__).resolve().parent.parent / "models" / "esc6_rf.joblib"

# 六个类别对应的中文名、提醒等级和处理建议（听障提醒场景的核心业务信息）
LABELS = {
    "car_horn": {
        "cn": "汽车鸣笛",
        "level": "高",
        "advice": "附近有车辆鸣笛，请停下确认来车方向后再通行。",
        "urgent": True,
    },
    "crying_baby": {
        "cn": "婴儿哭声",
        "level": "高",
        "advice": "宝宝可能醒了或在哭，请尽快前往查看。",
        "urgent": True,
    },
    "dog": {
        "cn": "狗叫声",
        "level": "中",
        "advice": "附近有狗在叫，经过时注意保持距离。",
        "urgent": False,
    },
    "door_wood_knock": {
        "cn": "敲门声",
        "level": "高",
        "advice": "门口有人在敲门，请先通过猫眼确认再开门。",
        "urgent": True,
    },
    "glass_breaking": {
        "cn": "玻璃破碎",
        "level": "紧急",
        "advice": "有玻璃破碎声，注意脚下安全，远离破碎区域。",
        "urgent": True,
    },
    "siren": {
        "cn": "警笛/救护车",
        "level": "紧急",
        "advice": "有车辆执行任务通过，请原地稍候再前行。",
        "urgent": True,
    },
}

_bundle = None


def load_bundle():
    """模型只加载一次，常驻内存"""
    global _bundle
    if _bundle is None:
        if not MODEL_PATH.exists():
            raise FileNotFoundError(
                f"模型文件不存在：{MODEL_PATH}，请先运行 python train_model.py"
            )
        _bundle = joblib.load(MODEL_PATH)
    return _bundle


def extract_features(audio_path, sr=22050):
    """音频 -> 44 维特征：20 维 MFCC + ZCR + RMS，各自求均值与标准差"""
    audio, sr = librosa.load(audio_path, sr=sr)
    if audio.size == 0:
        raise ValueError("音频内容为空，无法识别")
    frames = np.vstack([
        librosa.feature.mfcc(y=audio, sr=sr, n_mfcc=20),
        librosa.feature.zero_crossing_rate(audio),
        librosa.feature.rms(y=audio),
    ])
    return np.r_[frames.mean(axis=1), frames.std(axis=1)].reshape(1, -1)


def predict_file(audio_path):
    """识别一段音频，返回类别、置信度、前三候选和建议"""
    bundle = load_bundle()
    model = bundle["model"]
    features = extract_features(audio_path)

    proba = model.predict_proba(features)[0]
    order = np.argsort(proba)[::-1]
    classes = model.classes_

    top3 = [
        {
            "label": str(classes[i]),
            "label_cn": LABELS.get(str(classes[i]), {}).get("cn", str(classes[i])),
            "prob": round(float(proba[i]), 4),
        }
        for i in order[:3]
    ]

    top = top3[0]
    meta = LABELS.get(top["label"], {})
    return {
        "label": top["label"],
        "label_cn": top["label_cn"],
        "confidence": top["prob"],
        "top3": top3,
        "level": meta.get("level", "中"),
        "advice": meta.get("advice", "已识别该声音，请结合现场情况判断。"),
        "urgent": bool(meta.get("urgent", False)),
    }


def model_info():
    """管理员页面用的模型信息与特征重要性"""
    bundle = load_bundle()
    importance = sorted(
        bundle["feature_importance"].items(), key=lambda kv: kv[1], reverse=True
    )[:10]
    return {
        "classes": bundle["classes"],
        "class_counts": bundle["class_counts"],
        "cv_accuracy": bundle["cv_accuracy"],
        "cv_f1": bundle["cv_f1"],
        "n_samples": bundle["n_samples"],
        "importance": importance,
    }
