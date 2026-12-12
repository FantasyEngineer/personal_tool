use crate::ui::widgets;
use egui::{RichText, Ui};

struct Unit {
    name: &'static str,
    factor: f64,
}

struct Category {
    name: &'static str,
    units: &'static [Unit],
}

const LENGTH: &[Unit] = &[
    Unit { name: "米 m", factor: 1.0 },
    Unit { name: "千米 km", factor: 1000.0 },
    Unit { name: "厘米 cm", factor: 0.01 },
    Unit { name: "毫米 mm", factor: 0.001 },
    Unit { name: "英寸 in", factor: 0.0254 },
    Unit { name: "英尺 ft", factor: 0.3048 },
    Unit { name: "英里 mi", factor: 1609.344 },
    Unit { name: "海里 nmi", factor: 1852.0 },
];

const WEIGHT: &[Unit] = &[
    Unit { name: "千克 kg", factor: 1.0 },
    Unit { name: "克 g", factor: 0.001 },
    Unit { name: "毫克 mg", factor: 0.000001 },
    Unit { name: "吨 t", factor: 1000.0 },
    Unit { name: "斤", factor: 0.5 },
    Unit { name: "磅 lb", factor: 0.45359237 },
    Unit { name: "盎司 oz", factor: 0.028349523125 },
];

const AREA: &[Unit] = &[
    Unit { name: "平方米 m²", factor: 1.0 },
    Unit { name: "平方千米 km²", factor: 1_000_000.0 },
    Unit { name: "平方厘米 cm²", factor: 0.0001 },
    Unit { name: "亩", factor: 666.666_666_7 },
    Unit { name: "公顷 ha", factor: 10_000.0 },
    Unit { name: "平方英尺 ft²", factor: 0.092_903_04 },
];

const VOLUME: &[Unit] = &[
    Unit { name: "升 L", factor: 1.0 },
    Unit { name: "毫升 mL", factor: 0.001 },
    Unit { name: "立方米 m³", factor: 1000.0 },
    Unit { name: "加仑 gal(US)", factor: 3.785_411_784 },
];

const SPEED: &[Unit] = &[
    Unit { name: "米/秒 m/s", factor: 1.0 },
    Unit { name: "千米/时 km/h", factor: 0.277_777_8 },
    Unit { name: "英里/时 mph", factor: 0.447_04 },
    Unit { name: "节 kn", factor: 0.514_444 },
];

const DATA: &[Unit] = &[
    Unit { name: "字节 B", factor: 1.0 },
    Unit { name: "千字节 KB", factor: 1024.0 },
    Unit { name: "兆字节 MB", factor: 1024.0 * 1024.0 },
    Unit { name: "吉字节 GB", factor: 1024.0 * 1024.0 * 1024.0 },
    Unit { name: "太字节 TB", factor: 1024.0 * 1024.0 * 1024.0 * 1024.0 },
    Unit { name: "比特 bit", factor: 0.125 },
];

const TIME: &[Unit] = &[
    Unit { name: "秒 s", factor: 1.0 },
    Unit { name: "毫秒 ms", factor: 0.001 },
    Unit { name: "分钟 min", factor: 60.0 },
    Unit { name: "小时 h", factor: 3600.0 },
    Unit { name: "天 d", factor: 86400.0 },
    Unit { name: "周 w", factor: 604_800.0 },
];

const TEMP: &[Unit] = &[
    Unit { name: "摄氏度 ℃", factor: 0.0 },
    Unit { name: "华氏度 ℉", factor: 0.0 },
    Unit { name: "开尔文 K", factor: 0.0 },
];

const CATEGORIES: &[Category] = &[
    Category { name: "长度", units: LENGTH },
    Category { name: "重量", units: WEIGHT },
    Category { name: "面积", units: AREA },
    Category { name: "体积", units: VOLUME },
    Category { name: "速度", units: SPEED },
    Category { name: "数据", units: DATA },
    Category { name: "时间", units: TIME },
    Category { name: "温度", units: TEMP },
];

#[derive(Default)]
pub struct UnitTool {
    category: Option<usize>,
    input: String,
    result: String,
    error: Option<String>,
}

impl UnitTool {
    fn cat(&self) -> usize {
        self.category.unwrap_or(0)
    }

    fn convert(&mut self) {
        self.error = None;
        self.result.clear();
        let value: f64 = match self.input.trim().parse() {
            Ok(v) => v,
            Err(_) => {
                self.error = Some("请输入数字".to_owned());
                return;
            }
        };

        let category = &CATEGORIES[self.cat()];
        let mut out = String::new();

        if category.name == "温度" {
            let c = value;
            let f = c * 9.0 / 5.0 + 32.0;
            let k = c + 273.15;
            out.push_str(&format!("摄氏度 ℃：{c:.4}\n"));
            out.push_str(&format!("华氏度 ℉：{f:.4}\n"));
            out.push_str(&format!("开尔文 K：{k:.4}\n"));
            out.push_str("\n（输入按摄氏度解释）");
        } else {
            // 输入单位固定取该分类的第一项
            let base = value * category.units[0].factor;
            for unit in category.units {
                let converted = base / unit.factor;
                out.push_str(&format!("{:<14}{}\n", unit.name, fmt_number(converted)));
            }
        }

        self.result = out;
    }

    pub fn ui(&mut self, ui: &mut Ui) {
        ui.add_space(6.0);

        let mut cat = self.cat();
        ui.horizontal_wrapped(|ui| {
            for (index, category) in CATEGORIES.iter().enumerate() {
                ui.selectable_value(&mut cat, index, category.name);
            }
        });
        self.category = Some(cat);

        ui.add_space(6.0);
        let first = CATEGORIES[cat].units[0].name;
        ui.horizontal(|ui| {
            ui.add(
                egui::TextEdit::singleline(&mut self.input)
                    .desired_width(180.0)
                    .hint_text("输入数值"),
            );
            ui.label(RichText::new(format!("单位：{first}")).size(12.0));
            if ui.button("换算").clicked() {
                self.convert();
            }
        });

        if let Some(err) = &self.error {
            widgets::status(ui, false, err);
        }
        if !self.result.is_empty() {
            ui.add_space(6.0);
            widgets::output(ui, &self.result.clone(), 10);
        }
    }
}

fn fmt_number(value: f64) -> String {
    if value == 0.0 {
        return "0".to_owned();
    }
    let abs = value.abs();
    if !(0.001..1e12).contains(&abs) {
        format!("{value:.6e}")
    } else if abs >= 1000.0 {
        format!("{value:.2}")
    } else {
        let text = format!("{value:.6}");
        text.trim_end_matches('0').trim_end_matches('.').to_owned()
    }
}
