use crate::ui::widgets;
use egui::Ui;

pub struct DiffTool {
    left: String,
    right: String,
    out: String,
    msg: String,
    ok: bool,
    ignore_ws: bool,
}

impl Default for DiffTool {
    fn default() -> Self {
        Self {
            left: String::new(),
            right: String::new(),
            out: String::new(),
            msg: "左右各粘一段文本，点对比；输出是统一 diff（+ 新增 / - 删除）".to_owned(),
            ok: true,
            ignore_ws: true,
        }
    }
}

#[derive(Clone, Copy, PartialEq, Debug)]
enum Tag {
    Same,
    Del,
    Add,
}

impl DiffTool {
    fn run(&mut self) {
        let ignore_ws = self.ignore_ws;
        let norm = |s: &str| -> Vec<String> {
            s.lines()
                .map(|l| if ignore_ws { l.trim_end() } else { l }.to_string())
                .collect()
        };
        let a = norm(&self.left);
        let b = norm(&self.right);
        if a.is_empty() && b.is_empty() {
            self.msg = "两边都是空的".to_owned();
            self.ok = false;
            return;
        }

        let rows = diff(&a, &b);
        let (mut same, mut add, mut del) = (0, 0, 0);
        let mut out = String::new();
        for (tag, l, r, text) in &rows {
            let ln = l.map(|v| v.to_string()).unwrap_or_default();
            let rn = r.map(|v| v.to_string()).unwrap_or_default();
            match tag {
                Tag::Same => {
                    same += 1;
                    out.push_str(&format!("{ln:>4} {rn:>4}   {text}\n"));
                }
                Tag::Del => {
                    del += 1;
                    out.push_str(&format!("{ln:>4}      - {text}\n"));
                }
                Tag::Add => {
                    add += 1;
                    out.push_str(&format!("     {rn:>4} + {text}\n"));
                }
            }
        }
        self.out = out;
        self.msg = format!("相同 {same} 行 · 新增 {add} 行 · 删除 {del} 行");
        self.ok = add == 0 && del == 0;
    }

    pub fn ui(&mut self, ui: &mut Ui) {
        ui.add_space(4.0);
        ui.horizontal(|ui| {
            if ui.button("对比").clicked() {
                self.run();
            }
            ui.checkbox(&mut self.ignore_ws, "忽略行尾空白");
            if ui.button("交换左右").clicked() {
                std::mem::swap(&mut self.left, &mut self.right);
            }
            if ui.button("清空").clicked() {
                self.left.clear();
                self.right.clear();
                self.out.clear();
            }
        });
        ui.add_space(4.0);
        widgets::status(ui, self.ok, &self.msg);
        ui.add_space(6.0);

        ui.columns(2, |cols| {
            cols[0].label("旧文本");
            egui::ScrollArea::vertical()
                .id_salt("diff-left")
                .max_height(220.0)
                .show(&mut cols[0], |ui| {
                    ui.add(
                        egui::TextEdit::multiline(&mut self.left)
                            .font(egui::TextStyle::Monospace)
                            .desired_rows(10)
                            .desired_width(f32::INFINITY)
                            .code_editor(),
                    );
                });
            cols[1].label("新文本");
            egui::ScrollArea::vertical()
                .id_salt("diff-right")
                .max_height(220.0)
                .show(&mut cols[1], |ui| {
                    ui.add(
                        egui::TextEdit::multiline(&mut self.right)
                            .font(egui::TextStyle::Monospace)
                            .desired_rows(10)
                            .desired_width(f32::INFINITY)
                            .code_editor(),
                    );
                });
        });

        ui.add_space(6.0);
        if !self.out.is_empty() {
            ui.horizontal(|ui| {
                widgets::copy(ui, &self.out);
                widgets::hint(ui, "左列是旧文本行号，右列是新文本行号");
            });
            let mut view = self.out.clone();
            egui::ScrollArea::vertical()
                .id_salt("diff-out")
                .max_height(260.0)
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
}

/// 返回 (标记, 旧行号, 新行号, 内容)
fn diff(a: &[String], b: &[String]) -> Vec<(Tag, Option<usize>, Option<usize>, String)> {
    let n = a.len();
    let m = b.len();
    // 太大就不做 LCS，直接全量替换，免得卡死界面
    if n.saturating_mul(m) > 16_000_000 {
        let mut out = Vec::new();
        for (i, l) in a.iter().enumerate() {
            out.push((Tag::Del, Some(i + 1), None, l.clone()));
        }
        for (j, l) in b.iter().enumerate() {
            out.push((Tag::Add, None, Some(j + 1), l.clone()));
        }
        return out;
    }

    let w = m + 1;
    let mut dp = vec![0u32; (n + 1) * w];
    for i in (0..n).rev() {
        for j in (0..m).rev() {
            dp[i * w + j] = if a[i] == b[j] {
                dp[(i + 1) * w + j + 1] + 1
            } else {
                dp[(i + 1) * w + j].max(dp[i * w + j + 1])
            };
        }
    }

    let mut out = Vec::with_capacity(n + m);
    let (mut i, mut j) = (0usize, 0usize);
    while i < n && j < m {
        if a[i] == b[j] {
            out.push((Tag::Same, Some(i + 1), Some(j + 1), a[i].clone()));
            i += 1;
            j += 1;
        } else if dp[(i + 1) * w + j] >= dp[i * w + j + 1] {
            out.push((Tag::Del, Some(i + 1), None, a[i].clone()));
            i += 1;
        } else {
            out.push((Tag::Add, None, Some(j + 1), b[j].clone()));
            j += 1;
        }
    }
    while i < n {
        out.push((Tag::Del, Some(i + 1), None, a[i].clone()));
        i += 1;
    }
    while j < m {
        out.push((Tag::Add, None, Some(j + 1), b[j].clone()));
        j += 1;
    }
    out
}

#[cfg(test)]
mod tests {
    use super::*;

    fn lines(s: &str) -> Vec<String> {
        s.lines().map(|l| l.to_string()).collect()
    }

    #[test]
    fn simple_diff() {
        let rows = diff(&lines("a\nb\nc"), &lines("a\nx\nc"));
        assert_eq!(rows.len(), 4);
        assert_eq!(rows[1].0, Tag::Del);
        assert_eq!(rows[2].0, Tag::Add);
    }

    #[test]
    fn identical_is_all_same() {
        let a = lines("1\n2\n3");
        let rows = diff(&a, &a);
        assert!(rows.iter().all(|r| r.0 == Tag::Same));
        assert_eq!(rows.len(), 3);
    }

    #[test]
    fn pure_insert() {
        let rows = diff(&lines("a\nc"), &lines("a\nb\nc"));
        assert_eq!(rows.len(), 3);
        assert_eq!(rows[1].0, Tag::Add);
    }
}
