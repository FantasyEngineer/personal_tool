use crate::ui::widgets;
use egui::Ui;
use serde_json::{Map, Value};

#[derive(Clone, Copy, PartialEq, Eq)]
enum Fmt {
    Json,
    Yaml,
    Xml,
}

impl Fmt {
    const ALL: [Fmt; 3] = [Fmt::Json, Fmt::Yaml, Fmt::Xml];
    fn name(self) -> &'static str {
        match self {
            Fmt::Json => "JSON",
            Fmt::Yaml => "YAML",
            Fmt::Xml => "XML",
        }
    }
}

pub struct DataFormatTool {
    input: String,
    output: String,
    from: Option<Fmt>,
    to: Fmt,
    msg: String,
    ok: bool,
}

impl Default for DataFormatTool {
    fn default() -> Self {
        Self {
            input: String::new(),
            output: String::new(),
            from: None,
            to: Fmt::Json,
            msg: "直接粘内容，来源格式选「自动识别」也行".to_owned(),
            ok: true,
        }
    }
}

impl DataFormatTool {
    fn detect(&self) -> Fmt {
        if let Some(f) = self.from {
            return f;
        }
        let t = self.input.trim_start();
        if t.starts_with('<') {
            Fmt::Xml
        } else if t.starts_with('{') || t.starts_with('[') {
            Fmt::Json
        } else {
            Fmt::Yaml
        }
    }

    fn parse(&self) -> Result<Value, String> {
        let src = self.detect();
        match src {
            Fmt::Json => serde_json::from_str::<Value>(&self.input)
                .map_err(|e| format!("JSON 解析失败：{e}")),
            Fmt::Yaml => serde_yaml::from_str::<Value>(&self.input)
                .map_err(|e| format!("YAML 解析失败：{e}")),
            Fmt::Xml => xml_to_value(&self.input),
        }
    }

    fn convert(&mut self) {
        match self.parse() {
            Ok(value) => match self.to {
                Fmt::Json => match serde_json::to_string_pretty(&value) {
                    Ok(s) => {
                        self.output = s;
                        self.ok = true;
                        self.msg = format!("{} → JSON", self.detect().name());
                    }
                    Err(e) => {
                        self.msg = e.to_string();
                        self.ok = false;
                    }
                },
                Fmt::Yaml => match to_yaml(&value) {
                    Ok(s) => {
                        self.output = s;
                        self.ok = true;
                        self.msg = format!("{} → YAML", self.detect().name());
                    }
                    Err(e) => {
                        self.msg = e;
                        self.ok = false;
                    }
                },
                Fmt::Xml => {
                    let mut out = String::from("<?xml version=\"1.0\" encoding=\"UTF-8\"?>\n");
                    match value {
                        Value::Object(map) if map.len() == 1 => {
                            let (k, v) = map.iter().next().unwrap();
                            write_xml(&mut out, k, v, 0);
                        }
                        other => write_xml(&mut out, "root", &other, 0),
                    }
                    self.output = out;
                    self.ok = true;
                    self.msg = format!("{} → XML", self.detect().name());
                }
            },
            Err(e) => {
                self.msg = e;
                self.ok = false;
            }
        }
    }
}

fn to_yaml(v: &Value) -> Result<String, String> {
    serde_yaml::to_string(v).map_err(|e| format!("转 YAML 失败：{e}"))
}

// ---- XML 读写 ----------------------------------------------------------------

fn xml_to_value(src: &str) -> Result<Value, String> {
    use quick_xml::events::Event;
    use quick_xml::Reader;

    let mut reader = Reader::from_str(src);
    reader.config_mut().trim_text(true);

    // 栈：每层是 (元素名, 属性/子元素/文本 累积)
    let mut stack: Vec<(String, Map<String, Value>)> = Vec::new();
    let mut root: Option<Value> = None;

    loop {
        match reader.read_event() {
            Ok(Event::Start(e)) => {
                let name = String::from_utf8_lossy(e.name().as_ref()).to_string();
                let mut map = Map::new();
                for attr in e.attributes().flatten() {
                    let k = String::from_utf8_lossy(attr.key.as_ref()).to_string();
                    let v = String::from_utf8_lossy(&attr.value).to_string();
                    map.insert(format!("@{k}"), Value::String(v));
                }
                stack.push((name, map));
            }
            Ok(Event::Empty(e)) => {
                let name = String::from_utf8_lossy(e.name().as_ref()).to_string();
                let mut map = Map::new();
                for attr in e.attributes().flatten() {
                    let k = String::from_utf8_lossy(attr.key.as_ref()).to_string();
                    let v = String::from_utf8_lossy(&attr.value).to_string();
                    map.insert(format!("@{k}"), Value::String(v));
                }
                let value = Value::Object(map);
                if let Some((_, parent)) = stack.last_mut() {
                    push_child(parent, &name, value);
                } else {
                    root = Some(Value::Object(Map::from_iter([(name, value)])));
                }
            }
            Ok(Event::Text(e)) => {
                let text = e.unescape().map_err(|e| format!("文本转义失败：{e}"))?.to_string();
                let text = text.trim();
                if !text.is_empty() {
                    if let Some((_, map)) = stack.last_mut() {
                        let key = "#text".to_string();
                        let merged = match map.get(&key) {
                            Some(Value::String(old)) => format!("{old} {text}"),
                            _ => text.to_string(),
                        };
                        map.insert(key, Value::String(merged));
                    }
                }
            }
            Ok(Event::End(_)) => {
                if let Some((name, map)) = stack.pop() {
                    let value = Value::Object(map);
                    if let Some((_, parent)) = stack.last_mut() {
                        push_child(parent, &name, value);
                    } else {
                        root = Some(Value::Object(Map::from_iter([(name, value)])));
                    }
                }
            }
            Ok(Event::Eof) => break,
            Ok(_) => {}
            Err(e) => return Err(format!("XML 解析失败：{e}")),
        }
    }

    root.ok_or_else(|| "XML 里没找到根元素".to_string())
}

