"""调用大模型做翻译：OpenAI 兼容的 /chat/completions 接口，只用标准库。

不引入 openai SDK（会把 httpx + pydantic 拖进包体，多涨十几 MB），
这里用 urllib 直接 POST。接口地址 / 模型 / API Key 都写在
``~/.personal_toolbox/translate_settings.json``，DeepSeek、豆包（方舟）、
OpenAI 以及任何兼容网关都能接。
"""
import hashlib
import json
import os
import re
import urllib.error
import urllib.request
from collections import OrderedDict

from toolbox_app.kit.netkit import https_context

CONFIG_DIR = os.path.join(os.path.expanduser("~"), ".personal_toolbox")
SETTINGS_PATH = os.path.join(CONFIG_DIR, "translate_settings.json")

LANGUAGES = ("自动", "中文", "英文", "日文", "韩文", "法文", "德文", "西班牙文", "俄文")

DEFAULT_SETTINGS = {
    "base_url": "https://api.deepseek.com/v1",
    "model": "deepseek-chat",
    "api_key": "",
    "target": "自动",
    "timeout": 40,
}

# 单次请求最多塞这么多字，再长就按段落切块、逐块翻译后拼回去
CHUNK_SIZE = 3500
MAX_CHUNKS = 8

PROVIDERS_HINT = (
    "常见填法：\n"
    "  DeepSeek   https://api.deepseek.com/v1   deepseek-chat\n"
    "  豆包方舟   https://ark.cn-beijing.volces.com/api/v3   doubao-pro-32k\n"
    "  OpenAI     https://api.openai.com/v1     gpt-4o-mini\n"
    "  自建网关   http://192.168.1.10:8000/v1  任意模型名"
)


class TranslateError(Exception):
    """配置缺失、鉴权失败、接口报错等可读错误。"""


_cache = OrderedDict()
_CACHE_LIMIT = 200


# ---------------- 配置 ----------------
def load_settings():
    settings = dict(DEFAULT_SETTINGS)
    try:
        with open(SETTINGS_PATH, "r", encoding="utf-8") as file:
            saved = json.load(file)
        if isinstance(saved, dict):
            for key in settings:
                if key in saved and saved[key] not in (None, ""):
                    settings[key] = saved[key]
    except (OSError, ValueError):
        pass
    return settings


def save_settings(settings):
    os.makedirs(CONFIG_DIR, exist_ok=True)
    data = dict(DEFAULT_SETTINGS)
    data.update({k: v for k, v in settings.items() if k in DEFAULT_SETTINGS})
    with open(SETTINGS_PATH, "w", encoding="utf-8") as file:
        json.dump(data, file, ensure_ascii=False, indent=2)
    return data


def ready(settings=None):
    settings = settings or load_settings()
    return bool((settings.get("api_key") or "").strip()
                and (settings.get("base_url") or "").strip()
                and (settings.get("model") or "").strip())


# ---------------- 语言判断 ----------------
def looks_chinese(text):
    cjk = len(re.findall(r"[\u4e00-\u9fff]", text or ""))
    letters = len(re.findall(r"[A-Za-z]", text or ""))
    if cjk == 0:
        return False
    return cjk >= letters * 0.6


def pick_target(text, preferred="自动"):
    if preferred and preferred != "自动":
        return preferred
    return "英文" if looks_chinese(text) else "中文"


# ---------------- 请求 ----------------
def _endpoint(base_url):
    base = (base_url or "").strip().rstrip("/")
    if base.endswith("/chat/completions"):
        return base
    return base + "/chat/completions"


def _system_prompt(target):
    return ("你是专业翻译。把用户给的文本翻译成%s，只输出译文本身："
            "不要解释、不要加引号、不要复述原文，保留原有换行、缩进和列表符号。"
            "如果原文已经是%s，原样返回。" % (target, target))


def _chunks(text):
    text = text.strip()
    if len(text) <= CHUNK_SIZE:
        return [text]
    pieces, current = [], ""
    for line in text.splitlines(True):
        if len(current) + len(line) > CHUNK_SIZE and current:
            pieces.append(current)
            current = ""
        while len(line) > CHUNK_SIZE:          # 单行超长，硬切
            pieces.append(line[:CHUNK_SIZE])
            line = line[CHUNK_SIZE:]
        current += line
    if current:
        pieces.append(current)
    return pieces


def _post(base_url, api_key, payload, timeout):
    data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    request = urllib.request.Request(
        _endpoint(base_url), data=data, method="POST",
        headers={"Content-Type": "application/json",
                 "Authorization": "Bearer " + api_key,
                 "User-Agent": "Toolbox-Translate"})
    try:
        with urllib.request.urlopen(request, timeout=timeout, context=https_context()) as response:
            body = response.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as exc:
        detail = ""
        try:
            detail = exc.read().decode("utf-8", "replace")
            message = json.loads(detail).get("error", {})
            if isinstance(message, dict):
                detail = message.get("message") or detail
            elif isinstance(message, str):
                detail = message
        except Exception:
            pass
        if exc.code == 401:
            raise TranslateError("API Key 无效或没有权限（401）")
        if exc.code == 404:
            raise TranslateError("接口地址不对（404）：%s" % _endpoint(base_url))
        if exc.code == 429:
            raise TranslateError("请求太频繁或额度用完（429），稍后再试")
        raise TranslateError("接口返回 %s：%s" % (exc.code, (detail or "")[:200]))
    except urllib.error.URLError as exc:
        raise TranslateError("网络连不上：%s" % exc.reason)
    except TimeoutError:
        raise TranslateError("请求超时，检查网络或在设置里调大超时")
    try:
        return json.loads(body)
    except ValueError:
        raise TranslateError("接口返回的不是 JSON：%s" % body[:200])


def translate(text, target="自动", settings=None):
    """把 text 翻成 target；命中缓存直接返回。失败抛 TranslateError。"""
    text = (text or "").strip()
    if not text:
        raise TranslateError("没有要翻译的内容")
    settings = settings or load_settings()
    if not ready(settings):
        raise TranslateError("还没配置接口：点「设置」填接口地址、模型和 API Key")
    target = pick_target(text, target)
    digest = hashlib.sha1(("%s\x00%s" % (target, text)).encode("utf-8")).hexdigest()
    if digest in _cache:
        _cache.move_to_end(digest)
        return _cache[digest]
    pieces = _chunks(text)
    if len(pieces) > MAX_CHUNKS:
        raise TranslateError("文本太长（超过 %d 字），建议分段翻译" % (CHUNK_SIZE * MAX_CHUNKS))
    api_key = settings["api_key"].strip()
    base_url = settings["base_url"].strip()
    timeout = float(settings.get("timeout") or DEFAULT_SETTINGS["timeout"])
    results = []
    for index, piece in enumerate(pieces, 1):
        payload = {"model": settings["model"].strip(),
                   "messages": [{"role": "system", "content": _system_prompt(target)},
                                {"role": "user", "content": piece}],
                   "temperature": 0.2, "stream": False}
        reply = _post(base_url, api_key, payload, timeout)
        try:
            content = reply["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError):
            raise TranslateError("接口返回格式不认识：%s" % json.dumps(reply, ensure_ascii=False)[:200])
        content = (content or "").strip()
        if len(pieces) > 1:
            content = "[%d/%d]\n%s" % (index, len(pieces), content)
        results.append(content)
    result = "\n\n".join(results)
    _cache[digest] = result
    while len(_cache) > _CACHE_LIMIT:
        _cache.popitem(last=False)
    return result


def clear_cache():
    _cache.clear()
