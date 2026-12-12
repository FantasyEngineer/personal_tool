# 系统工具箱 · Rust 版

原 PyQt5 版（`../system_tool`）的 Rust 重写，界面用 `eframe`/`egui`，纯本地运行、不联网。

## 为什么重写

| | Python 版 | Rust 版 |
| --- | --- | --- |
| 运行时 | 需要 PyInstaller 打包的 Python 环境 | 单个 exe，无运行时依赖 |
| 体积 | 约 88 MB（mac）/ 40+ MB（Win） | **5.7 MB 单文件** |
| 启动 | 冷启动 1~2 秒 | 秒开（已实测） |
| HTTPS | 依赖系统证书链，打包后常报 `unable to get local issuer certificate` | rustls 静态根证书，不依赖系统 |
| OCR 运行库 | onnxruntime 与 Python 版本 ABI 绑定，要按 3.11/3.12 各发一份 | 后续接系统 OCR 或 `ort`，一份即可 |

## 已迁移（v0.1）

- **JSON 格式化**：格式化 / 压缩 / 校验 / 转义 / 可折叠树
- **哈希计算**：MD5 / SHA1 / SHA256 / SHA512，文本即时算、文件分块读
- **编解码**：Base64（含 URL-safe）/ URL 百分号 / Unicode 转义
- **正则测试**：实时匹配、常用预设、分组捕获
- **加解密**：JWT 解析与 HS256 校验、AES-256-GCM、HMAC-SHA256、PBKDF2 口令派生
- **生成器**：UUID v4、随机串、二维码（纯本地绘制）
- **文本工具**：排序 / 去重 / uniq -c / 去空行 / SQL IN / 命名风格转换 / 统计
- **日期时间**：时间戳按位数自动识别单位、9 个时区对照、日期反解时间戳
- **Cron 表达式**：解析 + 未来 8 次执行时间（本地时间）
- **颜色转换**：HEX / RGB / RGBA / HSL / HSV / CMYK 互转、色板取色
- **进程与端口**：进程列表、端口占用、过滤、结束进程（带二次确认）
- **网络诊断**：Ping / 路由追踪 / DNS 查询，GBK 输出自动转 UTF-8
- **chmod 权限**：权限位勾选 ↔ 八进制 ↔ 符号
- **数字转换**：2/8/10/16 进制互转、罗马数字、人民币金额大写
- **单位转换**：长度 / 重量 / 面积 / 体积 / 速度 / 数据 / 时间 / 温度
- **房贷计算器**：等额本息、等额本金、前 6 期明细
- **商余计算**：商、余数、向上取整
- **截图贴图**：全屏 / 延时 3 秒抓屏、预览上拖拽框选、保存 PNG、一键复制成图片到剪贴板、滚动长截图（自动滚轮 + 逐帧按重叠行拼接）
- **文字识别（OCR）**：悬停识别（鼠标停在哪个窗口就截哪个窗口去识别）、整屏识别、选图片识别；中英日多语言，识别结果带来源窗口与耗时

## OCR「悬停识别」怎么用

1. 打开「文字识别」，点 **悬停识别**（程序会自己最小化）
2. 把鼠标移到目标窗口上，停住约 1 秒就自动截图识别；想立刻抓就单击一下
3. 想取消按 `Esc`；识别完自动把窗口叫回来，中间会显示抓到的是哪个窗口的原图

实现上走 `WindowFromPoint` + `GA_ROOT` 找鼠标底下的顶层窗口，再用 DWM 扩展边框取区域、GDI `BitBlt` 抓像素，
透明覆盖层（NVIDIA 覆盖、输入法候选、影子窗口）会被过滤掉，不会误抓。

## 还没迁移（下一批）

- 截图贴图里的「贴图置顶」浮窗（现在只能复制或存文件，不能钉在屏幕上）
- 对象存储 / MinIO（`aws-sigv4` + `reqwest`，比 Python 那版手写签名省事）
- 数据格式（XML / YAML）、文本对比（`similar`）、开发速查命令库
- 托盘常驻、全局热键（`tray-icon` / `global-hotkey`）
- 应用内更新（`reqwest` + `zip` + `sha2`，配 `version.json`）
- ADB 调试、提醒事项、模拟锁屏、文字雨

## 运行

```powershell
.\build.ps1              # release 构建（推荐）
.\build.ps1 -Debug       # 调试构建
cargo run                # 开发模式直接跑
```

产物：`target\release\toolbox-rs.exe`，实测 **5.7 MB 单文件**，复制出去双击即可，无需任何运行时。

### 本机构建环境（重要）

本机没装 MSVC，走的是 **x86_64-pc-windows-gnu** 工具链，编译器之外还需要 `as.exe` / `dlltool.exe`，
已从 msys2 镜像解出放在 `C:\Users\hou\qoder\.mingw-bin\mingw64\bin`。直接 `cargo build` 会报
`error calling dlltool: program not found`，必须先把这个目录加进 PATH——`build.ps1` 已经代劳。

```powershell
# 手动构建时的完整前置
$env:Path = "$env:USERPROFILE\.cargo\bin;C:\Users\hou\qoder\.mingw-bin\mingw64\bin;$env:Path"
cargo build --release
```

依赖走 rsproxy 镜像，配置在 `C:\Users\hou\.cargo\config.toml`；因 Windows schannel 报
`CRYPT_E_REVOCATION_OFFLINE`，额外加了 `[http] check-revoke = false`。

## 结构

```
src/
├── main.rs        入口：窗口参数
├── app.rs         外壳：首页 / 搜索 / 最近使用 / 工具页
├── catalog.rs     工具注册表（加工具只改这里 + tools::Hub）
├── config.rs      最近使用与主题，写到 %APPDATA%\ToolboxRS
├── fonts.rs       中文字体加载（系统字体，不带打包字体）
├── ui/widgets.rs  通用零件：标题、结果块、复制按钮
└── tools/         每个工具一个文件
```

## 已知问题

- egui 的中文输入法（IME）在部分 Windows 环境下有候选框定位问题，JSON 编辑区这类长中文输入建议先小范围验证
- 中文字体走系统字体，Windows 已实测（微软雅黑 TTC）渲染正常；macOS 待验证