fn push_child(parent: &mut Map<String, Value>, name: &str, value: Value) {
    match parent.get_mut(name) {
        Some(Value::Array(arr)) => arr.push(value),
        Some(existing) => {
            let old = existing.take();
            *existing = Value::Array(vec![old, value]);
        }
        None => {
            parent.insert(name.to_string(), value);
        }
    }
}

fn write_xml(out: &mut String, name: &str, value: &Value, depth: usize) {
    let pad = "  ".repeat(depth);
    match value {
        Value::Object(map) => {
            let attrs: Vec<String> = map
                .iter()
                .filter(|(k, _)| k.starts_with('@'))
                .map(|(k, v)| format!(" {}=\"{}\"", &k[1..], escape_xml(&scalar(v))))
                .collect();
            let children: Vec<(&String, &Value)> =
                map.iter().filter(|(k, _)| !k.starts_with('@')).collect();
            let text = map.get("#text").map(scalar).unwrap_or_default();

            if children.is_empty() && text.is_empty() {
                out.push_str(&format!("{pad}<{name}{}/>\n", attrs.join("")));
                return;
            }
            if children.is_empty() {
                out.push_str(&format!(
                    "{pad}<{name}{}>{}</{name}>\n",
                    attrs.join(""),
                    escape_xml(&text)
                ));
                return;
            }

            out.push_str(&format!("{pad}<{name}{}>\n", attrs.join("")));
            if !text.is_empty() {
                out.push_str(&format!("{pad}  {}\n", escape_xml(&text)));
            }
            for (k, v) in children {
                if k == "#text" {
                    continue;
                }
                match v {
                    Value::Array(arr) => {
                        for item in arr {
                            write_xml(out, k, item, depth + 1);
                        }
                    }
                    other => write_xml(out, k, other, depth + 1),
                }
            }
            out.push_str(&format!("{pad}</{name}>\n"));
        }
        Value::Array(arr) => {
            for item in arr {
                write_xml(out, name, item, depth);
            }
        }
        other => out.push_str(&format!(
            "{pad}<{name}>{}</{name}>\n",
            escape_xml(&scalar(other))
        )),
    }
}

fn scalar(v: &Value) -> String {
    match v {
        Value::String(s) => s.clone(),
        Value::Null => String::new(),
        other => other.to_string(),
    }
}

fn escape_xml(s: &str) -> String {
    s.replace('&', "&amp;")
        .replace('<', "&lt;")
        .replace('>', "&gt;")
        .replace('"', "&quot;")
}

impl DataFormatTool {
    pub fn ui(&mut self, ui: &mut Ui) {
        ui.add_space(6.0);

        ui.horizontal(|ui| {
            ui.label("来源");
            let from_text = match self.from {
                None => "自动识别",
                Some(f) => f.name(),
            };
            egui::ComboBox::from_id_salt("df-from")
                .selected_text(from_text)
                .width(100.0)
                .show_ui(ui, |ui| {
                    ui.selectable_value(&mut self.from, None, "自动识别");
                    for f in Fmt::ALL {
                        ui.selectable_value(&mut self.from, Some(f), f.name());
                    }
                });
            ui.label("→");
            for f in Fmt::ALL {
                ui.selectable_value(&mut self.to, f, f.name());
            }
            if ui.button("转换").clicked() {
                self.convert();
            }
            if ui.button("压缩 JSON").clicked() {
                match self.parse().and_then(|v| {
                    serde_json::to_string(&v).map_err(|e| format!("压缩失败：{e}"))
                }) {
                    Ok(s) => {
                        self.output = s;
                        self.ok = true;
                        self.msg = "已压缩成一行".to_owned();
                    }
                    Err(e) => {
                        self.msg = e;
                        self.ok = false;
                    }
                }
            }
            if ui.button("清空").clicked() {
                self.input.clear();
                self.output.clear();
            }
        });

        ui.add_space(4.0);
        widgets::status(ui, self.ok, &self.msg);
        ui.add_space(4.0);

        ui.horizontal(|ui| {
            ui.label("输入");
            widgets::hint(ui, "粘 JSON / YAML / XML，来源选自动识别也能判断");
        });
        egui::ScrollArea::vertical()
            .id_salt("df-in")
            .max_height(240.0)
            .show(ui, |ui| {
                ui.add(
                    egui::TextEdit::multiline(&mut self.input)
                        .font(egui::TextStyle::Monospace)
                        .desired_rows(10)
                        .desired_width(f32::INFINITY)
                        .code_editor(),
                );
            });

        ui.add_space(6.0);
        ui.horizontal(|ui| {
            ui.label("输出");
            widgets::copy(ui, &self.output);
            if !self.output.is_empty() {
                widgets::hint(ui, &format!("{} 行", self.output.lines().count()));
            }
        });
        let mut view = self.output.clone();
        egui::ScrollArea::vertical()
            .id_salt("df-out")
            .max_height(300.0)
            .show(ui, |ui| {
                ui.add(
                    egui::TextEdit::multiline(&mut view)
                        .font(egui::TextStyle::Monospace)
                        .desired_rows(12)
                        .desired_width(f32::INFINITY)
                        .interactive(false),
                );
            });
    }
}
