use crate::ui::widgets;
use egui::{Color32, RichText, Ui};
use serde_json::Value;

#[derive(Default)]
pub struct JsonTool {
    input: String,
    result: String,
    error: Option<String>,
    tree: Option<Value>,
}

impl JsonTool {
    fn parse(&mut self) -> Option<Value> {
        match serde_json::from_str::<Value>(&self.input) {
            Ok(v) => {
                self.error = None;
                Some(v)
            }
            Err(e) => {
                self.error = Some(e.to_string());
                self.tree = None;
                None
            }
        }
    }

    fn format(&mut self, indent: usize) {
        if let Some(v) = self.parse() {
            let pad = " ".repeat(indent);
            self.result = serde_json::to_string_pretty(&v)
                .map(|s| {
                    if indent == 2 {
                        s
                    } else {
                        s.lines()
                            .map(|l| {
                                let spaces = l.len() - l.trim_start().len();
                                let level = spaces / 2;
                                format!("{}{}", pad.repeat(level), l.trim_start())
                            })
                            .collect::<Vec<_>>()
                            .join("\n")
                    }
                })
                .unwrap_or_default();
            self.tree = Some(v);
        }
    }

    fn compress(&mut self) {
        if let Some(v) = self.parse() {
            self.result = serde_json::to_string(&v).unwrap_or_default();
            self.tree = Some(v);
        }
    }

    fn validate(&mut self) {
        if let Some(v) = self.parse() {
            let kind = match &v {
                Value::Object(m) => format!("对象，{} 个键", m.len()),
                Value::Array(a) => format!("数组，{} 个元素", a.len()),
                Value::String(_) => "字符串".to_owned(),
                Value::Number(_) => "数字".to_owned(),
                Value::Bool(_) => "布尔值".to_owned(),
                Value::Null => "null".to_owned(),
            };
            self.result = format!("格式合法：{kind}");
            self.tree = Some(v);
        }
    }

    fn escape(&mut self) {
        let quoted = serde_json::to_string(&self.input).unwrap_or_default();
        self.result = quoted;
        self.error = None;
        self.tree = None;
    }

    fn unescape(&mut self) {
        match serde_json::from_str::<String>(&self.input) {
            Ok(s) => {
                self.result = s;
                self.error = None;
                self.tree = None;
            }
            Err(e) => self.error = Some(e.to_string()),
        }
    }

    pub fn ui(&mut self, ui: &mut Ui) {
        widgets::hint(
            ui,
            "粘贴 JSON 后格式化；校验结果与树视图在下方，树节点可展开",
        );
        ui.add_space(6.0);

        ui.horizontal_wrapped(|ui| {
            if ui.button("格式化（2 空格）").clicked() {
                self.format(2);
            }
            if ui.button("格式化（4 空格）").clicked() {
                self.format(4);
            }
            if ui.button("压缩").clicked() {
                self.compress();
            }
            if ui.button("校验").clicked() {
                self.validate();
            }
            if ui.button("转义").clicked() {
                self.escape();
            }
            if ui.button("还原转义").clicked() {
                self.unescape();
            }
            if ui.button("清空").clicked() {
                *self = Self::default();
            }
        });

        ui.add_space(6.0);
        ui.label(RichText::new("输入").size(13.0));
        widgets::mono_area(ui, "json-in", &mut self.input, 9);

        ui.add_space(4.0);
        match &self.error {
            Some(err) => widgets::status(ui, false, &format!("解析失败：{err}")),
            None if !self.result.is_empty() => widgets::status(ui, true, "解析成功"),
            None => {}
        }

        if !self.result.is_empty() {
            ui.add_space(6.0);
            ui.label(RichText::new("结果").size(13.0));
            widgets::output(ui, &self.result, 9);
        }

        if let Some(tree) = self.tree.as_ref() {
            ui.add_space(8.0);
            widgets::section(ui, "树视图");
            egui::ScrollArea::vertical()
                .id_salt("json-tree")
                .max_height(300.0)
                .show(ui, |ui| tree_ui(ui, tree, "root"));
        }
    }
}

fn summary(v: &Value) -> String {
    match v {
        Value::Object(m) => format!("{{…}} {} 个键", m.len()),
        Value::Array(a) => format!("[…] {} 项", a.len()),
        other => other.to_string(),
    }
}

fn value_text(v: &Value) -> RichText {
    match v {
        Value::String(s) => RichText::new(format!("\"{s}\"")).color(Color32::from_rgb(0x0b, 0x64, 0x2d)),
        Value::Number(n) => RichText::new(n.to_string()).color(Color32::from_rgb(0x1a, 0x5c, 0xc8)),
        Value::Bool(b) => RichText::new(b.to_string()).color(Color32::from_rgb(0xb0, 0x5a, 0x00)),
        Value::Null => RichText::new("null").color(Color32::from_gray(140)),
        other => RichText::new(other.to_string()),
    }
}

fn tree_ui(ui: &mut Ui, value: &Value, path: &str) {
    match value {
        Value::Object(map) => {
            for (key, child) in map {
                entry(ui, key, child, &format!("{path}/{key}"));
            }
        }
        Value::Array(items) => {
            for (index, child) in items.iter().enumerate() {
                entry(ui, &format!("[{index}]"), child, &format!("{path}/{index}"));
            }
        }
        other => {
            ui.label(value_text(other).monospace().size(13.0));
        }
    }
}

fn entry(ui: &mut Ui, key: &str, child: &Value, path: &str) {
    match child {
        Value::Object(_) | Value::Array(_) => {
            egui::CollapsingHeader::new(
                RichText::new(format!("{key}  {}", summary(child)))
                    .monospace()
                    .size(13.0),
            )
            .id_salt(path)
            .default_open(false)
            .show(ui, |ui| tree_ui(ui, child, path));
        }
        other => {
            ui.horizontal(|ui| {
                ui.label(
                    RichText::new(format!("{key}: "))
                        .monospace()
                        .size(13.0)
                        .color(Color32::from_gray(150)),
                );
                ui.label(value_text(other).monospace().size(13.0));
                if widgets_copy_button(ui) {
                    ui.ctx().copy_text(match other {
                        Value::String(s) => s.clone(),
                        v => v.to_string(),
                    });
                }
            });
        }
    }
}

fn widgets_copy_button(ui: &mut Ui) -> bool {
    ui.small_button("复制").clicked()
}