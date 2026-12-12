//! JSON 格式化：左边输入、右边按字段看结果，和原版 JsonFormatterWindow 一个布局。
//! 顶部一排工具按钮、左右两栏、右侧「格式化结果」带展开/折叠/搜索/复制。

use crate::ui::theme::{self, Pal};
use egui::{Color32, RichText, Ui};
use serde_json::Value;
use std::collections::HashMap;

const SAMPLE: &str = r#"{
  "name": "系统工具箱",
  "version": "1.0.70",
  "author": { "name": "jimmy", "home": "上海" },
  "tools": ["JSON", "哈希", "加解密"],
  "enabled": true,
  "weight": 12.5
}"#;

#[derive(Default)]
pub struct JsonTool {
    input: String,
    result: String,
    error: Option<String>,
    tree: Option<Value>,
    /// 树上每个节点手动展开/收起过没有：没有记录就按"前两层展开"算
    state: HashMap<String, bool>,
    /// 右侧搜索框内容与已生效的搜索词
    q_input: String,
    q: String,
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
            self.state.clear();
            self.tree = Some(v);
        }
    }

    fn compress(&mut self) {
        if let Some(v) = self.parse() {
            self.result = serde_json::to_string(&v).unwrap_or_default();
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
                self.input = s;
                self.error = None;
            }
            Err(e) => self.error = Some(e.to_string()),
        }
    }

    /// 中文标点 / 全角符号转英文：粘进来的 JSON 常带这个毛病
    fn fix_punct(&mut self) {
        const MAP: &[(char, char)] = &[
            ('“', '"'),
            ('”', '"'),
            ('‘', '\''),
            ('’', '\''),
            ('：', ':'),
            ('，', ','),
            ('｛', '{'),
            ('｝', '}'),
            ('［', '['),
            ('］', ']'),
            ('（', '('),
            ('）', ')'),
        ];
        self.input = self
            .input
            .chars()
            .map(|c| {
                MAP.iter()
                    .find(|(a, _)| *a == c)
                    .map(|(_, b)| *b)
                    .unwrap_or(c)
            })
            .collect();
    }

    fn search(&mut self) {
        self.q = self.q_input.trim().to_owned();
    }

    pub fn ui(&mut self, ui: &mut Ui) {
        let pal = Pal::of(ui.visuals().dark_mode);

        // ---- 顶部一排（原版：生成示例 / 压缩 / 压缩并转义 / 转义 / 去除转义 / 中文符号转英文 / 清空）----
        ui.horizontal_wrapped(|ui| {
            ui.spacing_mut().item_spacing.x = 8.0;
            if theme::flat_button(ui, &pal, "生成示例").clicked() {
                self.input = SAMPLE.to_owned();
                self.format(2);
            }
            if theme::flat_button(ui, &pal, "压缩").clicked() {
                self.compress();
            }
            if theme::flat_button(ui, &pal, "压缩并转义").clicked() {
                self.compress();
                self.escape();
            }
            if theme::flat_button(ui, &pal, "转义").clicked() {
                self.escape();
            }
            if theme::flat_button(ui, &pal, "去除转义").clicked() {
                self.unescape();
            }
            if theme::flat_button(ui, &pal, "中文符号转英文").clicked() {
                self.fix_punct();
            }
            if theme::flat_button(ui, &pal, "清空").clicked() {
                *self = Self::default();
            }
        });

        ui.add_space(8.0);

        // ---- 左右两栏，各占一半（原版是 QSplitter）----
        let total_w = ui.available_width();
        let total_h = ui.available_height().max(240.0);
        let col_w = ((total_w - 14.0) / 2.0).max(180.0);
        let mut do_search = false;

        ui.horizontal_top(|ui| {
            ui.spacing_mut().item_spacing.x = 14.0;

            // ===== 左：输入 JSON =====
            ui.allocate_ui_with_layout(
                egui::vec2(col_w, total_h),
                egui::Layout::top_down(egui::Align::Min),
                |ui| {
                    ui.set_width(col_w);
                    ui.horizontal(|ui| {
                        ui.label(
                            RichText::new("输入 JSON")
                                .size(12.0)
                                .strong()
                                .color(pal.ink),
                        );
                        ui.with_layout(
                            egui::Layout::right_to_left(egui::Align::Center),
                            |ui| {
                                if theme::primary_button(ui, &pal, "格式化", 70.0).clicked() {
                                    self.format(2);
                                }
                            },
                        );
                    });
                    ui.add_space(6.0);
                    let edit_h = (total_h - 32.0).max(150.0);
                    egui::Frame::none()
                        .stroke(egui::Stroke::new(1.0, pal.flat_border))
                        .rounding(egui::Rounding::same(4.0))
                        .inner_margin(egui::Margin::same(6.0))
                        .show(ui, |ui| {
                            ui.set_width(col_w - 14.0);
                            ui.set_min_height(edit_h - 14.0);
                            egui::ScrollArea::vertical()
                                .id_salt("json-in")
                                .auto_shrink([false, false])
                                .show(ui, |ui| {
                                    ui.add(
                                        egui::TextEdit::multiline(&mut self.input)
                                            .font(egui::TextStyle::Monospace)
                                            .code_editor()
                                            .desired_width(f32::INFINITY)
                                            .desired_rows(18)
                                            .hint_text("在这里粘贴 JSON"),
                                    );
                                });
                        });
                },
            );

            // ===== 右：格式化结果 =====
            ui.allocate_ui_with_layout(
                egui::vec2(col_w, total_h),
                egui::Layout::top_down(egui::Align::Min),
                |ui| {
                    ui.set_width(col_w);
                    ui.horizontal(|ui| {
                        ui.label(
                            RichText::new("格式化结果")
                                .size(12.0)
                                .strong()
                                .color(pal.ink),
                        );
                        ui.with_layout(
                            egui::Layout::right_to_left(egui::Align::Center),
                            |ui| {
                                ui.spacing_mut().item_spacing.x = 4.0;
                                if theme::flat_button(ui, &pal, "复制").clicked() {
                                    ui.ctx().copy_text(self.result.clone());
                                }
                                if theme::flat_button(ui, &pal, "搜索").clicked() {
                                    do_search = true;
                                }
                                let resp = ui.add_sized(
                                    egui::vec2(84.0, 24.0),
                                    egui::TextEdit::singleline(&mut self.q_input)
                                        .hint_text("搜索字段或值"),
                                );
                                if resp.lost_focus()
                                    && ui.input(|k| k.key_pressed(egui::Key::Enter))
                                {
                                    do_search = true;
                                }
                                if theme::flat_button(ui, &pal, "折叠到第 2 层").clicked() {
                                    self.state.clear();
                                }
                                if theme::flat_button(ui, &pal, "全部展开").clicked() {
                                    if let Some(v) = self.tree.clone() {
                                        self.state.clear();
                                        open_all(&v, "root", &mut self.state);
                                    }
                                }
                            },
                        );
                    });
                    ui.add_space(6.0);

                    let body_h = (total_h - 32.0).max(150.0);
                    egui::Frame::none()
                        .fill(if ui.visuals().dark_mode {
                            Color32::from_rgb(0x1A, 0x1E, 0x25)
                        } else {
                            Color32::WHITE
                        })
                        .stroke(egui::Stroke::new(1.0, pal.flat_border))
                        .rounding(egui::Rounding::same(4.0))
                        .inner_margin(egui::Margin::same(6.0))
                        .show(ui, |ui| {
                            ui.set_width(col_w - 14.0);
                            ui.set_min_height(body_h - 14.0);
                            egui::ScrollArea::both()
                                .id_salt("json-tree")
                                .auto_shrink([false, false])
                                .show(ui, |ui| match self.tree.clone() {
                                    Some(v) => {
                                        let shown = if self.q.is_empty() {
                                            Some(v)
                                        } else {
                                            filter(&v, &self.q)
                                        };
                                        match shown {
                                            Some(show) => tree_ui(
                                                ui,
                                                &show,
                                                "root",
                                                0,
                                                &pal,
                                                &mut self.state,
                                            ),
                                            None => {
                                                ui.label(
                                                    RichText::new("没有匹配的字段或值")
                                                        .size(12.0)
                                                        .color(pal.muted),
                                                );
                                            }
                                        }
                                    }
                                    None => match &self.error {
                                        Some(e) => {
                                            ui.label(
                                                RichText::new(format!("解析失败：{e}")).size(12.0).color(
                                                    Color32::from_rgb(0xC5, 0x22, 0x1F),
                                                ),
                                            );
                                        }
                                        None => {
                                            ui.label(
                                                RichText::new("格式化后在这里按字段看结果")
                                                    .size(12.0)
                                                    .color(pal.muted),
                                            );
                                        }
                                    },
                                });
                        });
                },
            );
        });

        if do_search {
            self.search();
        }
    }
}

