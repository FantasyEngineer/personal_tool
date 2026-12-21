"""大模型接口的公共配置：文字识别（大模型识别）和翻译共用这一份。

以前接口地址 / Key / 模型在两处各存一份（ocr_settings.json、translate_settings.json），
改一处另一处不生效；现在统一落到 ~/.personal_toolbox/llm_settings.json，
识别和翻译只引用这里，互相同步。
"""
import json
import os

CONFIG_DIR = os.path.join(os.path.expanduser("~"), ".personal_toolbox")
SETTINGS_PATH = os.path.join(CONFIG_DIR, "llm_settings.json")
TRANSLATE_LEGACY_PATH = os.path.join(CONFIG_DIR, "translate_settings.json")

DEFAULT_SETTINGS = {
    "base_url": "https://api.deepseek.com/v1",
    "model": "deepseek-chat",
    "api_key": "",
    "timeout": 40,
}

PROVIDERS_HINT = (
    "常见填法：\n"
    "  DeepSeek   https://api.deepseek.com/v1   deepseek-chat\n"
    "  豆包方舟   https://ark.cn-beijing.volces.com/api/v3   doubao-pro-32k\n"
    "  OpenAI     https://api.openai.com/v1     gpt-4o-mini\n"
    "  自建网关   http://192.168.1.10:8000/v1  任意模型名\n"
    "文字识别要选「大模型识别」时，模型得支持图像输入（qwen-vl、gpt-4o 这类）。"
)


def _read(path):
    try:
        with open(path, "r", encoding="utf-8") as file:
            data = json.load(file)
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def _migrate():
    """第一次使用时，从旧的两份配置里挑一份带 Key 的搬过来。"""
    settings = dict(DEFAULT_SETTINGS)
    for path in (TRANSLATE_LEGACY_PATH, os.path.join(CONFIG_DIR, "ocr_settings.json")):
        data = _read(path)
        if (data.get("api_key") or "").strip():
            for key in settings:
                value = data.get(key)
                if value not in (None, ""):
                    settings[key] = value
            break
    try:
        save_settings(settings)
    except OSError:
        pass
    return settings


def load_settings():
    if not os.path.exists(SETTINGS_PATH):
        return _migrate()
    settings = dict(DEFAULT_SETTINGS)
    data = _read(SETTINGS_PATH)
    for key in settings:
        value = data.get(key)
        if value not in (None, ""):
            settings[key] = value
    return settings


def save_settings(settings):
    data = dict(DEFAULT_SETTINGS)
    for key in data:
        if key in settings and settings[key] not in (None, ""):
            data[key] = settings[key]
    os.makedirs(CONFIG_DIR, exist_ok=True)
    temporary = SETTINGS_PATH + ".tmp"
    try:
        with open(temporary, "w", encoding="utf-8") as file:
            json.dump(data, file, ensure_ascii=False, indent=2)
        os.replace(temporary, SETTINGS_PATH)
    finally:
        if os.path.exists(temporary):
            os.remove(temporary)
    return data


def ready(settings=None):
    settings = settings or load_settings()
    return bool((settings.get("api_key") or "").strip()
                and (settings.get("base_url") or "").strip()
                and (settings.get("model") or "").strip())
