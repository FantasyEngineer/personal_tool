//! 工具注册表：名称、分类、说明与搜索关键词。
//!
//! 分类与顺序严格照原版（系统与桌面 / 编码与安全 / 文本与数据 / 时间与日程 / 数值计算 / 开发辅助），
//! 每个分类里按钮的先后也跟原版首页逐一对齐。

#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub enum Cat {
    Desktop,
    Security,
    TextData,
    Time,
    Calc,
    Dev,
}

impl Cat {
    pub const ALL: [Cat; 6] = [
        Cat::Desktop,
        Cat::Security,
        Cat::TextData,
        Cat::Time,
        Cat::Calc,
        Cat::Dev,
    ];

    pub fn name(self) -> &'static str {
        match self {
            Cat::Desktop => "系统与桌面",
            Cat::Security => "编码与安全",
            Cat::TextData => "文本与数据",
            Cat::Time => "时间与日程",
            Cat::Calc => "数值计算",
            Cat::Dev => "开发辅助",
        }
    }
}

pub struct Meta {
    pub id: &'static str,
    pub name: &'static str,
    pub cat: Cat,
    pub tip: &'static str,
    /// 搜索别名：拼音、英文、常见叫法
    pub keys: &'static [&'static str],
    /// 只在底部栏 / 菜单里出现，不上首页网格
    pub hidden: bool,
}

