use crate::ui::widgets;
use egui::{RichText, Ui};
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
    tab: usize,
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
            tab: 0,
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
        let pal = crate::ui::theme::Pal::of(ui.visuals().dark_mode);
        let mut idx = self.tab;
        let body_h = (crate::ui::theme::body_height() - 52.0).max(180.0);
        let col_w = ((ui.available_width() - 14.0) / 2.0).max(200.0);
        let box_h = (body_h - 56.0).max(120.0);

        ui.horizontal_top(|ui| {
            ui.spacing_mut().item_spacing.x = 14.0;

            // 左：输入
            ui.allocate_ui_with_layout(
                egui::vec2(col_w, body_h),
                egui::Layout::top_down(egui::Align::Min),
                |ui| {
                    ui.set_width(col_w);
                    ui.horizontal(|ui| {
                        let title = if idx == 0 { "输入 XML" } else { "输入内容" };
                        ui.label(RichText::new(title).size(12.0).strong().color(pal.ink));
                        ui.with_layout(egui::Layout::right_to_left(egui::Align::Center), |ui| {
                            ui.spacing_mut().item_spacing.x = 8.0;
                            let label = if idx == 0 { "格式化" } else { "转换" };
                            if crate::ui::theme::primary_button(ui, &pal, label, 70.0).clicked() {
                                if idx == 0 {
                                    self.from = Some(Fmt::Xml);
                                    self.to = Fmt::Xml;
                                }
                                self.convert();
                            }
                        });
                    });
                    if idx == 1 {
                        ui.add_space(4.0);
                        ui.horizontal(|ui| {
                            ui.label(RichText::new("来源").size(12.0).color(pal.ink));
                            egui::ComboBox::from_id_salt("df-from")
                                .selected_text(match self.from {
                                    None => "自动识别",
                                    Some(f) => f.name(),
                                })
                                .width(96.0)
                                .show_ui(ui, |ui| {
                                    ui.selectable_value(&mut self.from, None, "自动识别");
                                    for f in [Fmt::Json, Fmt::Yaml] {
                                        ui.selectable_value(&mut self.from, Some(f), f.name());
                                    }
                                });
                            ui.label("→");
                            for f in [Fmt::Json, Fmt::Yaml] {
                                ui.selectable_value(&mut self.to, f, f.name());
                            }
                        });
                    }
                    ui.add_space(6.0);
                    let mut input = std::mem::take(&mut self.input);
                    egui::Frame::none()
                        .stroke(egui::Stroke::new(1.0, pal.flat_border))
                        .rounding(egui::Rounding::same(4.0))
                        .inner_margin(egui::Margin::same(6.0))
                        .show(ui, |ui| {
                            ui.set_width(col_w - 14.0);
                            ui.add_sized(
                                egui::vec2(col_w - 16.0, box_h),
                                egui::TextEdit::multiline(&mut input)
                                    .font(egui::TextStyle::Monospace)
                                    .desired_width(f32::INFINITY),
                            );
                        });
                    self.input = input;
                    ui.add_space(4.0);
                    ui.label(
                        RichText::new(&self.msg)
                            .size(12.0)
                            .color(if self.ok {
                                pal.muted
                            } else {
                                egui::Color32::from_rgb(0xC5, 0x22, 0x1F)
                            }),
                    );
                },
            );

            // 右：结果
            ui.allocate_ui_with_layout(
                egui::vec2(col_w, body_h),
                egui::Layout::top_down(egui::Align::Min),
                |ui| {
                    ui.set_width(col_w);
                    ui.horizontal(|ui| {
                        let title = if idx == 0 { "格式化结果" } else { "转换结果" };
                        ui.label(RichText::new(title).size(12.0).strong().color(pal.ink));
                        ui.with_layout(egui::Layout::right_to_left(egui::Align::Center), |ui| {
                            ui.spacing_mut().item_spacing.x = 8.0;
                            if crate::ui::theme::flat_button(ui, &pal, "复制").clicked() {
                                ui.ctx().copy_text(self.output.clone());
                            }
                        });
                    });
                    ui.add_space(6.0);
                    let mut view = self.output.clone();
                    egui::Frame::none()
                        .fill(if ui.visuals().dark_mode {
                            egui::Color32::from_rgb(0x1A, 0x1E, 0x25)
                        } else {
                            egui::Color32::WHITE
                        })
                        .stroke(egui::Stroke::new(1.0, pal.flat_border))
                        .rounding(egui::Rounding::same(4.0))
                        .inner_margin(egui::Margin::same(6.0))
                        .show(ui, |ui| {
                            ui.set_width(col_w - 14.0);
                            ui.set_min_height(box_h);
                            if self.output.is_empty() {
                                ui.add_space(2.0);
                                ui.label(
                                    RichText::new("结果会显示在这里")
                                        .size(12.0)
                                        .color(pal.muted),
                                );
                            } else {
                                egui::ScrollArea::vertical()
                                    .id_salt("df-out")
                                    .auto_shrink([false, false])
                                    .max_height(box_h)
                                    .show(ui, |ui| {
                                        ui.add_sized(
                                            egui::vec2(col_w - 18.0, box_h),
                                            egui::TextEdit::multiline(&mut view)
                                                .font(egui::TextStyle::Monospace)
                                                .desired_width(f32::INFINITY)
                                                .interactive(false),
                                        );
                                    });
                            }
                        });
                },
            );
        });

        crate::ui::theme::bottom_tabs(ui, &pal, &["XML", "JSON ↔ YAML"], &mut idx);
        self.tab = idx;
    }
}
