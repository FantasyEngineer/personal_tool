use crate::ui::widgets;
use egui::{Align2, Color32, FontId, Ui};
use std::time::Instant;

struct Col {
    y: f32,
    speed: f32,
    len: usize,
}

pub struct MatrixTool {
    cols: Vec<Col>,
    glyphs: Vec<char>,
    size: f32,
    speed: f32,
    running: bool,
    last: Option<Instant>,
}

const POOL: &[char] = &[
    '0', '1', '2', '3', '4', '5', '6', '7', '8', '9', 'A', 'B', 'C', 'D', 'E', 'F', 'X', 'Y', 'Z',
    'ア', 'イ', 'ウ', 'エ', 'オ', 'カ', 'キ', 'ク', 'ケ', 'コ', 'サ', 'シ', 'ス', 'セ', 'ソ', 'タ',
    'チ', 'ツ', 'テ', 'ト', 'ナ', 'ニ', 'ヌ', 'ネ', 'ノ', 'ハ', 'ヒ', 'フ', 'ヘ', 'ホ', 'マ', 'ミ',
    'ム', 'メ', 'モ', 'ヤ', 'ユ', 'ヨ', 'ラ', 'リ', 'ル', 'レ', 'ロ',
];

impl Default for MatrixTool {
    fn default() -> Self {
        Self {
            cols: Vec::new(),
            glyphs: Vec::new(),
            size: 15.0,
            speed: 14.0,
            running: true,
            last: None,
        }
    }
}

impl MatrixTool {
    fn seed(&mut self, count: usize) {
        self.cols.clear();
        self.glyphs.clear();
        for i in 0..count {
            let seed = i as u64;
            self.cols.push(Col {
                y: -((seed * 7 % 40) as f32),
                speed: 0.6 + (seed % 11) as f32 * 0.09,
                len: 8 + (seed as usize * 13) % 14,
            });
        }
        // 每根柱子固定一列字符，滚动时才不会满屏乱跳
        let mut rng: u64 = 0x9E37_79B9_7F4A_7C15;
        for _ in 0..2560 {
            rng ^= rng << 13;
            rng ^= rng >> 7;
            rng ^= rng << 17;
            self.glyphs.push(POOL[(rng % POOL.len() as u64) as usize]);
        }
    }

    pub fn ui(&mut self, ui: &mut Ui) {
        ui.add_space(4.0);

        ui.horizontal(|ui| {
            if ui.button("重新生成").clicked() {
                let n = self.cols.len().max(40);
                self.seed(n);
            }
            let label = if self.running { "暂停" } else { "继续" };
            if ui.button(label).clicked() {
                self.running = !self.running;
            }
            ui.label("字号");
            ui.add(egui::Slider::new(&mut self.size, 9.0..=30.0).fixed_decimals(0));
            ui.label("速度");
            ui.add(egui::Slider::new(&mut self.speed, 3.0..=40.0).fixed_decimals(0));
            if ui.button("全屏").clicked() {
                ui.ctx()
                    .send_viewport_cmd(egui::ViewportCommand::Fullscreen(true));
            }
            if ui.button("退出全屏").clicked() {
                ui.ctx()
                    .send_viewport_cmd(egui::ViewportCommand::Fullscreen(false));
            }
        });
        ui.add_space(6.0);

        let (rect, _resp) = ui.allocate_exact_size(
            egui::vec2(ui.available_width(), ui.available_height().max(160.0)),
            egui::Sense::hover(),
        );
        let painter = ui.painter_at(rect);
        painter.rect_filled(rect, 4.0, Color32::from_rgb(4, 8, 6));

        let cw = self.size * 0.78;
        let cols = ((rect.width() / cw) as usize).max(1).min(110);
        if self.cols.len() != cols {
            self.seed(cols);
        }

        // 推进
        let now = Instant::now();
        let dt = self
            .last
            .map(|t| now.duration_since(t).as_secs_f32())
            .unwrap_or(0.016)
            .min(0.1);
        self.last = Some(now);
        if self.running {
            let rows = (rect.height() / self.size).max(1.0);
            for c in self.cols.iter_mut() {
                c.y += c.speed * self.speed * dt;
                if c.y - c.len as f32 > rows {
                    c.y = -((c.speed * 13.0) as f32);
                }
            }
            ui.ctx().request_repaint();
        }

        for (i, c) in self.cols.iter().enumerate() {
            let x = rect.left() + i as f32 * cw + cw * 0.5;
            for k in 0..c.len {
                let row = c.y - k as f32;
                if row < 0.0 {
                    continue;
                }
                let y = rect.top() + row * self.size + self.size * 0.5;
                if y > rect.bottom() {
                    break;
                }
                let idx = (i * 37 + (row.round() as usize) * 7 + k) % self.glyphs.len();
                let ch = self.glyphs[idx];
                let (color, scale) = if k == 0 {
                    (Color32::from_rgb(215, 255, 225), 1.0)
                } else {
                    let fade = 1.0 - k as f32 / c.len as f32;
                    (
                        Color32::from_rgba_unmultiplied(
                            40,
                            (200.0 * fade + 40.0) as u8,
                            90,
                            (255.0 * fade) as u8,
                        ),
                        0.95,
                    )
                };
                painter.text(
                    egui::pos2(x, y),
                    Align2::CENTER_CENTER,
                    ch,
                    FontId::monospace(self.size * scale),
                    color,
                );
            }
        }
    }
}
