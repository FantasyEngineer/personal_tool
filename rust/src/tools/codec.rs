use crate::ui::widgets;
use base64::engine::general_purpose::{STANDARD, URL_SAFE_NO_PAD};
use base64::Engine;
use egui::{RichText, Ui};
use percent_encoding::{percent_decode_str, utf8_percent_encode, NON_ALPHANUMERIC};

#[derive(Clone, Copy, PartialEq, Eq)]
enum Mode {
    Base64,
    Url,
    Unicode,
}

#[derive(Default)]
pub struct CodecTool {
    mode: Option<Mode>,
    input: String,
    output: String,
    error: Option<String>,
}

impl CodecTool {
    fn mode(&self) -> Mode {
        self.mode.unwrap_or(Mode::Base64)
    }

    fn encode(&mut self) {
        self.error = None;
        self.output = match self.mode() {
            Mode::Base64 => STANDARD.encode(self.input.as_bytes()),
            Mode::Url => utf8_percent_encode(&self.input, NON_ALPHANUMERIC).to_string(),
            Mode::Unicode => {
                let mut out = String::new();
                for ch in self.input.chars() {
                    let code = ch as u32;
                    if code < 128 {
                        out.push(ch);
                    } else if code <= 0xFFFF {
                        out.push_str(&format!("\\u{code:04X}"));
                    } else {
                        out.push_str(&format!("\\u{{{code:X}}}"));
                    }
                }
                out
            }
        };
    }

    fn decode(&mut self) {
        self.error = None;
        let text = self.input.trim().to_owned();
        self.output = match self.mode() {
            Mode::Base64 => {
                let engine = if text.contains('-') || text.contains('_') {
                    URL_SAFE_NO_PAD
                } else {
                    STANDARD
                };
                match engine.decode(text.as_bytes()) {
                    Ok(bytes) => match String::from_utf8(bytes) {
                        Ok(s) => s,
                        Err(e) => {
                            self.error = Some(format!("解码成功但不是 UTF-8 文本：{} 字节", e.as_bytes().len()));
                            String::new()
                        }
                    },
                    Err(e) => {
                        self.error = Some(e.to_string());
                        String::new()
                    }
                }
            }
            Mode::Url => percent_decode_str(&text)
                .decode_utf8()
                .map(|s| s.into_owned())
                .unwrap_or_else(|e| {
                    self.error = Some(e.to_string());
                    String::new()
                }),
            Mode::Unicode => {
                let mut out = String::new();
                let mut chars = text.chars().peekable();
                while let Some(c) = chars.next() {
                    if c == '\\' && chars.peek() == Some(&'u') {
                        chars.next();
                        if chars.peek() == Some(&'{') {
                            chars.next();
                            let mut hex = String::new();
                            for c in chars.by_ref() {
                                if c == '}' {
                                    break;
                                }
                                hex.push(c);
                            }
                            match u32::from_str_radix(&hex, 16).ok().and_then(char::from_u32) {
                                Some(ch) => out.push(ch),
                                None => {
                                    self.error = Some(format!("无法解析 \\u{{{hex}}}"));
                                }
                            }
                        } else {
                            let mut hex = String::new();
                            for _ in 0..4 {
                                match chars.next() {
                                    Some(c) => hex.push(c),
                                    None => break,
                                }
                            }
                            match u32::from_str_radix(&hex, 16).ok().and_then(char::from_u32) {
                                Some(ch) => out.push(ch),
                                None => self.error = Some(format!("无法解析 \\u{hex}")),
                            }
                        }
                    } else {
                        out.push(c);
                    }
                }
                out
            }
        };
    }

    pub fn ui(&mut self, ui: &mut Ui) {
        widgets::hint(ui, "Base64 / URL 百分号编码 / Unicode 转义，双向互转");
        ui.add_space(6.0);

        let mut mode = self.mode();
        ui.horizontal(|ui| {
            ui.selectable_value(&mut mode, Mode::Base64, "Base64");
            ui.selectable_value(&mut mode, Mode::Url, "URL");
            ui.selectable_value(&mut mode, Mode::Unicode, "Unicode 转义");
        });
        self.mode = Some(mode);

        ui.add_space(6.0);
        ui.label(RichText::new("输入").size(13.0));
        widgets::mono_area(ui, "codec-in", &mut self.input, 6);

        ui.horizontal(|ui| {
            if ui.button("编码").clicked() {
                self.encode();
            }
            if ui.button("解码").clicked() {
                self.decode();
            }
            if ui.button("交换上下").clicked() {
                std::mem::swap(&mut self.input, &mut self.output);
            }
            if ui.button("清空").clicked() {
                self.input.clear();
                self.output.clear();
                self.error = None;
            }
        });

        if let Some(err) = &self.error {
            ui.add_space(4.0);
            widgets::status(ui, false, err);
        }

        ui.add_space(6.0);
        ui.label(RichText::new("结果").size(13.0));
        widgets::output(ui, &self.output, 6);
    }
}