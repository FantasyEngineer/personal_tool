# 系统工具箱 · Rust 版

原 PyQt5 版（`../system_tool`）的 Rust 重写，界面用 `eframe`/`egui`，纯本地运行。

## 为什么重写

| | Python 版 | Rust 版 |
| --- | --- | --- |
| 运行时 | 需要 PyInstaller 打包的 Python 环境 | 单个 exe，无运行时依赖 |
| 体积 | 约 40+ MB（Win）/ 88 MB（mac） | **6.7 MB 单文件** |
| 启动 | 冷启动 1~2 秒 | 秒开 |
| OCR 运行库 | onnxruntime 与 Python ABI 绑定，要按版本各发一份 | 直接用系统 `Windows.Media.Ocr`，零模型文件 |
| 截图 / 剪贴板 | Pillow + win32 扩展 | GDI `BitBlt` + `CF_DIB`，全部走系统 API |

## 功能（原版功能已全部迁移）

**开发与数据**

- **JSON 格式化**：格式化 / 压缩 / 校验 / 转义 / 可折叠树
- **数据格式**：JSON / YAML / XML 互转，属性用 `@name`、文本节点用 `#text`
- **哈希计算**：MD5 / SHA1 / SHA256 / SHA512，文本即时算、文件分块读
- **编解码**：Base64（含 URL-safe）/ URL 百分号 / Unicode 转义
- **正则测试**：实时匹配、常用预设、分组捕获
- **加解密**：JWT 解析与 HS256 校验、AES-256-GCM、HMAC-SHA256、PBKDF2 口令派生
- **生成器**：UUID v4、随机串、二维码（纯本地绘制）
- **开发速查**：Git / Docker / K8s / Nginx / Linux / MySQL / Redis / Java / 网络 / ADB 常用命令，点一行复制
- **图片处理**：Base64 互转、PNG/JPG/BMP 转换、按宽/按高/最长边/百分比缩放压缩、一键贴到最上层

**文本与时间**

- **文本工具**：排序 / 去重 / uniq -c / 去空行 / SQL IN / 命名风格转换 / 统计
- **文本对比**：行级 LCS diff，带行号与新增删除统计
- **日期时间**：时间戳按位数自动识别单位、9 个时区对照、日期反解时间戳
- **Cron 表达式**：解析 + 未来 8 次执行时间
- **颜色转换**：HEX / RGB / RGBA / HSL / HSV / CMYK 互转、色板取色
- **提醒事项**：每天 / 工作日 / 每周 / 每月 / 每 N 天 / 仅一次，到点弹窗 + 提示音，可 5/10/30 分钟后再提醒

**系统与网络**

- **进程与端口**：进程列表、端口占用、过滤、结束进程（带二次确认）
- **网络诊断**：Ping / 路由追踪 / DNS 查询，GBK 输出自动转 UTF-8
- **chmod 权限**：权限位勾选 ↔ 八进制 ↔ 符号
- **截图贴图**：点一下整屏变暗，直接在桌面上拖框选区；选区下方出工具条（复制 / 保存 / 贴图 / 识别文字 / 矩形 / 箭头 / 画笔 / 撤销 / 取消），鼠标旁常驻像素放大镜和 HEX·RGB 取色；`Enter` 复制、`Esc` 取消、`C` 复制鼠标处颜色；截图贴图支持滚轮缩放、隐藏/显示全部、贴剪贴板图片
- **长截图**：框好区域后自动滚轮 + 重叠行拼接，滚动次数与每次格数可调
- **文字识别（OCR）**：悬停识别（鼠标停哪个窗口就截哪个）、整屏识别、选图识别；中英日多语言
- **贴图浮窗**：把图钉成无边框置顶小窗，双击关闭，右键可关闭或复制
- **对象存储**：MinIO / S3，列桶与目录、上传、下载、复制直链、删除；SigV4 自实现，HTTP 走系统 `curl.exe`
- **ADB 调试**：设备列表、应用列表、dumpsys、无线连接、自定义 shell
- **锁屏 / 防黑屏**：全屏黑幕 + 时钟，按住系统不休眠，可定时 30 分/1 小时
- **文字雨**：绿色字符雨屏保，字号速度可调，可全屏
- **检查更新**：比对 gitee 上的 `version.json`，给发布页入口，不自动替换 exe
- **托盘常驻 + 全局热键**：托盘菜单（打开 / 截图 / 退出），`Ctrl+Alt+A` 随时叫出截图

