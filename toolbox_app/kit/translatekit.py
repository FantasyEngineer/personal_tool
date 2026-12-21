"""调用大模型做翻译：OpenAI 兼容的 /chat/completions 接口，只用标准库。

不引入 openai SDK（会把 httpx + pydantic 拖进包体，多涨十几 MB），
这里用 urllib 直接 POST。接口地址 / 模型 / API Key 与「文字识别 → 大模型」共用
``~/.personal_toolbox/llm_settings.json``（见 llmkit），翻译只在
``translate_settings.json`` 里记自己的目标语言偏好。
"""
import hashlib
import json
import os
import re
import urllib.error
import urllib.request
from collections import OrderedDict

from toolbox_app.kit import llmkit
from toolbox_app.kit.netkit import https_context

CONFIG_DIR = os.path.join(os.path.expanduser("~"), ".personal_toolbox")
PREFS_PATH = os.path.join(CONFIG_DIR, "translate_settings.json")   # 只放翻译偏好

LANGUAGES = ("自动", "中文", "英文", "日文", "韩文", "法文", "德文", "西班牙文", "俄文")

DEFAULT_SETTINGS = dict(llmkit.DEFAULT_SETTINGS, target="自动")

# 单次请求最多塞这么多字，再长就按段落切块、逐块翻译后拼回去
CHUNK_SIZE = 3500
MAX_CHUNKS = 8

PROVIDERS_HINT = llmkit.PROVIDERS_HINT


class TranslateError(Exception):
    """配置缺失、鉴权失败、接口报错等可读错误。"""


_cache = OrderedDict()
_CACHE_LIMIT = 200


# ---------------- 配置 ----------------
def _load_target():
    try:
        with open(PREFS_PATH, "r", encoding="utf-8") as file:
            data = json.load(file)
    except (OSError, ValueError):
        return "自动"
    value = data.get("target") if isinstance(data, dict) else None
    return value if value in LANGUAGES else "自动"


def load_settings():
    """接口三件套来自公共配置，目标语言来自翻译自己的偏好文件。"""
    settings = llmkit.load_settings()
    settings["target"] = _load_target()
    return settings


def save_settings(settings):
    shared = llmkit.save_settings(settings)          # 与文字识别的大模型配置同步
    target = settings.get("target") if settings.get("target") in LANGUAGES else _load_target()
    os.makedirs(CONFIG_DIR, exist_ok=True)
    try:
        with open(PREFS_PATH, "w", encoding="utf-8") as file:
            json.dump({"target": target}, file, ensure_ascii=False, indent=2)
    except OSError:
        pass
    return dict(shared, target=target)


def ready(settings=None):
    settings = settings or load_settings()
    return llmkit.ready(settings)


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


def _ask(system, user, settings, timeout=None):
    """一次对话请求，返回纯文本回复。"""
    api_key = (settings.get("api_key") or "").strip()
    base_url = (settings.get("base_url") or "").strip()
    model = (settings.get("model") or "").strip()
    if not (api_key and base_url and model):
        raise TranslateError("还没配置接口：点「设置」填接口地址、模型和 API Key")
    timeout = float(timeout or settings.get("timeout") or DEFAULT_SETTINGS["timeout"])
    payload = {"model": model, "temperature": 0.2, "stream": False,
               "messages": [{"role": "system", "content": system},
                            {"role": "user", "content": user}]}
    reply = _post(base_url, api_key, payload, timeout)
    try:
        return (reply["choices"][0]["message"]["content"] or "").strip()
    except (KeyError, IndexError, TypeError):
        raise TranslateError("接口返回格式不认识：%s" % json.dumps(reply, ensure_ascii=False)[:200])


_LINES_SYSTEM = ("你是截图翻译引擎。用户会给出带序号的若干行文本，请把每一行翻译成%s。"
                 "严格按「序号. 译文」逐行输出，行数、序号必须与输入完全一致，"
                 "不要合并、不要拆行、不要加任何解释；原文已是%s的行原样输出。")

_LINE_RE = re.compile(r"^\s*(?:\[)?(\d+)(?:\])?\s*[.、):：]\s*(.*)$")


def translate_lines(lines, target="中文", settings=None, timeout=None):
    """按行翻译，返回与输入等长的列表；不需要翻的行给空串。

    截图里一行英文要单独贴在它右边，所以必须保住「第几行 → 哪句译文」的对应关系：
    一次请求把整批行按「序号. 译文」发过去，再按序号收回，个别行没回来就留空。
    """
    settings = settings or load_settings()
    if not ready(settings):
        raise TranslateError("还没配置接口：点「设置」填接口地址、模型和 API Key")
    lines = list(lines or [])
    results = ["" for _ in lines]
    todo = [index for index, text in enumerate(lines)
            if text and re.search(r"[A-Za-z]{3,}", text)]
    if not todo:
        return results
    batches, batch, size = [], [], 0
    for index in todo:
        length = len(lines[index].strip()) + 8
        if batch and (size + length > CHUNK_SIZE or len(batch) >= 30):
            batches.append(batch)
            batch, size = [], 0
        batch.append(index)
        size += length
    if batch:
        batches.append(batch)
    if len(batches) > MAX_CHUNKS:
        raise TranslateError("这个区域的行数太多了，缩小选区分几次翻译")
    system = _LINES_SYSTEM % (target, target)
    for batch in batches:
        payload_text = "\n".join("%d. %s" % (n + 1, lines[index].strip())
                                 for n, index in enumerate(batch))
        digest = hashlib.sha1(("%s\x00lines\x00%s" % (target, payload_text)).encode("utf-8")).hexdigest()
        content = _cache.get(digest)
        if content is None:
            content = _ask(system, payload_text, settings, timeout)
            _cache[digest] = content
            while len(_cache) > _CACHE_LIMIT:
                _cache.popitem(last=False)
        mapping = {}
        for row in (content or "").splitlines():
            match = _LINE_RE.match(row)
            if match:
                mapping[int(match.group(1))] = match.group(2).strip()
        for n, index in enumerate(batch):
            results[index] = mapping.get(n + 1, "")
    return results


def clear_cache():
    _cache.clear()