pub const TOOLS: &[Meta] = &[
    // ---------------- 系统与桌面 ----------------
    Meta {
        id: "net",
        name: "网络诊断",
        cat: Cat::Desktop,
        tip: "Ping · 路由追踪 · DNS 查询 · 端口扫描 · 测速",
        keys: &["ping", "dns", "tracert", "wangluo", "网络", "诊断"],
        hidden: false,
    },
    Meta {
        id: "process",
        name: "进程管理",
        cat: Cat::Desktop,
        tip: "进程列表 · 端口占用 · 搜索 · 结束进程",
        keys: &["process", "ps", "jincheng", "进程", "端口", "duankou"],
        hidden: false,
    },
    Meta {
        id: "config",
        name: "配置",
        cat: Cat::Desktop,
        tip: "环境变量 · Git 配置 · 镜像源 · SSH 密钥与主机 · 显示开关",
        keys: &[
            "config",
            "peizhi",
            "配置",
            "环境变量",
            "huanjing",
            "git",
            "镜像",
            "ssh",
        ],
        hidden: false,
    },
    Meta {
        id: "screenshot",
        name: "截图贴图",
        cat: Cat::Desktop,
        tip: "点一下立刻截屏 · 框选 · 标注 · 识别文字 · 复制 / 贴到桌面",
        keys: &["screenshot", "jietu", "截图", "截屏", "贴图", "tietu"],
        hidden: false,
    },
    Meta {
        id: "colorpick",
        name: "取色器",
        cat: Cat::Desktop,
        tip: "屏幕取色 · 全屏放大镜 · C 复制 · X 切换 HEX/RGB",
        keys: &[
            "pick",
            "quse",
            "quseqi",
            "取色",
            "取色器",
            "吸管",
            "fangdajing",
            "放大镜",
        ],
        hidden: false,
    },
    Meta {
        id: "image",
        name: "图片处理",
        cat: Cat::Desktop,
        tip: "Base64 互转 · 格式转换 · 缩放压缩 · 贴到最上层",
        keys: &["image", "tupian", "图片", "压缩", "转换", "水印", "base64"],
        hidden: false,
    },
    Meta {
        id: "matrix",
        name: "文字雨",
        cat: Cat::Desktop,
        tip: "绿色字符雨屏保 · 字号与速度可调",
        keys: &["matrix", "wenzhiyu", "文字雨", "屏保", "字符雨"],
        hidden: false,
    },
    Meta {
        id: "lockscreen",
        name: "防黑屏",
        cat: Cat::Desktop,
        tip: "全屏黑幕 + 时间 · 挂机防休眠 · 定时自动恢复",
        keys: &["lock", "fangheiping", "防黑屏", "防休眠", "挂机"],
        hidden: false,
    },
    Meta {
        id: "fakelock",
        name: "模拟锁屏",
        cat: Cat::Desktop,
        tip: "模仿系统锁屏界面 · 时间日期 · 点击解锁 · 保持唤醒",
        keys: &[
            "fakelock",
            "monisuoping",
            "模拟锁屏",
            "锁屏",
            "suoping",
            "lock",
        ],
        hidden: false,
    },
    Meta {
        id: "longshot",
        name: "长截图",
        cat: Cat::Desktop,
        tip: "框选区域后自动滚动逐帧抓拍，拼成一张长图",
        keys: &[
            "longshot",
            "changjietu",
            "长截图",
            "滚动截图",
            "gundongjietu",
            "scrollshot",
        ],
        hidden: false,
    },
    Meta {
        id: "s3",
        name: "对象存储",
        cat: Cat::Desktop,
        tip: "MinIO / S3 · 列桶与目录 · 上传下载 · 直链 · 删除",
        keys: &["s3", "minio", "duixiang", "对象存储", "oss", "bucket"],
        hidden: false,
    },
    // ---------------- 编码与安全 ----------------
    Meta {
        id: "crypto",
        name: "加解密",
        cat: Cat::Security,
        tip: "JWT 解析 · AES-256-GCM · RSA · HMAC-SHA256 · 口令派生 · 随机密钥",
        keys: &["jwt", "aes", "hmac", "rsa", "jiami", "加解密", "加密", "解密"],
        hidden: false,
    },
    Meta {
        id: "codec",
        name: "编解码",
        cat: Cat::Security,
        tip: "Base64 · URL 编码 · Unicode 转义",
        keys: &["base64", "url", "unicode", "bianma", "编码", "解码"],
        hidden: false,
    },
    Meta {
        id: "hash",
        name: "哈希计算",
        cat: Cat::Security,
        tip: "MD5 / SHA1 / SHA256 / SHA512 · 文本与文件",
        keys: &["hash", "md5", "sha", "哈希", "jiami"],
        hidden: false,
    },
    // ---------------- 文本与数据 ----------------
    Meta {
        id: "dataformat",
        name: "数据格式",
        cat: Cat::TextData,
        tip: "XML 格式化 · JSON / YAML ↔ 互转",
        keys: &["yaml", "xml", "json", "geshi", "格式", "转换"],
        hidden: false,
    },
    Meta {
        id: "regex",
        name: "正则测试",
        cat: Cat::TextData,
        tip: "实时匹配 · 高亮 · 分组捕获 · 常用预设",
        keys: &["regex", "zhengze", "正则", "匹配"],
        hidden: false,
    },
    Meta {
        id: "text",
        name: "文本工具",
        cat: Cat::TextData,
        tip: "处理与统计 · 文本对比",
        keys: &["text", "wenben", "排序", "去重", "驼峰", "下划线", "对比"],
        hidden: false,
    },
    Meta {
        id: "json",
        name: "JSON 格式化",
        cat: Cat::TextData,
        tip: "格式化 · 校验 · 压缩 · 转义 · 可折叠树",
        keys: &["json", "geshi", "格式化", "校验"],
        hidden: false,
    },
    // ---------------- 时间与日程 ----------------
    Meta {
        id: "datetime",
        name: "日期时间",
        cat: Cat::Time,
        tip: "时间戳互转 · 多时区对照 · 时间加减",
        keys: &["time", "timestamp", "shijian", "时间戳", "时区", "日期"],
        hidden: false,
    },
    Meta {
        id: "reminder",
        name: "提醒事项",
        cat: Cat::Time,
        tip: "每天 / 工作日 / 每周 / 每月 / 仅一次 · 提示音 · 稍后再说",
        keys: &["reminder", "tixing", "shixiang", "提醒", "打卡", "定时"],
        hidden: false,
    },
    Meta {
        id: "cron",
        name: "Cron 表达式",
        cat: Cat::Time,
        tip: "解析 · 下次执行时间 · 中文说明",
        keys: &["cron", "定时", "dingshi"],
        hidden: false,
    },
    // ---------------- 数值计算 ----------------
    Meta {
        id: "number",
        name: "数字转换",
        cat: Cat::Calc,
        tip: "进制转换 · 罗马数字 · 金额大写",
        keys: &["base", "hex", "jinzhi", "进制", "罗马", "金额", "大写"],
        hidden: false,
    },
    Meta {
        id: "divmod",
        name: "商余计算",
        cat: Cat::Calc,
        tip: "整除的商与余数",
        keys: &["divmod", "shangyu", "商", "余数"],
        hidden: false,
    },
    Meta {
        id: "unit",
        name: "单位转换",
        cat: Cat::Calc,
        tip: "字节 · 长度 · 重量 · 面积 · 体积 · 速度 · 温度 · 时间",
        keys: &["unit", "danwei", "单位", "换算"],
        hidden: false,
    },
    Meta {
        id: "loan",
        name: "房贷计算器",
        cat: Cat::Calc,
        tip: "等额本息 · 等额本金 · 逐月明细",
        keys: &["loan", "fangdai", "房贷", "贷款", "月供"],
        hidden: false,
    },
    // ---------------- 开发辅助 ----------------
    Meta {
        id: "cheatsheet",
        name: "开发速查",
        cat: Cat::Dev,
        tip: "Git · Docker · K8s · Nginx · MySQL · Java 常用命令，点一行就复制",
        keys: &["cheat", "sucha", "速查", "命令", "备忘", "nginx", "docker"],
        hidden: false,
    },
    Meta {
        id: "chmod",
        name: "chmod 权限",
        cat: Cat::Dev,
        tip: "八进制 ↔ 符号互转 · 权限位可视化",
        keys: &["chmod", "quanxian", "权限", "755"],
        hidden: false,
    },
    Meta {
        id: "color",
        name: "颜色转换",
        cat: Cat::Dev,
        tip: "HEX / RGB / HSL / HSV / CMYK 互转 · 取色",
        keys: &["color", "hex", "rgb", "yanse", "颜色"],
        hidden: false,
    },
    Meta {
        id: "generator",
        name: "生成器",
        cat: Cat::Dev,
        tip: "二维码 · 条形码 · UUID · 随机数",
        keys: &["uuid", "random", "qrcode", "barcode", "二维码", "条形码", "随机", "生成"],
        hidden: false,
    },
    Meta {
        id: "adb",
        name: "ADB 调试",
        cat: Cat::Dev,
        tip: "设备列表 · 应用列表 · dumpsys · 无线连接 · 自定义 shell",
        keys: &["adb", "android", "shouji", "调试", "安卓"],
        hidden: false,
    },
    // ---------------- 只在菜单里出现 ----------------
    Meta {
        id: "ocr",
        name: "文字识别",
        cat: Cat::Desktop,
        tip: "图片 / 屏幕取字 · 系统 OCR 引擎 · 中英日",
        keys: &["ocr", "shibie", "识别", "取字", "文字识别", "提取文字"],
        hidden: true,
    },
    Meta {
        id: "diff",
        name: "文本对比",
        cat: Cat::TextData,
        tip: "行级 diff · 新增删除统计 · 行号对照",
        keys: &["diff", "duibi", "对比", "比较", "差异"],
        hidden: true,
    },
    Meta {
        id: "update",
        name: "检查更新",
        cat: Cat::Desktop,
        tip: "比对 gitee 上的 version.json · 打开下载页",
        keys: &["update", "gengxin", "更新", "版本", "升级"],
        hidden: true,
    },
];

pub fn find(id: &str) -> Option<&'static Meta> {
    TOOLS.iter().find(|m| m.id == id)
}

pub fn name_of(id: &str) -> &'static str {
    find(id).map(|m| m.name).unwrap_or("未知工具")
}

/// 首页网格用的条目（跳过只藏在菜单里的）
pub fn listed() -> impl Iterator<Item = &'static Meta> {
    TOOLS.iter().filter(|m| !m.hidden)
}

/// 匹配工具：名称、说明、别名都参与，全部转小写比较。
pub fn matches(meta: &Meta, query: &str) -> bool {
    let q = query.trim().to_lowercase();
    if q.is_empty() {
        return true;
    }
    if meta.id.to_lowercase().contains(&q)
        || meta.name.to_lowercase().contains(&q)
        || meta.tip.to_lowercase().contains(&q)
    {
        return true;
    }
    meta.keys
        .iter()
        .any(|k| k.to_lowercase().contains(&q) || q.contains(&k.to_lowercase()))
}