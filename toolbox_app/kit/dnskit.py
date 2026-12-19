"""本机 DNS 服务器的查看与修改（Windows 为主，macOS 基础支持）。

Windows 走 PowerShell 的 ``Get-/Set-DnsClientServerAddress``：读不需要权限，
改需要管理员——非管理员时用 ``Start-Process -Verb RunAs`` 弹一次 UAC 再等结果。
macOS 走 ``networksetup``，修改时用 osascript 要一次管理员授权。
"""
import json
import os
import re
import subprocess
import tempfile

_IPV4_RE = re.compile(r"^(\d{1,3})\.(\d{1,3})\.(\d{1,3})\.(\d{1,3})$")

# 常用公共 DNS（第一个是「恢复自动获取」）
COMMON_DNS = (
    ("自动获取（DHCP / 运营商）", ()),
    ("阿里 DNS", ("223.5.5.5", "223.6.6.6")),
    ("腾讯 DNSPod", ("119.29.29.29", "182.254.116.116")),
    ("114 DNS", ("114.114.114.114", "114.114.115.115")),
    ("百度 DNS", ("180.76.76.76",)),
    ("CNNIC sDNS", ("1.2.4.8", "210.2.4.8")),
    ("Google Public DNS", ("8.8.8.8", "8.8.4.4")),
    ("Cloudflare", ("1.1.1.1", "1.0.0.1")),
    ("Quad9（拦恶意域名）", ("9.9.9.9", "149.112.112.112")),
    ("OpenDNS", ("208.67.222.222", "208.67.220.220")),
)


def valid_ipv4(text):
    match = _IPV4_RE.match((text or "").strip())
    return bool(match) and all(0 <= int(part) <= 255 for part in match.groups())


def _hide():
    if os.name == "nt":
        return {"creationflags": getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)}
    return {}


def is_admin():
    if os.name == "nt":
        try:
            import ctypes
            return bool(ctypes.windll.shell32.IsUserAnAdmin())
        except Exception:
            return False
    try:
        return os.geteuid() == 0
    except Exception:
        return False


# ---------------- Windows ----------------
_PS_UTF8 = "$OutputEncoding=[Console]::OutputEncoding=[Text.Encoding]::UTF8;"


def _run_ps(command, timeout=20):
    out = subprocess.run(
        ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", _PS_UTF8 + command],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
        timeout=timeout, **_hide())
    if out.returncode != 0:
        raise RuntimeError((out.stderr or out.stdout).strip() or "PowerShell 执行失败")
    return out.stdout or ""


_LIST_PS = (
    "$cfg = @{}; "
    "Get-CimInstance Win32_NetworkAdapterConfiguration -Filter 'IPEnabled=True' | "
    "ForEach-Object { $cfg[$_.SettingID] = $_ }; "
    "Get-NetAdapter | ForEach-Object { "
    "$c = $cfg[$_.InterfaceGuid]; "
    "[pscustomobject]@{ "
    "Alias = $_.Name; "
    "Index = $_.ifIndex; "
    "Up = ($_.Status -eq 'Up'); "
    "Servers = ((Get-DnsClientServerAddress -InterfaceIndex $_.ifIndex -AddressFamily IPv4)."
    "ServerAddresses -join ','); "
    "Auto = $(if ($c) { -not $c.DNSServerSearchOrder } else { $true }) } } | "
    "ConvertTo-Json -Depth 4 -Compress"
)

_VIRTUAL_HINTS = ("vmnet", "vethernet", "virtual", "loopback", "本地连接*", "蓝牙", "bluetooth",
                  "tap-", "tailscale", "zerotier", "docker", "wsl")


def _looks_virtual(name):
    lowered = (name or "").lower()
    return any(hint in lowered for hint in _VIRTUAL_HINTS)


def _windows_list():
    raw = _run_ps(_LIST_PS).strip()
    if not raw:
        return []
    data = json.loads(raw)
    if isinstance(data, dict):
        data = [data]
    items = []
    for row in data:
        servers = row.get("Servers") or ""
        if isinstance(servers, (list, tuple)):
            servers = ",".join(servers)
        servers = [s.strip() for s in str(servers).split(",") if s.strip()]
        name = row.get("Alias") or "未知网卡"
        items.append({"name": name,
                      "index": int(row.get("Index") or 0),
                      "servers": servers,
                      "auto": bool(row.get("Auto", True)),
                      "up": bool(row.get("Up", True))})
    # 连着的真实网卡排前面，虚拟网卡和断开的靠后
    items.sort(key=lambda it: (not it["up"], _looks_virtual(it["name"]),
                               not it["servers"], it["name"]))
    return items