fn value_text(v: &Value) -> RichText {
    match v {
        Value::String(s) => RichText::new(format!("\"{s}\""))
            .monospace()
            .size(13.0)
            .color(Color32::from_rgb(0x0B, 0x64, 0x2D)),
        Value::Number(n) => RichText::new(n.to_string())
            .monospace()
            .size(13.0)
            .color(Color32::from_rgb(0x1A, 0x5C, 0xC8)),
        Value::Bool(b) => RichText::new(b.to_string())
            .monospace()
            .size(13.0)
            .color(Color32::from_rgb(0xB0, 0x5A, 0x00)),
        Value::Null => RichText::new("null")
            .monospace()
            .size(13.0)
            .color(Color32::from_gray(140)),
        other => RichText::new(other.to_string()).monospace().size(13.0),
    }
}

fn summary(v: &Value) -> String {
    match v {
        Value::Object(m) => format!("{{…}} {} 个键", m.len()),
        Value::Array(a) => format!("[…] {} 项", a.len()),
        other => other.to_string(),
    }
}

fn open_all(v: &Value, path: &str, out: &mut HashMap<String, bool>) {
    match v {
        Value::Object(m) => {
            for (k, child) in m {
                let p = format!("{path}/{k}");
                if matches!(child, Value::Object(_) | Value::Array(_)) {
                    out.insert(p.clone(), true);
                }
                open_all(child, &p, out);
            }
        }
        Value::Array(a) => {
            for (i, child) in a.iter().enumerate() {
                let p = format!("{path}/{i}");
                if matches!(child, Value::Object(_) | Value::Array(_)) {
                    out.insert(p.clone(), true);
                }
                open_all(child, &p, out);
            }
        }
        _ => {}
    }
}