**计算与转换**

- **数字转换**：2/8/10/16 进制互转、罗马数字、人民币金额大写
- **单位转换**：长度 / 重量 / 面积 / 体积 / 速度 / 数据 / 时间 / 温度
- **房贷计算器**：等额本息、等额本金、前 6 期明细
- **商余计算**：商、余数、向上取整

## 截图「区域框选」怎么用

1. 打开「截图贴图」，点 **开始截图**，主窗口自己最小化并抓下整屏
2. 窗口随即铺满全屏（无边框置顶）并整体压暗，按住左键拖出选区，松手后选区下方出现工具条
3. 工具条：复制 / 保存 / 贴图 / 识别文字 / 矩形 / 箭头 / 画笔 / 颜色 / 撤销 / 取消
4. 鼠标旁边一直是像素放大镜，下面一行显示 HEX 与 RGB；按 `C` 直接复制这个颜色
5. `Enter` = 复制并关掉遮罩，`Esc` = 取消；复制成功后主窗口按原尺寸恢复，并把结果放在「上次结果」里

长截图：先在遮罩里框出区域并复制/取消回主界面，再在「滚动长截图」里设好次数和格数点开始，
3 秒内把鼠标移到目标窗口内容上，程序会自己滚轮并拼接。

## OCR「悬停识别」怎么用

1. 打开「文字识别」，点 **悬停识别**（程序会自己最小化）
2. 把鼠标移到目标窗口上，停住约 1 秒就自动截图识别；想立刻抓就单击一下
3. 想取消按 `Esc`；识别完自动把窗口叫回来，中间会显示抓到的是哪个窗口的原图

实现上走 `WindowFromPoint` + `GA_ROOT` 找鼠标底下的顶层窗口，再用 DWM 扩展边框取区域、GDI `BitBlt` 抓像素，
透明覆盖层（NVIDIA 覆盖、输入法候选、影子窗口）会被过滤掉，不会误抓。

## 对象存储说明

- 签名按 AWS SigV4 自己算（`hmac` + `sha2`），上传用 `UNSIGNED-PAYLOAD`，不额外引 HTTP 栈
- HTTP 走系统自带 `curl.exe`，请求体写临时文件，大文件不占内存
- 配置存 `%APPDATA%\ToolboxRS\s3.json`，界面上密钥默认打码
- 单元测试里有一条对照 AWS 官方 `aws-sig-v4-test-suite / get-vanilla` 的签名用例

## 运行

```powershell
.\build.ps1              # release 构建（推荐）
.\build.ps1 -Debug       # 调试构建
cargo run                # 开发模式直接跑
```

产物：`target\release\toolbox-rs.exe`，**6.7 MB 单文件**，复制出去双击即可，无需任何运行时。

调试用环境变量：

- `TOOLBOX_OPEN=screenshot` 直接开某个工具页
- `TOOLBOX_PIN=1` 启动时贴一张渐变测试图，验证置顶浮窗
- `toolbox-rs.exe --selftest` 抓屏 + 剪贴板 + OCR 自检，报告写 `%TEMP%\tb-selftest.txt`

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
├── main.rs        入口：窗口参数、--selftest
├── app.rs         外壳：首页 / 搜索 / 最近使用 / 工具页 / 托盘 / 提醒弹窗
├── catalog.rs     工具注册表（加工具只改这里 + tools::Hub）
├── config.rs      最近使用与主题，写到 %APPDATA%\ToolboxRS
├── fonts.rs       中文字体加载（系统字体，不带打包字体）
├── platform.rs    平台能力：抓屏、剪贴板、滚动拼接、OCR、防休眠、提示音
├── tray.rs        托盘图标 + Ctrl+Alt+A 轮询
├── ui/widgets.rs  通用零件：标题、结果块、复制按钮
└── tools/         每个工具一个文件（含 pin.rs 贴图浮窗、s3.rs 签名）
```

## 已知问题

- egui 的中文输入法（IME）在部分 Windows 环境下有候选框定位问题，JSON 编辑区这类长中文输入建议先小范围验证
- 中文字体走系统字体，Windows 已实测（微软雅黑 TTC）渲染正常；macOS 待验证
- 全局热键是轮询 `GetAsyncKeyState`（未注册系统热键），和别的程序同组合键不冲突，但按住时会持续触发（已做按键沿去重）
- 关闭窗口会收进托盘而不是退出；要真退出走托盘菜单「退出」