def _run_elevated_ps(body, timeout=120):
    """把一段 PowerShell 写进临时脚本执行；没管理员权限就弹 UAC 提权跑完。"""
    handle, path = tempfile.mkstemp(suffix=".ps1", prefix="toolbox-dns-")
    with os.fdopen(handle, "w", encoding="utf-8-sig") as file:
        file.write("$ErrorActionPreference='Stop'\n" + body + "\n")
    try:
        if is_admin():
            out = subprocess.run(
                ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", path],
                capture_output=True, text=True, encoding="utf-8", errors="replace",
                timeout=timeout, **_hide())
            if out.returncode != 0:
                raise RuntimeError((out.stderr or out.stdout).strip() or "设置失败")
            return
        command = ("$p = Start-Process powershell -Verb RunAs -WindowStyle Hidden -Wait -PassThru "
                   "-ArgumentList @('-NoProfile','-ExecutionPolicy','Bypass','-File',\"%s\"); "
                   "exit $p.ExitCode" % path)
        out = subprocess.run(
            ["powershell", "-NoProfile", "-Command", command],
            capture_output=True, text=True, encoding="utf-8", errors="replace",
            timeout=timeout, **_hide())
        if out.returncode != 0:
            message = (out.stderr or out.stdout or "").strip()
            if "canceled by the user" in message or "禁止" in message or "1223" in message \
                    or "已取消" in message:
                raise PermissionError("没有获得管理员授权，DNS 没有改动")
            raise RuntimeError(message or "设置失败")
    finally:
        try:
            os.remove(path)
        except OSError:
            pass


# ---------------- macOS ----------------
def _mac_services():
    out = subprocess.run(["networksetup", "-listallnetworkservices"],
                         capture_output=True, text=True, encoding="utf-8", errors="replace")
    services = []
    for line in (out.stdout or "").splitlines():
        line = line.strip()
        if not line or line.startswith("An asterisk") or line.startswith("*"):
            continue
        services.append(line)
    return services


def _mac_list():
    items = []
    for name in _mac_services():
        out = subprocess.run(["networksetup", "-getdnsservers", name],
                             capture_output=True, text=True, encoding="utf-8", errors="replace")
        text = (out.stdout or "").strip()
        servers = [line.strip() for line in text.splitlines() if valid_ipv4(line.strip())]
        items.append({"name": name, "index": name, "servers": servers})
    return items


def _mac_run(script, timeout=120):
    out = subprocess.run(["osascript", "-e", script], capture_output=True, text=True,
                         encoding="utf-8", errors="replace", timeout=timeout)
    if out.returncode != 0:
        message = (out.stderr or "").strip()
        if "User canceled" in message or "-128" in message:
            raise PermissionError("没有获得管理员授权，DNS 没有改动")
        raise RuntimeError(message or "设置失败")


# ---------------- 对外接口 ----------------
def list_dns():
    """返回 [{"name": 网卡名, "index": 网卡号/服务名, "servers": [DNS...]}]。"""
    if os.name == "nt":
        return _windows_list()
    return _mac_list()


def apply_dns(target, servers):
    """给某块网卡设静态 DNS；servers 是 IPv4 字符串列表。"""
    servers = [s.strip() for s in servers if s and s.strip()]
    if not servers:
        raise ValueError("至少要填一个 DNS 地址")
    for server in servers:
        if not valid_ipv4(server):
            raise ValueError("不是合法的 IPv4 地址: %s" % server)
    if os.name == "nt":
        body = "Set-DnsClientServerAddress -InterfaceIndex %d -ServerAddresses @(%s)" % (
            int(target), ",".join("'%s'" % s for s in servers))
        _run_elevated_ps(body)
        return
    _mac_run('do shell script "networksetup -setdnsservers \\"%s\\" %s" '
             'with administrator privileges' % (target, " ".join(servers)))


def reset_dns(target):
    """恢复成自动获取（DHCP 下发的 DNS）。"""
    if os.name == "nt":
        _run_elevated_ps("Set-DnsClientServerAddress -InterfaceIndex %d -ResetServerAddresses"
                         % int(target))
        return
    _mac_run('do shell script "networksetup -setdnsservers \\"%s\\" Empty" '
             'with administrator privileges' % target)


def flush_dns_cache():
    """刷掉系统 DNS 缓存，让新设置立刻被用上（不需要管理员）。"""
    if os.name == "nt":
        out = subprocess.run(["ipconfig", "/flushdns"], capture_output=True, text=True,
                             encoding="utf-8", errors="replace", timeout=20, **_hide())
        return out.returncode == 0
    ok = True
    for command in (["dscacheutil", "-flushcache"], ["killall", "-HUP", "mDNSResponder"]):
        try:
            out = subprocess.run(command, capture_output=True, text=True,
                                 encoding="utf-8", errors="replace", timeout=20)
            ok = ok and out.returncode == 0
        except Exception:
            ok = False
    return ok