/// 搜索过滤：字段名或值命中就留下，父节点只要孩子里有命中就跟着留下
fn filter(v: &Value, q: &str) -> Option<Value> {
    let ql = q.to_lowercase();
    let hit = |s: &str| s.to_lowercase().contains(&ql);
    match v {
        Value::Object(m) => {
            let mut out = serde_json::Map::new();
            for (k, child) in m {
                if hit(k) {
                    out.insert(k.clone(), child.clone());
                } else if let Some(c) = filter(child, q) {
                    out.insert(k.clone(), c);
                }
            }
            if out.is_empty() {
                None
            } else {
                Some(Value::Object(out))
            }
        }
        Value::Array(a) => {
            let mut out = Vec::new();
            for child in a {
                if let Some(c) = filter(child, q) {
                    out.push(c);
                } else if let Value::String(s) = child {
                    if hit(s) {
                        out.push(child.clone());
                    }
                }
            }
            if out.is_empty() {
                None
            } else {
                Some(Value::Array(out))
            }
        }
        Value::String(s) => {
            if hit(s) {
                Some(v.clone())
            } else {
                None
            }
        }
        other => {
            if hit(&other.to_string()) {
                Some(v.clone())
            } else {
                None
            }
        }
    }
}

fn tree_ui(ui: &mut Ui, v: &Value, path: &str, depth: usize, pal: &Pal, st: &mut HashMap<String, bool>) {
    match v {
        Value::Object(m) => {
            for (k, child) in m {
                entry(ui, k, child, &format!("{path}/{k}"), depth, pal, st);
            }
        }
        Value::Array(a) => {
            for (i, child) in a.iter().enumerate() {
                entry(ui, &format!("[{i}]"), child, &format!("{path}/{i}"), depth, pal, st);
            }
        }
        other => {
            ui.label(value_text(other));
        }
    }
}

fn entry(
    ui: &mut Ui,
    key: &str,
    child: &Value,
    path: &str,
    depth: usize,
    pal: &Pal,
    st: &mut HashMap<String, bool>,
) {
    let container = matches!(child, Value::Object(_) | Value::Array(_));
    let is_open = st.get(path).copied().unwrap_or(depth < 2);

    ui.horizontal(|ui| {
        ui.spacing_mut().item_spacing.x = 4.0;
        ui.add_space(12.0 * depth as f32);

        if container {
            let (rect, resp) =
                ui.allocate_exact_size(egui::vec2(12.0, 16.0), egui::Sense::click());
            let c = rect.center();
            let col = if resp.hovered() { pal.accent } else { pal.muted };
            if is_open {
                ui.painter().line_segment(
                    [
                        egui::pos2(c.x - 3.5, c.y - 1.5),
                        egui::pos2(c.x + 3.5, c.y - 1.5),
                    ],
                    egui::Stroke::new(1.4, col),
                );
            } else {
                let pts = vec![
                    egui::pos2(c.x - 2.5, c.y - 4.0),
                    egui::pos2(c.x + 2.5, c.y),
                    egui::pos2(c.x - 2.5, c.y + 4.0),
                ];
                ui.painter()
                    .add(egui::Shape::convex_polygon(pts, col, egui::Stroke::NONE));
            }
            if resp.clicked() {
                st.insert(path.to_owned(), !is_open);
                if is_open {
                    let prefix = format!("{path}/");
                    let kids: Vec<String> = st
                        .keys()
                        .filter(|p| p.starts_with(&prefix))
                        .cloned()
                        .collect();
                    for p in kids {
                        st.remove(&p);
                    }
                }
            }
            ui.label(RichText::new(key).monospace().size(13.0).color(pal.ink));
            ui.label(RichText::new(summary(child)).size(11.0).color(pal.muted));
        } else {
            ui.add_space(12.0);
            ui.label(
                RichText::new(format!("{key}:"))
                    .monospace()
                    .size(13.0)
                    .color(pal.muted),
            );
            ui.label(value_text(child));
            if ui.small_button("复制").clicked() {
                ui.ctx().copy_text(match child {
                    Value::String(s) => s.clone(),
                    v => v.to_string(),
                });
            }
        }
    });

    if container && is_open {
        tree_ui(ui, child, path, depth + 1, pal, st);
    }
}