import sys
import atexit
import os
import platform
import subprocess
import traceback
import faulthandler
import re
import socket
import json
import base64
import urllib.parse
import hashlib
import importlib
import xml.dom.minidom
import urllib.request
import http.client
import time
import uuid
import io
import qrcode
import random
import datetime
import email.utils
import colorsys
import decimal
import shutil
import shlex
import difflib
import hmac
import secrets
import string
import threading
import ctypes
import tempfile
import plistlib
import yaml
from PIL import Image
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.hazmat.primitives.asymmetric import padding as asym_padding
from cryptography.exceptions import InvalidSignature, InvalidTag

from toolbox_app.bootstrap import preload_windows_runtime

# Windows 上 PyQt5 自带的 msvcp140/vcruntime140 与 onnxruntime 冲突：先加载系统运行时，
# 否则之后再导入 onnxruntime（本地 OCR）会直接崩溃。必须赶在 PyQt5 之前执行。
preload_windows_runtime()

from PyQt5.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout, QStyleOptionViewItem,
                              QHBoxLayout, QLabel, QPushButton, QFrame, QToolTip,
                              QScrollArea, QMessageBox, QLineEdit,
                              QGraphicsDropShadowEffect, QTextEdit, QSplitter,
                              QPlainTextEdit, QComboBox, QCheckBox, QStackedWidget,
                              QRadioButton, QButtonGroup,
                              QGridLayout, QSpinBox, QTabWidget, QTabBar, QColorDialog,
                              QFileDialog, QInputDialog, QListWidget, QListWidgetItem,
                              QProgressDialog, QSystemTrayIcon, QMenu, QAction,
                              QTreeWidget, QTreeWidgetItem, QHeaderView,
                              QStyledItemDelegate, QStyle, QGraphicsOpacityEffect,
                              QDialog, QFormLayout, QDialogButtonBox,
                              QDateEdit, QDateTimeEdit, QTimeEdit,
                              QAbstractItemView, QKeySequenceEdit, QProgressBar, QSizePolicy,
                              QTableWidget, QTableWidgetItem,
                              QGraphicsView, QGraphicsScene, QGraphicsPixmapItem,
                              QToolButton)
from PyQt5.QtCore import Qt, QPoint, QPointF, QRect, QRectF, QThread, QObject, pyqtSignal, QTimer, QUrl, QLockFile, QDate, QDateTime, QTime, QAbstractNativeEventFilter, QEvent, QSize, QStandardPaths, QPropertyAnimation, QEasingCurve, QMimeData, QByteArray
from PyQt5.QtGui import (QFont, QCursor, QTextCursor, QColor, QPen, QPixmap, QPainter, QIcon,
                         QTextLayout, QTextOption,
                         QImage, QLinearGradient, QRadialGradient, QBrush, QDesktopServices, QPalette,
                         QKeySequence, QPainterPath, QPolygonF, QFontMetrics, QTransform)


from toolbox_app.constants import (
    APP_VERSION,
    LAUNCHER_BTN_W, LAUNCHER_BTN_H, LAUNCHER_GRID_SPACING,
    TOOL_USAGE_HISTORY_PATH, SEARCH_HISTORY_PATH,
    SHORTCUTS_PATH, TOOL_RENAMES, JSON_TABS_PATH,
)
from toolbox_app.assets import app_asset_path, app_icon
from toolbox_app.theme import (
    ui_font, FlowLayout, tool_win_geometry, _lineedit_style, _combo_style, _ComboClickFilter,
    _primary_btn, _secondary_btn, _plain_style, _output_style, _tab_style,
    _SelectAllFilter,
)
from toolbox_app.storage import (
    user_path, _read_text, _write_text,
    load_section_order, save_section_order, load_tool_order, save_tool_order,
)
from toolbox_app.natives import (
    WIN_ADVANCED_SUBKEY, win_no_console, visibility_read, visibility_write,
    _mac_cover_menu_bar, _mac_picker_nonactivating, _mac_is_cocoa,
    _mac_frontmost_pid, _mac_reactivate, _mac_activate_app,
    mac_input_access, mac_request_post_event_access,
    window_rects_in, window_at, window_show_without_activating,
    clipboard_sequence, simulate_paste, foreground_window, activate_window, mac_float_window, mac_mouse_button_down, mac_app_policy, mac_activate_app, mac_make_key_window,
)
from toolbox_app.kit.sysinfo import (
    collect_system_info, get_effective_ip, get_system_stats, human_mem, kill_process,
    list_processes, mac_screen_capture_granted, process_port_map,
)
from toolbox_app.kit.textkit import TEXT_OPS, text_stats, _text_escape_param
from toolbox_app.kit.diffkit import (
    DIFF_AUTO_LIMIT, DIFF_ROW_LIMIT, DIFF_COLORS, DIFF_LABELS,
    DIFF_DELTA_BG, DIFF_DELTA_FG, load_text_file, diff_rows, diff_segments, _text_pieces,
)
from toolbox_app.kit.cryptokit import (
    b64url_encode, jwt_parts, load_pem_key, as_public, jwt_verify, jwt_claim_notes,
    encode_blob, decode_blob, aes_encrypt, aes_decrypt, rsa_oaep, rsa_plain_limit,
    decode_maybe_text, passhash_make, passhash_verify,
    AES_MODES, AES_KEY_SOURCES, AES_KEY_BYTES, AES_PBKDF2_ROUNDS, HMAC_ALGS,
    PASS_ALGS, PASS_ROUNDS, PASS_SCRYPT_N, PASS_SCRYPT_R, PASS_SCRYPT_P,
)
from toolbox_app.kit.datetimekit import (
    DT_ZONES, DT_UNITS, DT_WEEKDAYS, DT_PRESET_PATTERNS, _dt_mono, _dt_zone_label, _dt_offset,
    dt_zone, dt_localize, dt_in_zone, dt_from_ns, dt_parse, dt_format,
    dt_relative, dt_workdays, dt_calendar_diff,
)
from toolbox_app.kit.convertkit import (
    UNIT_CATEGORIES, TEMP_UNITS, BASES, ratio_converters, temp_converters,
    unit_format, base_convert,
)
from toolbox_app.kit.screenkit import (
    LONG_SHOT_MAX_HEIGHT, crop_desktop, qimage_to_image, long_shot_missing_deps,
    frame_identical, gray_image, block_mean, best_vertical_offset, offset_score,
    stack_images,
)

mac_input_requested_once = [False]   # 首次用长截图时问一次辅助功能权限
from toolbox_app.kit.barcodekit import render_code128
from toolbox_app.kit import adbkit
from toolbox_app.kit import cronkit
from toolbox_app.kit.updatekit import (
    update_version_parts, validate_update_url, UpdateRedirectHandler,
    fetch_version_data, UpdateFetchError,
    mac_app_bundle, mac_app_translocated, mac_downloads_dir, mac_applications_dir,
    save_update_target, update_install_target,
    extract_update_package,
)
from toolbox_app.kit.netkit import https_context
from toolbox_app.kit.dnskit import (
    COMMON_DNS as DNS_PRESETS, apply_dns as dns_apply, flush_dns_cache as dns_flush_cache,
    list_dns as dns_list, reset_dns as dns_reset, valid_ipv4 as dns_valid_ipv4,
)
from toolbox_app.kit.translatekit import (
    LANGUAGES as TRANSLATE_LANGUAGES, PROVIDERS_HINT as TRANSLATE_PROVIDERS_HINT,
    TranslateError, load_settings as translate_load_settings, pick_target as translate_pick_target,
    save_settings as translate_save_settings, translate as translate_text,
    translate_lines as translate_lines,
)
from toolbox_app.kit.ocrkit import (
    OCR_ENGINE_LABELS, rapidocr_available, rapidocr_version, ocr_runtime_root,
    ocr_runtime_abi_issue, ocr_runtime_site, ocr_runtime_mismatch, rapidocr_engine,
    reset_ocr_runtime_cache, fetch_ocr_runtime_info,
    extract_runtime_zip, file_sha256, join_ocr_spans, run_ocr, ocr_mode_hint,
    ocr_llm_ready, load_ocr_settings, save_ocr_settings, run_translate_ocr,
)
from toolbox_app.kit import llmkit
from toolbox_app.kit.s3kit import (
    load_s3_settings, save_s3_settings, s3_test, s3_make_bucket, s3_list_buckets,
    s3_put_object, s3_list_objects, s3_get_object_bytes,
    s3_download_file, s3_delete_object, s3_delete_prefix, s3_upload_path,
    s3_presigned_url,
)
from toolbox_app.constants import S3_SETTINGS_PATH
from toolbox_app.kit.reminderkit import (
    REPEAT_CHOICES, REPEAT_DAILY, REPEAT_ONCE, REPEAT_WEEKDAY, REPEAT_INTERVAL,
    UNIT_CHOICES, INTERVAL_MAX, SNOOZE_MINUTES, MISSED_QUIET_SECONDS,
    load_reminders, save_reminders, interval_fields, interval_points,
    reminder_occurrence, reminder_upcoming, next_reminder, reminder_when_text,
)
from toolbox_app.kit.envkit import (
    POSIX_ENV_FILE, ENV_NAME_RE, user_env_location, load_user_env, save_user_env,
    remove_user_env,
)
from toolbox_app.kit.gitkit import (
    GIT_KEY_RE, git_global_path, git_global_list, git_global_set, git_global_unset,
)
from toolbox_app.kit.mirrorkit import (
    CUSTOM_MIRROR, mirror_targets,
)
from toolbox_app.kit.sshkit import (
    SSH_CONFIG_KEYS, SSH_ALIAS_RE, ssh_config_path, _ssh_canonical, ssh_parse_config,
    ssh_dump, ssh_summary, _ssh_merge_opts,
)


class ProcessListWorker(QThread):
    rows_ready = pyqtSignal(list, str)

    def run(self):
        rows = list_processes()
        port_map = process_port_map()
        for row in rows:
            ports = port_map.get(row["pid"], [])
            row["ports"] = ", ".join(str(p) for p in ports[:8])
            if len(ports) > 8:
                row["ports"] += " …"
        self.rows_ready.emit(rows, "共 %d 个进程" % len(rows))


class _ProcessItem(QTreeWidgetItem):
    """排序钩子要写在 item 上：Qt 只调用 QTreeWidgetItem 的比较函数，PyQt 里即 __lt__。"""

    def __init__(self, strings, pid, mem_kb):
        super().__init__(strings)
        self.pid = pid
        self.mem_kb = mem_kb

    def __lt__(self, other):
        col = self.treeWidget().sortColumn() if self.treeWidget() else -1
        if col == 1:
            return self.pid < other.pid
        if col == 2:
            return self.mem_kb < other.mem_kb
        return self.text(col).lower() < other.text(col).lower()


class ProcessManagerWindow(QMainWindow):
    """本机进程管理器：全量列表、按名称/PID/窗口标题即时过滤、端口过滤、结束进程。"""

    COLUMNS = ["名称", "PID", "内存", "端口", "窗口标题"]

    def __init__(self, parent):
        super().__init__(parent)
        self.setWindowTitle("进程管理")
        self.setGeometry(*tool_win_geometry())
        self.setStyleSheet("QMainWindow { background: #FFFFFF; }")
        self.worker = None
        self.init_ui()
        self.refresh()

    def init_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)
        layout.setContentsMargins(15, 15, 15, 10)
        layout.setSpacing(10)

        row = QHBoxLayout()
        row.setSpacing(8)
        row.addWidget(QLabel("搜索:"))
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("进程名 / PID / 窗口标题，可输入中文")
        self.search_input.setStyleSheet(_lineedit_style())
        self.search_input.textChanged.connect(self.refilter)
        row.addWidget(self.search_input, 1)

        row.addWidget(QLabel("端口:"))
        self.port_input = QLineEdit()
        self.port_input.setPlaceholderText("如 8080")
        self.port_input.setFixedWidth(80)
        self.port_input.setStyleSheet(_lineedit_style())
        self.port_input.textChanged.connect(self.refilter)
        row.addWidget(self.port_input)

        refresh_btn = QPushButton("刷新")
        refresh_btn.setFixedSize(64, 28)
        refresh_btn.setCursor(QCursor(Qt.PointingHandCursor))
        refresh_btn.setStyleSheet(_secondary_btn())
        refresh_btn.clicked.connect(self.refresh)
        row.addWidget(refresh_btn)

        self.kill_btn = QPushButton("结束进程")
        self.kill_btn.setFixedSize(80, 28)
        self.kill_btn.setCursor(QCursor(Qt.PointingHandCursor))
        self.kill_btn.setStyleSheet("""
            QPushButton { color: #FFFFFF; background: #FF5F57; border: none;
                border-radius: 4px; font-size: 12px; }
            QPushButton:hover { background: #E0443E; }
            QPushButton:pressed { background: #C73834; }
            QPushButton:disabled { background: #CCCCCC; }
        """)
        self.kill_btn.clicked.connect(self.kill_selected)
        row.addWidget(self.kill_btn)
        layout.addLayout(row)

        self.status_label = QLabel("正在枚举进程…")
        self.status_label.setFont(QFont("PingFang SC", 10))
        self.status_label.setStyleSheet("color: #999999;")
        layout.addWidget(self.status_label)

        self.tree = QTreeWidget()
        self.tree.setHeaderLabels(self.COLUMNS)
        self.tree.setSortingEnabled(True)
        self.tree.sortByColumn(2, Qt.DescendingOrder)
        self.tree.setSelectionMode(QTreeWidget.ExtendedSelection)
        self.tree.setUniformRowHeights(True)
        self.tree.setAlternatingRowColors(True)
        self.tree.setRootIsDecorated(False)
        # 列宽全部可拖动（名称/端口/窗口标题经常很长），最后一列自动吃掉剩余宽度
        header = self.tree.header()
        header.setSectionResizeMode(QHeaderView.Interactive)
        header.setStretchLastSection(True)
        self.tree.setHorizontalScrollMode(QAbstractItemView.ScrollPerPixel)
        for col, width in enumerate((280, 70, 85, 110)):
            self.tree.setColumnWidth(col, width)
        # 双击列之间的分隔线：自动缩到刚好放下该列最长内容
        header.sectionHandleDoubleClicked.connect(
            lambda col: self.tree.resizeColumnToContents(col))
        self.tree.setStyleSheet("""
            QTreeWidget { border: 1px solid #D0D0D0; border-radius: 6px; background: #FFFFFF;
                alternate-background-color: #FAFAFA; font-size: 12px;
                font-family: "Menlo", "Consolas", monospace; }
            QTreeWidget::item { height: 24px; }
            QTreeWidget::item:selected { background: #E8F0FE; color: #1A73E8; }
            QHeaderView::section { background: #F0F0F0; border: none;
                border-bottom: 1px solid #D0D0D0; padding: 5px;
                font-family: "PingFang SC"; font-size: 12px; color: #333333; }
        """)
        layout.addWidget(self.tree)

    def refresh(self):
        if self.worker is not None and self.worker.isRunning():
            return
        self.status_label.setText("正在枚举进程…")
        self.kill_btn.setEnabled(False)
        self.worker = ProcessListWorker()
        self.worker.rows_ready.connect(self.on_rows)
        self.worker.start()

    def on_rows(self, rows, summary):
        self.tree.setSortingEnabled(False)
        self.tree.clear()
        for proc in rows:
            item = _ProcessItem(
                [proc["name"], str(proc["pid"]), human_mem(proc["mem_kb"]),
                 proc.get("ports", ""), proc["title"]], proc["pid"], proc["mem_kb"])
            for col in (0, 3, 4):          # 长了也看得到：悬停显示全文
                item.setToolTip(col, item.text(col))
            self.tree.addTopLevelItem(item)
        self.tree.setSortingEnabled(True)
        self.tree.sortByColumn(2, Qt.DescendingOrder)
        self.kill_btn.setEnabled(True)
        if platform.system() == "Darwin" and not mac_screen_capture_granted():
            self.status_label.setText(
                '%s · <a href="x-apple.systempreferences:com.apple.preference.security'
                '?Privacy_ScreenCapture" style="color:#1A73E8;">开启「屏幕录制」权限</a>'
                ' 才能读到窗口标题' % summary)
            self.status_label.setOpenExternalLinks(True)
        else:
            self.status_label.setText(summary)
        self.refilter()

    def refilter(self):
        keyword = self.search_input.text().strip().lower()
        port = self.port_input.text().strip()
        total = self.tree.topLevelItemCount()
        shown = 0
        for i in range(total):
            item = self.tree.topLevelItem(i)
            hit = (not keyword or keyword in item.text(0).lower()
                   or keyword in item.text(1) or keyword in item.text(4).lower())
            if hit and port:
                hit = port in item.text(3)
            item.setHidden(not hit)
            if hit:
                shown += 1
        if keyword or port:
            self.status_label.setText("共 %d 个进程，匹配 %d 个" % (total, shown))

    def kill_selected(self):
        items = [item for item in self.tree.selectedItems() if not item.isHidden()]
        if not items:
            self.status_label.setText("请先选中要结束的进程（可按住 Ctrl/Shift 多选）。")
            return
        preview = ["%s (PID %s)" % (item.text(0), item.text(1)) for item in items[:6]]
        if len(items) > 6:
            preview.append("…")
        answer = QMessageBox.question(
            self, "结束进程确认",
            "确定结束 %d 个进程？\n%s\n\n未保存的数据会丢失。" % (len(items), "\n".join(preview)),
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        if answer != QMessageBox.Yes:
            return
        for item in items:
            kill_process(item.pid)
        self.status_label.setText("已结束 %d 个进程，正在刷新…" % len(items))
        self.refresh()

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Escape:
            self.close()

    def closeEvent(self, event):
        if self.worker is not None and self.worker.isRunning():
            self.worker.wait(3000)
        super().closeEvent(event)


class _TabArrowButton(QPushButton):
    """标签栏的翻页箭头：三角形自己画，免得各平台标准图标长得不一样。"""

    def __init__(self, direction, parent=None):
        super().__init__(parent)
        self._direction = direction          # -1 向左，1 向右
        self.setCursor(QCursor(Qt.PointingHandCursor))

    def paintEvent(self, event):
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        if not self.isEnabled():
            color = QColor("#CFCFCF")
        elif self.underMouse():
            color = QColor("#1A73E8")
        else:
            color = QColor("#666666")
        painter.setPen(Qt.NoPen)
        painter.setBrush(color)
        cx, cy = self.width() / 2.0, self.height() / 2.0
        half, depth = 5.0, 3.5
        if self._direction < 0:
            points = [QPointF(cx + depth, cy - half), QPointF(cx + depth, cy + half),
                      QPointF(cx - depth, cy)]
        else:
            points = [QPointF(cx - depth, cy - half), QPointF(cx - depth, cy + half),
                      QPointF(cx + depth, cy)]
        painter.drawPolygon(QPolygonF(points))


class BlankClickTabBar(QTabBar):
    """双击标签栏的空白处才新开标签（单击留白不再新建，免得点空处误加标签）。"""

    blank_double_clicked = pyqtSignal()
    bar_pressed = pyqtSignal()      # 在标签栏上按下（含空白处）：用来结束正在进行的改名

    def __init__(self, parent=None):
        super().__init__(parent)
        # QTabBar 处理双击时会自己再走一遍 mousePressEvent，
        # 那一趟不能当成「用户单击标签栏」，否则刚打开的双击改名框会被立刻收掉。
        self._in_double_click = False

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton and not self._in_double_click:
            self.bar_pressed.emit()
        super().mousePressEvent(event)

    def mouseDoubleClickEvent(self, event):
        if event.button() == Qt.LeftButton and self.tabAt(event.pos()) < 0:
            self.blank_double_clicked.emit()
            return
        self._in_double_click = True
        try:
            super().mouseDoubleClickEvent(event)
        finally:
            self._in_double_click = False


class _WrapItemDelegate(QStyledItemDelegate):
    """值太长时按列宽换行（长串如 URL / base64 也能在任意位置断行），不再省略号截断。"""

    def __init__(self, view):
        super().__init__(view)
        self._view = view

    @staticmethod
    def _col_width(view, option, index):
        width = view.columnWidth(index.column()) if view is not None else option.rect.width()
        return max(80, width - 14)

    def _make_layout(self, text, font, width):
        layout = QTextLayout(text, font)
        wrap = QTextOption()
        wrap.setWrapMode(QTextOption.WrapAtWordBoundaryOrAnywhere)
        layout.setTextOption(wrap)
        layout.beginLayout()
        y = 0.0
        while True:
            line = layout.createLine()
            if not line.isValid():
                break
            line.setLineWidth(width)
            line.setPosition(QPointF(0.0, y))
            y += line.height()
        layout.endLayout()
        return layout, y

    def _depth(self, index):
        depth = 0
        parent = index.parent()
        while parent.isValid():
            depth += 1
            parent = parent.parent()
        return depth

    def sizeHint(self, option, index):
        opt = QStyleOptionViewItem(option)
        self.initStyleOption(opt, index)
        text = opt.text or ""
        if not text:
            return QSize(60, 22)
        view = self._view or opt.widget
        indent = view.indentation() if view is not None else 16
        # 与绘制时一致：扣掉层级缩进，避免算出来的行数比实际少、末行被裁
        width = max(60, self._col_width(view, option, index) - indent * self._depth(index))
        _, height = self._make_layout(text, opt.font, width)
        fm = QFontMetrics(opt.font)
        return QSize(max(60, fm.horizontalAdvance(text[:20]) + 24), int(height) + 9)

    def paint(self, painter, option, index):
        opt = QStyleOptionViewItem(option)
        self.initStyleOption(opt, index)
        text = opt.text or ""
        opt.text = ""
        style = (opt.widget.style() if opt.widget is not None else QApplication.style())
        style.drawControl(QStyle.CE_ItemViewItem, opt, painter, opt.widget)
        if not text:
            return
        rect = style.subElementRect(QStyle.SE_ItemViewItemText, opt, opt.widget)
        rect = rect.adjusted(3, 2, -3, -2)
        if rect.width() <= 8:
            return
        layout, _ = self._make_layout(text, opt.font, rect.width())
        painter.save()
        painter.setClipRect(rect)
        if opt.state & QStyle.State_Selected:
            color = opt.palette.color(QPalette.HighlightedText)
        else:
            brush = index.data(Qt.ForegroundRole)
            if isinstance(brush, QBrush):
                color = brush.color()
            elif isinstance(brush, QColor):
                color = brush
            else:
                color = opt.palette.color(QPalette.Text)
        painter.setPen(QPen(color))
        layout.draw(painter, QPointF(rect.left(), rect.top()))
        painter.restore()


class _JsonItem(QTreeWidgetItem):
    """带原始 Python 值的节点。

    setData 存 dict 会被 Qt 转成 QMap（按字典序重排），读回来字段顺序就乱了；
    所以原始对象直接挂在 Python 属性上，数据角色只放「是否已建子项」这类标记。
    """

    def __init__(self, strings, value=None):
        super().__init__(strings)
        self.value = value


class JsonInputEdit(QPlainTextEdit):
    """JSON 输入框：超大文本只把前面一段交给编辑器，全文单独留在内存里。

    QPlainTextEdit 灌 10MB 文本要 6 秒、20MB 要十几秒，粘一段大 JSON 就等于整窗
    卡死。所以超过阈值时只显示前 MAX_SHOW 个字符当预览（只读），全文放在
    raw_full 里，格式化 / 压缩 / 复制都按全文处理，粘贴瞬间不再卡。
    """

    MAX_SHOW = 60000
    truncated_changed = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.raw_full = None
        self._applying = False
        # 关掉自动换行：超长单行（压缩过的 JSON 动辄几十万字符）配合自动换行，
        # Qt 排版会退化成卡死，宁可用横向滚动也不要卡。
        self.setLineWrapMode(QPlainTextEdit.NoWrap)
        self.textChanged.connect(self._on_text_changed)

    def _on_text_changed(self):
        if not self._applying:
            self.raw_full = None        # 用户手动改过，截断预览和全文就对不上了

    def full_text(self):
        return self.raw_full if self.raw_full is not None else self.toPlainText()

    def is_truncated(self):
        return self.raw_full is not None

    def set_text(self, text):
        text = text or ""
        self._applying = True
        try:
            if len(text) > self.MAX_SHOW:
                self.raw_full = text
                self.setReadOnly(True)
                super().setPlainText(text[:self.MAX_SHOW])
            else:
                self.raw_full = None
                self.setReadOnly(False)
                super().setPlainText(text)
        finally:
            self._applying = False
        self.truncated_changed.emit()

    def insertFromMimeData(self, source):
        import time as _time
        start = _time.time()
        text = source.text()            # 跨进程取剪贴板，体积大时这里本身就要花时间
        read = _time.time() - start
        if len(text) > self.MAX_SHOW:
            QApplication.setOverrideCursor(Qt.WaitCursor)
            try:
                self.set_text(text)     # 关键：整段不进文档，避免几秒的卡顿
            finally:
                QApplication.restoreOverrideCursor()
        else:
            super().insertFromMimeData(source)
        self._log_paste(len(text), read, _time.time() - start)

    @staticmethod
    def _log_paste(chars, read_s, total_s):
        """记一笔粘贴耗时，出问题时能直接看时间花在读剪贴板还是灌文档上。"""
        import time as _time
        try:
            path = os.path.join(os.path.expanduser("~"), ".personal_toolbox", "paste.log")
            os.makedirs(os.path.dirname(path), exist_ok=True)
            line = "%s 字符=%d 读剪贴板=%.2fs 合计=%.2fs\n" % (
                _time.strftime("%Y-%m-%d %H:%M:%S"), chars, read_s, total_s)
            with open(path, "a", encoding="utf-8") as f:
                f.write(line)
        except OSError:
            pass


class JsonFormatterWindow(QMainWindow):
    """JSON 处理：底部一行是多个标签，每个标签各存一份输入和结果，互不干扰。"""

    def __init__(self):
        super().__init__()
        self.setWindowTitle("JSON 格式化")
        self.setGeometry(*tool_win_geometry())
        self.setStyleSheet("QMainWindow { background: #FFFFFF; }")
        self._pages = {}
        self._save_timer = QTimer(self)
        self._save_timer.setSingleShot(True)
        self._save_timer.setInterval(600)
        self._save_timer.timeout.connect(self._save_tabs)
        self.init_ui()
        self._restore_tabs()
        self.tabs.currentChanged.connect(lambda _i: self._schedule_save())


    # ---------------------------------------------------------------- 标签持久化
    #
    # 每个底部标签的标题和输入都写进 ~/.personal_toolbox/json_tabs.json：
    # 关掉应用、下次点开「JSON 格式化」时，原来的标签和内容原样回来。
    JSON_TABS_LIMIT = 2 * 1024 * 1024   # 存档上限，超过就只留标题不留正文

    def _schedule_save(self):
        if hasattr(self, "_save_timer"):
            self._save_timer.start()

    def _save_tabs(self):
        tabs = []
        chars = 0
        for index in range(self.tabs.count()):
            page = self._pages.get(self.tabs.widget(index))
            if page is None:
                continue
            edit = page["input"]
            text = "" if edit.is_truncated() else edit.toPlainText()   # 大文件不存档正文
            chars += len(text) if text else 10 ** 7
            tabs.append({"title": self.tabs.tabText(index), "text": text})
        current = self.tabs.currentIndex()
        # 先按字符数粗判上限，避免为了判断大小把几十 MB 正文序列化一遍：
        # 中文按 3 字节估，1M 字符已经超过 2MB 存档预算。
        if chars > self.JSON_TABS_LIMIT // 2:
            data = {"tabs": [{"title": t["title"], "text": ""} for t in tabs], "current": current}
        else:
            data = {"tabs": tabs, "current": current}
        payload = json.dumps(data, ensure_ascii=False)
        try:
            _write_text(JSON_TABS_PATH, payload)
        except OSError:
            pass

    def _restore_tabs(self):
        data = {}
        try:
            with open(JSON_TABS_PATH, "r", encoding="utf-8") as f:
                data = json.load(f)
        except (OSError, ValueError):
            data = {}
        saved = data.get("tabs") if isinstance(data, dict) else None
        if not isinstance(saved, list) or not saved:
            return
        while self.tabs.count():                      # 清掉 init_ui 里那个空标签
            widget = self.tabs.widget(0)
            self._pages.pop(widget, None)
            self.tabs.removeTab(0)
        for entry in saved:
            if not isinstance(entry, dict):
                continue
            page = self._build_page()
            title = str(entry.get("title") or self._next_title())
            index = self.tabs.addTab(page["widget"], title)
            self.tabs.setTabToolTip(index, "双击标签重命名；双击标签栏右侧空白新建标签")
            page["input"].textChanged.connect(self._schedule_save)
            text = entry.get("text") or ""
            if text:
                page["input"].set_text(text)
                self._format_page(page)
        if not self.tabs.count():
            self.add_tab()
        current = data.get("current")
        if isinstance(current, int) and 0 <= current < self.tabs.count():
            self.tabs.setCurrentIndex(current)

    def closeEvent(self, event):
        self._save_tabs()
        super().closeEvent(event)

    def init_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)
        layout.setContentsMargins(15, 15, 15, 10)
        layout.setSpacing(10)

        tool_layout = QHBoxLayout()
        tool_layout.setSpacing(8)
        tools = [
            ("生成示例", self.gen_sample),
            ("压缩", self.do_minify),
            ("压缩并转义", self.do_minify_escape),
            ("转义", self.do_escape),
            ("去除转义", self.do_unescape),
            ("中文符号转英文", self.do_fix_punct),
            ("清空", self.do_clear),
        ]
        for text, handler in tools:
            b = QPushButton(text)
            b.setFixedHeight(28)
            b.setCursor(QCursor(Qt.PointingHandCursor))
            b.setStyleSheet("""
                QPushButton { color: #333333; background: #F0F0F0; border: 1px solid #D0D0D0;
                    border-radius: 4px; font-size: 12px; padding: 0 10px; }
                QPushButton:hover { background: #E0E0E0; border-color: #1A73E8; color: #1A73E8; }
            """)
            b.clicked.connect(handler)
            tool_layout.addWidget(b)
        tool_layout.addStretch()
        layout.addLayout(tool_layout)

        self.tabs = QTabWidget()
        self.tabs.setTabPosition(QTabWidget.South)
        self.tabs.setTabsClosable(True)
        self.tabs.setDocumentMode(True)
        self.tabs.setStyleSheet("""
            QTabWidget::pane { border: 1px solid #E0E0E0; border-radius: 6px; }
            QTabBar::tab { background: #F5F5F5; color: #666666; border: 1px solid #E0E0E0;
                border-top: none; padding: 4px 12px; font-size: 12px; margin-right: 3px;
                border-bottom-left-radius: 4px; border-bottom-right-radius: 4px; }
            QTabBar::tab:selected { background: #FFFFFF; color: #1A73E8; font-weight: bold; }
            QTabBar::tab:hover { color: #1A73E8; }
            QTabBar::close-button { subcontrol-position: right center; margin: 0 2px 0 2px; }
            QTabBar::close-button:hover { background: #FFE3E3; border-radius: 3px; }
            QTabBar::scroller { width: 0px; }
        """)
        self.tabs.tabCloseRequested.connect(self.close_tab)

        # 标签栏空白处一点就新建一个标签，不用再摆一个“新建”按钮。
        tab_bar = BlankClickTabBar(self.tabs)
        self.tabs.setTabBar(tab_bar)
        # setTabBar 会换掉整个标签栏，先前设的「可关闭」会丢，必须在这之后再设一次，
        # 否则底部的标签既没有 ×，右键也没有关闭入口。
        tab_bar.setTabsClosable(True)
        # QTabWidget 只在构造时把自己的 tabCloseRequested 接到内部标签栏上，
        # setTabBar 换上新标签栏后这层转发不会重建，× 发出的关闭请求到不了窗口。
        # 所以这里把标签栏的信号直接接到 close_tab，点了 × 才真的会关。
        tab_bar.tabCloseRequested.connect(self.close_tab)
        tab_bar.setContextMenuPolicy(Qt.CustomContextMenu)
        tab_bar.customContextMenuRequested.connect(self.show_tab_menu)
        tab_bar.blank_double_clicked.connect(self.add_tab)
        tab_bar.tabBarDoubleClicked.connect(self.begin_rename)
        # 标签名正在就地编辑时，点标签栏（尤其是空白处）就把这次改名收尾，
        # 不然输入框会一直挂在那儿等回车或 Esc。
        tab_bar.bar_pressed.connect(lambda: self._finish_tab_rename(True))
        # 标签栏右侧那一截留白属于 QTabWidget，也按「双击空白新建标签」处理。
        self.tabs.installEventFilter(self)

        # 原生滚动箭头会紧贴在最后一个标签右边，挤成一团看不清。
        # 上面把 QTabBar::scroller 的宽度压成 0 把它藏掉，这里自己在右侧留白里放一对箭头，
        # 与标签之间空出 TAB_SCROLL_GAP（40px）。
        self._tab_prev = self._make_tab_scroll_button(False)
        self._tab_next = self._make_tab_scroll_button(True)
        self.tabs.currentChanged.connect(lambda _i: self._place_tab_scroll_buttons())

        layout.addWidget(self.tabs, 1)

        self.add_tab()
        self._reserve_tab_bar_blank()

    # 标签栏右侧固定留出这么宽的一条空白：标签多到铺满时，还有地方双击新建标签，
    # 也放得下自己画的那对滚动箭头（40px 间隔 + 两个 22px 按钮 + 少量右边距）。
    TAB_BAR_BLANK = 96
    TAB_SCROLL_GAP = 40
    TAB_SCROLL_SIZE = 22

    def _make_tab_scroll_button(self, is_next):
        btn = _TabArrowButton(1 if is_next else -1, self.tabs)
        btn.setFixedSize(self.TAB_SCROLL_SIZE, self.TAB_SCROLL_SIZE)
        btn.setToolTip("下一个标签" if is_next else "上一个标签")
        btn.setStyleSheet("""
            QPushButton { background: #F5F5F5; border: 1px solid #E0E0E0;
                border-radius: 3px; padding: 0; }
            QPushButton:hover { border-color: #1A73E8; background: #FFFFFF; }
            QPushButton:disabled { background: #FAFAFA; border-color: #EDEDED; }
        """)
        btn.clicked.connect(lambda: self._step_tab(1 if is_next else -1))
        btn.hide()
        return btn

    def _step_tab(self, step):
        """箭头翻一个标签：切过去的标签会被 QTabBar 自动滚进可视区。"""
        index = self.tabs.currentIndex() + step
        if 0 <= index < self.tabs.count():
            self.tabs.setCurrentIndex(index)

    def _tabs_overflow(self):
        bar = self.tabs.tabBar()
        total = sum(bar.tabRect(i).width() for i in range(bar.count()))
        return total > bar.width()

    def _place_tab_scroll_buttons(self):
        """把两个箭头摆在标签栏右侧留白里，离标签 TAB_SCROLL_GAP；不挤的时候不显示。"""
        bar = getattr(self, "tabs", None)
        bar = bar.tabBar() if bar is not None else None
        if bar is None or not hasattr(self, "_tab_prev"):
            return
        show = self._tabs_overflow()
        self._tab_prev.setVisible(show)
        self._tab_next.setVisible(show)
        if not show:
            return
        geo = bar.geometry()
        x = geo.right() + 1 + self.TAB_SCROLL_GAP
        y = geo.center().y() - self.TAB_SCROLL_SIZE // 2
        self._tab_prev.move(x, y)
        self._tab_next.move(x + self.TAB_SCROLL_SIZE + 2, y)
        self._tab_prev.setEnabled(self.tabs.currentIndex() > 0)
        self._tab_next.setEnabled(self.tabs.currentIndex() < self.tabs.count() - 1)
        self._tab_prev.raise_()
        self._tab_next.raise_()

    def _reserve_tab_bar_blank(self):
        """把标签栏压窗宽短一截，右边那条空白归 QTabWidget，双击它就能新建标签。"""
        bar = self.tabs.tabBar()
        if bar is None:
            return
        width = max(200, self.tabs.width() - self.TAB_BAR_BLANK)
        if bar.maximumWidth() != width:
            bar.setMaximumWidth(width)
        QTimer.singleShot(0, self._place_tab_scroll_buttons)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if hasattr(self, "tabs"):
            # 立刻算一次按当前宽度压好；布局落定后再补一次，避免用到旧宽度。
            self._reserve_tab_bar_blank()
            QTimer.singleShot(0, self._reserve_tab_bar_blank)

    def showEvent(self, event):
        # 窗口按最终尺寸弹出时不会再有 resizeEvent，这里补算一次，标签栏别停在初始的窄宽度上。
        super().showEvent(event)
        if hasattr(self, "tabs"):
            self._reserve_tab_bar_blank()
            QTimer.singleShot(0, self._reserve_tab_bar_blank)

    def eventFilter(self, obj, event):
        if obj is self.tabs and event.type() == QEvent.Resize:
            # 标签区自己变宽变窄（窗口缩放、布局落定）时按新宽度重算右侧留白。
            self._reserve_tab_bar_blank()
            return False
        if obj is self.tabs and event.type() in (QEvent.MouseButtonPress, QEvent.MouseButtonDblClick) \
                and event.button() == Qt.LeftButton:
            bar_area = self.tabs.tabBar().geometry()
            pos = event.pos()
            if bar_area.top() <= pos.y() <= bar_area.bottom() and pos.x() > bar_area.right():
                if event.type() == QEvent.MouseButtonPress:
                    self._finish_tab_rename(True)   # 点右侧留白也把正在改的名收尾
                    return False
                self.add_tab()
                return True
        return super().eventFilter(obj, event)

    def _build_page(self):
        page = QWidget()
        page_layout = QVBoxLayout(page)
        page_layout.setContentsMargins(0, 8, 0, 0)
        page_layout.setSpacing(8)

        splitter = QSplitter(Qt.Horizontal)

        left_widget = QWidget()
        left_layout = QVBoxLayout(left_widget)
        left_layout.setContentsMargins(0, 0, 0, 0)

        left_header = QHBoxLayout()
        left_label = QLabel("输入 JSON")
        left_label.setFont(QFont("PingFang SC", 12, QFont.Bold))
        left_label.setStyleSheet("color: #333333;")
        left_header.addWidget(left_label)
        left_header.addStretch()

        format_btn = QPushButton("格式化")
        format_btn.setFixedSize(70, 28)
        format_btn.setCursor(QCursor(Qt.PointingHandCursor))
        format_btn.setStyleSheet("""
            QPushButton {
                color: #FFFFFF;
                background: #1A73E8;
                border: none;
                border-radius: 4px;
                font-size: 12px;
            }
            QPushButton:hover { background: #1557B0; }
        """)
        format_btn.clicked.connect(self.do_format)
        left_header.addWidget(format_btn)
        left_layout.addLayout(left_header)

        input_text = JsonInputEdit()
        input_text.setStyleSheet("""
            QPlainTextEdit {
                border: 1px solid #D0D0D0;
                border-radius: 4px;
                padding: 8px;
                font-family: "Menlo", "Consolas", "PingFang SC", monospace;
                font-size: 13px;
            }
        """)
        big_hint = QLabel()
        big_hint.setWordWrap(True)
        big_hint.setStyleSheet("color: #B26A00; font-size: 12px; padding: 0 2px;")
        big_hint.hide()
        left_layout.addWidget(big_hint)
        left_layout.addWidget(input_text)
        input_text.truncated_changed.connect(
            lambda w=input_text, h=big_hint: self._sync_big_hint(w, h))

        right_widget = QWidget()
        right_layout = QVBoxLayout(right_widget)
        right_layout.setContentsMargins(0, 0, 0, 0)

        right_header = QHBoxLayout()
        right_label = QLabel("格式化结果")
        right_label.setFont(QFont("PingFang SC", 12, QFont.Bold))
        right_label.setStyleSheet("color: #333333;")
        right_header.addWidget(right_label)
        right_header.addStretch()

        flat_btn = QPushButton("全部展开")
        flat_btn.setFixedHeight(28)
        flat_btn.setCursor(QCursor(Qt.PointingHandCursor))
        flat_btn.setStyleSheet("""
            QPushButton { color: #333333; background: #F0F0F0; border: 1px solid #D0D0D0;
                border-radius: 4px; font-size: 12px; padding: 0 8px; }
            QPushButton:hover { background: #E0E0E0; }
        """)
        flat_btn.clicked.connect(self.expand_all)
        right_header.addWidget(flat_btn)

        fold_btn = QPushButton("折叠到第 2 层")
        fold_btn.setFixedHeight(28)
        fold_btn.setCursor(QCursor(Qt.PointingHandCursor))
        fold_btn.setStyleSheet("""
            QPushButton { color: #333333; background: #F0F0F0; border: 1px solid #D0D0D0;
                border-radius: 4px; font-size: 12px; padding: 0 8px; }
            QPushButton:hover { background: #E0E0E0; }
        """)
        fold_btn.clicked.connect(self.collapse_to_second_level)
        right_header.addWidget(fold_btn)

        search_input = QLineEdit()
        search_input.setPlaceholderText("搜索字段或值")
        search_input.setFixedWidth(120)
        search_input.setStyleSheet("""
            QLineEdit {
                border: 1px solid #D0D0D0;
                border-radius: 4px;
                padding: 4px 8px;
                font-size: 12px;
            }
            QLineEdit:focus { border-color: #1A73E8; }
        """)
        search_input.returnPressed.connect(self.do_search)
        right_header.addWidget(search_input)

        search_btn = QPushButton("搜索")
        search_btn.setFixedSize(50, 28)
        search_btn.setCursor(QCursor(Qt.PointingHandCursor))
        search_btn.setStyleSheet("""
            QPushButton {
                color: #333333;
                background: #F0F0F0;
                border: 1px solid #D0D0D0;
                border-radius: 4px;
                font-size: 12px;
            }
            QPushButton:hover { background: #E0E0E0; }
        """)
        search_btn.clicked.connect(self.do_search)
        right_header.addWidget(search_btn)

        copy_btn = QPushButton("复制")
        copy_btn.setFixedSize(60, 28)
        copy_btn.setCursor(QCursor(Qt.PointingHandCursor))
        copy_btn.setStyleSheet("""
            QPushButton {
                color: #333333;
                background: #F0F0F0;
                border: 1px solid #D0D0D0;
                border-radius: 4px;
                font-size: 12px;
            }
            QPushButton:hover { background: #E0E0E0; }
        """)
        copy_btn.clicked.connect(self.do_copy)
        right_header.addWidget(copy_btn)

        right_layout.addLayout(right_header)

        stack = QStackedWidget()

        tree = QTreeWidget()
        tree.setHeaderLabels(["字段", "值"])
        tree.setColumnWidth(0, 200)
        tree.setIndentation(14)
        tree.setWordWrap(True)
        tree.setTextElideMode(Qt.ElideNone)
        tree.setUniformRowHeights(False)
        tree.setVerticalScrollMode(QAbstractItemView.ScrollPerPixel)
        tree.setItemDelegate(_WrapItemDelegate(tree))
        header = tree.header()
        header.setSectionResizeMode(0, QHeaderView.Interactive)
        header.setSectionResizeMode(1, QHeaderView.Stretch)
        tree.setAlternatingRowColors(True)
        tree.setAnimated(True)
        tree.setStyleSheet("""
            QTreeWidget {
                border: 1px solid #D0D0D0;
                border-radius: 4px;
                background: #FAFAFA;
                font-family: "Menlo", "Consolas", "PingFang SC", monospace;
                font-size: 13px;
            }
        """)
        tree.setContextMenuPolicy(Qt.CustomContextMenu)
        tree.customContextMenuRequested.connect(
            lambda pos, w=tree: self.show_tree_menu(w, pos))
        stack.addWidget(tree)

        text_out = QPlainTextEdit()
        text_out.setReadOnly(True)
        text_out.setStyleSheet("""
            QPlainTextEdit {
                border: 1px solid #D0D0D0;
                border-radius: 4px;
                padding: 8px;
                font-family: "Menlo", "Consolas", "PingFang SC", monospace;
                font-size: 13px;
                background: #FAFAFA;
            }
        """)
        text_out.setContextMenuPolicy(Qt.CustomContextMenu)
        text_out.customContextMenuRequested.connect(
            lambda pos, w=text_out: self.show_text_menu(w, pos))
        stack.addWidget(text_out)

        right_layout.addWidget(stack)

        splitter.addWidget(left_widget)
        splitter.addWidget(right_widget)
        splitter.setSizes([450, 450])

        page_layout.addWidget(splitter)

        info = {"widget": page, "input": input_text, "tree": tree, "stack": stack,
                "text": text_out, "search": search_input, "formatted": None,
                "parsed": None, "nodes": 0}
        tree.itemExpanded.connect(self._on_tree_expanded)
        self._pages[page] = info
        return info

    @staticmethod
    def _sync_big_hint(edit, hint):
        """大文本时代替编辑器正文的那条说明，告诉人「看到的不是全部」。"""
        full = edit.raw_full
        if full is None:
            hint.hide()
            return
        size = len(full.encode("utf-8")) / 1048576.0
        hint.setText("内容 %.1f MB，输入框只显示前 %d 个字符作为预览（只读）；"
                     "格式化、压缩、复制仍按完整内容处理。"
                     % (size, JsonInputEdit.MAX_SHOW))
        hint.show()

    def add_tab(self, title=None):
        page = self._build_page()
        index = self.tabs.addTab(page["widget"], title or self._next_title())
        self.tabs.setTabToolTip(index, "双击标签重命名；双击标签栏右侧空白新建标签")
        self.tabs.setCurrentIndex(index)
        page["input"].textChanged.connect(self._schedule_save)
        page["input"].setFocus()
        self._place_tab_scroll_buttons()
        self._schedule_save()
        return page

    def begin_rename(self, index=None):
        """双击底部标签就地改名：回车或失焦生效，Esc 放弃，点标签栏空白处也收尾。"""
        if index is None:
            index = self.tabs.currentIndex()
        if index is None or index < 0 or index >= self.tabs.count():
            return
        self._finish_tab_rename(True)   # 上一个还没收尾的输入框先关掉，别叠起来
        bar = self.tabs.tabBar()
        rect = bar.tabRect(index)
        if not rect.isValid():
            return
        edit = QLineEdit(bar)
        edit.setText(self.tabs.tabText(index))
        edit.setGeometry(rect.adjusted(1, 1, -1, -1))
        edit.setStyleSheet("""
            QLineEdit { background: #FFFFFF; color: #1A73E8; border: 1px solid #1A73E8;
                border-radius: 4px; padding: 0 4px; font-size: 12px; }
        """)
        edit.selectAll()
        edit.show()
        edit.setFocus()
        state = {"done": False}

        # 记住改名开始时这个标签在标签栏里的位置：名字变长变短会让 QTabBar 重新排版，
        # 它顺手把整条标签栏滚到别处去（常见是一路滚到最右端），收尾后要挪回原位。
        anchor = (index, rect.x())

        def finish(accept):
            if state["done"]:
                return
            state["done"] = True
            self._rename_finish = None
            if accept:
                text = edit.text().strip()
                if text:
                    self.tabs.setTabText(index, text)
                    self._place_tab_scroll_buttons()
                    self._schedule_save()
            edit.hide()
            edit.deleteLater()
            QTimer.singleShot(0, lambda: self._keep_tab_bar_anchor(*anchor))

        edit.returnPressed.connect(lambda: finish(True))
        edit.editingFinished.connect(lambda: finish(True))
        edit.keyPressEvent = self._rename_key_handler(edit, finish)
        self._rename_edit = edit      # 留住引用，避免输入框被提前回收
        self._rename_finish = finish
        # 输入框是标签栏的子控件，摆上去那一刻标签栏也可能自己挪一下，先对回原位
        QTimer.singleShot(0, lambda: self._keep_tab_bar_anchor(*anchor))

    def _tab_scroller(self, bar, left):
        """QTabBar 自带的滚动小按钮（被样式压成 0 宽，但 click() 仍能把标签栏平移几像素）。"""
        want = Qt.LeftArrow if left else Qt.RightArrow
        for btn in bar.findChildren(QToolButton):
            if btn.arrowType() == want:
                return btn
        return None

    def _keep_tab_bar_anchor(self, index, anchor_x):
        """改名收尾后把标签栏挪回改名前的横向位置，别整条滚到最右端。"""
        bar = getattr(self, "tabs", None)
        bar = bar.tabBar() if bar is not None else None
        if bar is None or index is None or not (0 <= index < self.tabs.count()):
            return
        if bar.tabRect(index).x() == anchor_x:
            return
        left = self._tab_scroller(bar, True)
        right = self._tab_scroller(bar, False)
        if left is None or right is None:
            return
        last = None
        for _ in range(300):
            now = bar.tabRect(index).x()
            if now == anchor_x:
                break
            if now == last:          # 已经顶到头，挪不动了
                break
            last = now
            (right if now > anchor_x else left).click()
        self._place_tab_scroll_buttons()

    def _finish_tab_rename(self, accept=True):
        """把正在进行的就地改名收尾（accept=False 等于按 Esc）；没在改名就什么也不做。"""
        finish = getattr(self, "_rename_finish", None)
        if callable(finish):
            finish(accept)

    @staticmethod
    def _rename_key_handler(edit, finish):
        original = QLineEdit.keyPressEvent

        def handler(event):
            if event.key() == Qt.Key_Escape:
                finish(False)
                return
            original(edit, event)

        return handler

    @staticmethod
    def _copy_text(text):
        if text:
            QApplication.clipboard().setText(text)

    def show_tree_menu(self, tree, pos):
        """结果树里右键：复制本行 / 复制值 / 复制字段名，对象数组还能整段复制。"""
        item = tree.itemAt(pos)
        if item is None:
            return
        field = item.text(0)
        shown = item.text(1)
        node = getattr(item, "value", None)
        container = isinstance(node, (dict, list))
        node_json = json.dumps(node, ensure_ascii=False, indent=2) if container else shown
        menu = QMenu(tree)
        menu.addAction("复制本行", lambda: self._copy_text("%s: %s" % (field, node_json)))
        menu.addAction("复制值", lambda: self._copy_text(node_json))
        menu.addAction("复制字段名", lambda: self._copy_text(field))
        if container:
            menu.addAction("复制此节点的 JSON", lambda: self._copy_text(node_json))
        menu.exec_(tree.viewport().mapToGlobal(pos))

    def show_text_menu(self, editor, pos):
        """纯文本结果（压缩/转义/报错）右键：复制本行、选中内容、全文。"""
        cursor = editor.textCursor()
        cursor.select(QTextCursor.LineUnderCursor)
        line = cursor.selectedText()
        menu = QMenu(editor)
        menu.addAction("复制本行", lambda: self._copy_text(line))
        if editor.textCursor().hasSelection():
            menu.addAction("复制选中内容",
                           lambda: self._copy_text(editor.textCursor().selectedText()))
        menu.addAction("复制全部", lambda: self._copy_text(editor.toPlainText()))
        menu.exec_(editor.viewport().mapToGlobal(pos))

    def _next_title(self):
        used = {self.tabs.tabText(i) for i in range(self.tabs.count())}
        number = 1
        while "JSON %d" % number in used:
            number += 1
        return "JSON %d" % number

    def close_tab(self, index):
        """关掉一个标签；关到最后一个时留一个空白标签，窗口不会变成空的。"""
        if index is None or index < 0 or index >= self.tabs.count():
            return
        self._finish_tab_rename(True)   # 正在改名的输入框先收尾，免得跟着标签一起留下
        widget = self.tabs.widget(index)
        self._pages.pop(widget, None)
        self.tabs.removeTab(index)
        if widget is not None:
            widget.deleteLater()
        if not self.tabs.count():
            self.add_tab()
        self._place_tab_scroll_buttons()
        self._schedule_save()

    def close_other_tabs(self, keep_index):
        for index in range(self.tabs.count() - 1, -1, -1):
            if index != keep_index:
                self.close_tab(index)
                if index < keep_index:
                    keep_index -= 1

    def show_tab_menu(self, pos):
        """底部标签右键：新建、重命名、关闭这一个 / 关闭其他 / 全部关闭。"""
        bar = self.tabs.tabBar()
        index = bar.tabAt(pos)
        menu = QMenu(self)
        menu.addAction("新建标签", self.add_tab)
        if index >= 0:
            menu.addSeparator()
            menu.addAction("重命名", lambda: self.begin_rename(index))
            menu.addAction("关闭", lambda: self.close_tab(index))
            if self.tabs.count() > 1:
                menu.addAction("关闭其他标签", lambda: self.close_other_tabs(index))
            menu.addAction("全部关闭", self.close_all_tabs)
        menu.exec_(bar.mapToGlobal(pos))

    def close_all_tabs(self):
        for index in range(self.tabs.count() - 1, -1, -1):
            self.close_tab(index)

    def _page(self):
        page = self._pages.get(self.tabs.currentWidget())
        if page is None:
            page = self.add_tab()
        return page

    def collapse_to_second_level(self):
        tree = self._page()["tree"]
        tree.collapseAll()
        tree.expandToDepth(1)

    def expand_all(self):
        """全部展开：大文档会一次性建出几十万节点，先问一句再动。"""
        page = self._page()
        nodes = page.get("nodes") or 0
        if nodes > self.EXPAND_ALL_WARN:
            answer = QMessageBox.question(
                self, "全部展开",
                "这个文档有 %d 个节点，全部展开需要几秒且占用较多内存。\n只展开需要看的部分会快得多，仍然全部展开吗？"
                % nodes, QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
            if answer != QMessageBox.Yes:
                return
        QApplication.setOverrideCursor(Qt.WaitCursor)
        QApplication.processEvents()
        try:
            page["tree"].expandAll()
        finally:
            QApplication.restoreOverrideCursor()

    EXPAND_ALL_WARN = 50000

    def _hint(self, value):
        if isinstance(value, dict):
            return "对象 · %d 个字段" % len(value)
        if isinstance(value, list):
            return "数组 · %d 项" % len(value)
        return "值"

    def _scalar(self, value):
        if value is None:
            return "null", "#999999"
        if value is True:
            return "true", "#0F7B3D"
        if value is False:
            return "false", "#0F7B3D"
        if isinstance(value, (int, float)):
            return repr(value), "#1C00CF"
        return '"%s"' % value, "#C41A16"

    def _add_node(self, parent, label, value):
        if isinstance(value, (dict, list)):
            item = _JsonItem([label, self._hint(value)], value)
            item.setForeground(1, QBrush(QColor("#8A8A8A")))
            item.setData(0, Qt.UserRole + 1, False)      # 子项还没建
            parent.addChild(item)
            if value:                                    # 占位子项：保证有展开三角
                placeholder = QTreeWidgetItem(item, [""])
                placeholder.setData(0, Qt.UserRole + 3, True)
        else:
            text, color = self._scalar(value)
            item = _JsonItem([label, text], value)
            item.setForeground(1, QBrush(QColor(color)))
            item.setToolTip(1, text)
            parent.addChild(item)

    # 每个容器一次只挂这么多子项，剩下的留一个「还有 N 项」占位。
    # 大 JSON 直接全量建树是卡死的主因（30 万节点 1.9 秒，几十万节点就是十几秒），
    # 惰性化之后首次渲染只建可见的那几十个节点。
    TREE_CHUNK = 800

    def _fill_children(self, item, container, offset=0, upto=None):
        """挂一批子节点（默认 TREE_CHUNK 个），再放一个「还有 N 项」占位。

        注意别先 list(enumerate(container))：十几万项的数组在分批加载时做这件事，
        每批都复制一遍全表，搜索定位那种连续加载会直接跑到十几秒。
        """
        total = len(container)
        end = total if upto is not None else min(offset + self.TREE_CHUNK, total)
        end = min(end, total)
        if isinstance(container, dict):
            keys = list(container.keys())[offset:end]
            for key in keys:
                self._add_node(item, str(key), container[key])
        else:
            for index in range(offset, end):
                self._add_node(item, "[%d]" % index, container[index])
        if end < total:
            more = QTreeWidgetItem(item, ["… 还有 %d 项，展开继续加载" % (total - end), ""])
            more.setForeground(0, QBrush(QColor("#1A73E8")))
            more.setData(0, Qt.UserRole + 2, (container, end))
            more_placeholder = QTreeWidgetItem(more, [""])
            more_placeholder.setData(0, Qt.UserRole + 3, True)

    def _on_tree_expanded(self, item):
        """展开时才建子节点；「还有 N 项」占位被展开就再挂下一批。"""
        tree = item.treeWidget()
        pending = item.data(0, Qt.UserRole + 2)
        if pending:
            container, offset = pending
            parent = item.parent() or tree.invisibleRootItem()
            parent.removeChild(item)
            self._fill_children(parent, container, offset)
            parent.setExpanded(True)
            self._schedule_fit(tree)
            return
        value = getattr(item, "value", None)
        if isinstance(value, (dict, list)) and not item.data(0, Qt.UserRole + 1):
            item.setData(0, Qt.UserRole + 1, True)
            for index in reversed(range(item.childCount())):
                child = item.child(index)
                if child.data(0, Qt.UserRole + 2) or child.data(0, Qt.UserRole + 3):
                    item.removeChild(child)
            self._fill_children(item, value, 0)
            self._schedule_fit(tree)

    def _schedule_fit(self, tree):
        """列宽自适应要遍历整棵树，展开时可能连着触发几十次，合并成一次。"""
        if tree is None:
            return
        if not hasattr(self, "_fit_timer"):
            self._fit_timer = QTimer(self)
            self._fit_timer.setSingleShot(True)
            self._fit_timer.setInterval(120)
            self._fit_timer.timeout.connect(self._fit_pending)
        self._fit_pending_tree = tree
        self._fit_timer.start()

    def _fit_pending(self):
        tree = getattr(self, "_fit_pending_tree", None)
        if tree is not None:
            self._fit_key_column(tree)

    def _load_until(self, item, container, target):
        """把容器一次加载到 target 下标（含），搜索定位大数组时用，避免逐批展开。"""
        total = len(container)
        for index in reversed(range(item.childCount())):
            child = item.child(index)
            if child.data(0, Qt.UserRole + 2) or child.data(0, Qt.UserRole + 3):
                item.removeChild(child)
        loaded = item.childCount()
        end = min(max(target + 1, loaded), total)
        if end > loaded:
            self._fill_children(item, container, loaded, upto=end)
        if end < total:
            more = QTreeWidgetItem(item, ["… 还有 %d 项，展开继续加载" % (total - end), ""])
            more.setForeground(0, QBrush(QColor("#1A73E8")))
            more.setData(0, Qt.UserRole + 2, (container, end))
            more_placeholder = QTreeWidgetItem(more, [""])
            more_placeholder.setData(0, Qt.UserRole + 3, True)

    def _add_children(self, parent, data):
        self._fill_children(parent, data, 0)

    def _fill_tree(self, tree, data, page=None):
        tree.clear()
        root = _JsonItem(["$", self._hint(data)], data)
        root.setForeground(1, QBrush(QColor("#8A8A8A")))
        tree.addTopLevelItem(root)
        root.setData(0, Qt.UserRole + 1, False)
        if data:
            placeholder = QTreeWidgetItem(root, [""])
            placeholder.setData(0, Qt.UserRole + 3, True)
        root.setExpanded(True)          # 触发 itemExpanded，只建第一层
        if page is not None and page.get("nodes", 0) < 20000:
            tree.expandToDepth(1)        # 小文档保持原来的两层展开

    def _fit_key_column(self, tree):
        """字段列按最深的 key 自适应：层级越深、key 越长，列越宽，避免 key 被挤成竖排。"""
        metrics = QFontMetrics(tree.font())
        indent = tree.indentation()
        widest = 0
        stack = [tree.topLevelItem(i) for i in range(tree.topLevelItemCount())]
        while stack:
            item = stack.pop()
            depth = 0
            parent = item.parent()
            while parent is not None:
                depth += 1
                parent = parent.parent()
            need = indent * depth + metrics.horizontalAdvance(item.text(0)) + 32
            if need > widest:
                widest = need
            stack.extend(item.child(i) for i in range(item.childCount()))
        viewport = tree.viewport().width()
        avail = viewport if viewport > 80 else 520
        # 先把宽度让给字段列，只给值列留 150px（值列本来就会换行）；实在放不下才折行
        tree.setColumnWidth(0, int(max(180, min(widest, avail - 150))))

    def _preview_title(self, data):
        if isinstance(data, dict):
            keys = list(data.keys())
            if keys:
                name = str(keys[0])
                return name if len(name) <= 14 else name[:14] + "…"
        elif isinstance(data, list):
            return "数组 %d 项" % len(data)
        return ""

    def _set_plain(self, text):
        page = self._page()
        page["stack"].setCurrentIndex(1)
        page["text"].setPlainText(text)

    def do_format(self):
        self._format_page(self._page())

    def _format_page(self, page):
        """格式化指定标签的页面（恢复存档时也要能对非当前页生效）。"""
        raw = page["input"].full_text().strip()
        if not raw:
            page["tree"].clear()
            page["parsed"] = None
            page["formatted"] = None
            page["nodes"] = 0
            page["stack"].setCurrentIndex(0)
            return
        QApplication.setOverrideCursor(Qt.WaitCursor)
        QApplication.processEvents()          # 先把等待光标画出来，别让人以为死掉
        try:
            try:
                parsed = json.loads(raw)
            except json.JSONDecodeError as e:
                page["tree"].clear()
                page["parsed"] = None
                page["formatted"] = None
                page["nodes"] = 0
                page["stack"].setCurrentIndex(1)
                page["text"].setPlainText("JSON 格式错误:\n%s" % e)
                return
            page["parsed"] = parsed
            page["formatted"] = None          # 缩进全文等到「复制」时再生成，别白算一遍
            page["nodes"] = self._count_nodes(parsed)
            self._fill_tree(page["tree"], parsed, page)
            self._fit_key_column(page["tree"])
            page["stack"].setCurrentIndex(0)
        finally:
            QApplication.restoreOverrideCursor()
        index = self.tabs.indexOf(page["widget"])
        if index >= 0 and self.tabs.tabText(index).startswith("JSON "):
            preview = self._preview_title(parsed)
            if preview:
                self.tabs.setTabText(index, preview)
                self._schedule_save()

    @staticmethod
    def _count_nodes(data, cap=400000):
        """数节点（带上限），用来判断要不要牺牲默认展开深度。"""
        total = 0
        stack = [data]
        while stack:
            node = stack.pop()
            total += 1
            if total >= cap:
                return cap
            if isinstance(node, dict):
                stack.extend(node.values())
            elif isinstance(node, list):
                stack.extend(node)
        return total

    def gen_sample(self):
        sample = json.dumps({
            "name": "张三",
            "age": 28,
            "active": True,
            "tags": ["开发者", "Python"],
            "address": {"city": "北京", "zip": "100000"},
            "score": 95.5,
            "email": None
        }, indent=2, ensure_ascii=False)
        self._page()["input"].set_text(sample)
        self.do_format()

    def do_minify(self):
        page = self._page()
        raw = page["input"].full_text().strip()
        if not raw:
            self._set_plain("")
            return
        try:
            parsed = json.loads(raw)
        except json.JSONDecodeError as e:
            self._set_plain("JSON 格式错误:\n%s" % e)
            return
        self._set_plain(json.dumps(parsed, separators=(',', ':'), ensure_ascii=False))

    def do_minify_escape(self):
        page = self._page()
        raw = page["input"].full_text().strip()
        if not raw:
            self._set_plain("")
            return
        try:
            parsed = json.loads(raw)
        except json.JSONDecodeError as e:
            self._set_plain("JSON 格式错误:\n%s" % e)
            return
        minified = json.dumps(parsed, separators=(',', ':'), ensure_ascii=False)
        self._set_plain(json.dumps(minified, ensure_ascii=False)[1:-1])

    def do_escape(self):
        page = self._page()
        raw = page["input"].full_text()
        if not raw:
            self._set_plain("")
            return
        self._set_plain(json.dumps(raw, ensure_ascii=False)[1:-1])

    def do_unescape(self):
        page = self._page()
        raw = page["input"].full_text().strip()
        if not raw:
            self._set_plain("")
            return
        if '\\' not in raw:
            self._set_plain(raw)
            return
        try:
            self._set_plain(json.loads('"' + raw + '"'))
        except json.JSONDecodeError:
            result = raw.replace('\\\\', '\x00').replace('\\"', '"') \
                        .replace('\\n', '\n').replace('\\t', '\t') \
                        .replace('\\r', '\r').replace('\\/', '/') \
                        .replace('\x00', '\\')
            self._set_plain(result)

    def do_fix_punct(self):
        mapping = {
            '｛': '{', '｝': '}', '［': '[', '］': ']',
            '，': ',', '：': ':', '；': ';',
            '“': '"', '”': '"', '‘': "'", '’': "'",
            '（': '(', '）': ')', '　': ' ',
        }
        page = self._page()
        text = page["input"].full_text()
        for cn, en in mapping.items():
            text = text.replace(cn, en)
        page["input"].set_text(text)
        self.do_format()

    def do_clear(self):
        page = self._page()
        page["input"].set_text("")
        page["tree"].clear()
        page["text"].setPlainText("")
        page["formatted"] = ""
        page["stack"].setCurrentIndex(0)

    def _search_data(self, data, keyword, limit=200):
        """在原始数据里找命中节点，返回 [label 路径]；惰性树没建的层级也能搜到。"""
        found = []
        stack = [(data, [])]
        while stack and len(found) < limit:
            node, path = stack.pop()
            if isinstance(node, dict):
                children = [(str(k), v) for k, v in node.items()]
            elif isinstance(node, list):
                children = [("[%d]" % i, v) for i, v in enumerate(node)]
            else:
                continue
            for label, value in children:
                child_path = path + [label]
                if keyword in label:
                    found.append(child_path)
                if isinstance(value, (dict, list)):
                    stack.append((value, child_path))
                elif keyword in str(value):
                    found.append(child_path)
        return found

    def _expand_more(self, item):
        """把容器里的「还有 N 项」占位再展开一批，直到全部挂出来。"""
        while True:
            more = None
            for i in range(item.childCount()):
                child = item.child(i)
                if child.data(0, Qt.UserRole + 2):
                    more = child
                    break
            if more is None:
                return
            more.setExpanded(True)

    def _reveal_path(self, page, path):
        """按 label 路径把树逐层展开到位，返回最末那个节点。"""
        tree = page["tree"]
        item = tree.topLevelItem(0)
        if item is None:
            return None
        item.setExpanded(True)
        for label in path:
            found = None
            for i in range(item.childCount()):
                child = item.child(i)
                if not child.data(0, Qt.UserRole + 2) and child.text(0) == label:
                    found = child
                    break
            container = getattr(item, "value", None)
            if found is None and isinstance(container, (dict, list)) and label.startswith("["):
                try:
                    target = int(label[1:-1])
                except ValueError:
                    target = None
                if target is not None and target < len(container):
                    self._load_until(item, container, target)     # 一次加载到位
                    for i in range(item.childCount()):
                        child = item.child(i)
                        if not child.data(0, Qt.UserRole + 2) and child.text(0) == label:
                            found = child
                            break
            if found is None and isinstance(container, dict) and label in container:
                self._fill_children(item, container, 0, upto=len(container))
                for i in range(item.childCount()):
                    child = item.child(i)
                    if child.text(0) == label and not child.data(0, Qt.UserRole + 2):
                        found = child
                        break
            if found is None:
                return None
            item = found
            item.setExpanded(True)
        return item

    def _walk(self, tree):
        stack = [tree.topLevelItem(i) for i in range(tree.topLevelItemCount())]
        while stack:
            item = stack.pop()
            yield item
            for i in range(item.childCount()):
                stack.append(item.child(i))

    def do_search(self):
        page = self._page()
        keyword = page["search"].text().strip()
        if not keyword:
            return
        if page["stack"].currentIndex() == 1:
            text = page["text"].toPlainText()
            if not text:
                return
            cursor = page["text"].textCursor()
            cursor.movePosition(QTextCursor.Start)
            page["text"].setTextCursor(cursor)
            if not page["text"].find(keyword):
                QMessageBox.information(self, "搜索结果", "未找到匹配内容", QMessageBox.Ok)
            return
        tree = page["tree"]
        if tree.topLevelItemCount() == 0:
            QMessageBox.information(self, "搜索结果", "还没有格式化结果", QMessageBox.Ok)
            return
        items = list(self._walk(tree))
        for item in items:
            item.setBackground(0, QBrush())
            item.setBackground(1, QBrush())
        matches = [item for item in items
                   if keyword in item.text(0) or keyword in item.text(1)]
        if not matches and page.get("parsed") is not None:
            # 惰性树只建展开过的节点，命中在更深层时按数据路径展开到位
            paths = self._search_data(page["parsed"], keyword)
            target = self._reveal_path(page, paths[0]) if paths else None
            if target is not None:
                target.setBackground(0, QBrush(QColor("#FFF3B0")))
                target.setBackground(1, QBrush(QColor("#FFF3B0")))
                tree.scrollToItem(target)
                tree.setCurrentItem(target)
                QMessageBox.information(
                    self, "搜索结果",
                    "命中内容在未展开的层级里，已自动展开到第一处（共找到 %d 处）" % len(paths),
                    QMessageBox.Ok)
                return
            QMessageBox.information(self, "搜索结果", "未找到匹配内容", QMessageBox.Ok)
            return
        if not matches:
            QMessageBox.information(self, "搜索结果", "未找到匹配内容", QMessageBox.Ok)
            return
        for item in matches:
            ancestor = item.parent()
            while ancestor is not None:
                ancestor.setExpanded(True)
                ancestor = ancestor.parent()
            item.setBackground(0, QBrush(QColor("#FFF3B0")))
            item.setBackground(1, QBrush(QColor("#FFF3B0")))
        tree.scrollToItem(matches[0])
        tree.setCurrentItem(matches[0])

    def do_copy(self):
        page = self._page()
        if page["stack"].currentIndex() == 0:
            if page.get("formatted") is None and page.get("parsed") is not None:
                QApplication.setOverrideCursor(Qt.WaitCursor)
                QApplication.processEvents()
                try:
                    page["formatted"] = json.dumps(page["parsed"], indent=2, ensure_ascii=False)
                finally:
                    QApplication.restoreOverrideCursor()
            text = page.get("formatted") or ""
        else:
            text = page["text"].toPlainText() or page.get("formatted") or ""
        if text:
            QApplication.clipboard().setText(text)
            QMessageBox.information(self, "已复制", "已复制到剪贴板", QMessageBox.Ok)

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Escape:
            self.close()


class XmlFormatterWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("XML 格式化")
        self.setGeometry(*tool_win_geometry())
        self.setStyleSheet("QMainWindow { background: #FFFFFF; }")
        self.init_ui()

    def init_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)
        layout.setContentsMargins(15, 15, 15, 10)
        layout.setSpacing(10)

        splitter = QSplitter(Qt.Horizontal)

        left_widget = QWidget()
        left_layout = QVBoxLayout(left_widget)
        left_layout.setContentsMargins(0, 0, 0, 0)

        left_header = QHBoxLayout()
        left_label = QLabel("输入 XML")
        left_label.setFont(QFont("PingFang SC", 12, QFont.Bold))
        left_label.setStyleSheet("color: #333333;")
        left_header.addWidget(left_label)
        left_header.addStretch()

        format_btn = QPushButton("格式化")
        format_btn.setFixedSize(70, 28)
        format_btn.setCursor(QCursor(Qt.PointingHandCursor))
        format_btn.setStyleSheet("""
            QPushButton { color: #FFFFFF; background: #1A73E8; border: none; border-radius: 4px; font-size: 12px; }
            QPushButton:hover { background: #1557B0; }
        """)
        format_btn.clicked.connect(self.do_format)
        left_header.addWidget(format_btn)
        left_layout.addLayout(left_header)

        self.input_text = QPlainTextEdit()
        self.input_text.setStyleSheet("""
            QPlainTextEdit { border: 1px solid #D0D0D0; border-radius: 4px; padding: 8px;
                font-family: "PingFang SC", "Microsoft YaHei", sans-serif; font-size: 13px; }
        """)
        left_layout.addWidget(self.input_text)

        right_widget = QWidget()
        right_layout = QVBoxLayout(right_widget)
        right_layout.setContentsMargins(0, 0, 0, 0)

        right_header = QHBoxLayout()
        right_label = QLabel("格式化结果")
        right_label.setFont(QFont("PingFang SC", 12, QFont.Bold))
        right_label.setStyleSheet("color: #333333;")
        right_header.addWidget(right_label)
        right_header.addStretch()

        copy_btn = QPushButton("复制")
        copy_btn.setFixedSize(60, 28)
        copy_btn.setCursor(QCursor(Qt.PointingHandCursor))
        copy_btn.setStyleSheet("""
            QPushButton { color: #333333; background: #F0F0F0; border: 1px solid #D0D0D0; border-radius: 4px; font-size: 12px; }
            QPushButton:hover { background: #E0E0E0; }
        """)
        copy_btn.clicked.connect(self.do_copy)
        right_header.addWidget(copy_btn)
        right_layout.addLayout(right_header)

        self.output_text = QTextEdit()
        self.output_text.setReadOnly(True)
        self.output_text.setStyleSheet("""
            QTextEdit { border: 1px solid #D0D0D0; border-radius: 4px; padding: 8px;
                font-family: "PingFang SC", "Microsoft YaHei", sans-serif; font-size: 13px; background: #FAFAFA; }
        """)
        right_layout.addWidget(self.output_text)

        splitter.addWidget(left_widget)
        splitter.addWidget(right_widget)
        splitter.setSizes([450, 450])
        layout.addWidget(splitter)

    def do_format(self):
        raw = self.input_text.toPlainText().strip()
        if not raw:
            self.output_text.setPlainText("")
            return
        try:
            dom = xml.dom.minidom.parseString(raw)
            formatted = dom.toprettyxml(indent="  ")
            lines = [line for line in formatted.split('\n') if line.strip()]
            self.output_text.setPlainText('\n'.join(lines))
        except Exception as e:
            self.output_text.setPlainText(f"XML 格式错误:\n{e}")

    def do_copy(self):
        text = self.output_text.toPlainText()
        if text:
            QApplication.clipboard().setText(text)
            QMessageBox.information(self, "已复制", "已复制到剪贴板", QMessageBox.Ok)

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Escape:
            self.close()


class Base64Window(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Base64 编解码")
        self.setGeometry(*tool_win_geometry())
        self.setStyleSheet("QMainWindow { background: #FFFFFF; }")
        self.init_ui()

    def init_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)
        layout.setContentsMargins(15, 15, 15, 10)
        layout.setSpacing(10)

        splitter = QSplitter(Qt.Horizontal)

        left_widget = QWidget()
        left_layout = QVBoxLayout(left_widget)
        left_layout.setContentsMargins(0, 0, 0, 0)

        left_header = QHBoxLayout()
        left_label = QLabel("输入内容")
        left_label.setFont(QFont("PingFang SC", 12, QFont.Bold))
        left_label.setStyleSheet("color: #333333;")
        left_header.addWidget(left_label)
        left_header.addStretch()

        encode_btn = QPushButton("编码")
        encode_btn.setFixedSize(60, 28)
        encode_btn.setCursor(QCursor(Qt.PointingHandCursor))
        encode_btn.setStyleSheet("""
            QPushButton { color: #FFFFFF; background: #1A73E8; border: none; border-radius: 4px; font-size: 12px; }
            QPushButton:hover { background: #1557B0; }
        """)
        encode_btn.clicked.connect(self.do_encode)
        left_header.addWidget(encode_btn)

        decode_btn = QPushButton("解码")
        decode_btn.setFixedSize(60, 28)
        decode_btn.setCursor(QCursor(Qt.PointingHandCursor))
        decode_btn.setStyleSheet("""
            QPushButton { color: #FFFFFF; background: #34A853; border: none; border-radius: 4px; font-size: 12px; }
            QPushButton:hover { background: #2D8E47; }
        """)
        decode_btn.clicked.connect(self.do_decode)
        left_header.addWidget(decode_btn)
        left_layout.addLayout(left_header)

        self.input_text = QPlainTextEdit()
        self.input_text.setStyleSheet("""
            QPlainTextEdit { border: 1px solid #D0D0D0; border-radius: 4px; padding: 8px;
                font-family: "PingFang SC", "Microsoft YaHei", sans-serif; font-size: 13px; }
        """)
        left_layout.addWidget(self.input_text)

        right_widget = QWidget()
        right_layout = QVBoxLayout(right_widget)
        right_layout.setContentsMargins(0, 0, 0, 0)

        right_header = QHBoxLayout()
        right_label = QLabel("结果")
        right_label.setFont(QFont("PingFang SC", 12, QFont.Bold))
        right_label.setStyleSheet("color: #333333;")
        right_header.addWidget(right_label)
        right_header.addStretch()

        swap_btn = QPushButton("交换")
        swap_btn.setFixedSize(60, 28)
        swap_btn.setCursor(QCursor(Qt.PointingHandCursor))
        swap_btn.setStyleSheet("""
            QPushButton { color: #333333; background: #F0F0F0; border: 1px solid #D0D0D0; border-radius: 4px; font-size: 12px; }
            QPushButton:hover { background: #E0E0E0; }
        """)
        swap_btn.clicked.connect(self.do_swap)
        right_header.addWidget(swap_btn)

        copy_btn = QPushButton("复制")
        copy_btn.setFixedSize(60, 28)
        copy_btn.setCursor(QCursor(Qt.PointingHandCursor))
        copy_btn.setStyleSheet("""
            QPushButton { color: #333333; background: #F0F0F0; border: 1px solid #D0D0D0; border-radius: 4px; font-size: 12px; }
            QPushButton:hover { background: #E0E0E0; }
        """)
        copy_btn.clicked.connect(self.do_copy)
        right_header.addWidget(copy_btn)
        right_layout.addLayout(right_header)

        self.output_text = QTextEdit()
        self.output_text.setReadOnly(True)
        self.output_text.setStyleSheet("""
            QTextEdit { border: 1px solid #D0D0D0; border-radius: 4px; padding: 8px;
                font-family: "PingFang SC", "Microsoft YaHei", sans-serif; font-size: 13px; background: #FAFAFA; }
        """)
        right_layout.addWidget(self.output_text)

        splitter.addWidget(left_widget)
        splitter.addWidget(right_widget)
        splitter.setSizes([450, 450])
        layout.addWidget(splitter)

    def do_encode(self):
        raw = self.input_text.toPlainText()
        if not raw:
            self.output_text.setPlainText("")
            return
        try:
            encoded = base64.b64encode(raw.encode('utf-8')).decode('utf-8')
            self.output_text.setPlainText(encoded)
        except Exception as e:
            self.output_text.setPlainText(f"编码错误:\n{e}")

    def do_decode(self):
        raw = self.input_text.toPlainText().strip()
        if not raw:
            self.output_text.setPlainText("")
            return
        try:
            decoded = base64.b64decode(raw).decode('utf-8')
            self.output_text.setPlainText(decoded)
        except Exception as e:
            self.output_text.setPlainText(f"解码错误:\n{e}")

    def do_copy(self):
        text = self.output_text.toPlainText()
        if text:
            QApplication.clipboard().setText(text)
            QMessageBox.information(self, "已复制", "已复制到剪贴板", QMessageBox.Ok)

    def do_swap(self):
        input_text = self.input_text.toPlainText()
        output_text = self.output_text.toPlainText()
        self.input_text.setPlainText(output_text)
        self.output_text.setPlainText(input_text)

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Escape:
            self.close()


class UnicodeEscapeWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Unicode 转义")
        self.setGeometry(*tool_win_geometry())
        self.setStyleSheet("QMainWindow { background: #FFFFFF; }")
        self.init_ui()

    def init_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)
        layout.setContentsMargins(15, 15, 15, 10)
        layout.setSpacing(10)

        splitter = QSplitter(Qt.Horizontal)

        left_widget = QWidget()
        left_layout = QVBoxLayout(left_widget)
        left_layout.setContentsMargins(0, 0, 0, 0)

        left_header = QHBoxLayout()
        left_label = QLabel("输入内容")
        left_label.setFont(QFont("PingFang SC", 12, QFont.Bold))
        left_label.setStyleSheet("color: #333333;")
        left_header.addWidget(left_label)
        left_header.addStretch()

        encode_btn = QPushButton("转义")
        encode_btn.setFixedSize(60, 28)
        encode_btn.setCursor(QCursor(Qt.PointingHandCursor))
        encode_btn.setStyleSheet("""
            QPushButton { color: #FFFFFF; background: #1A73E8; border: none; border-radius: 4px; font-size: 12px; }
            QPushButton:hover { background: #1557B0; }
        """)
        encode_btn.clicked.connect(self.do_encode)
        left_header.addWidget(encode_btn)

        decode_btn = QPushButton("还原")
        decode_btn.setFixedSize(60, 28)
        decode_btn.setCursor(QCursor(Qt.PointingHandCursor))
        decode_btn.setStyleSheet("""
            QPushButton { color: #FFFFFF; background: #34A853; border: none; border-radius: 4px; font-size: 12px; }
            QPushButton:hover { background: #2D8E47; }
        """)
        decode_btn.clicked.connect(self.do_decode)
        left_header.addWidget(decode_btn)
        left_layout.addLayout(left_header)

        self.input_text = QPlainTextEdit()
        self.input_text.setStyleSheet("""
            QPlainTextEdit { border: 1px solid #D0D0D0; border-radius: 4px; padding: 8px;
                font-family: "PingFang SC", "Microsoft YaHei", sans-serif; font-size: 13px; }
        """)
        left_layout.addWidget(self.input_text)

        right_widget = QWidget()
        right_layout = QVBoxLayout(right_widget)
        right_layout.setContentsMargins(0, 0, 0, 0)

        right_header = QHBoxLayout()
        right_label = QLabel("结果")
        right_label.setFont(QFont("PingFang SC", 12, QFont.Bold))
        right_label.setStyleSheet("color: #333333;")
        right_header.addWidget(right_label)
        right_header.addStretch()

        swap_btn = QPushButton("交换")
        swap_btn.setFixedSize(60, 28)
        swap_btn.setCursor(QCursor(Qt.PointingHandCursor))
        swap_btn.setStyleSheet("""
            QPushButton { color: #333333; background: #F0F0F0; border: 1px solid #D0D0D0; border-radius: 4px; font-size: 12px; }
            QPushButton:hover { background: #E0E0E0; }
        """)
        swap_btn.clicked.connect(self.do_swap)
        right_header.addWidget(swap_btn)

        copy_btn = QPushButton("复制")
        copy_btn.setFixedSize(60, 28)
        copy_btn.setCursor(QCursor(Qt.PointingHandCursor))
        copy_btn.setStyleSheet("""
            QPushButton { color: #333333; background: #F0F0F0; border: 1px solid #D0D0D0; border-radius: 4px; font-size: 12px; }
            QPushButton:hover { background: #E0E0E0; }
        """)
        copy_btn.clicked.connect(self.do_copy)
        right_header.addWidget(copy_btn)
        right_layout.addLayout(right_header)

        self.output_text = QTextEdit()
        self.output_text.setReadOnly(True)
        self.output_text.setStyleSheet("""
            QTextEdit { border: 1px solid #D0D0D0; border-radius: 4px; padding: 8px;
                font-family: "PingFang SC", "Microsoft YaHei", sans-serif; font-size: 13px; background: #FAFAFA; }
        """)
        right_layout.addWidget(self.output_text)

        splitter.addWidget(left_widget)
        splitter.addWidget(right_widget)
        splitter.setSizes([450, 450])
        layout.addWidget(splitter)

    def do_encode(self):
        raw = self.input_text.toPlainText()
        out = []
        for ch in raw:
            o = ord(ch)
            if ch == "\\":
                out.append("\\\\")
            elif o < 128:
                out.append(ch)
            elif o <= 0xFFFF:
                out.append("\\u%04x" % o)
            else:
                out.append("\\U%08x" % o)
        self.output_text.setPlainText("".join(out))

    def do_decode(self):
        raw = self.input_text.toPlainText()
        s = re.sub(r"\\u([0-9a-fA-F]{4})", lambda m: chr(int(m.group(1), 16)), raw)
        s = re.sub(r"\\U([0-9a-fA-F]{8})", lambda m: chr(int(m.group(1), 16)), s)
        s = s.replace("\\\\", "\\")
        self.output_text.setPlainText(s)

    def do_copy(self):
        text = self.output_text.toPlainText()
        if text:
            QApplication.clipboard().setText(text)
            QMessageBox.information(self, "已复制", "已复制到剪贴板", QMessageBox.Ok)

    def do_swap(self):
        input_text = self.input_text.toPlainText()
        output_text = self.output_text.toPlainText()
        self.input_text.setPlainText(output_text)
        self.output_text.setPlainText(input_text)

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Escape:
            self.close()


def scroll_host(widget, background="#FFFFFF"):
    """把工具窗口的内容套进滚动区。

    有些页面自己就要 690 多像素高、1200 多像素宽，直接塞进窗口会把窗口顶大，
    打开时比别的工具窗口大一圈。套一层滚动区后窗口恒为 tool_win_geometry() 的尺寸，
    内容放不下就在窗口里滚动。
    """
    scroll = QScrollArea()
    scroll.setWidgetResizable(True)
    scroll.setFrameShape(QFrame.NoFrame)
    scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
    scroll.setStyleSheet(
        "QScrollArea { background: %s; border: none; }"
        "QScrollArea > QWidget > QWidget { background: %s; }"
        "QScrollBar:vertical { width: 7px; background: transparent; margin: 2px; }"
        "QScrollBar::handle:vertical { background: #CAD4E2; border-radius: 3px; min-height: 24px; }"
        "QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }"
        "QScrollBar:horizontal { height: 7px; background: transparent; margin: 2px; }"
        "QScrollBar::handle:horizontal { background: #CAD4E2; border-radius: 3px; min-width: 24px; }"
        "QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal { width: 0; }"
        % (background, background))
    scroll.setWidget(widget)
    return scroll


class TabbedToolWindow(QMainWindow):
    """One entry point hosting several single-purpose tool windows as tabs."""

    def __init__(self, title, tools):
        super().__init__()
        self.setWindowTitle(title)
        self.setGeometry(*tool_win_geometry())
        self.setStyleSheet("QMainWindow { background: #FFFFFF; }")
        tabs = QTabWidget()
        tabs.setStyleSheet(_tab_style())
        # Each tab is a central widget lifted out of its own window class; those
        # owner objects hold the slots the tab's buttons are connected to.
        self._owners = []
        for cls, label in tools:
            win = cls()
            self._owners.append(win)
            tabs.addTab(scroll_host(win.takeCentralWidget()), label)
        self.setCentralWidget(tabs)

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Escape:
            self.close()


class CodecWindow(TabbedToolWindow):
    def __init__(self):
        super().__init__("编解码", (
            (Base64Window, "Base64"),
            (UrlEncodeWindow, "URL"),
            (UnicodeEscapeWindow, "Unicode 转义"),
        ))


class DataFormatWindow(TabbedToolWindow):
    def __init__(self):
        super().__init__("数据格式", (
            (XmlFormatterWindow, "XML"),
            (JsonYamlWindow, "JSON ↔ YAML"),
        ))


class GeneratorWindow(TabbedToolWindow):
    def __init__(self):
        super().__init__("生成器", (
            (QrCodeWindow, "二维码"),
            (BarcodeWindow, "条形码"),
            (UuidWindow, "UUID"),
            (RandomWindow, "随机数"),
        ))


class NumberConvertWindow(TabbedToolWindow):
    def __init__(self):
        super().__init__("数字转换", (
            (BaseConvertWindow, "进制"),
            (RomanNumeralWindow, "罗马数字"),
            (RmbUppercaseWindow, "金额大写"),
        ))


class NetworkDiagnosticsWindow(TabbedToolWindow):
    def __init__(self):
        super().__init__("网络诊断", (
            (PingWindow, "Ping"),
            (TracerouteWindow, "路由追踪"),
            (DNSWindow, "DNS"),
            (PortScanWindow, "端口扫描"),
            (SpeedTestWindow, "测速"),
        ))
        ping, trace, dns, ports, _speed = self._owners
        self._target_inputs = [ping.target_input, trace.target_input, dns.domain_input, ports.target_input]
        for edit in self._target_inputs:
            edit.setToolTip("目标地址在 Ping、路由追踪、DNS、端口扫描间同步")
            edit.textEdited.connect(self._sync_target)

    def _sync_target(self, text):
        for edit in self._target_inputs:
            if edit.text() != text:
                edit.setText(text)

    def closeEvent(self, event):
        self._owners[-1].close()
        super().closeEvent(event)


class _DiffCellDelegate(QStyledItemDelegate):
    """「修改」行的正文自己画：只有真正改动的字符带上红底红字。"""

    TEXT_COLUMNS = (1, 3)

    def paint(self, painter, option, index):
        segments = index.data(Qt.UserRole)
        if (index.column() not in self.TEXT_COLUMNS or not segments
                or option.state & QStyle.State_Selected):
            super().paint(painter, option, index)
            return
        text = index.data(Qt.DisplayRole) or ""
        rect = option.rect
        painter.save()
        painter.setClipRect(rect)
        painter.fillRect(rect, QColor("#FFFFFF"))
        metrics = option.fontMetrics
        painter.setFont(option.font)
        baseline = float(rect.center().y()) + metrics.ascent() - metrics.height() / 2.0
        x = float(rect.left()) + 4
        for piece, changed in _text_pieces(text, segments):
            if not piece:
                continue
            width = metrics.horizontalAdvance(piece)
            if changed:
                painter.fillRect(QRectF(x, float(rect.top()), float(width), float(rect.height())),
                                 QColor(DIFF_DELTA_BG))
                painter.setPen(QPen(QColor(DIFF_DELTA_FG)))
            else:
                painter.setPen(QPen(QColor("#202124")))
            painter.drawText(QPointF(x, baseline), piece)
            x += width
        painter.restore()


class DiffWindow(QMainWindow):
    """左右两段文本的对比：改了哪几行、加了几行、删了几行，一眼看清。"""

    COLUMNS = ("原文行", "原文", "对比行", "对比后")

    def __init__(self):
        super().__init__()
        self.setWindowTitle("文本对比")
        self.setGeometry(*tool_win_geometry())
        self.setStyleSheet("QMainWindow { background: #FFFFFF; }")
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self.run_diff)
        self._hunks = []
        self.init_ui()

    def init_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)
        layout.setContentsMargins(15, 15, 15, 10)
        layout.setSpacing(10)

        options = QHBoxLayout()
        options.setSpacing(10)
        run_btn = QPushButton("对比")
        run_btn.setFixedSize(56, 28)
        run_btn.setCursor(QCursor(Qt.PointingHandCursor))
        run_btn.setStyleSheet(_primary_btn())
        run_btn.clicked.connect(lambda _c: self.run_diff(True))
        options.addWidget(run_btn)
        self.space_check = QCheckBox("忽略空白")
        self.space_check.setStyleSheet("QCheckBox { font-family: 'PingFang SC'; font-size: 12px; }")
        self.space_check.toggled.connect(lambda _c: self.run_diff())
        options.addWidget(self.space_check)
        self.case_check = QCheckBox("忽略大小写")
        self.case_check.setStyleSheet("QCheckBox { font-family: 'PingFang SC'; font-size: 12px; }")
        self.case_check.toggled.connect(lambda _c: self.run_diff())
        options.addWidget(self.case_check)
        self.only_check = QCheckBox("只看差异")
        self.only_check.setStyleSheet("QCheckBox { font-family: 'PingFang SC'; font-size: 12px; }")
        self.only_check.toggled.connect(lambda _c: self.run_diff())
        options.addWidget(self.only_check)
        options.addStretch()

        for text, tip, step in (("↑", "上一处差异", -1), ("↓", "下一处差异", 1)):
            nav_btn = QPushButton(text)
            nav_btn.setFixedSize(30, 28)
            nav_btn.setToolTip(tip)
            nav_btn.setCursor(QCursor(Qt.PointingHandCursor))
            nav_btn.setStyleSheet(_secondary_btn())
            nav_btn.clicked.connect(lambda _c=False, s=step: self.jump_hunk(s))
            options.addWidget(nav_btn)

        swap_btn = QPushButton("交换左右")
        swap_btn.setFixedSize(74, 28)
        swap_btn.setCursor(QCursor(Qt.PointingHandCursor))
        swap_btn.setStyleSheet(_secondary_btn())
        swap_btn.clicked.connect(self.swap_sides)
        options.addWidget(swap_btn)

        copy_btn = QPushButton("复制 diff")
        copy_btn.setFixedSize(74, 28)
        copy_btn.setCursor(QCursor(Qt.PointingHandCursor))
        copy_btn.setStyleSheet(_secondary_btn())
        copy_btn.clicked.connect(self.copy_unified)
        options.addWidget(copy_btn)

        clear_btn = QPushButton("清空")
        clear_btn.setFixedSize(56, 28)
        clear_btn.setCursor(QCursor(Qt.PointingHandCursor))
        clear_btn.setStyleSheet(_secondary_btn())
        clear_btn.clicked.connect(self.do_clear)
        options.addWidget(clear_btn)
        layout.addLayout(options)

        body = QSplitter(Qt.Vertical)
        panes = QWidget()
        pane_layout = QHBoxLayout(panes)
        pane_layout.setContentsMargins(0, 0, 0, 0)
        pane_layout.setSpacing(10)
        self.left_edit, left_pane = self._build_pane("原文", "onlDiffL")
        self.right_edit, right_pane = self._build_pane("对比后", "onlDiffR")
        pane_layout.addWidget(left_pane, 1)
        pane_layout.addWidget(right_pane, 1)
        body.addWidget(panes)

        self.result_tree = QTreeWidget()
        self.result_tree.setColumnCount(len(self.COLUMNS))
        self.result_tree.setHeaderLabels(self.COLUMNS)
        self.result_tree.setRootIsDecorated(False)
        self.result_tree.setAlternatingRowColors(False)
        self.result_tree.setSelectionMode(QTreeWidget.ExtendedSelection)
        self.result_tree.setItemDelegate(_DiffCellDelegate(self.result_tree))
        self.result_tree.setStyleSheet("""
            QTreeWidget { border: 1px solid #D0D0D0; border-radius: 6px; background: #FFFFFF;
                font-family: "Menlo", "Consolas", monospace; font-size: 12px; }
            QTreeWidget::item { padding: 2px 4px; }
            QHeaderView::section { background: #F5F5F5; border: none; padding: 4px;
                font-family: "PingFang SC"; font-size: 11px; color: #666666; }
        """)
        header = self.result_tree.header()
        header.setSectionResizeMode(0, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(2, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.Stretch)
        header.setSectionResizeMode(3, QHeaderView.Stretch)
        body.addWidget(self.result_tree)
        body.setStretchFactor(0, 2)
        body.setStretchFactor(1, 3)
        layout.addWidget(body, 1)

        self.status_label = QLabel("粘贴两段文本即可自动对比；也可以点「打开」直接读文件。")
        self.status_label.setFont(QFont("PingFang SC", 11))
        self.status_label.setStyleSheet("color: #999999;")
        layout.addWidget(self.status_label)

    def _build_pane(self, title, object_name):
        container = QWidget()
        box = QVBoxLayout(container)
        box.setContentsMargins(0, 0, 0, 0)
        box.setSpacing(6)

        row = QHBoxLayout()
        label = QLabel(title)
        label.setFont(QFont("PingFang SC", 12, QFont.Bold))
        label.setStyleSheet("color: #333333;")
        row.addWidget(label)
        row.addStretch()
        open_btn = QPushButton("打开")
        open_btn.setFixedSize(52, 24)
        open_btn.setCursor(QCursor(Qt.PointingHandCursor))
        open_btn.setStyleSheet(_secondary_btn())
        row.addWidget(open_btn)
        box.addLayout(row)

        edit = QPlainTextEdit()
        edit.setObjectName(object_name)
        edit.setStyleSheet(_plain_style())
        edit.setPlaceholderText("在此粘贴 %s ..." % title)
        edit.textChanged.connect(self.schedule_diff)
        box.addWidget(edit, 1)
        open_btn.clicked.connect(lambda _c, e=edit: self.load_into(e))
        return edit, container

    def load_into(self, edit):
        path, _selected = QFileDialog.getOpenFileName(self, "选择文本文件", os.path.expanduser("~"),
                                                    "文本文件 (*.txt *.md *.json *.yaml *.py *.log);;所有文件 (*)")
        if not path:
            return
        try:
            edit.setPlainText(load_text_file(path))
        except OSError as e:
            self.status_label.setText("读取失败：%s" % e)
            return
        self.status_label.setText("已读入 %s" % path)

    def schedule_diff(self):
        self._timer.start(350)

    def swap_sides(self):
        left, right = self.left_edit.toPlainText(), self.right_edit.toPlainText()
        self.left_edit.setPlainText(right)
        self.right_edit.setPlainText(left)

    def do_clear(self):
        self.left_edit.clear()
        self.right_edit.clear()
        self.result_tree.clear()
        self.status_label.setText("已清空。")

    def run_diff(self, force=False):
        self._timer.stop()
        left = self.left_edit.toPlainText()
        right = self.right_edit.toPlainText()
        if not left and not right:
            self.result_tree.clear()
            self.status_label.setText("两段文本都是空的。")
            return
        l_count, r_count = len(left.splitlines()), len(right.splitlines())
        if max(l_count, r_count) > DIFF_AUTO_LIMIT and not force:
            self.result_tree.clear()
            self.status_label.setText("文本较大（%d / %d 行），点「对比」强制执行。" % (l_count, r_count))
            return
        rows = diff_rows(left, right, self.space_check.isChecked(), self.case_check.isChecked())
        counts = {kind: 0 for kind in DIFF_LABELS}
        for row in rows:
            counts[row[0]] += 1
        starts = {i for i, row in enumerate(rows)
                  if row[0] != "equal" and (i == 0 or rows[i - 1][0] == "equal")}
        if self.only_check.isChecked():
            shown = [(i, row) for i, row in enumerate(rows) if row[0] != "equal"]
        else:
            shown = list(enumerate(rows))
        self.result_tree.clear()
        self._hunks = []
        limit = min(len(shown), DIFF_ROW_LIMIT)
        for index, (kind, l_no, l_text, r_no, r_text) in shown[:limit]:
            if index in starts:
                self._hunks.append(self.result_tree.topLevelItemCount())
            item = QTreeWidgetItem(["" if l_no is None else str(l_no), l_text,
                                   "" if r_no is None else str(r_no), r_text])
            color = DIFF_COLORS.get(kind)
            if color:
                for column in range(len(self.COLUMNS)):
                    item.setBackground(column, QColor(color))
                    item.setToolTip(column, DIFF_LABELS[kind])
            if kind == "replace":
                l_segs, r_segs = diff_segments(l_text, r_text)
                for column, segs in ((1, l_segs), (3, r_segs)):
                    item.setData(column, Qt.UserRole, segs)
                    item.setBackground(column, QColor("#FFFFFF"))
            self.result_tree.addTopLevelItem(item)
        if not any(counts[kind] for kind in ("insert", "delete", "replace")):
            self.status_label.setText("两段文本一致（%d 行%s）。"
                                      % (counts["equal"], "，忽略空白/大小写"
                                         if (self.space_check.isChecked() or self.case_check.isChecked()) else ""))
            self.status_label.setStyleSheet("color: #188038; font-family: 'PingFang SC'; font-size: 11px;")
            return
        self.status_label.setStyleSheet("color: #999999; font-family: 'PingFang SC'; font-size: 11px;")
        text = ("差异 %d 处：修改 %d · 新增 %d · 删除 %d · 相同 %d 行 · ↑↓ 跳转"
                % (len(self._hunks), counts["replace"], counts["insert"], counts["delete"], counts["equal"]))
        if len(shown) > limit:
            text += "（仅显示前 %d 行）" % limit
        if self.only_check.isChecked():
            text += " · 已过滤相同行"
        self.status_label.setText(text)

    def jump_hunk(self, step):
        count = self.result_tree.topLevelItemCount()
        hunks = [h for h in self._hunks if h < count]
        if not hunks:
            return
        current = self.result_tree.currentItem()
        pos = self.result_tree.indexOfTopLevelItem(current) if current else (-1 if step > 0 else count)
        later = [h for h in hunks if h > pos] if step > 0 else [h for h in hunks if h < pos]
        target = (later[0] if step > 0 else later[-1]) if later else (hunks[0] if step > 0 else hunks[-1])
        item = self.result_tree.topLevelItem(target)
        self.result_tree.setCurrentItem(item)
        self.result_tree.scrollToItem(item, QAbstractItemView.PositionAtCenter)
        self.result_tree.setFocus()

    def copy_unified(self):
        left = self.left_edit.toPlainText().splitlines()
        right = self.right_edit.toPlainText().splitlines()
        diff = list(difflib.unified_diff(left, right, "原文", "对比后", lineterm="", n=3))
        if not diff:
            self.status_label.setText("两段文本没有差异。")
            return
        QApplication.clipboard().setText("\n".join(diff))
        self.status_label.setText("已复制标准 diff（%d 行）。" % len(diff))

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Escape:
            self.close()


class TextProcessWindow(QMainWindow):
    """文本处理：行操作 / 转换 / 合并拆分（作用于选区或全文，可撤销）+ 实时统计。"""

    def __init__(self):
        super().__init__()
        self.setWindowTitle("文本处理")
        self.setGeometry(*tool_win_geometry())
        self.setStyleSheet("QMainWindow { background: #FFFFFF; }")
        self._stat_timer = QTimer(self)
        self._stat_timer.setSingleShot(True)
        self._stat_timer.timeout.connect(self.refresh_stats)
        self.init_ui()

    def init_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)
        layout.setContentsMargins(12, 12, 12, 8)
        layout.setSpacing(8)

        menu_style = """
            QMenu { background: #FFFFFF; border: 1px solid #D0D0D0; padding: 4px; font-size: 12px; }
            QMenu::item { padding: 5px 22px 5px 14px; }
            QMenu::item:selected { background: #E8F0FE; color: #1A73E8; }
            QMenu::separator { height: 1px; background: #E8EAED; margin: 4px 6px; }
        """
        bar = QHBoxLayout()
        bar.setSpacing(6)
        for name, ops in TEXT_OPS.items():
            btn = QPushButton(name + " ▾")
            btn.setFixedHeight(28)
            btn.setCursor(QCursor(Qt.PointingHandCursor))
            btn.setStyleSheet(_primary_btn() + "QPushButton::menu-indicator { width: 0; }")
            menu = QMenu(btn)
            menu.setStyleSheet(menu_style)
            for op in ops:
                if op is None:
                    menu.addSeparator()
                    continue
                label, fn = op
                menu.addAction(label).triggered.connect(lambda _c=False, l=label, f=fn: self.apply_op(l, f))
            btn.setMenu(menu)
            bar.addWidget(btn)
        bar.addStretch()
        self.wrap_check = QCheckBox("自动换行")
        self.wrap_check.setStyleSheet("QCheckBox { font-size: 12px; }")
        self.wrap_check.toggled.connect(lambda on: self.editor.setLineWrapMode(
            QPlainTextEdit.WidgetWidth if on else QPlainTextEdit.NoWrap))
        bar.addWidget(self.wrap_check)
        for text, slot in (("打开", self.open_file), ("复制", self.copy_all), ("清空", self.do_clear)):
            btn = QPushButton(text)
            btn.setFixedHeight(28)
            btn.setCursor(QCursor(Qt.PointingHandCursor))
            btn.setStyleSheet(_secondary_btn())
            btn.clicked.connect(slot)
            bar.addWidget(btn)
            if text == "复制":
                self.copy_btn = btn
        layout.addLayout(bar)

        params = QHBoxLayout()
        params.setSpacing(6)
        self.param_edits = {}
        for key, label, default, width in (("sep", "分隔符", ",", 60), ("prefix", "前缀", "", 90),
                                           ("suffix", "后缀", "", 90)):
            tip = QLabel(label)
            tip.setStyleSheet("color: #5F6368; font-size: 12px;")
            params.addWidget(tip)
            edit = QLineEdit(default)
            edit.setFixedWidth(width)
            edit.setStyleSheet(_lineedit_style())
            edit.setToolTip("支持 \\n 换行、\\t 制表符")
            params.addWidget(edit)
            self.param_edits[key] = edit
        params.addStretch()
        hint = QLabel("有选区时只处理选中部分 · Ctrl+Z 撤销")
        hint.setStyleSheet("color: #9AA0A6; font-size: 11px;")
        params.addWidget(hint)
        layout.addLayout(params)

        body = QSplitter(Qt.Horizontal)
        self.editor = QPlainTextEdit()
        self.editor.setLineWrapMode(QPlainTextEdit.NoWrap)
        self.editor.setFont(QFont("Consolas", 10) if platform.system() == "Windows" else QFont("Menlo", 12))
        self.editor.setStyleSheet("QPlainTextEdit { border: 1px solid #D0D0D0; border-radius: 4px; padding: 6px; }")
        self.editor.setPlaceholderText("粘贴或输入文本，用上方菜单排序、去重、转换命名风格、生成 SQL IN 列表等")
        self.editor.textChanged.connect(lambda: self._stat_timer.start(150))
        self.editor.cursorPositionChanged.connect(self.refresh_cursor)
        self.editor.selectionChanged.connect(lambda: self._stat_timer.start(150))
        body.addWidget(self.editor)

        panel = QWidget()
        panel.setObjectName("textStatPanel")
        panel.setStyleSheet("#textStatPanel { background: #F8F9FA; border: 1px solid #E3E6EA; border-radius: 4px; }")
        grid = QGridLayout(panel)
        grid.setContentsMargins(10, 8, 10, 8)
        grid.setHorizontalSpacing(8)
        grid.setVerticalSpacing(3)
        self.stat_scope = QLabel("全文")
        self.stat_scope.setStyleSheet("color: #1A73E8; font-size: 12px; font-weight: bold; background: transparent;")
        grid.addWidget(self.stat_scope, 0, 0, 1, 2)
        self.stat_values = []
        for r, (name, _) in enumerate(text_stats(""), 1):
            key = QLabel(name)
            key.setStyleSheet("color: #5F6368; font-size: 12px; background: transparent;")
            value = QLabel("0")
            value.setStyleSheet("color: #202124; font-size: 12px; font-weight: bold; background: transparent;")
            value.setTextInteractionFlags(Qt.TextSelectableByMouse)
            grid.addWidget(key, r, 0)
            grid.addWidget(value, r, 1)
            self.stat_values.append(value)
        grid.setRowStretch(len(self.stat_values) + 1, 1)
        panel.setMinimumWidth(200)
        body.addWidget(panel)
        body.setStretchFactor(0, 1)
        body.setSizes([480, 210])
        layout.addWidget(body, 1)

        status = QHBoxLayout()
        self.status_label = QLabel("")
        self.status_label.setStyleSheet("color: #5F6368; font-size: 11px;")
        status.addWidget(self.status_label, 1)
        self.cursor_label = QLabel("")
        self.cursor_label.setStyleSheet("color: #9AA0A6; font-size: 11px;")
        status.addWidget(self.cursor_label)
        layout.addLayout(status)
        self.refresh_stats()
        self.refresh_cursor()

    def _params(self):
        return {k: _text_escape_param(e.text()) for k, e in self.param_edits.items()}

    def _target(self):
        cursor = self.editor.textCursor()
        if cursor.hasSelection():
            return cursor, cursor.selectedText().replace("\u2029", "\n"), True
        cursor.select(QTextCursor.Document)
        return cursor, self.editor.toPlainText(), False

    def apply_op(self, label, fn):
        self.editor.setFocus()
        cursor, text, partial = self._target()
        if not text:
            self.status_label.setText("没有可处理的文本。")
            return
        try:
            result = fn(text, self._params())
        except (ValueError, TypeError, SyntaxError) as e:
            self.status_label.setText(f"{label}失败：{e}")
            return
        if result == text:
            self.status_label.setText(f"{label}：内容没有变化。")
            return
        start = cursor.selectionStart()
        cursor.beginEditBlock()
        cursor.insertText(result)
        cursor.endEditBlock()
        if partial:
            cursor.setPosition(start)
            cursor.setPosition(start + len(result), QTextCursor.KeepAnchor)
            self.editor.setTextCursor(cursor)
        before, after = text.count("\n") + 1, result.count("\n") + 1
        delta = f"，{before} → {after} 行" if before != after else ""
        scope = "选区" if partial else "全文"
        self.status_label.setText(f"已对{scope}执行「{label}」{delta}（Ctrl+Z 撤销）")

    def refresh_stats(self):
        cursor = self.editor.textCursor()
        if cursor.hasSelection():
            text = cursor.selectedText().replace("\u2029", "\n")
            self.stat_scope.setText("选区")
        else:
            text = self.editor.toPlainText()
            self.stat_scope.setText("全文")
        for label, (_, value) in zip(self.stat_values, text_stats(text)):
            label.setText(value)

    def refresh_cursor(self):
        cursor = self.editor.textCursor()
        info = f"行 {cursor.blockNumber() + 1}，列 {cursor.positionInBlock() + 1}"
        if cursor.hasSelection():
            info += f"  ·  已选 {abs(cursor.position() - cursor.anchor())} 字符"
        self.cursor_label.setText(info)

    def open_file(self):
        path, _ = QFileDialog.getOpenFileName(self, "选择文本文件", os.path.expanduser("~"),
                                              "文本文件 (*.txt *.md *.csv *.log *.json *.yaml *.yml *.xml *.sql *.py);;所有文件 (*)")
        if not path:
            return
        try:
            with open(path, "rb") as f:
                raw = f.read()
            text = load_text_file(path)
        except OSError as e:
            self.status_label.setText(f"读取失败：{e}")
            return
        crlf = raw.count(b"\r\n")
        lf = raw.count(b"\n") - crlf
        ending = "CRLF" if crlf and not lf else "LF" if lf and not crlf else "混合换行" if crlf else "无换行"
        bom = " · 带 BOM" if raw.startswith(b"\xef\xbb\xbf") else ""
        self.editor.setPlainText(text)
        self.status_label.setText(f"已打开 {os.path.basename(path)} · {len(raw):,} B · {ending}{bom}")

    def copy_all(self):
        text = self.editor.toPlainText()
        if not text:
            return
        QApplication.clipboard().setText(text)
        self.copy_btn.setText("已复制")
        QTimer.singleShot(900, lambda: self.copy_btn.setText("复制"))

    def do_clear(self):
        cursor = self.editor.textCursor()
        cursor.select(QTextCursor.Document)
        cursor.removeSelectedText()
        self.editor.setFocus()
        self.status_label.setText("已清空（Ctrl+Z 可恢复）")

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Escape:
            self.close()


class TextToolWindow(TabbedToolWindow):
    def __init__(self):
        super().__init__("文本工具", (
            (TextProcessWindow, "处理与统计"),
            (DiffWindow, "文本对比"),
        ))


class ImageToolWindow(QMainWindow):
    SAVE_FORMATS = ["PNG", "JPEG", "WEBP", "GIF", "BMP", "TIFF"]
    MIME = {"PNG": "image/png", "JPEG": "image/jpeg", "WEBP": "image/webp",
            "GIF": "image/gif", "BMP": "image/bmp", "TIFF": "image/tiff"}
    EXT = {"PNG": "png", "JPEG": "jpg", "WEBP": "webp", "GIF": "gif", "BMP": "bmp", "TIFF": "tiff"}
    IMAGE_EXTS = ("png", "jpg", "jpeg", "webp", "gif", "bmp", "tiff", "tif")
    QUALITY_FORMATS = ("JPEG", "WEBP")
    # 300dpi 换算的常用尺寸：证件类为竖版，冲印类的“几寸”指长边英寸
    PHOTO_SIZE_GROUPS = [
        ("证件照", [
            ("1寸 295×413 (2.5×3.5cm)", 295, 413),
            ("小二寸 413×531 (3.5×4.5cm)", 413, 531),
            ("大一寸 390×567 (3.3×4.8cm)", 390, 567),
            ("2寸 413×626 (3.5×5.3cm)", 413, 626),
            ("3寸 650×993 (5.5×8.4cm)", 650, 993),
        ]),
        ("冲印", [
            ("5寸 1050×1500 (8.9×12.7cm)", 1050, 1500),
            ("6寸 1200×1800 (10.2×15.2cm)", 1200, 1800),
            ("7寸 1500×2100 (12.7×17.8cm)", 1500, 2100),
        ]),
    ]

    SEC_BTN = """
        QPushButton { color: #333333; background: #F0F0F0; border: 1px solid #D0D0D0;
            border-radius: 4px; font-size: 12px; }
        QPushButton:hover { background: #E0E0E0; }
    """
    PRIMARY_BTN = """
        QPushButton { color: #FFFFFF; background: #1A73E8; border: none; border-radius: 4px; font-size: 12px; }
        QPushButton:hover { background: #1557B0; }
    """
    FIELD = """
        border: 1px solid #D0D0D0; border-radius: 4px; padding: 4px 6px;
        font-family: "Menlo", "Consolas", monospace; font-size: 13px; background: #FFFFFF;
    """

    def __init__(self):
        super().__init__()
        self.setWindowTitle("图片处理")
        self.setGeometry(*tool_win_geometry())
        self.setStyleSheet("QMainWindow { background: #FFFFFF; }")
        self.setAcceptDrops(True)
        self.pil_img = None
        self.src_path = None
        self.raw_bytes = None
        self.src_format = None
        self._aspect_lock = False
        self.init_ui()

    def _sec_btn(self, text):
        b = QPushButton(text)
        b.setFixedHeight(30)
        b.setCursor(QCursor(Qt.PointingHandCursor))
        b.setStyleSheet(self.SEC_BTN)
        return b

    def _pri_btn(self, text):
        b = QPushButton(text)
        b.setFixedHeight(30)
        b.setCursor(QCursor(Qt.PointingHandCursor))
        b.setStyleSheet(self.PRIMARY_BTN)
        return b

    def init_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)
        layout.setContentsMargins(15, 15, 15, 10)
        layout.setSpacing(10)

        top = QHBoxLayout()
        self.preview = QLabel()
        self.preview.setFixedSize(180, 170)
        self.preview.setAlignment(Qt.AlignCenter)
        self.preview.setCursor(QCursor(Qt.PointingHandCursor))
        self.preview.setText("拖入图片\n或点击选择")
        self.preview.setStyleSheet(
            "QLabel { border: 2px dashed #C0C0C0; border-radius: 8px; color: #999999;"
            " font-family: 'PingFang SC'; font-size: 13px; background: #FAFAFA; }")
        self.preview.mousePressEvent = lambda e: self.choose_file()
        top.addWidget(self.preview)

        right = QVBoxLayout()
        self.path_edit = QLineEdit()
        self.path_edit.setReadOnly(True)
        self.path_edit.setPlaceholderText("文件路径")
        self.path_edit.setStyleSheet(
            "QLineEdit { border: 1px solid #D0D0D0; border-radius: 4px; padding: 4px 6px;"
            " font-family: 'PingFang SC'; font-size: 12px; color: #666; background: #FFFFFF; }")
        right.addWidget(self.path_edit)

        self.info_label = QLabel("未选择图片")
        self.info_label.setFont(QFont("PingFang SC", 12))
        self.info_label.setStyleSheet("color: #333333;")
        self.info_label.setWordWrap(True)
        right.addWidget(self.info_label)

        btn_row = QHBoxLayout()
        choose_btn = self._sec_btn("选择文件")
        choose_btn.setFixedWidth(90)
        choose_btn.clicked.connect(self.choose_file)
        btn_row.addWidget(choose_btn)
        clear_btn = self._sec_btn("清除")
        clear_btn.setFixedWidth(70)
        clear_btn.clicked.connect(self.clear_image)
        btn_row.addWidget(clear_btn)
        btn_row.addStretch()
        right.addLayout(btn_row)
        right.addStretch()
        top.addLayout(right, 1)
        layout.addLayout(top)

        tabs = QTabWidget()
        tabs.setStyleSheet("""
            QTabWidget::tab-bar { alignment: left; }
            QTabBar::tab { font-family: "PingFang SC"; font-size: 12px; padding: 6px 14px;
                color: #333333; background: #F0F0F0; border: 1px solid #D0D0D0; border-bottom: none;
                border-top-left-radius: 4px; border-top-right-radius: 4px; }
            QTabBar::tab:selected { color: #1A73E8; background: #FFFFFF; }
            QTabWidget::pane { border: 1px solid #D0D0D0; border-radius: 4px; }
        """)
        tabs.addTab(self._build_b64_tab(), "转 Base64")
        tabs.addTab(self._build_convert_tab(), "格式转换")
        tabs.addTab(self._build_resize_tab(), "缩放压缩")
        layout.addWidget(tabs, 1)

    def _build_b64_tab(self):
        page = QWidget()
        v = QVBoxLayout(page)
        v.setContentsMargins(12, 12, 12, 12)
        v.setSpacing(10)

        row = QHBoxLayout()
        self.b64_prefix = QCheckBox("包含 data URI 前缀 (data:image/...;base64,)")
        self.b64_prefix.setChecked(True)
        self.b64_prefix.setStyleSheet("QCheckBox { font-family: 'PingFang SC'; font-size: 12px; color: #333; }")
        self.b64_prefix.toggled.connect(self._regen_b64)
        row.addWidget(self.b64_prefix)
        row.addStretch()

        self.b64_btn = self._pri_btn("生成 Base64")
        self.b64_btn.setFixedWidth(110)
        self.b64_btn.clicked.connect(self.generate_base64)
        row.addWidget(self.b64_btn)
        copy_btn = self._sec_btn("复制")
        copy_btn.setFixedWidth(70)
        copy_btn.clicked.connect(self.copy_base64)
        self.b64_copy_btn = copy_btn
        row.addWidget(copy_btn)
        v.addLayout(row)

        self.b64_out = QPlainTextEdit()
        self.b64_out.setReadOnly(True)
        self.b64_out.setStyleSheet(
            "QPlainTextEdit { border: 1px solid #D0D0D0; border-radius: 4px; padding: 8px;"
            " font-family: 'Menlo', 'Consolas', monospace; font-size: 12px; background: #FAFAFA; }")
        v.addWidget(self.b64_out, 1)
        return page

    def _build_convert_tab(self):
        page = QWidget()
        v = QVBoxLayout(page)
        v.setContentsMargins(12, 12, 12, 12)
        v.setSpacing(10)

        grid = QGridLayout()
        grid.setHorizontalSpacing(10)
        grid.setVerticalSpacing(10)

        grid.addWidget(self._lab("目标格式"), 0, 0)
        self.conv_fmt = QComboBox()
        self.conv_fmt.addItems(self.SAVE_FORMATS)
        self.conv_fmt.setStyleSheet(_combo_style(size=13, mono=True))
        self.conv_fmt.currentIndexChanged.connect(lambda i: self._toggle_quality(self.conv_fmt.currentText(), self.conv_quality))
        grid.addWidget(self.conv_fmt, 0, 1)

        grid.addWidget(self._lab("质量 (1-100)"), 0, 2)
        self.conv_quality = QSpinBox()
        self.conv_quality.setRange(1, 100)
        self.conv_quality.setValue(90)
        self.conv_quality.setFixedWidth(80)
        self.conv_quality.setStyleSheet("QSpinBox { %s }" % self.FIELD)
        grid.addWidget(self.conv_quality, 0, 3)

        save_btn = self._pri_btn("保存为…")
        save_btn.setFixedWidth(110)
        save_btn.clicked.connect(self.convert_save)
        grid.addWidget(save_btn, 1, 3, Qt.AlignRight)
        v.addLayout(grid)

        self.conv_status = QLabel("仅 JPEG / WEBP 支持质量设置。")
        self.conv_status.setStyleSheet("color: #999999; font-family: 'PingFang SC'; font-size: 12px;")
        v.addWidget(self.conv_status)
        v.addStretch()
        self._toggle_quality("JPEG", self.conv_quality)
        return page

    def _build_resize_tab(self):
        page = QWidget()
        v = QVBoxLayout(page)
        v.setContentsMargins(12, 12, 12, 12)
        v.setSpacing(10)

        grid = QGridLayout()
        grid.setHorizontalSpacing(10)
        grid.setVerticalSpacing(10)

        grid.addWidget(self._lab("宽 (px)"), 0, 0)
        self.rw = QLineEdit()
        self.rw.setStyleSheet("QLineEdit { %s }" % self.FIELD)
        self.rw.textChanged.connect(lambda: self._aspect_sync("w"))
        grid.addWidget(self.rw, 0, 1)

        grid.addWidget(self._lab("高 (px)"), 0, 2)
        self.rh = QLineEdit()
        self.rh.setStyleSheet("QLineEdit { %s }" % self.FIELD)
        self.rh.textChanged.connect(lambda: self._aspect_sync("h"))
        grid.addWidget(self.rh, 0, 3)

        self.keep_aspect = QCheckBox("保持比例")
        self.keep_aspect.setChecked(True)
        self.keep_aspect.setStyleSheet("QCheckBox { font-family: 'PingFang SC'; font-size: 12px; color: #333; }")
        grid.addWidget(self.keep_aspect, 1, 0, 1, 2)

        grid.addWidget(self._lab("格式"), 1, 2)
        self.r_fmt = QComboBox()
        self.r_fmt.addItems(self.SAVE_FORMATS)
        self.r_fmt.setStyleSheet(_combo_style(size=13, mono=True))
        self.r_fmt.currentIndexChanged.connect(lambda i: self._toggle_quality(self.r_fmt.currentText(), self.r_quality))
        grid.addWidget(self.r_fmt, 1, 3)

        grid.addWidget(self._lab("质量"), 2, 0)
        self.r_quality = QSpinBox()
        self.r_quality.setRange(1, 100)
        self.r_quality.setValue(85)
        self.r_quality.setFixedWidth(80)
        self.r_quality.setStyleSheet("QSpinBox { %s }" % self.FIELD)
        grid.addWidget(self.r_quality, 2, 1)

        rsave = self._pri_btn("保存为…")
        rsave.setFixedWidth(110)
        rsave.clicked.connect(self.resize_save)
        grid.addWidget(rsave, 2, 3, Qt.AlignRight)

        grid.addWidget(self._lab("常用尺寸"), 3, 0)
        self.r_preset = QComboBox()
        self.r_preset.addItem("自定义", None)
        for group, sizes in self.PHOTO_SIZE_GROUPS:
            self.r_preset.insertSeparator(self.r_preset.count())
            header = self.r_preset.count()
            self.r_preset.addItem(group)
            # Non-selectable group heading: separators alone do not label the group.
            self.r_preset.model().item(header).setFlags(Qt.NoItemFlags)
            for label, pw, ph in sizes:
                self.r_preset.addItem(label, (pw, ph))
        self.r_preset.setStyleSheet(_combo_style(size=13, mono=True))
        self.r_preset.currentIndexChanged.connect(self._apply_preset)
        grid.addWidget(self.r_preset, 3, 1, 1, 2)

        self.r_crop = QCheckBox("居中裁剪填充")
        self.r_crop.setStyleSheet("QCheckBox { font-family: 'PingFang SC'; font-size: 12px; color: #333; }")
        self.r_crop.setToolTip("按目标比例从中心裁掉多余部分，避免证件照被拉伸变形")
        grid.addWidget(self.r_crop, 3, 3, Qt.AlignRight)
        v.addLayout(grid)

        self.r_status = QLabel("留空的维度按比例自动计算；修改宽/高即可联动。")
        self.r_status.setStyleSheet("color: #999999; font-family: 'PingFang SC'; font-size: 12px;")
        v.addWidget(self.r_status)
        v.addStretch()
        self._toggle_quality("PNG", self.r_quality)
        return page

    @staticmethod
    def _lab(text):
        l = QLabel(text)
        l.setStyleSheet("color: #333333; font-family: 'PingFang SC'; font-size: 12px;")
        return l

    @staticmethod
    def _toggle_quality(fmt, spin):
        spin.setEnabled(fmt in ImageToolWindow.QUALITY_FORMATS)

    # ---- load / preview ----
    def choose_file(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "选择图片", "",
            "图片 (*.png *.jpg *.jpeg *.webp *.gif *.bmp *.tiff *.tif)")
        if path:
            self.load_image(path)

    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls():
            for url in event.mimeData().urls():
                if url.toLocalFile().lower().rsplit(".", 1)[-1] in self.IMAGE_EXTS:
                    event.acceptProposedAction()
                    return

    def dropEvent(self, event):
        for url in event.mimeData().urls():
            p = url.toLocalFile()
            if p.lower().rsplit(".", 1)[-1] in self.IMAGE_EXTS:
                self.load_image(p)
                break

    def load_image(self, path):
        try:
            with open(path, "rb") as f:
                raw = f.read()
            img = Image.open(io.BytesIO(raw))
            img.load()
        except Exception as e:
            QMessageBox.warning(self, "打开失败", f"无法读取图片:\n{e}")
            return
        self.pil_img = img
        self.src_path = path
        self.raw_bytes = raw
        self.src_format = (img.format or path.lower().rsplit(".", 1)[-1]).upper()
        self.path_edit.setText(os.path.basename(path))
        self.info_label.setText(
            "格式: %s    尺寸: %d × %d    模式: %s\n大小: %s" % (
                self.src_format, img.width, img.height, img.mode, self._human_size(len(raw))))
        self.b64_out.setPlainText("")
        self.r_status.setText("图片已加载，可缩放 / 压缩后另存。")
        self._refresh_preview()

    def clear_image(self):
        self.pil_img = None
        self.src_path = None
        self.raw_bytes = None
        self.src_format = None
        self.path_edit.setText("")
        self.info_label.setText("未选择图片")
        self.b64_out.setPlainText("")
        self.rw.clear()
        self.rh.clear()
        self.preview.setText("拖入图片\n或点击选择")
        self.preview.setPixmap(QPixmap())
        self.preview.setStyleSheet(
            "QLabel { border: 2px dashed #C0C0C0; border-radius: 8px; color: #999999;"
            " font-family: 'PingFang SC'; font-size: 13px; background: #FAFAFA; }")

    def _refresh_preview(self):
        if not self.pil_img:
            return
        try:
            thumb = self.pil_img.convert("RGB").copy()
            thumb.thumbnail((176, 158))
            buf = io.BytesIO()
            thumb.save(buf, "PNG")
            pm = QPixmap()
            pm.loadFromData(buf.getvalue())
            self.preview.setPixmap(pm)
            self.preview.setStyleSheet("QLabel { border: 1px solid #D0D0D0; border-radius: 8px; background: #FAFAFA; }")
        except Exception:
            pass

    @staticmethod
    def _human_size(n):
        for unit in ("B", "KB", "MB", "GB"):
            if n < 1024:
                return f"{n:.0f} {unit}" if unit == "B" else f"{n:.1f} {unit}"
            n /= 1024.0
        return f"{n:.1f} TB"

    def _require(self):
        if not self.pil_img:
            QMessageBox.information(self, "提示", "请先选择或拖入一张图片")
            return False
        return True

    # ---- Base64 ----
    def generate_base64(self):
        if not self._require():
            return
        b64 = base64.b64encode(self.raw_bytes).decode("ascii")
        if self.b64_prefix.isChecked():
            mime = self.MIME.get(self.src_format, "image/png")
            text = f"data:{mime};base64,{b64}"
        else:
            text = b64
        self.b64_out.setPlainText(text)

    def _regen_b64(self):
        if self.pil_img and self.b64_out.toPlainText():
            self.generate_base64()

    def copy_base64(self):
        text = self.b64_out.toPlainText()
        if not text:
            return
        QApplication.clipboard().setText(text)
        self.b64_copy_btn.setText("已复制")
        QTimer.singleShot(1200, lambda: self.b64_copy_btn.setText("复制"))

    # ---- conversion ----
    def _prepare(self, img, fmt):
        if fmt == "JPEG":
            if img.mode in ("RGBA", "LA") or (img.mode == "P" and "transparency" in img.info):
                bg = Image.new("RGB", img.size, (255, 255, 255))
                rgba = img.convert("RGBA")
                bg.paste(rgba, mask=rgba.split()[-1])
                return bg
            return img.convert("RGB")
        if fmt == "BMP":
            return img.convert("RGB") if img.mode not in ("1", "L", "RGB") else img
        if fmt == "TIFF":
            return img.convert("RGB") if img.mode not in ("L", "RGB") else img
        if fmt == "GIF":
            return img.convert("P", palette=Image.ADAPTIVE)
        return img

    def convert_save(self):
        if not self._require():
            return
        fmt = self.conv_fmt.currentText()
        base = os.path.splitext(self.src_path)[0] if self.src_path else "image"
        save_path, _ = QFileDialog.getSaveFileName(
            self, "保存图片", base + "." + self.EXT[fmt],
            "%s (*.%s)" % (fmt, self.EXT[fmt]))
        if not save_path:
            return
        self._save(self.pil_img, fmt, self.conv_quality.value(), save_path, self.conv_status)

    def resize_save(self):
        if not self._require():
            return
        w, h = self._target_size()
        if not w or not h:
            self.r_status.setText("请填写有效的宽或高。")
            self.r_status.setStyleSheet("color: #D93025; font-family: 'PingFang SC'; font-size: 12px;")
            return
        try:
            src = self.pil_img
            if self.r_crop.isChecked():
                src = self._crop_to_aspect(src, w, h)
            resized = src.resize((w, h), Image.LANCZOS)
        except Exception as e:
            self.r_status.setText(f"缩放失败: {e}")
            self.r_status.setStyleSheet("color: #D93025; font-family: 'PingFang SC'; font-size: 12px;")
            return
        fmt = self.r_fmt.currentText()
        base = os.path.splitext(self.src_path)[0] if self.src_path else "image"
        save_path, _ = QFileDialog.getSaveFileName(
            self, "保存缩放图", f"{base}_{w}x{h}." + self.EXT[fmt],
            "%s (*.%s)" % (fmt, self.EXT[fmt]))
        if not save_path:
            return
        self._save(resized, fmt, self.r_quality.value(), save_path, self.r_status)

    def _apply_preset(self, index):
        size = self.r_preset.itemData(index)
        if not size:
            return
        w, h = size
        # Block the aspect linkage while filling both fields, otherwise the width
        # change would rewrite the preset height from the source image ratio.
        self._aspect_lock = True
        try:
            self.rw.setText(str(w))
            self.rh.setText(str(h))
        finally:
            self._aspect_lock = False
        self.r_crop.setChecked(True)
        self.r_status.setText("已选 %s，居中裁剪填充。" % self.r_preset.itemText(index))
        self.r_status.setStyleSheet("color: #666666; font-family: 'PingFang SC'; font-size: 12px;")

    @staticmethod
    def _crop_to_aspect(img, w, h):
        target = w / float(h)
        ow, oh = img.width, img.height
        if abs(ow / float(oh) - target) < 1e-3:
            return img
        if ow / float(oh) > target:
            crop_w = max(1, int(round(oh * target)))
            left = (ow - crop_w) // 2
            return img.crop((left, 0, left + crop_w, oh))
        crop_h = max(1, int(round(ow / target)))
        top = (oh - crop_h) // 2
        return img.crop((0, top, ow, top + crop_h))

    def _save(self, img, fmt, quality, save_path, status_label):
        try:
            out = self._prepare(img, fmt)
            params = {}
            if fmt in self.QUALITY_FORMATS:
                params["quality"] = quality
            if fmt == "PNG":
                params["optimize"] = True
            out.save(save_path, fmt, **params)
            size = os.path.getsize(save_path)
            status_label.setText("已保存: %s  (%s)" % (os.path.basename(save_path), self._human_size(size)))
            status_label.setStyleSheet("color: #188038; font-family: 'PingFang SC'; font-size: 12px;")
        except Exception as e:
            status_label.setText(f"保存失败: {e}")
            status_label.setStyleSheet("color: #D93025; font-family: 'PingFang SC'; font-size: 12px;")

    # ---- aspect link ----
    def _target_size(self):
        try:
            w = int(self.rw.text()) if self.rw.text().strip() else None
            h = int(self.rh.text()) if self.rh.text().strip() else None
        except ValueError:
            return None, None
        if self.pil_img:
            ow, oh = self.pil_img.width, self.pil_img.height
            if w and not h:
                h = max(1, round(w * oh / ow))
            elif h and not w:
                w = max(1, round(h * ow / oh))
        return w, h

    def _aspect_sync(self, changed):
        if not self.pil_img or self._aspect_lock or not self.keep_aspect.isChecked():
            return
        ow, oh = self.pil_img.width, self.pil_img.height
        self._aspect_lock = True
        try:
            if changed == "w":
                if self.rw.text().strip().isdigit():
                    self.rh.setText(str(max(1, round(int(self.rw.text()) * oh / ow))))
            else:
                if self.rh.text().strip().isdigit():
                    self.rw.setText(str(max(1, round(int(self.rh.text()) * ow / oh))))
        finally:
            self._aspect_lock = False

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Escape:
            self.close()


class RmbUppercaseWindow(QMainWindow):
    DIGITS = "零壹贰叁肆伍陆柒捌玖"
    SEC = ["", "万", "亿", "万亿", "亿亿", "万亿亿"]

    def __init__(self):
        super().__init__()
        self.setWindowTitle("金额大写")
        self.setGeometry(*tool_win_geometry())
        self.setStyleSheet("QMainWindow { background: #FFFFFF; }")
        self.init_ui()

    def init_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)
        layout.setContentsMargins(15, 15, 15, 10)
        layout.setSpacing(12)

        form = QGridLayout()
        form.setHorizontalSpacing(10)
        form.setVerticalSpacing(10)

        in_label = QLabel("输入金额(元)")
        in_label.setFont(QFont("PingFang SC", 12, QFont.Bold))
        in_label.setStyleSheet("color: #333333;")
        form.addWidget(in_label, 0, 0)

        self.amount_edit = QLineEdit()
        self.amount_edit.setPlaceholderText("如 1234.56 或 1,234,000 (支持负数)")
        self.amount_edit.setStyleSheet("""
            QLineEdit { border: 1px solid #D0D0D0; border-radius: 4px; padding: 6px 8px;
                font-family: "Menlo", "Consolas", monospace; font-size: 13px; }
            QLineEdit:focus { border-color: #1A73E8; }
        """)
        self.amount_edit.textChanged.connect(self.convert)
        form.addWidget(self.amount_edit, 0, 1)

        clear_btn = QPushButton("清空")
        clear_btn.setFixedSize(70, 30)
        clear_btn.setCursor(QCursor(Qt.PointingHandCursor))
        clear_btn.setStyleSheet("""
            QPushButton { color: #333333; background: #F0F0F0; border: 1px solid #D0D0D0; border-radius: 4px; font-size: 12px; }
            QPushButton:hover { background: #E0E0E0; }
        """)
        clear_btn.clicked.connect(self.do_clear)
        form.addWidget(clear_btn, 0, 2)

        layout.addLayout(form)

        self.status_label = QLabel("输入数字金额，自动转换为中文大写(人民币)。")
        self.status_label.setFont(QFont("PingFang SC", 11))
        self.status_label.setStyleSheet("color: #999999;")
        layout.addWidget(self.status_label)

        out_label = QLabel("中文大写")
        out_label.setFont(QFont("PingFang SC", 12, QFont.Bold))
        out_label.setStyleSheet("color: #333333;")
        layout.addWidget(out_label)

        row = QHBoxLayout()
        self.result_edit = QLineEdit()
        self.result_edit.setReadOnly(True)
        self.result_edit.setStyleSheet("""
            QLineEdit { border: 1px solid #D0D0D0; border-radius: 4px; padding: 8px 10px;
                font-family: "PingFang SC", "Microsoft YaHei"; font-size: 16px; color: #1A73E8; background: #FAFAFA; }
        """)
        row.addWidget(self.result_edit, 1)

        copy_btn = QPushButton("复制")
        copy_btn.setFixedSize(70, 34)
        copy_btn.setCursor(QCursor(Qt.PointingHandCursor))
        copy_btn.setStyleSheet("""
            QPushButton { color: #FFFFFF; background: #1A73E8; border: none; border-radius: 4px; font-size: 12px; }
            QPushButton:hover { background: #1557B0; }
        """)
        copy_btn.clicked.connect(self.do_copy)
        row.addWidget(copy_btn)
        layout.addLayout(row)
        layout.addStretch()

    def set_status(self, text, ok=True):
        self.status_label.setText(text)
        self.status_label.setStyleSheet("color: %s; font-size: 11px;" % ("#188038" if ok else "#D93025"))

    def do_clear(self):
        self.amount_edit.blockSignals(True)
        self.amount_edit.clear()
        self.amount_edit.blockSignals(False)
        self.result_edit.setText("")
        self.status_label.setText("输入数字金额，自动转换为中文大写(人民币)。")
        self.status_label.setStyleSheet("color: #999999; font-size: 11px;")

    def do_copy(self):
        text = self.result_edit.text()
        if text:
            QApplication.clipboard().setText(text)
            self.set_status("已复制到剪贴板", ok=True)

    def _group4(self, g):
        units = ["", "拾", "佰", "仟"]
        res = ""
        zero = False
        for pos in range(3, -1, -1):
            digit = (g // (10 ** pos)) % 10
            if digit == 0:
                if res:
                    zero = True
            else:
                if zero:
                    res += "零"
                    zero = False
                res += self.DIGITS[digit] + units[pos]
        return res

    def _int_to_cn(self, num):
        if num == 0:
            return "零"
        groups = []
        while num > 0:
            groups.append(num % 10000)
            num //= 10000
        out = ""
        for i in range(len(groups) - 1, -1, -1):
            g = groups[i]
            if g == 0:
                continue
            if out and g < 1000:
                out += "零"
            out += self._group4(g) + self.SEC[i]
        return out

    def convert(self):
        s = self.amount_edit.text().strip().replace(",", "").replace("，", "")
        if not s:
            self.result_edit.setText("")
            self.status_label.setText("输入数字金额，自动转换为中文大写(人民币)。")
            self.status_label.setStyleSheet("color: #999999; font-size: 11px;")
            return
        neg = s.startswith("-")
        if neg:
            s = s[1:]
        if not re.match(r"^\d*\.?\d+$", s):
            self.result_edit.setText("")
            self.set_status("请输入合法的数字金额", ok=False)
            return
        try:
            val = decimal.Decimal(s).quantize(decimal.Decimal("0.01"), rounding=decimal.ROUND_HALF_UP)
        except decimal.InvalidOperation:
            self.set_status("数值超出范围", ok=False)
            return
        int_part = int(val)
        frac = int((val - int_part) * 100)
        jiao, fen = frac // 10, frac % 10
        if len(str(int_part)) > 20:
            self.set_status("整数部分过大(最多支持到万亿亿)", ok=False)
            return

        if int_part == 0 and frac == 0:
            result = "零元整"
        else:
            parts = []
            if int_part > 0:
                parts.append(self._int_to_cn(int_part) + "元")
            if jiao == 0 and fen == 0:
                parts.append("整")
            else:
                if jiao > 0:
                    parts.append(self.DIGITS[jiao] + "角")
                elif int_part > 0:
                    parts.append("零")
                if fen > 0:
                    parts.append(self.DIGITS[fen] + "分")
            result = "".join(parts)
        if neg and result != "零元整":
            result = "负" + result
        self.result_edit.setText(result)
        self.set_status("转换成功", ok=True)

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Escape:
            self.close()


class RomanNumeralWindow(QMainWindow):
    VALS = [1000, 900, 500, 400, 100, 90, 50, 40, 10, 9, 5, 4, 1]
    SYMS = ["M", "CM", "D", "CD", "C", "XC", "L", "XL", "X", "IX", "V", "IV", "I"]
    CHAR = {"I": 1, "V": 5, "X": 10, "L": 50, "C": 100, "D": 500, "M": 1000}

    def __init__(self):
        super().__init__()
        self.setWindowTitle("罗马数字转换")
        self.setGeometry(*tool_win_geometry())
        self.setStyleSheet("QMainWindow { background: #FFFFFF; }")
        self.init_ui()

    def init_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)
        layout.setContentsMargins(15, 15, 15, 10)
        layout.setSpacing(12)

        form = QGridLayout()
        form.setHorizontalSpacing(10)
        form.setVerticalSpacing(10)

        in_label = QLabel("输入")
        in_label.setFont(QFont("PingFang SC", 12, QFont.Bold))
        in_label.setStyleSheet("color: #333333;")
        form.addWidget(in_label, 0, 0)

        self.input_edit = QLineEdit()
        self.input_edit.setPlaceholderText("阿拉伯数字(1-3999) 或 罗马数字,如 MCMXCIV")
        self.input_edit.setStyleSheet("""
            QLineEdit { border: 1px solid #D0D0D0; border-radius: 4px; padding: 6px 8px;
                font-family: "Menlo", "Consolas", monospace; font-size: 13px; }
            QLineEdit:focus { border-color: #1A73E8; }
        """)
        self.input_edit.textChanged.connect(self.convert)
        form.addWidget(self.input_edit, 0, 1)

        clear_btn = QPushButton("清空")
        clear_btn.setFixedSize(70, 30)
        clear_btn.setCursor(QCursor(Qt.PointingHandCursor))
        clear_btn.setStyleSheet("""
            QPushButton { color: #333333; background: #F0F0F0; border: 1px solid #D0D0D0; border-radius: 4px; font-size: 12px; }
            QPushButton:hover { background: #E0E0E0; }
        """)
        clear_btn.clicked.connect(self.do_clear)
        form.addWidget(clear_btn, 0, 2)
        layout.addLayout(form)

        self.status_label = QLabel("自动识别输入方向：数字转罗马，或罗马转数字。")
        self.status_label.setFont(QFont("PingFang SC", 11))
        self.status_label.setStyleSheet("color: #999999;")
        layout.addWidget(self.status_label)

        self.arab_edit, arab_row = self._result_row("阿拉伯数字")
        layout.addLayout(arab_row)
        self.roman_edit, roman_row = self._result_row("罗马数字")
        layout.addLayout(roman_row)
        layout.addStretch()

    def _result_row(self, title):
        box = QVBoxLayout()
        lab = QLabel(title)
        lab.setFont(QFont("PingFang SC", 11, QFont.Bold))
        lab.setStyleSheet("color: #333333;")
        box.addWidget(lab)
        row = QHBoxLayout()
        edit = QLineEdit()
        edit.setReadOnly(True)
        edit.setStyleSheet("""
            QLineEdit { border: 1px solid #D0D0D0; border-radius: 4px; padding: 6px 8px;
                font-family: "Menlo", "Consolas", monospace; font-size: 14px; color: #1A73E8; background: #FAFAFA; }
        """)
        row.addWidget(edit, 1)
        btn = QPushButton("复制")
        btn.setFixedSize(70, 32)
        btn.setCursor(QCursor(Qt.PointingHandCursor))
        btn.setStyleSheet("""
            QPushButton { color: #FFFFFF; background: #1A73E8; border: none; border-radius: 4px; font-size: 12px; }
            QPushButton:hover { background: #1557B0; }
        """)
        btn.clicked.connect(lambda _=False, e=edit: self._copy(e))
        row.addWidget(btn)
        box.addLayout(row)
        return edit, box

    def _copy(self, edit):
        text = edit.text()
        if text:
            QApplication.clipboard().setText(text)
            self.set_status("已复制到剪贴板", ok=True)

    def set_status(self, text, ok=True):
        self.status_label.setText(text)
        self.status_label.setStyleSheet("color: %s; font-size: 11px;" % ("#188038" if ok else "#D93025"))

    def do_clear(self):
        self.input_edit.blockSignals(True)
        self.input_edit.clear()
        self.input_edit.blockSignals(False)
        self.arab_edit.setText("")
        self.roman_edit.setText("")
        self.status_label.setText("自动识别输入方向：数字转罗马，或罗马转数字。")
        self.status_label.setStyleSheet("color: #999999; font-size: 11px;")

    def to_roman(self, num):
        out = ""
        for v, sym in zip(self.VALS, self.SYMS):
            while num >= v:
                out += sym
                num -= v
        return out

    def roman_to_int(self, s):
        total = 0
        prev = 0
        for ch in reversed(s):
            v = self.CHAR.get(ch)
            if v is None:
                return None
            if v < prev:
                total -= v
            else:
                total += v
                prev = v
        return total

    def convert(self):
        raw = self.input_edit.text().strip()
        if not raw:
            self.arab_edit.setText("")
            self.roman_edit.setText("")
            self.status_label.setText("自动识别输入方向：数字转罗马，或罗马转数字。")
            self.status_label.setStyleSheet("color: #999999; font-size: 11px;")
            return
        if raw.isdigit():
            n = int(raw)
            if n < 1 or n > 3999:
                self.arab_edit.setText("")
                self.roman_edit.setText("")
                self.set_status("数字需在 1-3999 之间(罗马数字标准范围)", ok=False)
                return
            self.arab_edit.setText(str(n))
            self.roman_edit.setText(self.to_roman(n))
            self.set_status("数字 → 罗马", ok=True)
        else:
            up = raw.upper().replace(" ", "")
            if any(c not in self.CHAR for c in up):
                self.arab_edit.setText("")
                self.roman_edit.setText("")
                self.set_status("含非法字符，罗马数字仅由 I V X L C D M 组成", ok=False)
                return
            n = self.roman_to_int(up)
            if n is None or n < 1 or n > 3999:
                self.arab_edit.setText("")
                self.roman_edit.setText("")
                self.set_status("无法转换为有效罗马数字(范围 1-3999)", ok=False)
                return
            canonical = self.to_roman(n)
            self.arab_edit.setText(str(n))
            self.roman_edit.setText(canonical)
            if canonical != up:
                self.set_status("罗马 → 数字 (%s 非标准写法，规范为 %s)" % (raw.upper(), canonical), ok=True)
            else:
                self.set_status("罗马 → 数字", ok=True)

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Escape:
            self.close()


class ScreenPickOverlay(QWidget):
    """全屏透明取色罩：跟随鼠标的放大镜 loupe。C 复制并退出、X 切换 HEX/RGB、左键/右键/ESC 退出。
    复制只进剪贴板，复制后放大镜消失，不弹出任何应用窗口。"""

    copied = pyqtSignal(QColor)
    closed = pyqtSignal()
    SRC = 25          # 采样边长（奇数，中心即光标像素）
    ZOOM = 10         # 放大倍数
    OFFSET = 28       # loupe 相对光标的偏移，避免采样到自身

    def __init__(self):
        # 普通窗口 + WA_ShowWithoutActivating + AppKit 抬层级：罩在最前但不切换前台应用，
        # 被取色的应用保持原样。不用 showFullScreen()（原生全屏 Space 切换会黑屏）。
        super().__init__(None, Qt.Window | Qt.FramelessWindowHint |
                         Qt.WindowStaysOnTopHint)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setMouseTracking(True)
        self.setCursor(Qt.CrossCursor)
        self._pos = QCursor.pos()
        self._center = QColor("#FFFFFF")
        self._hint = ""
        self._prev_pid = None
        self._format = "HEX"
        self._key_prev = {"esc": False, "c": False, "x": False, "lmb": False, "rmb": False}
        self._cg = None
        # 不抢焦点，故 ESC/C/X 用 HID 键态轮询读取（无需辅助功能权限）
        self._key_timer = QTimer(self)
        self._key_timer.setInterval(40)
        self._key_timer.timeout.connect(self._poll_keys)

    def start(self):
        self._pos = QCursor.pos()
        self._prev_pid = _mac_frontmost_pid()
        self._key_prev = {"esc": False, "c": False, "x": False, "lmb": False, "rmb": False}
        if platform.system() == "Windows":
            self._key_prev = {
                key: bool(ctypes.windll.user32.GetAsyncKeyState(vk) & 0x8000)
                for key, vk in (("esc", 0x1B), ("c", 0x43), ("x", 0x58),
                                ("lmb", 0x01), ("rmb", 0x02))
            }
        geo = QRect()
        for s in QApplication.screens():
            geo = geo.united(s.geometry())
        if geo.isNull():
            geo = QApplication.primaryScreen().geometry()
        self.setGeometry(geo)
        # 只 show()（WA_ShowWithoutActivating）；raise_/activateWindow/setFocus/
        # makeKeyAndOrderFront 都会把本应用切到前台、挤掉被取色的应用，一律不用。
        self.show()
        if _mac_is_cocoa():
            try:
                _mac_picker_nonactivating(self)
            except Exception:
                pass
        self._key_timer.start()
        self.update()

    def _poll_keys(self):
        # 半透明置顶窗在 Windows 上常收不到 hover 的 mouseMoveEvent，
        # 这里借定时器主动读取光标位置，保证放大镜始终跟随鼠标移动。
        pos = QCursor.pos()
        if pos != self._pos:
            self._pos = pos
            self.update()
        try:
            if platform.system() == "Darwin":
                if self._cg is None:
                    from ctypes.util import find_library
                    self._cg = ctypes.cdll.LoadLibrary(find_library("CoreGraphics"))
                    self._cg.CGEventSourceKeyState.restype = ctypes.c_bool
                    self._cg.CGEventSourceKeyState.argtypes = [
                        ctypes.c_int, ctypes.c_uint16]
                # kCGEventSourceStateHIDSystemState=1; kVK_Escape=53, C=8, X=7
                state = {"esc": self._cg.CGEventSourceKeyState(1, 53),
                         "c": self._cg.CGEventSourceKeyState(1, 8),
                         "x": self._cg.CGEventSourceKeyState(1, 7)}
            elif platform.system() == "Windows":
                g = ctypes.windll.user32.GetAsyncKeyState
                state = {"esc": bool(g(0x1B) & 0x8000),
                         "c": bool(g(0x43) & 0x8000),
                         "x": bool(g(0x58) & 0x8000),
                         "lmb": bool(g(0x01) & 0x8000),
                         "rmb": bool(g(0x02) & 0x8000)}
            else:
                return
            for key, pressed in state.items():
                rising = pressed and not self._key_prev[key]
                self._key_prev[key] = pressed
                if not rising:
                    continue
                if key == "esc":
                    self.close()
                    return
                elif key == "c":
                    self._copy_current()
                    return
                elif key == "x":
                    self._toggle_format()
                elif key in ("lmb", "rmb"):
                    self.close()
                    return
        except Exception:
            write_startup_log("屏幕取色输入读取失败：\n" + traceback.format_exc())
            self.close()

    def _format_value(self, fmt):
        r, g, b, _ = self._center.getRgb()
        if fmt == "HEX":
            return self._center.name().upper()
        return "rgb(%d, %d, %d)" % (r, g, b)

    def _copy_current(self):
        text = self._format_value(self._format)
        QApplication.clipboard().setText(text)
        self.copied.emit(QColor(self._center))
        # 复制即退出取色：放大镜消失，owner 静默不弹窗
        self.close()

    def _toggle_format(self):
        self._format = "RGB" if self._format == "HEX" else "HEX"
        self.update()

    def mouseMoveEvent(self, event):
        self._pos = event.globalPos()
        self.update()

    def mousePressEvent(self, event):
        # 左键/右键都退出；复制改由 C 键触发，不再弹窗
        if event.button() in (Qt.LeftButton, Qt.RightButton):
            self.close()

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Escape:
            self.close()
        elif event.key() == Qt.Key_C:
            self._copy_current()
        elif event.key() == Qt.Key_X:
            self._toggle_format()
        else:
            super().keyPressEvent(event)

    def closeEvent(self, event):
        self._key_timer.stop()
        # 退出时把前台交还给取色前的应用，不让它退到后台
        if self._prev_pid:
            _mac_reactivate(self._prev_pid)
        self.closed.emit()
        super().closeEvent(event)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        screen = QApplication.screenAt(self._pos) or QApplication.primaryScreen()
        geo = screen.geometry()
        half = self.SRC // 2
        # grabWindow 坐标空间各平台不同：macOS 用逻辑坐标，Windows 缩放≠100% 用物理像素；
        # 统一减去屏幕原点以支持多显示器（副屏原点可能非 0,0）。
        dpr = screen.devicePixelRatio()
        local = self._pos - geo.topLeft()
        if platform.system() == "Darwin":
            px, py = local.x(), local.y()
        else:
            px = int(round(local.x() * dpr))
            py = int(round(local.y() * dpr))
        grab = screen.grabWindow(0, px - half, py - half, self.SRC, self.SRC)
        grab.setDevicePixelRatio(1.0)
        loupe = self.SRC * self.ZOOM
        # loupe 位置：光标右下，夹在屏幕内
        lx = min(max(self._pos.x() + self.OFFSET, geo.x()), geo.right() - loupe - 8)
        ly = min(max(self._pos.y() + self.OFFSET, geo.y()), geo.bottom() - loupe - 76)
        box = QRect(lx, ly, loupe, loupe)

        if grab.isNull():
            self._hint = "无法读取屏幕：请在系统隐私设置中授予屏幕录制权限"
            painter.setPen(Qt.NoPen)
            painter.setBrush(QColor(255, 255, 255, 235))
            painter.drawRoundedRect(box, 6, 6)
            painter.setPen(QColor("#D93025"))
            painter.setFont(QFont("PingFang SC", 11))
            painter.drawText(box.adjusted(12, 12, -12, -12),
                             Qt.AlignCenter | Qt.TextWordWrap, self._hint)
            painter.end()
            return

        img = grab.toImage()
        self._center = img.pixelColor(img.width() // 2, img.height() // 2)
        mag = img.scaled(loupe, loupe, Qt.IgnoreAspectRatio, Qt.FastTransformation)
        painter.drawImage(box, mag)

        # 像素网格
        painter.setPen(QColor(255, 255, 255, 40))
        for i in range(1, self.SRC):
            painter.drawLine(box.x() + i * self.ZOOM, box.y(),
                             box.x() + i * self.ZOOM, box.bottom())
            painter.drawLine(box.x(), box.y() + i * self.ZOOM,
                             box.right(), box.y() + i * self.ZOOM)
        # 中心像素高亮 + 十字
        cx = box.x() + half * self.ZOOM
        cy = box.y() + half * self.ZOOM
        painter.setPen(QPen(QColor("#FFFFFF"), 2))
        painter.drawRect(cx, cy, self.ZOOM, self.ZOOM)
        painter.setPen(QPen(QColor("#000000"), 1))
        painter.drawRect(cx - 1, cy - 1, self.ZOOM + 2, self.ZOOM + 2)
        # 外框
        painter.setPen(QPen(QColor("#1A73E8"), 2))
        painter.drawRoundedRect(box.adjusted(-1, -1, 1, 1), 6, 6)

        # 信息条：色块 + 当前格式值 / 另一格式 / 按键提示（三行，避免重叠）
        info = QRect(box.x(), box.bottom() + 6, loupe, 64)
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor(255, 255, 255, 235))
        painter.drawRoundedRect(info, 6, 6)
        painter.setBrush(self._center)
        painter.setPen(QPen(QColor("#D0D0D0"), 1))
        painter.drawRoundedRect(info.x() + 8, info.y() + 12, 40, 40, 4, 4)
        other = "RGB" if self._format == "HEX" else "HEX"
        painter.setPen(QColor("#1F2328"))
        painter.setFont(QFont("Menlo", 12, QFont.Bold))
        painter.drawText(info.x() + 56, info.y() + 22, self._format_value(self._format))
        painter.setFont(QFont("Menlo", 10))
        painter.setPen(QColor("#57606A"))
        painter.drawText(info.x() + 56, info.y() + 38, self._format_value(other))
        painter.setFont(QFont("PingFang SC", 9))
        painter.setPen(QColor("#8B949E"))
        painter.drawText(info.x() + 56, info.y() + 54, "C 复制并退出 · X 切换 · 左键/ESC 退出")
        painter.end()


class _MonitorRect(ctypes.Structure):
    _fields_ = [("left", ctypes.c_long), ("top", ctypes.c_long),
                ("right", ctypes.c_long), ("bottom", ctypes.c_long)]


class _MonitorInfoEx(ctypes.Structure):
    _fields_ = [("cbSize", ctypes.c_ulong), ("rcMonitor", _MonitorRect),
                ("rcWork", _MonitorRect), ("dwFlags", ctypes.c_ulong),
                ("szDevice", ctypes.c_wchar * 32)]


def windows_monitors():
    """列出每块显示器的物理矩形（虚拟桌面坐标）：[(设备名, (x, y, w, h))]。

    QScreen.geometry() 是 Qt 的逻辑坐标，跟这里的物理矩形不一定一致（缩放屏），
    所以只拿设备名去配对，尺寸交给调用方做等比换算。
    """
    user32 = ctypes.windll.user32
    result = []
    callback_type = ctypes.WINFUNCTYPE(ctypes.c_int, ctypes.c_ulong, ctypes.c_ulong,
                                       ctypes.POINTER(_MonitorRect), ctypes.c_void_p)

    def collect(hmonitor, hdc, lprc, data):
        info = _MonitorInfoEx()
        info.cbSize = ctypes.sizeof(_MonitorInfoEx)
        if user32.GetMonitorInfoW(hmonitor, ctypes.byref(info)):
            rect = info.rcMonitor
            result.append((info.szDevice or "",
                           (rect.left, rect.top,
                            rect.right - rect.left, rect.bottom - rect.top)))
        return 1

    user32.EnumDisplayMonitors(0, None, callback_type(collect), 0)
    return result


def _grab_monitor(rect):
    """按显示器物理矩形抓一块桌面，返回 QPixmap（物理像素，未设 dpr）。

    Windows 上 QScreen.grabWindow(0) 不可靠：多显示器时经常只给回主屏的内容，
    副屏直接是空的，于是整个截图只能截主屏。改从桌面 DC 按显示器矩形取图。
    """
    from PIL import ImageGrab
    x, y, width, height = rect
    if width <= 0 or height <= 0:
        return None
    image = ImageGrab.grab(bbox=(x, y, x + width, y + height), all_screens=True)
    if image is None:
        return None
    image = image.convert("RGB")
    data = image.tobytes("raw", "RGB")
    qimage = QImage(data, image.width, image.height, image.width * 3, QImage.Format_RGB888)
    return QPixmap.fromImage(qimage.copy())


def capture_desktop():
    if platform.system() == "Darwin":
        from ctypes.util import find_library
        cg = ctypes.cdll.LoadLibrary(find_library("CoreGraphics"))
        if hasattr(cg, "CGPreflightScreenCaptureAccess"):
            cg.CGPreflightScreenCaptureAccess.restype = ctypes.c_bool
            if not cg.CGPreflightScreenCaptureAccess():
                # ad-hoc 签名每次发版 cdhash 都会变，旧授权记录可能对新包失效
                # （系统设置里开关看着是开的，实际仍被拒）。主动请求一次可把授权
                # 落到当前这个包上，并弹出系统原生授权框。
                if hasattr(cg, "CGRequestScreenCaptureAccess"):
                    cg.CGRequestScreenCaptureAccess.restype = ctypes.c_bool
                    cg.CGRequestScreenCaptureAccess()
                raise ValueError("请在系统设置 → 隐私与安全性 → 屏幕录制中授权工具箱后重启应用；"
                                 "若开关已开启仍提示，请先关闭再开启（或移除后重新添加）再重启")
    screens = QApplication.screens()
    geometry = QRect()
    for screen in screens:
        geometry = geometry.united(screen.geometry())
    dpr = max(screen.devicePixelRatio() for screen in screens)
    desktop = QPixmap(round(geometry.width() * dpr), round(geometry.height() * dpr))
    desktop.setDevicePixelRatio(dpr)
    desktop.fill(Qt.black)
    # 先把每块显示器单独抓下来，避免 Qt 在多屏时把内容全画成主屏
    monitors = {}
    if platform.system() == "Windows":
        try:
            for device, rect in windows_monitors():
                grabbed = _grab_monitor(rect)
                if grabbed is not None and not grabbed.isNull():
                    monitors[(device or "").lower()] = grabbed
        except Exception:
            monitors = {}
    missing = 0
    painter = QPainter(desktop)
    try:
        for screen in screens:
            target = screen.geometry().translated(-geometry.topLeft())
            grabbed = monitors.get((screen.name() or "").lower())
            if grabbed is not None:
                # 物理像素图按 Qt 逻辑矩形铺，缩放屏（dpr≠1）也能对齐
                grabbed.setDevicePixelRatio(grabbed.width() / max(1, target.width()))
                painter.drawPixmap(target, grabbed)
                continue
            image = screen.grabWindow(0)
            if image.isNull():
                missing += 1
                continue
            painter.drawPixmap(target, image)
    finally:
        painter.end()
    if missing >= len(screens):
        raise ValueError("无法读取屏幕，请检查系统的屏幕录制权限")
    return desktop, geometry


def scroll_screen_at(point, notches):
    """在屏幕指定位置模拟鼠标滚轮（notches 为格数，可为小数，正数向下滚动）。

    Windows 上系统「一次滚 N 行」时一格就有 200 px 甚至更多，
    长截图要能发不满一格的滚动量，否则短选区第一步就会把重叠冲掉。
    """
    if not notches:
        return
    system = platform.system()
    try:
        if system == "Windows":
            delta = int(round(120 * float(notches)))
            if delta == 0:
                return
            user32 = ctypes.windll.user32
            user32.SetCursorPos(int(point.x()), int(point.y()))
            user32.mouse_event(0x0800, 0, 0, -delta, 0)
        elif system == "Darwin":
            from ctypes.util import find_library
            cg = ctypes.cdll.LoadLibrary(find_library("CoreGraphics"))

            class CGPoint(ctypes.Structure):
                _fields_ = [("x", ctypes.c_double), ("y", ctypes.c_double)]

            cg.CGWarpMouseCursorPosition.argtypes = [CGPoint]
            cg.CGWarpMouseCursorPosition(CGPoint(float(point.x()), float(point.y())))
            # CGEventCreateScrollWheelEvent 是可变参数函数，ctypes 在 Apple Silicon
            # 上无法正确传递可变参（滚轮量会读到栈上垃圾值），改用非可变的
            # CGEventCreate + CGEventSetType + CGEventSetIntegerValueField 组合。
            cg.CGEventSourceCreate.restype = ctypes.c_void_p
            cg.CGEventSourceCreate.argtypes = [ctypes.c_uint32]
            cg.CGEventCreate.restype = ctypes.c_void_p
            cg.CGEventCreate.argtypes = [ctypes.c_void_p]
            cg.CGEventSetType.argtypes = [ctypes.c_void_p, ctypes.c_uint32]
            cg.CGEventSetIntegerValueField.argtypes = [ctypes.c_void_p, ctypes.c_uint32, ctypes.c_int64]
            cg.CGEventSetLocation.argtypes = [ctypes.c_void_p, CGPoint]
            cg.CGEventPost.argtypes = [ctypes.c_uint32, ctypes.c_void_p]
            cg.CFRelease.argtypes = [ctypes.c_void_p]
            # 用 HID 事件源，事件才像真的滚轮/触控板输入
            source = cg.CGEventSourceCreate(1)  # kCGEventSourceStateHIDSystemState
            event = cg.CGEventCreate(source)
            if event:
                cg.CGEventSetType(event, 22)  # kCGEventScrollWheel
                # 关键：滚轮事件不带坐标时系统按 (0,0) 派发，光标下的窗口收不到，
                # 于是「滚了但页面没动」，长截图只能抓到 1 帧。
                cg.CGEventSetLocation(event, CGPoint(float(point.x()), float(point.y())))
                # 伪装成「鼠标滚轮」而不是触控板：
                # - isContinuous=0 不会触发系统惯性，滚动量不会忽大忽小
                # - 行增量 + 定点增量一起给，AppKit 各控件都认
                cg.CGEventSetIntegerValueField(event, 88, 0)  # kCGScrollWheelEventIsContinuous
                ticks = int(round(float(notches)))
                if ticks == 0:
                    # mac 只认整数单位，小数格数凑成至少 1 个单位，别变成「滚了但没动」
                    ticks = 1 if notches > 0 else -1
                cg.CGEventSetIntegerValueField(event, 11, -ticks)             # kCGScrollWheelEventDeltaAxis1
                cg.CGEventSetIntegerValueField(event, 93, -ticks * 65536)     # kCGScrollWheelEventFixedPtDeltaAxis1
                cg.CGEventPost(0, event)
                cg.CFRelease(event)
            if source:
                cg.CFRelease(source)
    except (OSError, AttributeError, ValueError):
        pass


def save_screenshot(parent, image):
    name = "截图_%s.png" % datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    path, _ = QFileDialog.getSaveFileName(parent, "保存截图", name, "PNG 图片 (*.png)")
    if not path:
        return False
    if not image.save(path, "PNG"):
        QMessageBox.warning(parent, "保存失败", "无法写入图片，请检查文件路径与权限")
        return False
    return True


class OcrRuntimeDownloadWorker(QThread):
    """下载并解压离线 OCR 运行时（在后台线程里做，界面走进度条）。"""

    progress = pyqtSignal(int, int)
    status = pyqtSignal(str)
    ready = pyqtSignal(str)
    failed = pyqtSignal(str)

    def __init__(self, info, parent=None):
        super().__init__(parent)
        self.info = info
        self.cancelled = threading.Event()

    def cancel(self):
        self.cancelled.set()

    def run(self):
        staging = None
        try:
            root = ocr_runtime_root()
            os.makedirs(root, exist_ok=True)
            version = self.info.get("version") or "current"
            staging = tempfile.mkdtemp(prefix=".download-", dir=root)
            archive = os.path.join(staging, "runtime.zip")
            self.status.emit("正在下载离线识别引擎…")
            self._download(archive)
            if self.cancelled.is_set():
                raise InterruptedError
            expected = (self.info.get("sha256") or "").lower()
            if expected and file_sha256(archive) != expected:
                raise ValueError("下载文件校验失败，请重试。")
            self.status.emit("正在解压离线识别引擎…")
            unpacked = os.path.join(staging, "unpacked")
            extract_runtime_zip(archive, unpacked)
            os.remove(archive)
            # 压缩包是按某个 Python 版本编译的，先确认里面的 .pyd/.so 与实际解释器
            # ABI 一致，别装下去等识别时才报「No module named 'xxx._xxx'」
            mismatch = ocr_runtime_mismatch(unpacked)
            if mismatch:
                raise ValueError(
                    "运行库与当前 Python %d.%d 不匹配（压缩包里是 %s 构建的）。\n"
                    "请改用系统 OCR，或稍后重试——若持续出现，说明发布端还没提供该 Python 版本的运行库。"
                    % (sys.version_info[0], sys.version_info[1], " / ".join(mismatch)))
            marker = {"version": version,
                      "python": "%d.%d" % sys.version_info[:2],
                      "platform": "macos" if platform.system() == "Darwin" else "windows"}
            with open(os.path.join(unpacked, "runtime.json"), "w", encoding="utf-8") as file:
                json.dump(marker, file)
            if self.cancelled.is_set():
                raise InterruptedError
            target = os.path.join(root, version)
            shutil.rmtree(target, ignore_errors=True)
            os.replace(unpacked, target)
            # 同目录下的旧版本一并删掉，避免用户目录越占越大
            for name in os.listdir(root):
                if name != version and not name.startswith("."):
                    shutil.rmtree(os.path.join(root, name), ignore_errors=True)
            self.ready.emit(target)
        except InterruptedError:
            pass
        except Exception as exc:  # 网络/磁盘/压缩包异常统一提示，不影响其他功能
            if not self.cancelled.is_set():
                self.failed.emit(str(exc)[:300])
        finally:
            if staging:
                shutil.rmtree(staging, ignore_errors=True)

    def _download(self, path):
        request = urllib.request.Request(self.info["url"], headers={
            "User-Agent": "Toolbox/" + APP_VERSION,
            "Accept": "application/zip, application/octet-stream"})
        opener = urllib.request.build_opener(
            UpdateRedirectHandler(), urllib.request.HTTPSHandler(context=https_context()))
        with opener.open(request, timeout=20) as response, open(path, "wb") as output:
            validate_update_url(response.geturl())
            try:
                total = int(response.headers.get("Content-Length") or 0)
            except (TypeError, ValueError):
                total = 0
            if total <= 0:
                total = int(self.info.get("size") or 0)
            limit = 512 * 1024 * 1024
            received, last_progress = 0, 0.0
            self.progress.emit(0, total)
            while True:
                if self.cancelled.is_set():
                    raise InterruptedError
                chunk = response.read(256 * 1024)
                if not chunk:
                    break
                received += len(chunk)
                if received > limit:
                    raise ValueError("下载内容超出大小限制。")
                output.write(chunk)
                if time.monotonic() - last_progress >= 0.1:
                    self.progress.emit(received, total)
                    last_progress = time.monotonic()
            self.progress.emit(received, total)
            if total and received < total:
                raise ValueError("下载不完整，请重试。")


_ocr_runtime_prompted = False  # 本次运行里是否已向用户弹过下载询问


def ensure_ocr_runtime(parent=None, force=False):
    """由设置页「下载引擎」按钮调用：下载本地 OCR 运行时并返回是否就绪。

    截图识别过程不会调用这里，缺运行库时只提示用户回设置页下载。
    """
    global _ocr_runtime_prompted
    if rapidocr_available():
        return True
    if _ocr_runtime_prompted and not force:
        return False
    answer = QMessageBox.question(
        parent, "下载离线识别引擎",
        "本地离线文字识别需要先下载运行库（约 100 MB，只需一次）。\n"
        "下载后断网也能识别。\n\n现在下载吗？",
        QMessageBox.Yes | QMessageBox.No, QMessageBox.Yes)
    if answer != QMessageBox.Yes:
        _ocr_runtime_prompted = True
        return False
    info, error = None, ""
    QApplication.setOverrideCursor(Qt.WaitCursor)
    try:
        info = fetch_ocr_runtime_info()
    except Exception as exc:  # 断网、服务器无该文件等
        error = str(exc)[:200]
    finally:
        QApplication.restoreOverrideCursor()
    if info is None:
        QMessageBox.warning(parent, "无法下载离线识别引擎",
                            "获取下载地址失败：%s\n请稍后重试。" % error)
        return False
    dialog = QProgressDialog("正在准备下载…", "取消", 0, 100, parent)
    dialog.setWindowTitle("下载离线识别引擎")
    dialog.setWindowModality(Qt.WindowModal)
    dialog.setMinimumDuration(0)
    dialog.setAutoClose(False)
    dialog.setAutoReset(False)
    dialog.setValue(0)
    worker = OcrRuntimeDownloadWorker(info, parent)
    state = {"ok": False, "error": ""}

    def on_progress(received, total):
        if total <= 0:
            return
        dialog.setMaximum(total)
        dialog.setValue(min(received, total))
        dialog.setLabelText("正在下载离线识别引擎… %.1f / %.1f MB"
                            % (received / 1048576.0, total / 1048576.0))

    def on_ready(_path):
        state["ok"] = True
        dialog.reset()
        dialog.accept()

    def on_failed(message):
        state["error"] = message
        dialog.reset()
        dialog.accept()

    def on_cancel():
        state["error"] = "已取消下载。"
        worker.cancel()

    worker.progress.connect(on_progress)
    worker.status.connect(dialog.setLabelText)
    worker.ready.connect(on_ready)
    worker.failed.connect(on_failed)
    dialog.canceled.connect(on_cancel)
    worker.start()
    try:
        dialog.exec_()
    finally:
        if worker.isRunning():
            worker.cancel()
        # 取消后最多再等一次 socket 超时（20 秒），避免线程还在跑就析构
        worker.wait(20000)
        dialog.reset()
    if not state["ok"]:
        if state["error"] and state["error"] != "已取消下载。":
            QMessageBox.warning(parent, "离线识别引擎下载失败",
                                "%s\n\n可稍后重试，或在设置里改用系统 OCR。" % state["error"])
        return False
    reset_ocr_runtime_cache()
    importlib.invalidate_caches()
    if not rapidocr_available():
        QMessageBox.warning(parent, "离线识别引擎不可用",
                            ocr_runtime_abi_issue() or "运行库已下载，但当前环境加载失败，请检查后重试。")
        return False
    return True


def warm_rapidocr():
    """后台预热引擎，避免第一次识别多等初始化时间。"""
    write_startup_log("warm_rapidocr 线程开始")
    try:
        rapidocr_engine()
        write_startup_log("本地 OCR 预热完成")
    except Exception as exc:
        # 预热失败不影响使用（识别时会重新尝试并回退系统 OCR），但写进日志便于排查
        write_startup_log("本地 OCR 预热失败：%s: %s" % (type(exc).__name__, exc))


class ScreenshotOcrWorker(QThread):
    """截图所选区域文字识别，返回带词框的版面结果。

    普通识别按设置里选定的引擎执行；``translate=True`` 时走翻译专用链路：
    先本地 OCR（设置里选的优先），拿不到文字再由大模型直接读图兜底。
    """

    result_ready = pyqtSignal(object, str, str)

    def __init__(self, image, parent, translate=False):
        super().__init__(parent)
        self.image = image if isinstance(image, QImage) else image.toImage()
        self.translate = bool(translate)
        self._cancelled = threading.Event()
        self._process = None

    def cancel(self):
        self._cancelled.set()
        process = self._process
        if process is not None:
            try:
                process.kill()
            except OSError:
                pass

    def run(self):
        if self.translate:
            layout, source, error = run_translate_ocr(self.image, self._cancelled, self._register_process)
        else:
            layout, source, error = run_ocr(self.image, self._cancelled, self._register_process)
        if layout is not None and not layout.get("lines"):
            error = error or "未识别到文字。"
        if not self._cancelled.is_set():
            self.result_ready.emit(layout, source, error)

    def _register_process(self, process):
        self._process = process


class ScreenshotTranslateWorker(QThread):
    """把截图 OCR 出来的每一行翻成中文，返回 (行号, 译文) 列表。"""

    result_ready = pyqtSignal(object, str)

    def __init__(self, lines, parent):
        super().__init__(parent)
        self.lines = list(lines)
        self._cancelled = threading.Event()

    def cancel(self):
        self._cancelled.set()

    def run(self):
        try:
            translated = translate_lines(self.lines, "中文")
        except TranslateError as exc:
            if not self._cancelled.is_set():
                self.result_ready.emit([], str(exc))
            return
        except Exception as exc:
            if not self._cancelled.is_set():
                self.result_ready.emit([], "翻译失败：%s" % exc)
            return
        if self._cancelled.is_set():
            return
        pairs = []
        for index, text in enumerate(translated):
            original = (self.lines[index] or "").strip()
            if text and text != original:
                pairs.append((index, text))
        self.result_ready.emit(pairs, "")


class KeyStateWatcher(QObject):
    """全屏覆盖层的按键兜底：直接读系统键态，不依赖键盘焦点。

    macOS 上被热键唤起的应用不一定能从系统手里拿到键盘焦点，覆盖窗口看着在最前，
    Qt 的 keyPressEvent 却收不到 Esc / 空格；取色器早就用 HID 键态轮询解决过这个
    问题（CGEventSourceKeyState 不需要辅助功能授权），这里复用同样思路。
    """

    pressed = pyqtSignal(str)

    KEYS = {"esc": (53, 0x1B), "space": (49, 0x20), "enter": (36, 0x0D)}

    def __init__(self, names, parent=None):
        super().__init__(parent)
        self._names = tuple(names)
        self._prev = {}
        self._cg = None
        self._timer = QTimer(self)
        self._timer.setInterval(40)
        self._timer.timeout.connect(self._poll)

    def start(self):
        # 打开瞬间先吃掉「已经按着」的键态，避免上一个动作的尾音进来
        self._prev = {name: self._down(name) for name in self._names}
        self._timer.start()

    def stop(self):
        self._timer.stop()

    def _down(self, name):
        mac_key, win_vk = self.KEYS[name]
        if platform.system() == "Darwin":
            if self._cg is None:
                from ctypes.util import find_library
                self._cg = ctypes.cdll.LoadLibrary(find_library("CoreGraphics"))
                self._cg.CGEventSourceKeyState.restype = ctypes.c_bool
                self._cg.CGEventSourceKeyState.argtypes = [ctypes.c_int, ctypes.c_uint16]
            return bool(self._cg.CGEventSourceKeyState(1, mac_key))
        if platform.system() == "Windows":
            return bool(ctypes.windll.user32.GetAsyncKeyState(win_vk) & 0x8000)
        return False

    def _poll(self):
        for name in self._names:
            down = self._down(name)
            rising = down and not self._prev.get(name, False)
            self._prev[name] = down
            if rising:
                self.pressed.emit(name)


class CaptureOverlay(QWidget):
    captured = pyqtSignal(QPixmap, str, QRect)
    cancelled = pyqtSignal()
    ocr_requested = pyqtSignal(QPixmap)
    translate_requested = pyqtSignal(QPixmap)
    LOUPE_SOURCE = 15
    LOUPE_ZOOM = 10

    def __init__(self, desktop, geometry, auto_copy=False):
        super().__init__(None, Qt.Window | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint)
        self.setAttribute(Qt.WA_DeleteOnClose)
        self.setGeometry(geometry)
        self.setCursor(Qt.CrossCursor)
        self.setMouseTracking(True)
        self.desktop = desktop
        self._desktop_image = desktop.toImage()
        # 拿不到键盘焦点时 Esc 也要能用：读系统键态兜底
        self._esc_watcher = KeyStateWatcher(("esc",), self)
        self._esc_watcher.pressed.connect(lambda _name: self._handle_escape())
        self._desktop_image.setDevicePixelRatio(1.0)
        self._pixel_pos = None
        self._pixel_point = QPoint()
        self._pixel_color = QColor()
        self._pixel_format = "HEX"
        self._ocr_busy = False
        self._ocr_mode = False     # 识别完成后的取字模式：选区内拖选文字复制
        self._ocr_spans = []       # [(行号, QRectF, 词框)]，窗口坐标
        self._ocr_line_texts = []  # 每行原文，用于保留英文词间空格
        self._ocr_translations = []  # [(行号, 中文译文)]，就地贴在每行右侧
        self._ocr_line_boxes = {}    # 行号 → 该行词框并集（窗口坐标）
        self._ocr_selected = []    # 被选中的词框下标
        self._ocr_text_origin = None
        self._text_editor = None   # 就地文字输入框（文字模式下点击选区直接输入）
        self._text_anchor = QPointF(0.0, 0.0)  # 输入框对应的落字位置（相对选区）
        self._text_drag = None     # 拖动中的文字标注：{"index", "start_point", "start_rel"}
        self._auto_copy = auto_copy
        self._selection = QRect()
        self._accepted = False
        self._origin = None
        self._drag = None
        self._start_rect = QRect()
        self._windows = []          # 屏幕上的顶层窗口 [(QRect, 标题)]，覆盖层内部坐标
        self._hover_window = QRect()
        self._hover_title = ""
        self._click_window = QRect()
        self._press_point = None
        self._mode = "select"
        self._color = QColor("#F44336")
        self._width = 2
        self._annotations = []
        self._redo = []
        self._current = None
        self.toolbar = QFrame(self)
        self.toolbar.setObjectName("captureToolbar")
        self.toolbar.setStyleSheet(
            "QFrame#captureToolbar { background: #FFFFFF; border: 1px solid #D9E0EA; border-radius: 6px; }"
            "QPushButton { background: transparent; border: none; border-radius: 4px; }"
            "QPushButton:hover { background: #EDF4FF; }"
            "QPushButton:checked { background: #DCEBFF; }")
        layout = QVBoxLayout(self.toolbar)
        layout.setContentsMargins(6, 6, 6, 6)
        layout.setSpacing(4)
        buttons = QHBoxLayout()
        buttons.setSpacing(2)
        self.tool_buttons = {}
        for name, tip in (("select", "移动 / 调整选区"), ("rectangle", "矩形"), ("arrow", "箭头"),
                          ("pen", "画笔"), ("text", "文字 · 点击选区直接输入，按住已有文字可拖动"), ("undo", "撤销 · Ctrl+Z"),
                          ("redo", "重做 · Ctrl+Shift+Z"),
                          ("translate", "翻译文字 · Ctrl+Shift+O · 识别英文后把中文直接盖在原文上"),
                          ("ocr", "识别文字 · Ctrl+O · 识别后框内拖选即可复制"),
                          ("save", "保存 PNG · Ctrl+S"), ("pin", "贴到桌面 · Ctrl+T · 不改剪贴板"),
                          ("copy", "复制并完成 · Enter / Ctrl+C"), ("cancel", "取消 · Esc")):
            button = QPushButton()
            button.setFixedSize(30, 30)
            button.setIcon(self._icon(name))
            button.setIconSize(QSize(20, 20))
            button.setToolTip(tip)
            button.setFocusPolicy(Qt.NoFocus)
            button.setCursor(Qt.PointingHandCursor)
            if name in ("select", "rectangle", "arrow", "pen", "text"):
                button.setCheckable(True)
                button.clicked.connect(lambda checked, mode=name: self._set_mode(mode))
            elif name == "undo":
                button.clicked.connect(self._undo)
            elif name == "redo":
                button.clicked.connect(self._redo_annotation)
            elif name == "ocr":
                button.clicked.connect(self._start_ocr)
            elif name == "translate":
                button.clicked.connect(self._start_translate)
            elif name == "cancel":
                button.clicked.connect(self.close)
            else:
                button.clicked.connect(lambda checked, action=name: self._complete(action))
            self.tool_buttons[name] = button
            buttons.addWidget(button)
            if name in ("text", "redo"):
                separator = QFrame()
                separator.setFrameShape(QFrame.VLine)
                separator.setStyleSheet("color: #E3E8EF;")
                buttons.addWidget(separator)
        layout.addLayout(buttons)
        self.ocr_status = QLabel()
        self.ocr_status.setWordWrap(True)
        self.ocr_status.setMaximumWidth(380)
        self.ocr_status.setStyleSheet("color: #697386; font-size: 12px; padding: 2px 4px;")
        layout.addWidget(self.ocr_status)
        self.ocr_status.hide()
        self.palette_row = QWidget()
        palette_layout = QHBoxLayout(self.palette_row)
        palette_layout.setContentsMargins(2, 0, 2, 0)
        palette_layout.setSpacing(7)
        self.color_buttons = {}
        for value in ("#F44336", "#FFB020", "#27AE60", "#2684FF", "#FFFFFF", "#202B3D"):
            button = QPushButton()
            button.setFixedSize(18, 18)
            button.setFocusPolicy(Qt.NoFocus)
            button.setToolTip(value)
            button.clicked.connect(lambda checked, color=value: self._set_color(color))
            self.color_buttons[value] = button
            palette_layout.addWidget(button)
        palette_layout.addStretch()
        self.width_buttons = {}
        for width in (2, 4, 6):
            button = QPushButton()
            button.setFixedSize(24, 22)
            button.setCheckable(True)
            button.setChecked(width == self._width)
            button.setFocusPolicy(Qt.NoFocus)
            button.setToolTip("%s px" % width)
            icon = QPixmap(16, 16)
            icon.fill(Qt.transparent)
            painter = QPainter(icon)
            painter.setRenderHint(QPainter.Antialiasing)
            painter.setPen(Qt.NoPen)
            painter.setBrush(QColor("#344054"))
            painter.drawEllipse(QPointF(8, 8), width / 2 + 1, width / 2 + 1)
            painter.end()
            button.setIcon(QIcon(icon))
            button.clicked.connect(lambda checked, value=width: self._set_width(value))
            self.width_buttons[width] = button
            palette_layout.addWidget(button)
        layout.addWidget(self.palette_row)
        self._set_color(self._color.name().upper())
        self._set_mode("select")
        self.toolbar.hide()
        if not self._selection.isEmpty():
            self._position_toolbar()
        self._update_pixel()
        self._pixel_timer = QTimer(self)
        self._pixel_timer.setInterval(40)
        self._pixel_timer.timeout.connect(self._update_pixel)
        self._pixel_timer.start()
        QTimer.singleShot(0, self._load_windows)

    def _load_windows(self):
        """打开截图时抓一次窗口矩形：悬停高亮、单击直接选中整个窗口。

        原生接口取不到（权限不足 / 不支持的桌面）就留空，退回纯框选，不影响原有流程。
        """
        try:
            self._windows = window_rects_in(self.geometry())
        except Exception:
            self._windows = []
        self.update()

    def _window_at(self, point):
        """光标下可以「整窗选中」的窗口；已有选区或用绘图工具时不做窗口吸附。"""
        if not self._windows or self._mode != "select" or not self._selection.isEmpty():
            return QRect()
        return window_at(self._windows, point)

    def _title_for(self, rect):
        if rect.isEmpty():
            return ""
        for window_rect, title in self._windows:
            if window_rect == rect:
                return title
        return ""

    def _update_pixel(self, point=None):
        point = self.mapFromGlobal(QCursor.pos()) if point is None else point
        point = QPoint(min(max(point.x(), 0), self.width() - 1),
                       min(max(point.y(), 0), self.height() - 1))
        if point == self._pixel_pos:
            return
        self._pixel_pos = point
        dpr = self.desktop.devicePixelRatio()
        self._pixel_point = QPoint(min(round(point.x() * dpr), self._desktop_image.width() - 1),
                                   min(round(point.y() * dpr), self._desktop_image.height() - 1))
        self._pixel_color = self._desktop_image.pixelColor(self._pixel_point)
        self.update()

    def _pixel_value(self, fmt):
        if fmt == "HEX":
            return self._pixel_color.name().upper()
        return "rgb(%s, %s, %s)" % (self._pixel_color.red(), self._pixel_color.green(), self._pixel_color.blue())

    def _loupe_rect(self):
        if self._ocr_busy or self._ocr_mode or self._mode != "select" \
                or (self.toolbar.isVisible() and self.toolbar.geometry().contains(self._pixel_pos)):
            return QRect()
        screen = QApplication.screenAt(self.mapToGlobal(self._pixel_pos)) or QApplication.primaryScreen()
        area = screen.geometry().translated(-self.geometry().topLeft()).intersected(self.rect())
        width, height = 224, 254
        x, y = self._pixel_pos.x() + 24, self._pixel_pos.y() + 24
        if x + width > area.x() + area.width() - 8:
            x = self._pixel_pos.x() - width - 24
        if y + height > area.y() + area.height() - 8:
            y = self._pixel_pos.y() - height - 24
        x = max(area.x() + 8, min(x, area.x() + area.width() - width - 8))
        y = max(area.y() + 8, min(y, area.y() + area.height() - height - 8))
        box = QRect(x, y, width, height)
        if self.toolbar.isVisible() and box.intersects(self.toolbar.geometry()):
            above = self.toolbar.y() - height - 8
            below = self.toolbar.y() + self.toolbar.height() + 8
            if above >= area.y() + 8:
                box.moveTop(above)
            elif below + height <= area.y() + area.height() - 8:
                box.moveTop(below)
        return box

    def _draw_loupe(self, painter):
        box = self._loupe_rect()
        if box.isEmpty():
            return
        painter.save()
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setPen(QPen(QColor("#CBD5E1"), 1))
        painter.setBrush(Qt.white)
        painter.drawRoundedRect(box.adjusted(0, 0, -1, -1), 6, 6)
        size = self.LOUPE_SOURCE * self.LOUPE_ZOOM
        grid = QRect(box.x() + (box.width() - size) // 2, box.y() + 8, size, size)
        half = self.LOUPE_SOURCE // 2
        sample = self._desktop_image.copy(self._pixel_point.x() - half, self._pixel_point.y() - half,
                                          self.LOUPE_SOURCE, self.LOUPE_SOURCE)
        painter.setRenderHint(QPainter.Antialiasing, False)
        painter.setRenderHint(QPainter.SmoothPixmapTransform, False)
        painter.drawImage(grid, sample)
        painter.setPen(QColor(255, 255, 255, 60))
        for index in range(1, self.LOUPE_SOURCE):
            painter.drawLine(grid.x() + index * self.LOUPE_ZOOM, grid.y(),
                             grid.x() + index * self.LOUPE_ZOOM, grid.bottom())
            painter.drawLine(grid.x(), grid.y() + index * self.LOUPE_ZOOM,
                             grid.right(), grid.y() + index * self.LOUPE_ZOOM)
        center = QRect(grid.x() + half * self.LOUPE_ZOOM, grid.y() + half * self.LOUPE_ZOOM,
                       self.LOUPE_ZOOM, self.LOUPE_ZOOM)
        painter.setBrush(Qt.NoBrush)
        painter.setPen(QPen(Qt.black, 1))
        painter.drawRect(center.adjusted(-1, -1, 0, 0))
        painter.setPen(QPen(Qt.white, 1))
        painter.drawRect(center.adjusted(0, 0, -1, -1))
        painter.setPen(QPen(QColor("#CBD5E1"), 1))
        painter.drawRect(grid.adjusted(0, 0, -1, -1))
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setBrush(self._pixel_color)
        painter.drawRoundedRect(QRect(box.x() + 12, box.y() + 172, 28, 32), 3, 3)
        painter.setPen(QColor("#202B3D"))
        font = ui_font(11, 13)
        font.setBold(True)
        painter.setFont(font)
        painter.drawText(box.x() + 50, box.y() + 184, self._pixel_value(self._pixel_format))
        painter.setFont(ui_font(10, 12))
        painter.setPen(QColor("#697386"))
        other = "RGB" if self._pixel_format == "HEX" else "HEX"
        painter.drawText(box.x() + 50, box.y() + 202, self._pixel_value(other))
        position = self.mapToGlobal(self._pixel_pos)
        painter.setFont(ui_font(9, 11))
        painter.drawText(box.x() + 12, box.y() + 224, "X: %s   Y: %s" % (position.x(), position.y()))
        painter.drawText(box.x() + 12, box.y() + 244, "C 复制%s并退出 · X 切换" % self._pixel_format)
        painter.restore()

    def _icon(self, name):
        image = QPixmap(20, 20)
        image.fill(Qt.transparent)
        painter = QPainter(image)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setPen(QPen(QColor("#2684FF" if name in ("pin", "copy") else "#344054"), 1.6, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        if name == "select":
            painter.drawPolygon(QPolygonF([QPointF(4, 2), QPointF(15, 11), QPointF(10, 12), QPointF(8, 17)]))
        elif name == "rectangle":
            painter.drawRect(QRectF(3, 4, 14, 12))
        elif name == "arrow":
            painter.drawLine(3, 16, 16, 3)
            painter.drawLine(9, 3, 16, 3)
            painter.drawLine(16, 3, 16, 10)
        elif name == "pen":
            path = QPainterPath(QPointF(2, 15))
            path.cubicTo(6, 2, 8, 19, 12, 8)
            path.cubicTo(15, 1, 16, 5, 18, 4)
            painter.drawPath(path)
        elif name == "text":
            painter.drawLine(3, 4, 17, 4)
            painter.drawLine(10, 4, 10, 17)
            painter.drawLine(6, 17, 14, 17)
        elif name in ("undo", "redo"):
            if name == "redo":
                painter.translate(20, 0)
                painter.scale(-1, 1)
            painter.drawArc(QRectF(4, 5, 13, 12), -70 * 16, 230 * 16)
            painter.drawLine(3, 4, 3, 10)
            painter.drawLine(3, 10, 9, 10)
        elif name == "ocr":
            painter.drawLine(2, 6, 2, 2)
            painter.drawLine(2, 2, 6, 2)
            painter.drawLine(14, 2, 18, 2)
            painter.drawLine(18, 2, 18, 6)
            painter.drawLine(2, 14, 2, 18)
            painter.drawLine(2, 18, 6, 18)
            painter.drawLine(14, 18, 18, 18)
            painter.drawLine(18, 18, 18, 14)
            painter.setFont(ui_font(9, 11, True))
            painter.drawText(QRect(3, 3, 14, 14), Qt.AlignCenter, "A")
        elif name == "translate":
            painter.setFont(ui_font(7, 9, True))
            painter.drawText(QRect(0, 1, 8, 9), Qt.AlignCenter, "A")
            painter.setFont(ui_font(8, 10, True))
            painter.drawText(QRect(10, 6, 10, 11), Qt.AlignCenter, "文")
            painter.drawLine(3, 16, 8, 16)
            painter.drawLine(6, 14, 8, 16)
        elif name == "save":
            painter.drawRect(QRectF(3, 3, 14, 14))
            painter.drawRect(QRectF(6, 3, 8, 5))
            painter.drawRect(QRectF(6, 12, 8, 5))
        elif name == "pin":
            painter.drawLine(6, 3, 14, 3)
            painter.drawLine(7, 3, 7, 8)
            painter.drawLine(13, 3, 13, 8)
            painter.drawPolygon(QPolygonF([QPointF(7, 8), QPointF(4, 12), QPointF(16, 12), QPointF(13, 8)]))
            painter.drawLine(10, 12, 10, 18)
        elif name == "copy":
            painter.drawRect(QRectF(3, 3, 10, 11))
            painter.setBrush(Qt.white)
            painter.drawRect(QRectF(7, 7, 10, 11))
        elif name == "cancel":
            painter.drawLine(5, 5, 15, 15)
            painter.drawLine(5, 15, 15, 5)
        painter.end()
        return QIcon(image)

    def _set_mode(self, mode):
        if mode != "text":
            self._confirm_text_editor()
        self._mode = mode
        for name, button in self.tool_buttons.items():
            if button.isCheckable():
                button.setChecked(name == mode)
        self.palette_row.setVisible(mode != "select")
        self.setCursor(Qt.SizeAllCursor if mode == "select" and not self._selection.isEmpty() else Qt.CrossCursor)
        if not self._selection.isEmpty():
            self._position_toolbar()
        self.update()

    def _set_color(self, color):
        self._color = QColor(color)
        for value, button in self.color_buttons.items():
            border = "2px solid #2684FF" if value == color else "1px solid #CBD5E1"
            button.setStyleSheet("QPushButton { background: %s; border: %s; border-radius: 9px; }" % (value, border))

    def _set_width(self, width):
        self._width = width
        for value, button in self.width_buttons.items():
            button.setChecked(value == width)

    def _position_toolbar(self):
        self.toolbar.adjustSize()
        screen = QApplication.screenAt(self.mapToGlobal(self._selection.center())) or QApplication.primaryScreen()
        area = screen.geometry().translated(-self.geometry().topLeft()).intersected(self.rect())
        x = min(max(self._selection.x() + self._selection.width() - self.toolbar.width(), area.x() + 8),
                area.x() + area.width() - self.toolbar.width() - 8)
        y = self._selection.y() + self._selection.height() + 12
        if y + self.toolbar.height() > area.y() + area.height() - 8:
            y = self._selection.y() - self.toolbar.height() - 12
        y = max(area.y() + 8, min(y, area.y() + area.height() - self.toolbar.height() - 8))
        self.toolbar.move(x, y)
        self.toolbar.show()
        self.tool_buttons["undo"].setEnabled(bool(self._annotations) and not self._ocr_busy)
        self.tool_buttons["redo"].setEnabled(bool(self._redo) and not self._ocr_busy)

    def _set_ocr_busy(self, busy):
        self._ocr_busy = busy
        for name, button in self.tool_buttons.items():
            button.setEnabled(name == "cancel" or not busy)
        self.palette_row.setEnabled(not busy)
        self.setCursor(Qt.WaitCursor if busy else Qt.CrossCursor)
        self.update()

    def _start_ocr(self):
        if self._selection.isEmpty() or self._ocr_busy or self._origin is not None:
            return
        self._confirm_text_editor()
        self._exit_ocr_mode()
        settings = load_ocr_settings()
        hint = ocr_mode_hint(settings.get("mode") or "system", settings)
        if hint:
            # 缺运行库 / 缺接口参数一律先提示，不在截图里下载或改配置
            self.ocr_status.setText(hint)
            self.ocr_status.show()
            self._position_toolbar()
            return
        self.ocr_status.setText("正在识别所选区域文字… · Esc 取消")
        self.ocr_status.show()
        self._set_ocr_busy(True)
        self._position_toolbar()
        self.ocr_requested.emit(crop_desktop(self.desktop, self._selection))

    def _start_translate(self):
        """识别所选区域，再把英文逐行翻成中文，直接盖在对应行的原文上。"""
        if self._selection.isEmpty() or self._ocr_busy or self._origin is not None:
            return
        self._confirm_text_editor()
        self._exit_ocr_mode()
        settings = translate_load_settings()
        if not (settings.get("api_key") or "").strip():
            self.ocr_status.setText("翻译要先配接口：主界面「配置」→「大模型」填接口地址、模型和 API Key")
            self.ocr_status.show()
            self._position_toolbar()
            return
        self.ocr_status.setText("正在识别并翻译所选区域… · 先本地 OCR，识别不出再让大模型读图 · Esc 取消")
        self.ocr_status.show()
        self._set_ocr_busy(True)
        self._position_toolbar()
        self.translate_requested.emit(crop_desktop(self.desktop, self._selection))

    def set_ocr_result(self, layout, source, error, keep_busy=False):
        if not keep_busy:
            self._set_ocr_busy(False)
        if layout is None or error:
            self._set_ocr_busy(False)
            self.ocr_status.setText("识别失败：" + error if error else "识别失败，请调整选区后重试。")
            self._position_toolbar()
            return
        spans, line_texts = self._layout_spans(layout)
        if not spans:
            self._set_ocr_busy(False)
            self.ocr_status.setText("未识别到文字，请调整选区或放大原页面后重试。")
            self._position_toolbar()
            return
        self._ocr_line_texts = line_texts
        self._ocr_spans = spans
        self._ocr_selected = []
        self._ocr_translations = []
        self._ocr_line_boxes = {}
        self._ocr_mode = True
        self.setCursor(Qt.IBeamCursor)
        if keep_busy:
            self.ocr_status.setText("%s 识别到 %d 段文字 · 正在翻译…" % (source, len(spans)))
        else:
            self.ocr_status.setText("%s 识别到 %d 段文字 · 选区内拖选复制 · Esc 返回调整" % (source, len(spans)))
        self._position_toolbar()
        self.update()

    def set_translations(self, pairs, error=""):
        """贴回译文：pairs 是 [(行号, 中文)]，按行号算好该行词框的并集。"""
        self._set_ocr_busy(False)
        self._ocr_translations = []
        self._ocr_line_boxes = {}
        if error:
            self.ocr_status.setText("翻译失败：" + error)
        elif not pairs:
            self.ocr_status.setText("没有可翻译的英文（或译文与原文相同）· Esc 返回")
        else:
            self._ocr_translations = list(pairs)
            for line_no, box, _span in self._ocr_spans:
                merged = self._ocr_line_boxes.get(line_no)
                self._ocr_line_boxes[line_no] = box if merged is None else merged.united(box)
            self.ocr_status.setText("已翻译 %d 行 · 中文盖在原文上 · Esc 返回调整" % len(pairs))
        self._position_toolbar()
        self.update()

    def ocr_line_texts(self):
        """逐行原文：优先用引擎给的整行文本（RapidOCR/系统 OCR），没有就从词框拼（大模型识别）。"""
        if self._ocr_line_texts:
            return list(self._ocr_line_texts)
        rows = {}
        for line_no, _box, span in self._ocr_spans:
            rows.setdefault(line_no, []).append(str(span.get("t") or ""))
        texts = []
        for key in sorted(rows):
            merged = ""
            for piece in rows[key]:
                if merged and piece and merged[-1].isascii() and merged[-1].isalnum() \
                        and piece[0].isascii() and piece[0].isalnum():
                    merged += " "
                merged += piece
            texts.append(merged.strip())
        return texts

    def _layout_spans(self, layout):
        """把识别结果坐标（像素或归一化）映射到窗口坐标：选区图对应 _selection 区域。"""
        width = float(layout.get("width") or 0)
        height = float(layout.get("height") or 0)
        if width <= 0 or height <= 0:
            return [], []
        scale_x = self._selection.width() / width
        scale_y = self._selection.height() / height
        origin_x = self._selection.x()
        origin_y = self._selection.y()
        spans = []
        for line_no, line in enumerate(layout.get("lines") or []):
            for span in line:
                box = QRectF(origin_x + span["x"] * scale_x, origin_y + span["y"] * scale_y,
                             span["w"] * scale_x, span["h"] * scale_y)
                spans.append((line_no, box, span))
        return spans, list(layout.get("texts") or [])

    def _ocr_select_in(self, rect):
        # 横向拖动时高度可能为 0，稍微放大避免漏选
        rect = rect.adjusted(-2, -2, 2, 2)
        chosen = [index for index, (_, box, _) in enumerate(self._ocr_spans)
                  if rect.intersects(box.toRect())]
        if chosen != self._ocr_selected:
            self._ocr_selected = chosen
            self.update()

    def _ocr_selected_text(self):
        """按阅读顺序拼接选中文字：换行保留，英文词间空格按整行原文还原。"""
        groups = []
        for index in self._ocr_selected:
            line_no, _, span = self._ocr_spans[index]
            if groups and groups[-1][0] == line_no:
                groups[-1][1].append(span)
            else:
                groups.append((line_no, [span]))
        parts = []
        for line_no, spans in groups:
            text = self._ocr_line_texts[line_no] if line_no < len(self._ocr_line_texts) else None
            parts.append(join_ocr_spans(spans, text))
        return "\n".join(parts)

    def _ocr_copy_selected(self):
        if not self._ocr_selected:
            self.ocr_status.setText("没有选中文字 · 选区内继续拖选 · Esc 返回")
            self._position_toolbar()
            return
        text = self._ocr_selected_text()
        QApplication.clipboard().setText(text)
        self.ocr_status.setText("已复制 %d 个字符 · 选区内继续拖选 · Esc 返回" % len(text))
        self._position_toolbar()

    def _exit_ocr_mode(self):
        """退出取字模式，清空识别结果；选区本身保留，可继续调整或重新识别。"""
        if not self._ocr_mode and not self._ocr_spans:
            return
        self._ocr_mode = False
        self._ocr_text_origin = None
        self._ocr_spans = []
        self._ocr_line_texts = []
        self._ocr_translations = []
        self._ocr_line_boxes = {}
        self._ocr_selected = []
        self.setCursor(Qt.SizeAllCursor if self._mode == "select" and not self._selection.isEmpty() else Qt.CrossCursor)
        self.update()

    def _handles(self):
        rect = self._selection
        left, top = rect.x(), rect.y()
        right, bottom = left + rect.width(), top + rect.height()
        cx, cy = left + rect.width() // 2, top + rect.height() // 2
        return {"nw": QPoint(left, top), "n": QPoint(cx, top), "ne": QPoint(right, top),
                "e": QPoint(right, cy), "se": QPoint(right, bottom), "s": QPoint(cx, bottom),
                "sw": QPoint(left, bottom), "w": QPoint(left, cy)}

    def _hit_handle(self, point):
        if self._selection.isEmpty():
            return None
        distances = [(abs(point.x() - pos.x()) + abs(point.y() - pos.y()), name)
                     for name, pos in self._handles().items()
                     if abs(point.x() - pos.x()) <= 7 and abs(point.y() - pos.y()) <= 7]
        return min(distances)[1] if distances else None

    def _draw_annotations(self, painter):
        painter.save()
        painter.translate(self._selection.topLeft())
        painter.setClipRect(QRect(0, 0, self._selection.width(), self._selection.height()))
        painter.setRenderHint(QPainter.Antialiasing)
        items = self._annotations + ([self._current] if self._current else [])
        for item in items:
            points = item["points"]
            painter.setPen(QPen(item["color"], item["width"], Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            painter.setBrush(Qt.NoBrush)
            if item["tool"] == "rectangle":
                painter.drawRect(QRectF(points[0], points[-1]).normalized())
            elif item["tool"] == "arrow":
                start, end = points[0], points[-1]
                delta = end - start
                length = (delta.x() ** 2 + delta.y() ** 2) ** 0.5
                painter.drawLine(start, end)
                if length > 1:
                    tip = min(length, 10 + item["width"] * 2)
                    base = end - delta * (tip / length)
                    normal = QPointF(-delta.y(), delta.x()) * (tip * 0.45 / length)
                    painter.setBrush(item["color"])
                    painter.drawPolygon(QPolygonF([end, base + normal, base - normal]))
            elif item["tool"] == "pen":
                path = QPainterPath(points[0])
                for point in points[1:]:
                    path.lineTo(point)
                if len(points) == 1:
                    painter.drawPoint(points[0])
                else:
                    painter.drawPath(path)
            elif item["tool"] == "text":
                font = ui_font(14, 18)
                font.setPixelSize(16 + item["width"] * 2)
                painter.setFont(font)
                painter.drawText(points[0] + QPointF(0, painter.fontMetrics().ascent()), item["text"])
        painter.restore()

    def _draw_translations(self, painter):
        """中文译文直接盖在原文上：深色圆角块遮住该行原文，中文写在块里。"""
        if not self._ocr_translations:
            return
        painter.save()
        painter.setPen(Qt.NoPen)
        for line_no, text in self._ocr_translations:
            box = self._ocr_line_boxes.get(line_no)
            if box is None:
                continue
            cover = QRect(int(box.left()) - 4, int(box.top()) - 2,
                          int(box.width()) + 8, int(box.height()) + 4).intersected(self.rect())
            if cover.width() < 12 or cover.height() < 10:
                continue
            shown = (text or "").replace("\n", " ").strip()
            if not shown:
                continue
            # 字号先按行高估，写不下再逐像素缩，最后才省略
            size = max(9, min(16, int(cover.height() * 0.74)))
            while size > 8:
                painter.setFont(ui_font(size, size))
                if painter.fontMetrics().horizontalAdvance(shown) <= cover.width() - 10:
                    break
                size -= 1
            painter.setFont(ui_font(size, size))
            metrics = painter.fontMetrics()
            if metrics.horizontalAdvance(shown) > cover.width() - 8:
                shown = metrics.elidedText(shown, Qt.ElideRight, cover.width() - 8)
            painter.setBrush(QColor(28, 34, 46))   # 不透明，才能把下面的原文彻底盖住
            painter.drawRoundedRect(cover, 4, 4)
            painter.setPen(QColor("#FFFFFF"))
            painter.drawText(cover.adjusted(4, 0, -4, 0), Qt.AlignCenter, shown)
            painter.setPen(Qt.NoPen)
        painter.restore()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.drawPixmap(0, 0, self.desktop)
        painter.fillRect(self.rect(), QColor(0, 0, 0, 105))
        if self._selection.isEmpty() and not self._ocr_mode and not self._hover_window.isEmpty() \
                and not self._ocr_busy:
            # 悬停在某个窗口上：整窗照亮，点一下就能直接选中
            hover = self._hover_window
            painter.save()
            painter.setClipRect(hover)
            painter.drawPixmap(0, 0, self.desktop)
            painter.restore()
            painter.setBrush(Qt.NoBrush)
            painter.setPen(QPen(QColor("#2684FF"), 2))
            painter.drawRect(hover.adjusted(1, 1, -1, -1))
            label = "%d × %d" % (hover.width(), hover.height())
            painter.setFont(ui_font(10, 12))
            metrics = painter.fontMetrics()
            badge = QRect(hover.right() - metrics.horizontalAdvance(label) - 18, hover.bottom() - 26,
                          metrics.horizontalAdvance(label) + 14, 20)
            painter.fillRect(badge, QColor("#202B3D"))
            painter.setPen(Qt.white)
            painter.drawText(badge, Qt.AlignCenter, label)
        if not self._selection.isEmpty():
            painter.save()
            painter.setClipRect(self._selection)
            painter.drawPixmap(0, 0, self.desktop)
            painter.restore()
            self._draw_annotations(painter)
            painter.save()
            painter.setPen(Qt.NoPen)
            painter.setBrush(QColor(0, 120, 215, 185))
            for index in self._ocr_selected:
                painter.drawRoundedRect(self._ocr_spans[index][1].adjusted(-1, -1, 1, 1), 2, 2)
            painter.restore()
            self._draw_translations(painter)
            painter.setPen(QPen(QColor("#2684FF"), 1))
            painter.drawRect(self._selection.adjusted(0, 0, -1, -1))
            if self._mode == "select" and not self._ocr_busy and not self._ocr_mode:
                painter.setBrush(Qt.white)
                for point in self._handles().values():
                    painter.drawRect(QRect(point.x() - 3, point.y() - 3, 6, 6))
        screen = QApplication.screenAt(QCursor.pos()) or QApplication.primaryScreen()
        area = screen.geometry().translated(-self.geometry().topLeft())
        painter.setFont(ui_font(11, 13))
        text = "拖动框选 · C 复制颜色 · X 切换 · Esc 取消"
        if self._selection.isEmpty() and not self._hover_window.isEmpty() and not self._ocr_mode:
            text = ("单击选中「%s」窗口 · 拖动自由框选 · Esc 取消" % self._hover_title
                    if self._hover_title else "单击选中该窗口 · 拖动自由框选 · Esc 取消")
        if self._ocr_busy:
            text = "正在识别所选区域文字 · Esc 取消"
        elif self._ocr_mode:
            text = "框内拖选文字松开即复制 · Esc 返回调整选区"
        elif not self._selection.isEmpty():
            dpr = self.desktop.devicePixelRatio()
            text = "%s × %s px · 拖动调整 · Enter 复制 · Ctrl+O 识别文字 · Ctrl+Shift+O 翻译 · Ctrl+T 贴图" % (
                round(self._selection.width() * dpr), round(self._selection.height() * dpr))
        width = painter.fontMetrics().horizontalAdvance(text) + 24
        hint = QRect(area.x() + 16, area.y() + 16, width, 30)
        painter.fillRect(hint, QColor("#202B3D"))
        painter.setPen(Qt.white)
        painter.drawText(hint, Qt.AlignCenter, text)
        self._draw_loupe(painter)

    def mousePressEvent(self, event):
        if self._ocr_busy:
            if event.button() == Qt.RightButton:
                self.close()
            return
        if self._ocr_mode:
            if event.button() == Qt.RightButton:
                self._exit_ocr_mode()
                self.ocr_status.hide()
                return
            if event.button() != Qt.LeftButton:
                return
            point = event.pos()
            if self._selection.adjusted(-2, -2, 2, 2).contains(point):
                self._ocr_text_origin = point
                self._ocr_select_in(QRect(point - QPoint(3, 3), QSize(6, 6)))
            else:
                self._exit_ocr_mode()
                self.ocr_status.hide()
            return
        if event.button() == Qt.RightButton:
            self._cancel_text_editor()
            if self._selection.isEmpty() or self._auto_copy:
                self.close()
            else:
                self._selection = QRect()
                self._annotations.clear()
                self._redo.clear()
                self._current = None
                self._origin = self._drag = None
                self._set_mode("select")
                self.ocr_status.hide()
                self.toolbar.hide()
                self.update()
            return
        if event.button() != Qt.LeftButton:
            return
        point = event.pos()
        self._origin = point
        self._start_rect = QRect(self._selection)
        if self._mode != "select" and self._selection.contains(point):
            if self._mode == "text":
                self._origin = None
                self._confirm_text_editor()
                hit = self._hit_text(point)
                if hit is not None:
                    self._text_drag = {"index": hit, "start_point": point,
                                       "start_rel": QPointF(self._annotations[hit]["points"][0])}
                else:
                    self._open_text_editor(point)
                return
            self._drag = "draw"
            relative = QPointF(point - self._selection.topLeft())
            self._current = {"tool": self._mode, "points": [relative], "color": QColor(self._color), "width": self._width}
        else:
            self._confirm_text_editor()
            self._exit_ocr_mode()
            self.ocr_status.hide()
            handle = self._hit_handle(point)
            if handle and self._mode == "select":
                self._drag = handle
            elif self._selection.contains(point):
                self._drag = "move"
            else:
                self._drag = "new"
                self._click_window = self._window_at(point)
                self._press_point = point
                self._hover_window = QRect()
                self._hover_title = ""
                self._selection = QRect()
                self.ocr_status.hide()
                self._annotations.clear()
                self._redo.clear()
                self._set_mode("select")
            self.toolbar.hide()
        self.update()

    def mouseMoveEvent(self, event):
        point = QPoint(min(max(event.pos().x(), 0), self.width()), min(max(event.pos().y(), 0), self.height()))
        self._update_pixel(point)
        if self._ocr_busy:
            return
        if self._ocr_mode:
            if self._ocr_text_origin is not None:
                self._ocr_select_in(QRect(self._ocr_text_origin, point).normalized())
            else:
                self.setCursor(Qt.IBeamCursor if self._selection.contains(point) else Qt.ArrowCursor)
            return
        if self._text_drag is not None:
            info = self._text_drag
            delta = point - info["start_point"]
            rel = info["start_rel"] + QPointF(delta)
            rel.setX(min(max(rel.x(), 0.0), float(self._selection.width())))
            rel.setY(min(max(rel.y(), 0.0), float(self._selection.height())))
            self._annotations[info["index"]]["points"][0] = rel
            self.update()
            return
        if self._origin is None:
            if self._mode == "text":
                self.setCursor(Qt.SizeAllCursor if self._hit_text(point) is not None else Qt.CrossCursor)
                return
            handle = self._hit_handle(point) if self._mode == "select" else None
            cursors = {"nw": Qt.SizeFDiagCursor, "se": Qt.SizeFDiagCursor, "ne": Qt.SizeBDiagCursor,
                       "sw": Qt.SizeBDiagCursor, "n": Qt.SizeVerCursor, "s": Qt.SizeVerCursor,
                       "w": Qt.SizeHorCursor, "e": Qt.SizeHorCursor}
            hover = self._window_at(point)
            if hover != self._hover_window:
                self._hover_window = hover
                self._hover_title = self._title_for(hover)
                self.update()
            if handle:
                cursor = cursors.get(handle, Qt.CrossCursor)
            elif self._mode == "select" and self._selection.contains(point):
                cursor = Qt.SizeAllCursor
            elif not hover.isEmpty():
                cursor = Qt.PointingHandCursor
            else:
                cursor = Qt.CrossCursor
            self.setCursor(cursor)
            return
        if self._drag == "new":
            self._selection = QRect(min(point.x(), self._origin.x()), min(point.y(), self._origin.y()),
                                    abs(point.x() - self._origin.x()), abs(point.y() - self._origin.y())).intersected(self.rect())
        elif self._drag == "move":
            delta = point - self._origin
            rect = self._start_rect
            dx = min(max(delta.x(), -rect.x()), self.width() - rect.x() - rect.width())
            dy = min(max(delta.y(), -rect.y()), self.height() - rect.y() - rect.height())
            self._selection = rect.translated(dx, dy)
        elif self._drag == "draw":
            relative = QPointF(point - self._selection.topLeft())
            if self._current["tool"] == "pen":
                self._current["points"].append(relative)
            else:
                self._current["points"] = [self._current["points"][0], relative]
        elif self._drag:
            rect = self._start_rect
            left, top, right, bottom = rect.x(), rect.y(), rect.x() + rect.width(), rect.y() + rect.height()
            if "w" in self._drag:
                left = min(point.x(), right - 2)
            if "e" in self._drag:
                right = max(point.x(), left + 2)
            if "n" in self._drag:
                top = min(point.y(), bottom - 2)
            if "s" in self._drag:
                bottom = max(point.y(), top + 2)
            self._selection = QRect(left, top, right - left, bottom - top)
        self.update()

    def mouseReleaseEvent(self, event):
        if self._ocr_mode:
            if event.button() == Qt.LeftButton and self._ocr_text_origin is not None:
                self._ocr_text_origin = None
                self._ocr_copy_selected()
            return
        if self._text_drag is not None:
            self._text_drag = None
            return
        if event.button() != Qt.LeftButton or self._origin is None:
            return
        self.mouseMoveEvent(event)
        self._origin = None
        if self._drag == "draw":
            self._annotations.append(self._current)
            self._current = None
            self._redo.clear()
        if self._drag == "new" and not self._click_window.isEmpty():
            # 几乎没拖动 = 单击：直接选中光标下的整个窗口
            snap, self._click_window = QRect(self._click_window), QRect()
            moved = (event.pos() - self._press_point).manhattanLength() if self._press_point else 999
            self._press_point = None
            if moved <= 3:
                self._drag = None
                self._selection = snap.intersected(self.rect())
                self._set_mode("select")
                if self._auto_copy:
                    self._complete("copy")
                else:
                    self._position_toolbar()
                    self.update()
                return
        self._drag = None
        self._press_point = None
        self._click_window = QRect()
        if self._selection.width() < 2 or self._selection.height() < 2:
            self._selection = QRect()
            self.update()
            return
        if self._auto_copy:
            self._complete("copy")
        else:
            self._position_toolbar()
            self.update()

    def mouseDoubleClickEvent(self, event):
        if event.button() == Qt.LeftButton and self._mode == "select" and self._selection.contains(event.pos()):
            self._origin = self._drag = None
            self._complete("copy")
        else:
            self.mousePressEvent(event)

    def _hit_text(self, point):
        """返回点击命中的文字标注下标（后画的优先），未命中返回 None。"""
        for index in reversed(range(len(self._annotations))):
            item = self._annotations[index]
            if item["tool"] != "text":
                continue
            font = ui_font(14, 18)
            font.setPixelSize(16 + item["width"] * 2)
            metrics = QFontMetrics(font)
            origin = item["points"][0] + QPointF(self._selection.topLeft())
            rect = QRect(int(origin.x()) - 4, int(origin.y()) - 4,
                         metrics.horizontalAdvance(item["text"]) + 16, metrics.height() + 8)
            if rect.contains(point):
                return index
        return None

    def _open_text_editor(self, point):
        """在点击处打开就地输入框：直接打字，回车落字，Esc 取消。"""
        font = ui_font(14, 18)
        font.setPixelSize(16 + self._width * 2)
        metrics = QFontMetrics(font)
        editor = QLineEdit(self)
        editor.setFont(font)
        editor.setStyleSheet(
            "QLineEdit { background: rgba(255, 255, 255, 235); border: 1px solid #2684FF;"
            " border-radius: 3px; padding: 2px 4px; selection-background-color: #2684FF; }")
        palette = editor.palette()
        palette.setColor(QPalette.Text, self._color)
        editor.setPalette(palette)
        editor.setFixedSize(max(160, metrics.horizontalAdvance("00000000")), metrics.height() + 12)
        editor.move(min(max(point.x(), self._selection.x()), self._selection.right() - editor.width() + 1),
                    min(max(point.y(), self._selection.y()), self._selection.bottom() - editor.height() + 1))
        editor.textChanged.connect(lambda _: self._adjust_text_editor(editor, metrics))
        editor.returnPressed.connect(self._confirm_text_editor)
        self._text_anchor = QPointF(point - self._selection.topLeft())
        self._text_editor = editor
        editor.show()
        editor.setFocus()
        self.update()

    def _adjust_text_editor(self, editor, metrics):
        """输入内容变长时输入框跟随加宽。"""
        editor.resize(max(160, metrics.horizontalAdvance(editor.text()) + 40), editor.height())

    def _confirm_text_editor(self):
        """把就地输入框里的文字落为标注；空内容则丢弃。"""
        editor, self._text_editor = self._text_editor, None
        if editor is None:
            return
        text = editor.text().strip()
        editor.deleteLater()
        if not text:
            return
        self._annotations.append({"tool": "text", "points": [QPointF(self._text_anchor)],
                                  "color": QColor(self._color), "width": self._width, "text": text})
        self._redo.clear()
        self._position_toolbar()
        self.update()

    def _cancel_text_editor(self):
        editor, self._text_editor = self._text_editor, None
        if editor is not None:
            editor.deleteLater()

    def _undo(self):
        if self._annotations:
            self._redo.append(self._annotations.pop())
            self._position_toolbar()
            self.update()

    def _redo_annotation(self):
        if self._redo:
            self._annotations.append(self._redo.pop())
            self._position_toolbar()
            self.update()

    def result_image(self):
        image = crop_desktop(self.desktop, self._selection)
        painter = QPainter(image)
        painter.translate(-self._selection.topLeft())
        self._draw_annotations(painter)
        painter.end()
        return image

    def _complete(self, action):
        if self._ocr_busy or self._selection.isEmpty():
            return
        image = self.result_image()
        if action == "save" and not save_screenshot(self, image):
            return
        self._accepted = True
        self.captured.emit(image, action, self._selection.translated(self.geometry().topLeft()))
        self.close()

    def _handle_escape(self):
        """Esc：先退文字识别 / 文字输入，再关闭整个截图。"""
        if self._ocr_mode:
            self._exit_ocr_mode()
            self.ocr_status.hide()
            return
        if self._text_editor is not None:
            self._cancel_text_editor()
            return
        self.close()

    def showEvent(self, event):
        super().showEvent(event)
        self._esc_watcher.start()

    def keyPressEvent(self, event):
        key, mods = event.key(), event.modifiers()
        if key == Qt.Key_Escape:
            self._handle_escape()
        elif self._ocr_busy:
            return
        elif mods & Qt.ControlModifier and mods & Qt.ShiftModifier and key == Qt.Key_O:
            self._start_translate()
        elif mods & Qt.ControlModifier and key == Qt.Key_O:
            self._start_ocr()
        elif self._ocr_mode and mods & Qt.ControlModifier and key == Qt.Key_C:
            self._ocr_copy_selected()
        elif key in (Qt.Key_Return, Qt.Key_Enter):
            self._complete("copy")
        elif mods & Qt.ControlModifier and key in (Qt.Key_C, Qt.Key_S, Qt.Key_T):
            self._complete({Qt.Key_C: "copy", Qt.Key_S: "save", Qt.Key_T: "pin"}[key])
        elif mods & Qt.ControlModifier and key == Qt.Key_Z:
            self._redo_annotation() if mods & Qt.ShiftModifier else self._undo()
        elif key == Qt.Key_C and mods == Qt.NoModifier:
            self._update_pixel()
            QApplication.clipboard().setText(self._pixel_value(self._pixel_format))
            self.close()
        elif key == Qt.Key_X and mods == Qt.NoModifier:
            self._pixel_format = "RGB" if self._pixel_format == "HEX" else "HEX"
            self.update()
        elif key in (Qt.Key_Left, Qt.Key_Right, Qt.Key_Up, Qt.Key_Down) and not self._selection.isEmpty():
            self._exit_ocr_mode()
            self.ocr_status.hide()
            step = 10 if mods & Qt.ShiftModifier else 1
            dx = {Qt.Key_Left: -step, Qt.Key_Right: step}.get(key, 0)
            dy = {Qt.Key_Up: -step, Qt.Key_Down: step}.get(key, 0)
            rect = self._selection
            dx = min(max(dx, -rect.x()), self.width() - rect.x() - rect.width())
            dy = min(max(dy, -rect.y()), self.height() - rect.y() - rect.height())
            self._selection.translate(dx, dy)
            self._position_toolbar()
            self.update()
        else:
            super().keyPressEvent(event)

    def closeEvent(self, event):
        self._esc_watcher.stop()
        self._pixel_timer.stop()
        self._cancel_text_editor()
        if not self._accepted:
            self.cancelled.emit()
        super().closeEvent(event)


class PinnedImageWindow(QWidget):
    closed = pyqtSignal(object)

    def __init__(self, image, origin=None):
        super().__init__(None, Qt.Tool | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint)
        self.setWindowTitle("桌面贴图")
        self.setAttribute(Qt.WA_DeleteOnClose)
        self.setAttribute(Qt.WA_StyledBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setMouseTracking(True)
        self.image = image
        self._drag_offset = None
        self._scale = 1.0
        self.preview = QLabel(self)
        self.preview.setAlignment(Qt.AlignCenter)
        self.preview.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.setStyleSheet("PinnedImageWindow { background: #FFFFFF; border: 1px solid #82AFF0; }")
        self.close_btn = QPushButton("×", self)
        self.close_btn.setFixedSize(22, 22)
        self.close_btn.setCursor(Qt.PointingHandCursor)
        self.close_btn.setToolTip("关闭贴图 · 双击图片仅隐藏")
        self.close_btn.setFocusPolicy(Qt.NoFocus)
        self.close_btn.setStyleSheet("QPushButton { color: #344054; background: #FFFFFF; border: 1px solid #D9E0EA; border-radius: 3px; font-size: 18px; } QPushButton:hover { color: white; background: #E5484D; border-color: #E5484D; }")
        self.close_btn.clicked.connect(self.close)
        self.info = QLabel(self)
        self.info.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.info.setStyleSheet("color: white; background: rgba(32, 43, 61, 190); border-radius: 3px; padding: 3px 6px; font-size: 11px;")
        if origin is not None:
            self._resize_image()
            # 图片在窗口内有 2px 边框，向左上偏移使像素与原屏幕位置重合。
            self.move(origin - QPoint(2, 2))
        else:
            screen = QApplication.screenAt(QCursor.pos()) or QApplication.primaryScreen()
            area = screen.availableGeometry()
            logical = image.size() / image.devicePixelRatio()
            self._scale = min(1.0, area.width() * 0.75 / logical.width(), area.height() * 0.75 / logical.height())
            self._resize_image()
            position = QCursor.pos() + QPoint(18, 18)
            self.move(min(max(position.x(), area.x()), area.x() + area.width() - self.width()),
                      min(max(position.y(), area.y()), area.y() + area.height() - self.height()))
        self.close_btn.hide()
        self.info.hide()

    def _resize_image(self):
        logical = self.image.size() / self.image.devicePixelRatio()
        self.resize(max(32, round(logical.width() * self._scale)) + 4,
                    max(32, round(logical.height() * self._scale)) + 4)
        self._update_info()

    def _update_info(self):
        self.info.setText("%s%% · 透明度 %s%%" % (round(self._scale * 100), round((1 - self.windowOpacity()) * 100)))
        self.info.adjustSize()
        self.info.move(5, max(5, self.height() - self.info.height() - 5))

    def resizeEvent(self, event):
        self.preview.setGeometry(self.rect().adjusted(2, 2, -2, -2))
        dpr = self.devicePixelRatioF()
        pixmap = self.image.scaled(self.preview.size() * dpr, Qt.KeepAspectRatio, Qt.SmoothTransformation)
        pixmap.setDevicePixelRatio(dpr)
        self.preview.setPixmap(pixmap)
        self.close_btn.move(self.width() - 26, 4)
        self.close_btn.raise_()
        self.info.raise_()
        self._update_info()
        super().resizeEvent(event)

    def enterEvent(self, event):
        self.close_btn.show()
        self.info.show()
        super().enterEvent(event)

    def leaveEvent(self, event):
        self.close_btn.hide()
        self.info.hide()
        super().leaveEvent(event)

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.setFocus()
            self._drag_offset = event.globalPos() - self.pos()

    def mouseMoveEvent(self, event):
        if self._drag_offset is not None and event.buttons() & Qt.LeftButton:
            self.move(event.globalPos() - self._drag_offset)

    def mouseReleaseEvent(self, event):
        self._drag_offset = None

    def mouseDoubleClickEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._drag_offset = None
            self.hide()

    def _zoom(self, scale, anchor=None):
        anchor = QPointF(anchor if anchor is not None else self.rect().center())
        global_anchor = QPointF(self.pos()) + anchor
        ratio_x, ratio_y = anchor.x() / self.width(), anchor.y() / self.height()
        self._scale = min(5.0, max(0.1, scale))
        self._resize_image()
        self.move(round(global_anchor.x() - self.width() * ratio_x), round(global_anchor.y() - self.height() * ratio_y))

    def _set_opacity(self, value):
        self.setWindowOpacity(min(1.0, max(0.1, value)))
        self._update_info()

    def wheelEvent(self, event):
        delta = event.angleDelta().y()
        if delta:
            if event.modifiers() & Qt.ControlModifier:
                self._set_opacity(self.windowOpacity() + (0.1 if delta > 0 else -0.1))
            else:
                self._zoom(self._scale * (1.1 if delta > 0 else 1 / 1.1), event.pos())
        event.accept()

    def contextMenuEvent(self, event):
        menu = QMenu(self)
        menu.addAction("复制图片\tCtrl+C", lambda: QApplication.clipboard().setImage(self.image.toImage()))
        menu.addAction("保存 PNG\tCtrl+S", lambda: save_screenshot(self, self.image))
        menu.addAction("原始大小\t0", lambda: self._zoom(1.0))
        opacity = menu.addMenu("不透明度 · Ctrl+滚轮")
        for percent in (100, 75, 50, 25):
            action = opacity.addAction("%s%%" % percent)
            action.setCheckable(True)
            action.setChecked(abs(self.windowOpacity() - percent / 100) < 0.01)
            action.triggered.connect(lambda checked, value=percent: self._set_opacity(value / 100))
        menu.addSeparator()
        menu.addAction("隐藏贴图\t双击 / Esc", self.hide)
        menu.addAction("关闭贴图\tDelete", self.close)
        menu.exec_(event.globalPos())

    def keyPressEvent(self, event):
        key, mods = event.key(), event.modifiers()
        if key == Qt.Key_Escape:
            self.hide()
        elif key == Qt.Key_Delete:
            self.close()
        elif key == Qt.Key_C and mods & Qt.ControlModifier:
            QApplication.clipboard().setImage(self.image.toImage())
        elif key == Qt.Key_S and mods & Qt.ControlModifier:
            save_screenshot(self, self.image)
        elif key == Qt.Key_0 and not mods:
            self._zoom(1.0)
        elif key in (Qt.Key_Plus, Qt.Key_Equal, Qt.Key_Minus):
            increase = key != Qt.Key_Minus
            if mods & Qt.ControlModifier:
                self._set_opacity(self.windowOpacity() + (0.1 if increase else -0.1))
            else:
                self._zoom(self._scale * (1.1 if increase else 1 / 1.1))
        else:
            super().keyPressEvent(event)

    def closeEvent(self, event):
        self.closed.emit(self)
        super().closeEvent(event)


class LongShotOverlay(QWidget):
    """长截图选区：拖拽框出区域，之后手动滚动逐帧抓拍。"""

    selected = pyqtSignal(QRect)   # 屏幕逻辑坐标
    cancelled = pyqtSignal()

    def __init__(self, desktop, geometry):
        super().__init__(None, Qt.Window | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint)
        self.setAttribute(Qt.WA_DeleteOnClose)
        self.setGeometry(geometry)
        self.setCursor(Qt.CrossCursor)
        self.setMouseTracking(True)
        self.desktop = desktop
        self._origin_offset = geometry.topLeft()
        self._origin = None
        self._rect = QRect()
        self._accepted = False
        self._esc_watcher = KeyStateWatcher(("esc",), self)
        self._esc_watcher.pressed.connect(lambda _name: self.close())

    def showEvent(self, event):
        super().showEvent(event)
        self._esc_watcher.start()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.drawPixmap(0, 0, self.desktop)
        painter.fillRect(self.rect(), QColor(0, 0, 0, 150))
        if not self._rect.isEmpty():
            painter.save()
            painter.setClipRect(self._rect)
            painter.drawPixmap(0, 0, self.desktop)
            painter.restore()
            painter.setPen(QPen(QColor("#1A73E8"), 2))
            painter.setBrush(Qt.NoBrush)
            painter.drawRect(self._rect.adjusted(1, 1, -1, -1))
            # 四角白色把手，让选中范围一眼可辨
            painter.setPen(Qt.NoPen)
            painter.setBrush(QColor("#FFFFFF"))
            for corner in (self._rect.topLeft(), self._rect.topRight(),
                           self._rect.bottomLeft(), self._rect.bottomRight()):
                painter.drawRect(QRect(corner.x() - 4, corner.y() - 4, 8, 8))
            painter.setFont(ui_font(9, 12))
            tag_top = self._rect.top() - 22 if self._rect.top() >= 24 else self._rect.top() + 4
            tag = QRect(self._rect.left(), tag_top,
                        min(120, self._rect.width()), 20)
            painter.setBrush(QColor(255, 255, 255, 230))
            painter.setPen(Qt.NoPen)
            painter.drawRoundedRect(tag, 3, 3)
            painter.setPen(QColor("#1A73E8"))
            painter.drawText(tag.adjusted(5, 0, -5, 0), Qt.AlignLeft | Qt.AlignVCenter,
                             "%d × %d" % (self._rect.width(), self._rect.height()))
        painter.setFont(ui_font(10, 13))
        metrics = painter.fontMetrics()
        hint = "拖拽框选长截图区域 · 松开后自动滚动拼接 · Esc 取消"
        width = metrics.horizontalAdvance(hint) + 32
        bar = QRect((self.width() - width) // 2, 22, width, 40)
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor(32, 43, 61, 225))
        painter.drawRoundedRect(bar, 8, 8)
        painter.setPen(QColor("#FFFFFF"))
        painter.drawText(bar.adjusted(16, 0, -16, 0), Qt.AlignLeft | Qt.AlignVCenter, hint)

    def mousePressEvent(self, event):
        if event.button() == Qt.RightButton:
            self.close()
            return
        if event.button() != Qt.LeftButton:
            return
        self._origin = event.pos()
        self._rect = QRect(self._origin, self._origin)
        self.update()

    def mouseMoveEvent(self, event):
        if self._origin is None:
            return
        self._rect = QRect(self._origin, event.pos()).normalized()
        self.update()

    def mouseReleaseEvent(self, event):
        if event.button() != Qt.LeftButton or self._origin is None:
            return
        self._origin = None
        rect = self._rect.normalized().intersected(self.rect())
        if rect.width() < 30 or rect.height() < 30:
            self._rect = QRect()
            self.update()
            return
        self._accepted = True
        # 先隐藏遮罩层再发信号：否则首帧会把变暗的遮罩和选区框一起拍进去
        self.hide()
        self.selected.emit(rect.translated(self._origin_offset))
        self.close()

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Escape:
            self.close()
        else:
            super().keyPressEvent(event)

    def closeEvent(self, event):
        self._esc_watcher.stop()
        if not self._accepted:
            self.cancelled.emit()
        super().closeEvent(event)


class LongShotSession(QObject):
    """长截图：自动滚动逐帧抓拍，也可暂停后自己滚动、按空格抓拍。"""

    progress = pyqtSignal(int, int)      # 已拼接高度（设备像素）、帧数
    notice = pyqtSignal(str)             # 操作提示
    mode_changed = pyqtSignal(bool)      # True=自动滚动中
    finished = pyqtSignal(object, str)   # QImage、结果说明

    def __init__(self, rect, parent=None):
        super().__init__(parent)
        self.rect = rect                 # 屏幕逻辑坐标
        self.mask = None                 # 抓屏时临时隐藏的提示条
        self.auto = True
        self._rows = []
        self._last_frame = None
        self._dpr = 1.0
        self._done = False
        self._frames = 0
        self._busy = False
        self._notches = 1.0
        # 一格滚多少像素：首帧后按实测校准；默认值只是占位
        self._pixels_per_notch = 200.0
        self._calibrated = False
        # 先滚不足一格探一下（Windows 实测 0.4 格≈80 px）：步子太大第一步就会把重叠冲掉。
        # 不同 App 一格位移差别极大，滚不动时由 _adapt_probe 逐次加倍。
        self._probe_notches = 0.4
        # 最小步长：再小不少程序会先把滚轮量累积起来、之后突跳，反而更不可控
        self._min_notches = 0.4
        # 滚过头时逐步缩小步长
        self._step_scale = 1.0
        # 刚回滚过一帧，下一帧画面不变属于预期，不计入「到底部」判定
        self._resyncing = False
        self._adapt_retry = 0
        self._no_tail_streak = 0
        self._last_result = "ok"
        self._still = 0
        self._cursor = QCursor.pos()

    # ---------- 对外接口 ----------
    def start(self):
        """抓首帧，随后按 auto 状态自动滚动或等待手动抓拍。"""
        if self._last_frame is not None or self._busy or self._done:
            return
        self._request_grab(first=True)

    def capture(self):
        """手动抓一帧（会自动暂停自动滚动）。"""
        if self._busy or self._done or self._last_frame is None:
            return
        self.set_auto(False)
        self._request_grab(first=False)

    def set_auto(self, enabled):
        if self._done or self.auto == enabled:
            return
        self.auto = enabled
        self.mode_changed.emit(enabled)
        if enabled:
            QTimer.singleShot(200, self._auto_step)

    def finish(self):
        """结束拼接并输出结果。"""
        if self._last_frame is None:
            self._finish("还没有抓拍到画面", ok=False)
            return
        self._finish("共 %d 帧" % self._frames)

    def cancel(self):
        if not self._done:
            self._done = True
            QCursor.setPos(self._cursor)
            self.finished.emit(None, "已取消长截图")

    # ---------- 自动滚动 ----------
    def _auto_step(self):
        if self._done or not self.auto or self._busy:
            return
        if self._total_height() >= LONG_SHOT_MAX_HEIGHT:
            self._finish("已达到最大长度 %d 像素" % LONG_SHOT_MAX_HEIGHT)
            return
        if not self._rows:
            return
        frame_height = self._rows[0].height
        if self._calibrated:
            target = max(60.0, frame_height * 0.45) * self._step_scale
            notches = target / self._pixels_per_notch
            # 单次滚动不超过选区高度的 70%，保证两帧之间总有重叠
            ceiling = max(self._min_notches, frame_height * 0.7 / self._pixels_per_notch)
            notches = min(notches, ceiling)
        else:
            # 还没实测出「一格滚多少像素」：先用很小的探测步长，失败后自动调整
            notches = self._probe_notches * self._step_scale
        notches = max(self._min_notches, min(float(notches), 12.0))
        self._notches = notches
        scroll_screen_at(self.rect.center(), notches)
        QTimer.singleShot(320, lambda: self._request_grab(first=False))

    # ---------- 抓屏与拼接 ----------
    def _request_grab(self, first):
        if self._done or self._busy:
            return
        self._busy = True
        if self.mask is not None:
            self.mask.hide()
        QTimer.singleShot(160, lambda: self._do_grab(first))

    def _do_grab(self, first):
        self._busy = False
        if self._done:
            return
        try:
            appended = self._take(first)
        except Exception:
            # 这里是 Qt 定时器槽：异常漏出去 PyQt5 会直接 qFatal 结束进程（表现为闪退），
            # 所以就地兜住，写成日志再给用户一句提示。
            detail = traceback.format_exc()
            write_startup_log("长截图抓帧失败：\n" + detail)
            self._finish("长截图失败：%s" % detail.strip().splitlines()[-1][:160], ok=False)
            return
        if self._done:
            return
        self._show_mask()
        if self.auto:
            if not appended:
                self._adapt_probe()
            QTimer.singleShot(150 if appended else 350, self._auto_step)

    def _show_mask(self):
        if self.mask is None:
            return
        self.mask.show()
        self.mask.raise_()
        self.mask.activateWindow()
        self.mask.setFocus()
        QTimer.singleShot(40, self.mask._refocus)

    def _take(self, first):
        image = self._grab()
        if image is None:
            self._last_result = "error"
            self._finish("无法读取屏幕，请检查系统的屏幕录制权限", ok=False)
            return False
        current = qimage_to_image(image)
        if first:
            self._rows = [current]
            self._last_frame = current
            self._frames = 1
            self.progress.emit(current.height, self._frames)
            self._last_result = "ok"
            return True
        if frame_identical(current, self._last_frame):
            self._last_result = "still"
            if self._resyncing:
                # 刚从「滚过头」回退，画面回到原样是正常的，接着用更小的步长重试
                self._resyncing = False
                self._still = 0
                return False
            if self.auto and self._notches < 1.0 and self._still == 0:
                # 不足一格时有的程序会先累积滚轮量，当帧没动不代表到底
                self._last_result = "still"
                return False
            if self.auto:
                self._still += 1
                # 连续两次画面不动就认为到底了，自动完成
                if self._still >= 2:
                    self._finish("共 %d 帧（已到底部）" % self._frames)
                return False
            self.notice.emit("画面没有变化：请先滚动页面再按空格")
            return False
        start = self._overlap_offset(self._last_frame, current)
        if start is None:
            self._last_result = "no_overlap"
            if self.auto and self._notches > self._min_notches * 1.01:
                # 滚过头了：先退回原位，再用一半步长重来，别直接丢内容/报废本次长截图
                scroll_screen_at(self.rect.center(), -self._notches)
                self._step_scale = max(0.25, self._step_scale * 0.5)
                self._resyncing = True
                self._still = 0
                self._last_result = "rolled_back"
                self.notice.emit("滚动幅度过大，已回退并按一半步长重试")
                return False
            if not self.auto:
                self.notice.emit("找不到重叠部分：滚动幅度请控制在选区高度的 80% 以内再按空格")
            elif self._calibrated or self._notches <= self._min_notches * 1.01:
                # 已经是最小步长还是找不到重叠：别再空转，交回手动模式
                self.set_auto(False)
                self.notice.emit("自动滚动没找到重叠部分，已暂停 · 手动滚动后按空格继续")
            return False
        tail = current.crop((0, start, current.width, current.height))
        remaining = LONG_SHOT_MAX_HEIGHT - self._total_height()
        if tail.height > remaining:
            tail = tail.crop((0, 0, tail.width, max(0, remaining)))
        if tail.height == 0:
            self._last_result = "no_tail"
            if self._total_height() >= LONG_SHOT_MAX_HEIGHT:
                self._finish("已达到最大长度 %d 像素" % LONG_SHOT_MAX_HEIGHT)
            elif not self.auto:
                self.notice.emit("画面没有新增内容：请继续滚动后再按空格")
            return False
        self._rows.append(tail)
        self._last_frame = current
        self._frames += 1
        self._still = 0
        self._resyncing = False
        self._adapt_retry = 0
        self._no_tail_streak = 0
        self._last_result = "ok"
        if start > 0:
            # start 是「新内容在当帧里的起始行」，实际位移 = 帧高 - start
            shift = float(current.height - start)
            measured = shift / max(0.01, float(self._notches))
            if not self._calibrated and measured >= 20.0:
                self._pixels_per_notch = measured
                self._calibrated = True
            elif self._calibrated and measured >= 20.0:
                # 用本次实测轻微修正，避免一路累积误差
                self._pixels_per_notch = 0.7 * self._pixels_per_notch + 0.3 * measured
            overlap_ratio = start / max(1.0, float(current.height))
            if overlap_ratio < 0.2:
                self._step_scale = max(0.25, self._step_scale * 0.6)
            elif overlap_ratio > 0.45:
                self._step_scale = min(1.0, self._step_scale * 1.2)
        self.progress.emit(self._total_height(), self._frames)
        return True

    def _adapt_probe(self):
        """自动模式下这一格没拼上：调整探测步长再试，实在找不到合适步长才暂停。

        不同 App 一格滚轮位移差别极大（文本编辑器约 20 像素、浏览器约 160 像素），
        所以不能写死一个步长，靠失败反馈自动收敛。
        """
        if self._done or not self.auto:
            return
        result = self._last_result
        if result == "still":
            if self._still >= 2:
                return                     # 真的到底了，_take 里已经收尾
            self._no_tail_streak = 0
            self._probe_notches = min(40, self._probe_notches * 2)
        elif result == "no_tail":
            # 画面没往上走：可能是这一格滚不动（步长太小），也可能是真的到底了
            self._no_tail_streak += 1
            if self._no_tail_streak >= 3:
                self._finish("共 %d 帧（已到底部）" % self._frames)
                return
            self._probe_notches = min(40, self._probe_notches * 2)
        elif result == "no_overlap":
            # 滚过头了，「新内容」全部跑出画面（步长已到下限时 _take 会直接转手动）
            self._no_tail_streak = 0
            self._probe_notches = max(self._min_notches, self._probe_notches / 2)
        else:
            return
        self._adapt_retry += 1
        if self._adapt_retry > 5:
            self.auto = False
            self.mode_changed.emit(False)
            self.notice.emit("自动滚动没找到合适的步长，已暂停 · 手动滚动后按空格继续")

    def _grab(self):
        try:
            desktop, geometry = capture_desktop()
        except (OSError, ValueError):
            return None
        self._dpr = desktop.devicePixelRatio() or 1.0
        rectangle = QRect(self.rect.topLeft() - geometry.topLeft(), self.rect.size())
        cropped = crop_desktop(desktop, rectangle)
        return None if cropped.isNull() else cropped.toImage()

    def _overlap_offset(self, previous, current):
        """返回 current 中新增内容的起始行；找不到可靠重叠返回 None。

        纯 Pillow 实现：先块平均降采样做粗匹配，再在原分辨率逐行精修。
        相似度是平均绝对差（见 screenkit.match_score），不依赖 numpy。
        依次用底部两段条带做匹配（兼容滚动幅度不同的情况），
        每段都要求两处条带结果一致，避免页面元素重复时拼错或丢行。
        """
        if previous.width != current.width:
            return None
        previous_gray = gray_image(previous)
        current_gray = gray_image(current)
        factor = max(1, min(8, previous_gray.width // 320))
        previous_small = block_mean(previous_gray, factor)
        current_small = block_mean(current_gray, factor)
        previous_height = previous_gray.height
        for first_fraction, second_fraction in ((0.6, 0.82), (0.82, 0.92)):
            offsets = []
            for fraction in (first_fraction, second_fraction):
                top = max(8, int(previous_height * fraction))
                coarse = best_vertical_offset(previous_small, current_small, top // factor)
                if coarse is None:
                    break
                # 粗匹配误差不超过一个降采样块，精修时把附近几个像素都试一遍
                strip_height = previous_height - top
                window = coarse * factor - strip_height
                best_score, best = -2.0, window
                for candidate in range(window - factor - 2, window + factor + 3):
                    score = offset_score(previous_gray, current_gray, top, candidate)
                    if score > best_score:
                        best_score, best = score, candidate
                if best_score < 0.7:
                    break
                offsets.append(best + strip_height)
            if len(offsets) == 2 and abs(offsets[0] - offsets[1]) <= 2:
                return offsets[0]
        return None

    def _total_height(self):
        return sum(row.height for row in self._rows)

    def _finish(self, message, ok=True):
        if self._done:
            return
        self._done = True
        QCursor.setPos(self._cursor)
        if self._frames <= 1 and ok:
            hint = "未检测到滚动"
            if sys.platform == "darwin":
                try:
                    if not mac_input_access()[0]:
                        hint += "：缺少「辅助功能」权限"
                except Exception:
                    pass
            message = "共 1 帧 · %s" % hint
        if not ok or not self._rows:
            self.finished.emit(None, message)
            return
        merged = stack_images(self._rows)
        width, height = merged.width, merged.height
        image = QImage(merged.tobytes(), width, height, width * 3, QImage.Format_RGB888).copy()
        image.setDevicePixelRatio(self._dpr)
        self.finished.emit(image, message)


class LongShotStatus(QWidget):
    """长截图进行中的悬浮状态条（自动滚动 / 手动抓拍）。"""

    capture_requested = pyqtSignal()
    finish_requested = pyqtSignal()
    cancel_requested = pyqtSignal()
    auto_toggled = pyqtSignal(bool)

    def __init__(self):
        super().__init__(None, Qt.Tool | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint)
        self.setAttribute(Qt.WA_ShowWithoutActivating, False)
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setFocusPolicy(Qt.StrongFocus)
        # 状态条同样可能拿不到焦点：Esc 取消、空格抓拍、回车完成都读键态兜底
        self._key_watcher = KeyStateWatcher(("esc", "space", "enter"), self)
        self._key_watcher.pressed.connect(self._on_key_state)
        self.setStyleSheet("QWidget { background: #202B3D; border-radius: 10px; }"
                           "QLabel { color: #FFFFFF; background: transparent; }"
                           "QPushButton { color: #FFFFFF; background: #38465C; border: none;"
                           " border-radius: 6px; padding: 5px 14px; }"
                           "QPushButton:hover { background: #46566F; }")
        layout = QHBoxLayout(self)
        layout.setContentsMargins(16, 10, 12, 10)
        layout.setSpacing(10)
        self.label = QLabel("正在自动滚动，逐帧拼接长图")
        self.label.setFont(ui_font(10, 13))
        layout.addWidget(self.label)
        self._height = 0
        self._frames = 0
        self._auto = True
        self.auto_btn = QPushButton("暂停自动 · 空格")
        self.auto_btn.setCursor(Qt.PointingHandCursor)
        self.auto_btn.clicked.connect(lambda: self.auto_toggled.emit(not self._auto))
        layout.addWidget(self.auto_btn)
        for text, signal in (("完成 · 回车", self.finish_requested),
                             ("取消 · Esc", self.cancel_requested)):
            button = QPushButton(text)
            button.setCursor(Qt.PointingHandCursor)
            button.clicked.connect(signal.emit)
            layout.addWidget(button)
        self.adjustSize()
        self._place()

    def _place(self):
        screen = QApplication.primaryScreen().availableGeometry()
        self.move(screen.center().x() - self.width() // 2, screen.top() + 90)

    def _text(self):
        if self._auto:
            return "正在自动滚动 · 已拼 %d 像素 · %d 帧" % (self._height, self._frames)
        return "已暂停 · 已拼 %d 像素 · %d 帧 · 自己滚动后按空格抓拍" % (self._height, self._frames)

    def set_progress(self, height, frames):
        self._height, self._frames = height, frames
        self.label.setText(self._text())
        self.adjustSize()
        self._place()

    def set_auto(self, enabled):
        self._auto = enabled
        self.auto_btn.setText("暂停自动 · 空格" if enabled else "继续自动")
        self.label.setText(self._text())
        self.adjustSize()
        self._place()
        self._refocus()

    def set_notice(self, text):
        self.label.setText(text)
        self.adjustSize()
        self._place()
        self._refocus()

    def _on_key_state(self, name):
        if not self.isVisible():
            return
        if name == "esc":
            self.cancel_requested.emit()
        elif name == "space":
            self.capture_requested.emit()
        else:
            self.finish_requested.emit()

    def showEvent(self, event):
        super().showEvent(event)
        self._key_watcher.start()

    def closeEvent(self, event):
        self._key_watcher.stop()
        super().closeEvent(event)

    def _refocus(self):
        self.raise_()
        self.activateWindow()
        self.setFocus()

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Space:
            self.capture_requested.emit()
        elif event.key() in (Qt.Key_Return, Qt.Key_Enter):
            self.finish_requested.emit()
        elif event.key() == Qt.Key_Escape:
            self.cancel_requested.emit()
        else:
            super().keyPressEvent(event)


class LongShotPreview(QDialog):
    """长截图结果预览：可滚动查看、复制或保存。"""

    def __init__(self, image, message="", parent=None):
        super().__init__(parent)
        self.image = image
        self.setWindowTitle("长截图预览")
        self.resize(880, 640)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 12, 14, 12)
        layout.setSpacing(10)
        dpr = image.devicePixelRatio() or 1.0
        info = QLabel("尺寸：%d × %d%s" % (round(image.width() / dpr), round(image.height() / dpr),
                                        ("  ·  " + message) if message else ""))
        info.setStyleSheet("color: #53657E;")
        layout.addWidget(info)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet("QScrollArea { border: 1px solid #E4EAF2; border-radius: 8px; background: #F5F7FB; }")
        label = QLabel()
        label.setAlignment(Qt.AlignTop | Qt.AlignHCenter)
        pixmap = QPixmap.fromImage(image)
        viewport_width = 820
        if pixmap.width() > viewport_width:
            pixmap = pixmap.scaledToWidth(viewport_width, Qt.SmoothTransformation)
        label.setPixmap(pixmap)
        scroll.setWidget(label)
        layout.addWidget(scroll, 1)
        buttons = QHBoxLayout()
        buttons.addStretch(1)
        copy_btn = QPushButton("复制到剪贴板 · Ctrl+C")
        copy_btn.clicked.connect(self._copy)
        save_btn = QPushButton("保存 PNG · Ctrl+S")
        save_btn.clicked.connect(self._save)
        close_btn = QPushButton("关闭 · Esc")
        close_btn.clicked.connect(self.close)
        for button in (copy_btn, save_btn, close_btn):
            button.setCursor(Qt.PointingHandCursor)
            buttons.addWidget(button)
        layout.addLayout(buttons)

    def _copy(self):
        QApplication.clipboard().setImage(self.image)
        self.setWindowTitle("长截图预览 · 已复制")

    def _save(self):
        if save_screenshot(self, self.image):
            self.setWindowTitle("长截图预览 · 已保存")

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Escape:
            self.close()
        elif event.key() == Qt.Key_C and event.modifiers() & Qt.ControlModifier:
            self._copy()
        elif event.key() == Qt.Key_S and event.modifiers() & Qt.ControlModifier:
            self._save()
        else:
            super().keyPressEvent(event)


class ScreenshotTool(QObject):
    def __init__(self, main):
        super().__init__(main)
        self.main = main
        self.overlay = None
        self.pins = []
        self._ocr_worker = None
        self._ocr_workers = []
        self._translate_worker = None
        self._pending_translate = False
        self._restore_windows = []
        self._auto_copy = False
        self._prev_pid = None
        self._prev_hwnd = None
        self._prev_own = True
        self._quitting = False
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self._take_capture)
        QApplication.instance().aboutToQuit.connect(self.stop)

    def capture(self):
        self._begin_capture(False)

    def capture_copy(self):
        self._begin_capture(True)

    def _begin_capture(self, auto_copy):
        if self.overlay is not None:
            self.overlay.close()
            return
        if self._timer.isActive():
            return
        self._prev_pid = _mac_frontmost_pid()
        # 前台就是本应用自己（比如从工具箱里点截图）时，收尾该把主窗口正常还原；
        # 前台是别的应用时只把主窗口放回去、不抢焦点，也不顶到最前面。
        self._prev_own = self._prev_pid is None
        if platform.system() == "Windows":
            user32 = ctypes.windll.user32
            user32.GetForegroundWindow.restype = ctypes.c_void_p
            self._prev_hwnd = user32.GetForegroundWindow()
            pid = ctypes.c_ulong()
            user32.GetWindowThreadProcessId.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_ulong)]
            user32.GetWindowThreadProcessId(ctypes.c_void_p(self._prev_hwnd), ctypes.byref(pid))
            self._prev_own = pid.value == os.getpid()
        self._auto_copy = auto_copy
        self._restore_windows = [self.main] if self.main.isVisible() else []
        for window in self._restore_windows:
            window.hide()
        self._timer.start(180)

    def _take_capture(self):
        try:
            desktop, geometry = capture_desktop()
        except (OSError, ValueError) as exc:
            self._restore()
            QMessageBox.warning(self.main, "截图失败", str(exc))
            return
        self.overlay = CaptureOverlay(desktop, geometry, self._auto_copy)
        self.overlay.captured.connect(self._finish_capture)
        self.overlay.cancelled.connect(self._cancel_capture)
        self.overlay.ocr_requested.connect(self._recognize_text)
        self.overlay.translate_requested.connect(self._begin_translate)
        self.overlay.show()
        if self.overlay.geometry() != geometry:
            # 多屏时系统偶尔会把无边框窗口卡在单块屏里，show 之后按虚拟桌面矩形硬掰回去
            self.overlay.setGeometry(geometry)
        self.overlay.raise_()
        self.overlay.activateWindow()
        self.overlay.setFocus()
        if _mac_is_cocoa():
            _mac_activate_app()   # 后台应用的覆盖层不一定能自己抢到前台

    def _restore(self):
        windows, self._restore_windows = self._restore_windows, []
        quiet_until = time.monotonic() + 1.2
        if not self._quitting:
            for window in windows:
                nonactivating = window.testAttribute(Qt.WA_ShowWithoutActivating)
                window.setAttribute(Qt.WA_ShowWithoutActivating)
                window.show()
                window.setAttribute(Qt.WA_ShowWithoutActivating, nonactivating)
            if self._prev_pid:
                _mac_reactivate(self._prev_pid)
            if self._prev_hwnd:
                user32 = ctypes.windll.user32
                user32.SetForegroundWindow.argtypes = [ctypes.c_void_p]
                user32.SetForegroundWindow(self._prev_hwnd)
            if windows and not self._prev_own:
                # 用户原来在别的应用里干活：主窗口只放回原位，压到其它窗口后面，
                # 并在接下来的一小段时间里不许「应用激活」把主窗口抬上来
                for window in windows:
                    window_show_without_activating(window, keep_back=True)
                setattr(self.main, "_raise_quiet_until", quiet_until)
                _mac_hold_back(self.main, self._prev_pid)
        self._prev_pid = None
        self._prev_hwnd = None
        self._prev_own = True

    def _recognize_text(self, image, translate=False):
        worker = ScreenshotOcrWorker(image, self, translate=translate)
        self._ocr_worker = worker
        self._ocr_workers.append(worker)
        worker.result_ready.connect(self._ocr_result)
        worker.finished.connect(self._ocr_worker_finished)
        worker.start()

    def _ocr_result(self, layout, source, error):
        if self.sender() is self._ocr_worker and self.overlay is not None:
            self._ocr_worker = None
            translating = self._pending_translate
            self._pending_translate = False
            self.overlay.set_ocr_result(layout, source, error, keep_busy=translating)
            if translating:
                lines = list(self.overlay.ocr_line_texts() or []) if self.overlay is not None else []
                if layout is None or error:
                    # 识别阶段就失败了：状态行已写明原因，别再覆盖成「没有可翻译的英文」
                    self.overlay._set_ocr_busy(False)
                elif not lines:
                    self.overlay.set_translations([], "")
                else:
                    self._start_translation(lines)

    def _begin_translate(self, image):
        """翻译：先本地 OCR 拿逐行原文，识别不出才让大模型直接读图，然后翻译文字。"""
        self._pending_translate = True
        self._recognize_text(image, translate=True)

    def _start_translation(self, lines):
        worker = ScreenshotTranslateWorker(lines, self)
        self._translate_worker = worker
        self._ocr_workers.append(worker)
        worker.result_ready.connect(self._translation_result)
        worker.finished.connect(self._ocr_worker_finished)
        worker.start()

    def _translation_result(self, pairs, error):
        if self.sender() is self._translate_worker and self.overlay is not None:
            self._translate_worker = None
            self.overlay.set_translations(pairs, error)

    def _ocr_worker_finished(self):
        worker = self.sender()
        self._ocr_workers.remove(worker)
        worker.deleteLater()

    def _cancel_ocr(self):
        worker, self._ocr_worker = self._ocr_worker, None
        if worker is not None:
            worker.cancel()
        self._pending_translate = False
        translate_worker, self._translate_worker = self._translate_worker, None
        if translate_worker is not None:
            translate_worker.cancel()

    def _cancel_capture(self):
        self._cancel_ocr()
        self.overlay = None
        self._restore()

    def _finish_capture(self, image, action, rectangle):
        self.overlay = None
        self._restore()
        # 只有"复制并完成"才写剪贴板；贴图不写，否则会把刚识别并复制的文字覆盖成图片
        if action == "copy":
            QApplication.clipboard().setImage(image.toImage())
        if action == "pin":
            self.pin(image, rectangle.topLeft())

    def paste(self):
        clipboard = QApplication.clipboard().mimeData()
        image = QApplication.clipboard().pixmap() if clipboard and clipboard.hasImage() else QPixmap()
        if image.isNull() and clipboard and clipboard.hasUrls():
            urls = clipboard.urls()
            if len(urls) == 1 and urls[0].isLocalFile():
                image = QPixmap(urls[0].toLocalFile())
        if image.isNull():
            QMessageBox.information(self.main, "贴图", "剪贴板中没有图片，请先复制一张图片或截屏")
            return
        self.pin(image)

    def pin(self, image, origin=None):
        pin = PinnedImageWindow(image, origin)
        pin.closed.connect(self._remove_pin)
        self.pins.append(pin)
        pin.show()
        pin.raise_()
        return pin

    def _remove_pin(self, pin):
        self.pins.remove(pin)

    def toggle_pins(self):
        show = not any(pin.isVisible() for pin in self.pins)
        for pin in self.pins:
            pin.setVisible(show)

    def stop(self):
        self._quitting = True
        self._timer.stop()
        if self.overlay is not None:
            self.overlay.close()
            self.overlay = None
        for pin in list(self.pins):
            pin.close()
        for worker in list(self._ocr_workers):
            worker.cancel()
        for worker in list(self._ocr_workers):
            worker.wait()
        self._restore_windows.clear()


class AdbTask(QThread):
    """在后台跑一次 adb 操作（安装/卸载/刷新设备），结果回主线程。"""

    done = pyqtSignal(object)

    def __init__(self, func, parent=None):
        super().__init__(parent)
        self._func = func

    def run(self):
        try:
            result = self._func()
        except Exception as exc:  # adb 不在、超时、权限不足都统一提示
            result = ("error", str(exc)[:400])
        self.done.emit(result)


class AdbDownloadWorker(QThread):
    """下载 Google 官方 platform-tools 并解出 adb。"""

    progress = pyqtSignal(int, int)
    status = pyqtSignal(str)
    ready = pyqtSignal(str)
    failed = pyqtSignal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.cancelled = threading.Event()

    def cancel(self):
        self.cancelled.set()

    def run(self):
        try:
            self.status.emit("正在从 Google 下载 platform-tools…")
            path = adbkit.download_adb(
                progress=lambda done, total: self.progress.emit(done, total),
                cancelled=self.cancelled)
            self.ready.emit(path)
        except InterruptedError:
            pass
        except Exception as exc:
            if not self.cancelled.is_set():
                self.failed.emit(str(exc)[:300])


def _windows_force_foreground(widget):
    """Windows：把窗口从最小化拉回来并抢到最前。

    Qt 的 raise_/activateWindow 在 Windows 上不保证生效：窗口最小化时 isVisible()
    仍然是 True，只 raise 不会解除最小化；还有「只有前台进程才能抢焦点」的限制，
    后台进程调用 SetForegroundWindow 只会闪一下任务栏。这里补两步系统调用。
    """
    if sys.platform != "win32":
        return
    try:
        user32 = ctypes.windll.user32
        hwnd = int(widget.winId())
        user32.ShowWindow(hwnd, 9)  # SW_RESTORE
        user32.SetForegroundWindow(hwnd)
        if user32.GetForegroundWindow() != hwnd:
            # 模拟一次 Alt 键，系统才会把前台权限交给本进程
            user32.keybd_event(0x12, 0, 0, 0)
            user32.keybd_event(0x12, 0, 2, 0)
            user32.SetForegroundWindow(hwnd)
    except Exception:
        pass


def _raise_above_menubar(widget):
    """macOS：把窗口层级抬到菜单栏 / Dock 之上，否则铺不满整块屏幕。"""
    if sys.platform != "darwin":
        return
    try:
        import ctypes
        from ctypes import c_void_p, c_char_p, c_long, c_ulong

        objc = ctypes.cdll.LoadLibrary("/usr/lib/libobjc.A.dylib")
        objc.sel_registerName.restype = c_void_p
        objc.sel_registerName.argtypes = [c_char_p]

        def sel(name):
            return objc.sel_registerName(name.encode())

        def send(restype, argtypes, *args):
            fn = objc.objc_msgSend
            fn.restype = restype
            fn.argtypes = argtypes
            return fn(*args)

        view = c_void_p(int(widget.winId()))
        window = send(c_void_p, [c_void_p, c_void_p], view, sel("window"))
        if not window:
            return
        # NSScreenSaverWindowLevel = 1000，高于菜单栏(24)与 Dock(20)
        send(None, [c_void_p, c_void_p, c_long], window, sel("setLevel:"), 1000)
        # canJoinAllSpaces | stationary | fullScreenAuxiliary：任何桌面/全屏应用上都显示
        send(None, [c_void_p, c_void_p, c_ulong], window, sel("setCollectionBehavior:"), 1 | 16 | 256)
    except Exception:
        pass


def _win_set_window_pos(widget_or_hwnd, insert_after, x=0, y=0, w=0, h=0,
                        flags=0x0001 | 0x0002 | 0x0010):
    """Win32 SetWindowPos 的安全包装。

    直接 `SetWindowPos(int(winId()), ...)` 会把 64 位句柄截成 32 位，调用静默失败
    （返回 0、不报错），所以句柄和插入位置一律按 c_void_p 传。
    insert_after 用 -1 = HWND_TOPMOST，-2 = HWND_NOTOPMOST。
    默认 flags: SWP_NOSIZE | SWP_NOMOVE | SWP_NOACTIVATE。
    """
    try:
        import ctypes
        hwnd = widget_or_hwnd if isinstance(widget_or_hwnd, int) else int(widget_or_hwnd.winId())
        ok = ctypes.windll.user32.SetWindowPos(
            ctypes.c_void_p(hwnd), ctypes.c_void_p(insert_after & 0xFFFFFFFFFFFFFFFF),
            int(x), int(y), int(w), int(h), int(flags))
        return bool(ok)
    except Exception:
        return False


class _TitlePinBadge(QWidget):
    """浮在窗口标题栏右侧的「钉住」按钮。

    Windows 的原生标题栏塞不进 Qt 控件，所以这里用一个小工具窗口贴着宿主标题栏
    右侧（三个系统按钮的左边）走，点一下把宿主钉在最前面。置顶直接改 Win32 的
    WS_EX_TOPMOST，比 setWindowFlag 少一次隐藏再显示的闪动。
    """

    # 与系统按钮同尺寸：宽度 = 一个标题栏按钮宽，高度 = 整条标题栏高。
    # 布局右侧再留 3px 安全边，保证不会盖到最小化按钮的点击区。
    SAFE_GAP = 3

    def __init__(self, host):
        # 故意做成「无父窗口」的独立 topmost 小窗：一旦让它成为宿主的 owned window，
        # 宿主就再也设不上 WS_EX_TOPMOST（SetWindowPos 返回成功、样式却不生效），
        # 钉住功能直接失效。代价是得自己管显隐，所以只在宿主是活动窗口（或已钉住）时露脸。
        super().__init__(None, Qt.Tool | Qt.FramelessWindowHint
                         | Qt.WindowStaysOnTopHint | Qt.NoDropShadowWindowHint)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setFocusPolicy(Qt.NoFocus)
        self.setCursor(Qt.PointingHandCursor)
        caption_h, per_btn = self._caption_size()
        self.setFixedSize(per_btn, caption_h)
        self.setToolTip("钉住窗口：始终显示在其他窗口前面")
        self._host = host
        self._pinned = False
        self._hover = False
        host.installEventFilter(self)
        host.destroyed.connect(self._on_host_gone)
        self._timer = QTimer(self)
        self._timer.setInterval(250)
        self._timer.timeout.connect(self._follow)
        self._timer.start()

    def _on_host_gone(self, *_):
        self._host = None
        self._timer.stop()
        self.close()
        self.deleteLater()

    # ---------- 跟随标题栏 ----------
    @staticmethod
    def _caption_size():
        """(标题栏高度, 单个系统按钮宽)，都按当前 DPI 现算。

        系统按钮（最小化/最大化/关闭）在 100% DPI 下每个约 46px 宽，本机 125%
        缩放实测每格 ~58px；SM_CXSIZE 给的 46 偏小，所以用 46×缩放 推宽度。
        """
        height, per_btn = 30, 46
        try:
            import ctypes
            user32 = ctypes.windll.user32
            try:
                dpi = int(user32.GetDpiForSystem()) or 96
            except Exception:
                dpi = 96
            per_btn = int(round(46 * dpi / 96.0))
            try:
                height = int(round(user32.GetSystemMetricsForDpi(4, dpi) or 30))  # SM_CYCAPTION
            except Exception:
                height = int(user32.GetSystemMetrics(4)) or 30
        except Exception:
            pass
        return max(16, height), max(24, per_btn)

    def _follow(self):
        host = self._host
        if host is None or not host.isVisible() or host.isMinimized():
            if self.isVisible():
                self.hide()
            return
        # 只有宿主在前台（或已经钉住）才露出来，避免别家窗口盖着宿主时徽标单独浮在外面
        if not (self._pinned or host.isActiveWindow()):
            if self.isVisible():
                self.hide()
            return
        frame = host.frameGeometry()
        title_h, per_btn = self._caption_size()
        top = frame.top()
        client_top = host.geometry().top()
        # 整条标题栏（含顶部缩放边框）：与系统按钮的可点范围等高
        w = per_btn
        h = client_top - top if client_top - top >= 8 else title_h
        if (self.width(), self.height()) != (w, h):
            self.setFixedSize(w, h)
        x = frame.right() + 1 - per_btn * 3 - self.SAFE_GAP - w
        if self.pos() != QPoint(x, top):
            self.move(x, top)
        if not self.isVisible():
            self.show()
        self.raise_()

    def eventFilter(self, obj, event):
        if obj is self._host and event.type() in (QEvent.Move, QEvent.Resize, QEvent.Show,
                                                  QEvent.Hide, QEvent.Close,
                                                  QEvent.WindowStateChange,
                                                  QEvent.WindowActivate,
                                                  QEvent.WindowDeactivate):
            self._follow()
        return False

    # ---------- 外观 ----------
    def enterEvent(self, event):
        self._hover = True
        self.update()

    def leaveEvent(self, event):
        self._hover = False
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        # 底和系统按钮一样铺满整格：悬停浅灰、钉住淡蓝，不做圆角小胶囊
        if self._hover or self._pinned:
            painter.setPen(Qt.NoPen)
            painter.setBrush(QColor(26, 115, 232, 28) if self._pinned else QColor(0, 0, 0, 22))
            painter.drawRect(self.rect())
        color = QColor("#1A73E8") if self._pinned else QColor("#5A6675")
        # 图钉本身是斜的、重心偏上，整格居中后再压 1px 才能和系统图标视觉齐平
        painter.translate(self.width() / 2.0, self.height() / 2.0 + 1.0)
        painter.rotate(-45)
        painter.setPen(Qt.NoPen)
        painter.setBrush(color)
        # 帽 → 身 → 针，三笔画图钉
        painter.drawRoundedRect(QRectF(-5.6, -7.2, 11.2, 4.2), 1.6, 1.6)
        painter.drawPolygon(QPolygonF([QPointF(-3.5, -2.9), QPointF(3.5, -2.9),
                                       QPointF(1.8, 2.2), QPointF(-1.8, 2.2)]))
        painter.setPen(QPen(color, 1.6, Qt.SolidLine, Qt.RoundCap))
        painter.drawLine(QPointF(0, 2.2), QPointF(0, 7.4))

    # ---------- 交互 ----------
    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._toggle()
            event.accept()

    def _toggle(self):
        self._pinned = not self._pinned
        applied = _win_set_window_pos(self._host, -1 if self._pinned else -2)
        if not applied:
            self._host.setWindowFlag(Qt.WindowStaysOnTopHint, self._pinned)
            self._host.show()
        self.setToolTip("取消钉住" if self._pinned else "钉住窗口：始终显示在其他窗口前面")
        self.update()
        self._follow()


class _PinBadgeInstaller(QObject):
    """给所有工具窗口（QMainWindow）自动挂标题栏「钉住」按钮。

    挂在 app 上收 Show 事件，省得几十个窗口类一个个改；主窗口用 skip() 排除。
    """

    def __init__(self, app):
        super().__init__(app)
        self._skipped = []

    def skip(self, *windows):
        for win in windows:
            if win is not None and win not in self._skipped:
                self._skipped.append(win)

    def attach(self, win):
        if not isinstance(win, QMainWindow):
            return
        if win in self._skipped or getattr(win, "_pin_badge", None) is not None:
            return
        try:
            badge = _TitlePinBadge(win)
            win._pin_badge = badge
            badge._follow()
        except Exception:
            pass

    def eventFilter(self, obj, event):
        if event.type() == QEvent.Show:
            # 必须等 Show 处理完再挂：在 Show 事件里创建 Qt.Tool 子窗口，宿主之后
            # 再也设不上 WS_EX_TOPMOST（SetWindowPos 返回成功但样式不生效），钉住就失效。
            QTimer.singleShot(0, lambda w=obj: self.attach(w))
        return False


class LockScreenOverlay(QWidget):
    """一块屏幕上的模拟锁屏：全屏置顶、吞掉键鼠，点两下才回到桌面。

    macOS 走深色渐变 + 正中大时钟的版式；Windows 走系统锁屏的版式——
    日期在上、时间偏下、右下角网络/电量，点一下浮出居中的毛玻璃密码框。
    """

    def __init__(self, screen, on_unlock, style=None):
        super().__init__(None, Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint
                         | Qt.NoDropShadowWindowHint)
        self.setAttribute(Qt.WA_DeleteOnClose, True)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setCursor(Qt.ArrowCursor)
        self._on_unlock = on_unlock
        self._armed = False
        style = style or ("windows" if platform.system() == "Windows" else "macos")
        self._win_style = (style == "windows")
        # 记住自己属于哪块屏幕：副屏被挪动或被系统改写过位置后，靠名字/原始矩形
        # 还能找回来，不能靠「窗口中心落在哪」判断（窗口已经被挪走了就全错）
        self._screen_name = screen.name()
        self._screen_geo = QRect(screen.geometry())
        self.setGeometry(screen.geometry())

        self.unlock_btn = QPushButton("解锁" if self._win_style else "点击解锁", self)
        self.unlock_btn.setCursor(Qt.PointingHandCursor)
        self.unlock_btn.setFixedHeight(36 if self._win_style else 34)
        self.unlock_btn.setVisible(False)
        if self._win_style:
            self.unlock_btn.setStyleSheet("""
                QPushButton { background: #0067C0; color: #FFFFFF; border: none;
                    border-radius: 6px; font-size: 13px; padding: 0 14px; }
                QPushButton:hover { background: #1B79CE; }
                QPushButton:pressed { background: #005AA8; }
            """)
        else:
            self.unlock_btn.setStyleSheet("""
                QPushButton { background: rgba(255,255,255,0.18); color: #FFFFFF;
                    border: 1px solid rgba(255,255,255,0.38); border-radius: 17px;
                    font-size: 13px; padding: 0 24px; }
                QPushButton:hover { background: rgba(255,255,255,0.30); }
            """)
        self.unlock_btn.clicked.connect(self._unlock)

        # Windows 风格的密码输入框（只是样子，不校验密码，回车即解锁）
        self.pwd_edit = None
        if self._win_style:
            self.pwd_edit = QLineEdit(self)
            self.pwd_edit.setPlaceholderText("密码")
            self.pwd_edit.setEchoMode(QLineEdit.Password)
            self.pwd_edit.setFixedHeight(36)
            self.pwd_edit.setVisible(False)
            self.pwd_edit.setStyleSheet("""
                QLineEdit { background: rgba(255,255,255,0.10); color: #FFFFFF;
                    border: 1px solid rgba(255,255,255,0.22); border-radius: 6px;
                    padding: 0 12px; font-size: 13px; }
                QLineEdit:focus { border: 1px solid rgba(120,180,255,0.85); }
            """)
            self.pwd_edit.returnPressed.connect(self._unlock)

        self._timer = QTimer(self)
        self._timer.setInterval(500)
        self._timer.timeout.connect(self._tick)
        self._timer.start()

    # ---------- 布局 ----------
    # Windows 锁屏的日期 / 时钟靠屏幕上方，密码框单独落在下面，两者不再绑在一起：
    # 时钟取 0.355 起排（1440p 上时钟中心约 46.5%，原来 51.5% 仍偏下），
    # 密码框回到 0.775，和大时钟之间留出空档。
    WIN_TEXT_TOP = 0.355
    WIN_PANEL_TOP = 0.775

    def _panel_rect(self):
        width = min(380, max(300, int(self.width() * 0.30)))
        top = self.WIN_PANEL_TOP if self._win_style else 0.775
        return QRect(int((self.width() - width) / 2), int(self.height() * top), width, 56)

    def _layout_widgets(self):
        if self._win_style:
            panel = self._panel_rect()
            if self.pwd_edit is not None:
                self.pwd_edit.setGeometry(panel.left() + 16, panel.top() + 10,
                                          panel.width() - 16 - 92, 36)
            self.unlock_btn.setGeometry(panel.right() - 86, panel.top() + 10, 74, 36)
        else:
            self.unlock_btn.adjustSize()
            self.unlock_btn.move(int((self.width() - self.unlock_btn.width()) / 2),
                                 int(self.height() * 0.74))

    def _arm(self):
        if self._armed:
            return
        self._armed = True
        self._layout_widgets()
        self.unlock_btn.show()
        if self.pwd_edit is not None:
            self.pwd_edit.show()
            self.pwd_edit.setFocus()
        self.update()

    # ---------- 画面 ----------
    def _own_screen(self):
        """找回自己那块屏。屏幕重排后 QScreen 对象会换新的，所以先按名字认。"""
        for candidate in QApplication.screens():
            if self._screen_name and candidate.name() == self._screen_name:
                return candidate
        for candidate in QApplication.screens():
            if QRect(candidate.geometry()) == self._screen_geo:
                return candidate
        return None

    def _sync_screen_geometry(self):
        """把窗口摆回屏幕的真实矩形。

        副屏和主屏上下错开（副屏比主屏高出一截）时，Qt 给没有标题栏的顶层窗口
        做初始几何校正 / Windows 重新摆放，都有可能把这个 1080 高的窗口从
        y=-593 挪到 y=0，结果副屏上只盖住下半张。这里每 500ms 按 QScreen 现算一遍，
        发现对不上就 setGeometry，再走 Win32 SetWindowPos 硬按到位。
        """
        screen = self._own_screen()
        if screen is None:
            return
        target = QRect(screen.geometry())
        if QRect(self.geometry()) != target:
            self.setGeometry(target)
        self._screen_geo = target
        if platform.system() == "Windows":
            # HWND_TOPMOST=-1，SWP_NOACTIVATE=0x0010
            _win_set_window_pos(self, -1, target.x(), target.y(),
                                target.width(), target.height(), 0x0010)

    def showEvent(self, event):
        super().showEvent(event)
        self._sync_screen_geometry()

    def _tick(self):
        self.raise_()          # 别被别的窗口盖过去
        self._sync_screen_geometry()   # 位置被系统挪过就按回去（同时重申置顶）
        self.update()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._layout_widgets()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        rect = QRectF(self.rect())
        now = QDateTime.currentDateTime()
        if self._win_style:
            self._paint_windows(painter, rect, now)
        else:
            self._paint_macos(painter, rect, now)

    # ---- macOS 版式 ----
    def _paint_macos(self, painter, rect, now):
        gradient = QLinearGradient(rect.topLeft(), QPointF(rect.width() * 0.45, rect.height()))
        gradient.setColorAt(0.0, QColor("#1B2440"))
        gradient.setColorAt(0.55, QColor("#141A31"))
        gradient.setColorAt(1.0, QColor("#0B1020"))
        painter.fillRect(rect, gradient)

        # 两团柔光，模仿壁纸的景深，不至于一片死黑
        for cx, cy, radius, color in ((0.16, 0.20, 0.62, QColor(96, 134, 255, 72)),
                                      (0.88, 0.76, 0.68, QColor(255, 138, 92, 52))):
            glow = QRadialGradient(QPointF(rect.width() * cx, rect.height() * cy),
                                   rect.height() * radius)
            glow.setColorAt(0.0, color)
            glow.setColorAt(1.0, QColor(0, 0, 0, 0))
            painter.setBrush(QBrush(glow))
            painter.setPen(Qt.NoPen)
            painter.drawRect(rect)

        clock_font = QFont("Helvetica Neue")
        clock_font.setWeight(QFont.Light)
        clock_font.setPixelSize(max(56, int(rect.height() * 0.155)))
        painter.setFont(clock_font)
        painter.setPen(QColor("#F3F6FF"))
        painter.drawText(QRectF(0, rect.height() * 0.26, rect.width(), rect.height() * 0.22),
                         Qt.AlignHCenter | Qt.AlignVCenter, now.toString("HH:mm"))

        date_font = QFont("PingFang SC")
        date_font.setPixelSize(18)
        painter.setFont(date_font)
        painter.setPen(QColor(228, 236, 252, 205))
        weekday = "一二三四五六日"[now.date().dayOfWeek() - 1]
        painter.drawText(QRectF(0, rect.height() * 0.48, rect.width(), 30),
                         Qt.AlignHCenter | Qt.AlignVCenter,
                         "%d月%d日  星期%s" % (now.date().month(), now.date().day(), weekday))

        # 头像圈
        avatar_r = 22
        painter.setBrush(QColor(255, 255, 255, 38))
        painter.setPen(QColor(255, 255, 255, 60))
        painter.drawEllipse(QPointF(rect.width() / 2, rect.height() * 0.62), avatar_r, avatar_r)
        painter.setPen(QColor(240, 245, 255))
        avatar_font = QFont("PingFang SC")
        avatar_font.setPixelSize(16)
        painter.setFont(avatar_font)
        painter.drawText(QRectF(rect.width() / 2 - avatar_r, rect.height() * 0.62 - avatar_r,
                                avatar_r * 2, avatar_r * 2),
                         Qt.AlignCenter, "🔒")

        name_font = QFont("PingFang SC")
        name_font.setPixelSize(14)
        painter.setFont(name_font)
        painter.setPen(QColor(226, 235, 252, 190))
        painter.drawText(QRectF(0, rect.height() * 0.62 + avatar_r + 6, rect.width(), 24),
                         Qt.AlignHCenter | Qt.AlignVCenter, self._user_name())

        hint_font = QFont("PingFang SC")
        hint_font.setPixelSize(13)
        painter.setFont(hint_font)
        painter.setPen(QColor(214, 226, 250, 170))
        hint = "点击任意位置，或按任意键，再点「点击解锁」" if not self._armed else ""
        painter.drawText(QRectF(0, rect.height() * 0.72, rect.width(), 26),
                         Qt.AlignHCenter | Qt.AlignVCenter, hint)
    # ---- Windows 版式 ----
    def _paint_windows(self, painter, rect, now):
        gradient = QLinearGradient(rect.topLeft(), QPointF(rect.width() * 0.35, rect.height()))
        gradient.setColorAt(0.0, QColor("#1E2838"))
        gradient.setColorAt(0.55, QColor("#121A26"))
        gradient.setColorAt(1.0, QColor("#070B12"))
        painter.fillRect(rect, gradient)

        glow = QRadialGradient(QPointF(rect.width() * 0.20, rect.height() * 0.88),
                               rect.height() * 0.62)
        glow.setColorAt(0.0, QColor(28, 92, 168, 72))
        glow.setColorAt(1.0, QColor(0, 0, 0, 0))
        painter.setBrush(QBrush(glow))
        painter.setPen(Qt.NoPen)
        painter.drawRect(rect)

        weekday = "一二三四五六日"[now.date().dayOfWeek() - 1]

        # Windows 的日期在大时钟上方（真实锁屏的日期 / 时间成组居中偏上，
        # 原来按 0.505 / 0.545 排，1440p 上时钟中心落到 62% 高度，看着太靠下）
        date_font = QFont("Microsoft YaHei")
        date_font.setPixelSize(max(15, int(rect.height() * 0.021)))
        painter.setFont(date_font)
        painter.setPen(QColor(238, 244, 255, 215))
        painter.drawText(QRectF(0, rect.height() * self.WIN_TEXT_TOP, rect.width(), 26),
                         Qt.AlignHCenter | Qt.AlignVCenter,
                         "%d月%d日，星期%s" % (now.date().month(), now.date().day(), weekday))

        clock_font = QFont("Segoe UI Light")
        clock_font.setWeight(QFont.Light)
        clock_font.setPixelSize(max(56, int(rect.height() * 0.115)))
        painter.setFont(clock_font)
        painter.setPen(QColor("#FFFFFF"))
        painter.drawText(QRectF(0, rect.height() * (self.WIN_TEXT_TOP + 0.040),
                                rect.width(), rect.height() * 0.14),
                         Qt.AlignHCenter | Qt.AlignVCenter, now.toString("HH:mm"))

        self._paint_status_icons(painter, rect)

        hint_font = QFont("Microsoft YaHei")
        hint_font.setPixelSize(13)
        painter.setFont(hint_font)
        painter.setPen(QColor(222, 232, 250, 165))
        if not self._armed:
            painter.drawText(QRectF(0, rect.height() * 0.86, rect.width(), 26),
                             Qt.AlignHCenter | Qt.AlignVCenter, "按任意键或点击屏幕以解锁")

        if self._armed:
            panel = QRectF(self._panel_rect())
            painter.setBrush(QColor(26, 33, 46, 210))
            painter.setPen(QColor(255, 255, 255, 45))
            painter.drawRoundedRect(panel, 8, 8)

            avatar_r = 24
            acx, acy = rect.width() / 2, panel.top() - 58
            painter.setBrush(QColor(255, 255, 255, 30))
            painter.setPen(QColor(255, 255, 255, 70))
            painter.drawEllipse(QPointF(acx, acy), avatar_r, avatar_r)
            painter.setPen(QColor(240, 245, 255))
            avatar_font = QFont("Microsoft YaHei")
            avatar_font.setPixelSize(17)
            painter.setFont(avatar_font)
            painter.drawText(QRectF(acx - avatar_r, acy - avatar_r, avatar_r * 2, avatar_r * 2),
                             Qt.AlignCenter, "🔒")

            name_font = QFont("Microsoft YaHei")
            name_font.setPixelSize(14)
            painter.setFont(name_font)
            painter.setPen(QColor(232, 240, 255, 200))
            painter.drawText(QRectF(0, acy + avatar_r + 6, rect.width(), 22),
                             Qt.AlignHCenter | Qt.AlignVCenter, self._user_name())

    def _paint_status_icons(self, painter, rect):
        """右下角的网络 / 电量图标，Windows 锁屏的标志性角落。"""
        pen = QPen(QColor(236, 242, 252, 200))
        pen.setWidthF(2.0)
        painter.setPen(pen)
        painter.setBrush(Qt.NoBrush)

        # WiFi：三条同心弧 + 底部圆点
        cx, cy = rect.width() - 96, rect.height() - 34
        for radius in (20, 13, 6):
            painter.drawArc(QRectF(cx - radius, cy - radius, radius * 2, radius * 2),
                            45 * 16, 90 * 16)
        painter.setBrush(QColor(236, 242, 252, 200))
        painter.drawEllipse(QPointF(cx, cy), 2.0, 2.0)

        # 电池：外框 + 80% 电量 + 右侧电极
        bx, by, bw, bh = rect.width() - 56, rect.height() - 41, 28, 14
        painter.setBrush(Qt.NoBrush)
        painter.drawRoundedRect(QRectF(bx, by, bw, bh), 3, 3)
        painter.setBrush(QColor(236, 242, 252, 150))
        painter.setPen(Qt.NoPen)
        painter.drawRoundedRect(QRectF(bx + 3, by + 3, (bw - 6) * 0.8, bh - 6), 2, 2)
        painter.setBrush(QColor(236, 242, 252, 200))
        painter.drawRoundedRect(QRectF(bx + bw + 2, by + 4, 3, 6), 1, 1)

    def _user_name(self):
        home = os.path.expanduser("~")
        return os.path.basename(home.rstrip("/")) or "Toolbox"

    # ---------- 交互 ----------
    def mousePressEvent(self, event):
        self._arm()

    def keyPressEvent(self, event):
        # 第一下按键只是「唤醒锁屏」，再按回车才解锁，避免手滑碰键盘就暴露桌面
        if not self._armed:
            self._arm()
            return
        if event.key() in (Qt.Key_Return, Qt.Key_Enter, Qt.Key_Space):
            self._unlock()

    def _unlock(self):
        if callable(self._on_unlock):
            self._on_unlock()


class LockScreenController(QObject):
    """把所有屏幕铺满模拟锁屏，同时按住系统不休眠。"""

    unlocked = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.overlays = []
        self._awake = None

    def is_locked(self):
        return bool(self.overlays)

    def lock(self):
        if self.overlays:
            return
        screens = QApplication.screens()
        for screen in screens:
            overlay = LockScreenOverlay(screen, self.unlock)
            overlay.show()
            _raise_above_menubar(overlay)
            overlay.raise_()
            overlay.activateWindow()
            overlay.setFocus()
            self.overlays.append(overlay)
        self._keep_awake(True)

    def unlock(self):
        for overlay in list(self.overlays):
            try:
                overlay.close()
                overlay.deleteLater()
            except Exception:
                pass
        self.overlays = []
        self._keep_awake(False)
        self.unlocked.emit()

    def _keep_awake(self, active):
        if platform.system() == "Windows":
            self._keep_awake_windows(active)
            return
        try:
            if active:
                if self._awake is None or self._awake.poll() is not None:
                    # 屏幕不熄、系统不休眠，后台任务照常跑
                    self._awake = subprocess.Popen(
                        ["caffeinate", "-d", "-i", "-m", "-s"],
                        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                    record_awake_process(self._awake)
            else:
                if self._awake is not None and self._awake.poll() is None:
                    # caffeinate 对 SIGTERM / SIGINT 不响应，只能 SIGKILL
                    self._awake.kill()
                    try:
                        self._awake.wait(timeout=2)
                    except Exception:
                        pass
                self._awake = None
                forget_awake_process()
        except Exception:
            self._awake = None

    @staticmethod
    def _keep_awake_windows(active):
        """Windows 没有 caffeinate，改用 SetThreadExecutionState 按住显示与系统。"""
        try:
            import ctypes

            ES_CONTINUOUS = 0x80000000
            ES_SYSTEM_REQUIRED = 0x00000001
            ES_DISPLAY_REQUIRED = 0x00000002
            flags = ES_CONTINUOUS
            if active:
                flags |= ES_SYSTEM_REQUIRED | ES_DISPLAY_REQUIRED
            ctypes.windll.kernel32.SetThreadExecutionState(ctypes.c_uint(flags))
        except Exception:
            pass


class AdbWindow(QMainWindow):
    """安卓调试：检测设备、无线连接、安装/卸载 APK、触发调试授权弹窗。"""

    POLL_INTERVAL = 3000

    def __init__(self):
        super().__init__()
        self.setWindowTitle("ADB 调试")
        self.setGeometry(*tool_win_geometry())
        self._workers = []
        self._devices = []
        self._refreshing = False
        self._download_worker = None
        self._recorder = None
        self._record_timer = QTimer(self)
        self._record_timer.setInterval(1000)
        self._record_timer.timeout.connect(self._record_tick)
        self._init_ui()
        self._poll = QTimer(self)
        self._poll.setInterval(self.POLL_INTERVAL)
        self._poll.timeout.connect(self._poll_devices)
        self.refresh_state()
        self.refresh_devices()

    # ---------- 界面 ----------
    def _init_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)
        layout.setContentsMargins(12, 10, 12, 8)
        layout.setSpacing(7)
        layout.addWidget(self._build_status_box())
        layout.addWidget(self._build_device_box())
        layout.addWidget(self._build_app_box())
        layout.addWidget(self._build_capture_box())
        self.log = QPlainTextEdit()
        self.log.setReadOnly(True)
        self.log.setFont(QFont("Menlo", 12))
        self.log.setStyleSheet(_plain_style() + "QPlainTextEdit { background: #FAFBFC; color: #33435A; }")
        self.log.setPlaceholderText("操作记录会显示在这里")
        self.log.setMinimumHeight(72)
        layout.addWidget(self.log, 1)

    def _card(self, title):
        frame = QFrame()
        frame.setObjectName("adbCard")
        frame.setStyleSheet(
            "QFrame#adbCard { background: #FFFFFF; border: 1px solid #E4EAF2; border-radius: 10px; }")
        box = QVBoxLayout(frame)
        box.setContentsMargins(12, 6, 12, 8)
        box.setSpacing(5)
        label = QLabel(title)
        label.setFont(ui_font(11, 12, bold=True))
        label.setStyleSheet("color: #53657E; border: none;")
        box.addWidget(label)
        return frame, box

    def _build_status_box(self):
        frame = QFrame()
        frame.setObjectName("adbBar")
        frame.setStyleSheet(
            "QFrame#adbBar { background: #F7F9FC; border: 1px solid #E4EAF2; border-radius: 8px; }")
        box = QVBoxLayout(frame)
        box.setContentsMargins(10, 6, 10, 6)
        box.setSpacing(4)
        row = QHBoxLayout()
        row.setSpacing(6)
        self.adb_label = QLabel()
        self.adb_label.setWordWrap(True)
        self.adb_label.setStyleSheet("color: #53657E; border: none; font-size: 11px;")
        row.addWidget(self.adb_label, 1)
        self.download_btn = QPushButton("下载 adb（约 8 MB）")
        self.download_btn.setCursor(Qt.PointingHandCursor)
        self.download_btn.setStyleSheet(_primary_btn())
        self.download_btn.clicked.connect(self.start_download)
        self.server_btn = QPushButton("重启 adb 服务")
        self.server_btn.setCursor(Qt.PointingHandCursor)
        self.server_btn.setStyleSheet(_secondary_btn())
        self.server_btn.clicked.connect(self.restart_server)
        self.server_btn.setFixedHeight(24)
        self.download_btn.setFixedHeight(24)
        row.addWidget(self.download_btn)
        row.addWidget(self.server_btn)
        box.addLayout(row)
        self.progress = QProgressBar()
        self.progress.setVisible(False)
        self.progress.setFixedHeight(14)
        self.progress.setTextVisible(False)
        box.addWidget(self.progress)
        return frame

    def _build_device_box(self):
        frame, box = self._card("设备")
        self.device_list = QListWidget()
        self.device_list.setFixedHeight(66)
        self.device_list.setFont(QFont("Menlo", 11))
        self.device_list.setStyleSheet(
            "QListWidget { border: 1px solid #E4EAF2; border-radius: 6px; background: #FBFCFE; }")
        box.addWidget(self.device_list)
        self.device_hint = QLabel("")
        self.device_hint.setStyleSheet("color: #8290A5; border: none; font-size: 11px;")
        row = QHBoxLayout()
        row.setSpacing(6)
        for text, slot in (("刷新设备", self.refresh_devices),
                           ("无线连接…", self.wireless_connect),
                           ("断开无线", self.wireless_disconnect),
                           ("触发调试授权弹窗", self.trigger_auth)):
            button = QPushButton(text)
            button.setCursor(Qt.PointingHandCursor)
            button.setFixedHeight(24)
            button.setStyleSheet(_secondary_btn() if text != "触发调试授权弹窗" else _primary_btn())
            if text == "触发调试授权弹窗":
                button.setToolTip("手机需先打开「开发者选项 → USB 调试」；若手机没弹授权框，点这里重启 adb 服务让它重新弹。")
            button.clicked.connect(slot)
            row.addWidget(button)
        row.addStretch()
        row.addWidget(self.device_hint)
        box.addLayout(row)
        return frame

    def _build_app_box(self):
        frame, box = self._card("应用管理")
        row = QHBoxLayout()
        row.setSpacing(6)
        self.apk_edit = QLineEdit()
        self.apk_edit.setReadOnly(True)
        self.apk_edit.setPlaceholderText("选择 APK 文件")
        pick = QPushButton("选择 APK…")
        pick.setCursor(Qt.PointingHandCursor)
        pick.setStyleSheet(_secondary_btn())
        pick.clicked.connect(self.pick_apk)
        row.addWidget(self.apk_edit, 1)
        row.addWidget(pick)
        self.reinstall_check = QCheckBox("覆盖 -r")
        self.reinstall_check.setChecked(True)
        self.reinstall_check.setToolTip("覆盖安装：已装过同包名时用 -r 直接替换，保留应用数据")
        self.grant_check = QCheckBox("授权 -g")
        self.grant_check.setChecked(True)
        self.grant_check.setToolTip("安装时用 -g 授予应用申请的全部运行时权限")
        install_btn = QPushButton("安装")
        install_btn.setCursor(Qt.PointingHandCursor)
        install_btn.setFixedHeight(24)
        install_btn.setStyleSheet(_primary_btn())
        install_btn.setToolTip("把选中的 APK 安装到列表里选中的设备（多台设备时先在设备卡片里选一台）")
        install_btn.clicked.connect(self.install_apk)
        row.addWidget(self.reinstall_check)
        row.addWidget(self.grant_check)
        row.addWidget(install_btn)
        box.addLayout(row)

        row = QHBoxLayout()
        row.setSpacing(6)
        row.addWidget(self._tiny_label("包名"))
        self.pkg_combo = QComboBox()
        self.pkg_combo.setEditable(True)
        if self.pkg_combo.lineEdit() is not None:
            # QComboBox 本身不支持占位文案，得挂到内部 QLineEdit 上
            self.pkg_combo.lineEdit().setPlaceholderText("com.example.app")
        self.pkg_combo.setStyleSheet(_combo_style())
        list_btn = QPushButton("列出第三方应用")
        list_btn.setCursor(Qt.PointingHandCursor)
        list_btn.setStyleSheet(_secondary_btn())
        list_btn.clicked.connect(self.list_packages)
        row.addWidget(self.pkg_combo, 1)
        row.addWidget(list_btn)
        self.keep_data_check = QCheckBox("保留数据 -k")
        self.keep_data_check.setToolTip("卸载时保留应用数据与缓存（-k），重装后数据还在")
        row.addWidget(self.keep_data_check)
        uninstall_btn = QPushButton("卸载")
        uninstall_btn.setCursor(Qt.PointingHandCursor)
        uninstall_btn.setFixedHeight(24)
        uninstall_btn.setStyleSheet(_secondary_btn())
        uninstall_btn.clicked.connect(self.uninstall_apk)
        row.addWidget(uninstall_btn)
        box.addLayout(row)
        return frame

    def _build_capture_box(self):
        frame, box = self._card("记录与抓屏")
        row = QHBoxLayout()
        row.setSpacing(8)
        row.addWidget(self._tiny_label("尺寸"))
        self.size_combo = QComboBox()
        self.size_combo.addItems(["原尺寸", "720x1280", "540x960", "1080x1920"])
        self.size_combo.setStyleSheet(_combo_style())
        row.addWidget(self.size_combo)
        row.addWidget(self._tiny_label("码率"))
        self.bitrate_combo = QComboBox()
        self.bitrate_combo.addItems(["8M", "4M", "16M", "2M"])
        self.bitrate_combo.setStyleSheet(_combo_style())
        row.addWidget(self.bitrate_combo)
        row.addWidget(self._tiny_label("最长"))
        self.duration_combo = QComboBox()
        self.duration_combo.addItems(["180 秒（设备上限）", "120 秒", "60 秒", "30 秒"])
        self.duration_combo.setStyleSheet(_combo_style())
        row.addWidget(self.duration_combo)
        row.addStretch()
        self.record_btn = QPushButton("开始录屏")
        self.record_btn.setCursor(Qt.PointingHandCursor)
        self.record_btn.setFixedHeight(24)
        self.record_btn.setStyleSheet(_primary_btn())
        self.record_btn.clicked.connect(self.toggle_record)
        self.shot_btn = QPushButton("截图 PNG")
        self.shot_btn.setCursor(Qt.PointingHandCursor)
        self.shot_btn.setFixedHeight(24)
        self.shot_btn.setStyleSheet(_secondary_btn())
        self.shot_btn.setToolTip("用 adb exec-out screencap -p 直接抓屏成 PNG")
        self.shot_btn.clicked.connect(self.screenshot)
        row.addWidget(self.record_btn)
        row.addWidget(self.shot_btn)
        box.addLayout(row)

        row = QHBoxLayout()
        row.setSpacing(6)
        self.save_edit = QLineEdit(adbkit.default_record_dir())
        self.save_edit.setReadOnly(True)
        self.save_edit.setPlaceholderText("录屏与截图保存目录")
        self.save_edit.setToolTip("录屏用手机自带的 screenrecord，只录画面不录声音；录完自动拉回这个目录")
        pick_dir = QPushButton("选择目录…")
        pick_dir.setCursor(Qt.PointingHandCursor)
        pick_dir.setFixedHeight(24)
        pick_dir.setStyleSheet(_secondary_btn())
        pick_dir.clicked.connect(self.pick_record_dir)
        row.addWidget(self.save_edit, 1)
        row.addWidget(pick_dir)
        box.addLayout(row)
        return frame

    def _tiny_label(self, text):
        label = QLabel(text)
        label.setStyleSheet("color: #8290A5; border: none; font-size: 11px;")
        return label

    # ---------- 通用 ----------
    def showEvent(self, event):
        super().showEvent(event)
        self._poll.start()
        self.refresh_state()

    def hideEvent(self, event):
        super().hideEvent(event)
        self._poll.stop()

    def closeEvent(self, event):
        self._poll.stop()
        self._record_timer.stop()
        if self._recorder is not None:
            try:
                self._recorder.stop()
            except Exception:
                pass
            self._recorder = None
        if self._download_worker is not None:
            self._download_worker.cancel()
        for worker in list(self._workers):
            worker.wait(2000)
        super().closeEvent(event)

    def _log(self, text):
        self.log.appendPlainText(text)

    def _run(self, title, func, handler):
        """后台跑一次操作；title 打印到日志，handler 处理返回值。"""
        self._log("» %s" % title)
        worker = AdbTask(func, self)
        self._workers.append(worker)

        def finish(result):
            handler(result)
            if worker in self._workers:
                self._workers.remove(worker)

        worker.done.connect(finish)
        worker.start()

    def _report(self, result):
        if not isinstance(result, tuple) or len(result) != 2:
            self._log(str(result)[:400])
            return
        status, text = result
        if status == "ok":
            self._log(text or "完成")
        else:
            self._log("失败：%s" % (text or "未知错误"))

    def _current_serial(self):
        item = self.device_list.currentItem()
        if item is not None:
            return item.data(Qt.UserRole)
        if len(self._devices) == 1:
            return self._devices[0]["serial"]
        if not self._devices:
            self._log("还没有已连接的设备，先点「刷新设备」。")
            return None
        self._log("检测到多台设备，请先在列表里选中一台。")
        return None

    # ---------- 状态与下载 ----------
    def refresh_state(self):
        path = adbkit.adb_path()
        if path:
            try:
                version = adbkit.version_text(path)
            except Exception:
                version = ""
            self.adb_label.setText("adb 已就绪：%s\n%s" % (version or "platform-tools", path))
            self.adb_label.setStyleSheet("color: #1A7F37; border: none;")
            self.download_btn.setText("重新下载 adb")
            self.server_btn.setVisible(True)
        else:
            self.adb_label.setText("还没有 adb：首次使用点下面的按钮，从 Google 官方下载 platform-tools（约 8 MB），"
                                   "下载完就一直用本地这份，不再联网。")
            self.adb_label.setStyleSheet("color: #B25000; border: none;")
            self.download_btn.setText("下载 adb（约 8 MB）")
            self.server_btn.setVisible(False)

    def start_download(self):
        if self._download_worker is not None and self._download_worker.isRunning():
            return
        self.progress.setVisible(True)
        self.progress.setRange(0, 0)
        self.progress.setFormat("正在下载 platform-tools…")
        self._log("开始下载 %s" % adbkit.download_url())
        worker = AdbDownloadWorker(self)
        self._download_worker = worker
        worker.status.connect(self._log)
        worker.progress.connect(self._download_progress)
        worker.ready.connect(self._download_ready)
        worker.failed.connect(self._download_failed)
        worker.start()

    def _download_progress(self, done, total):
        if total:
            self.progress.setRange(0, total)
            self.progress.setValue(min(done, total))
        else:
            self.progress.setRange(0, 0)

    def _download_ready(self, path):
        self.progress.setVisible(False)
        self._log("adb 已就绪：%s" % path)
        self._download_worker = None
        self.refresh_state()
        self.refresh_devices()

    def _download_failed(self, message):
        self.progress.setVisible(False)
        self._log("下载失败：%s" % message)
        self._download_worker = None
        QMessageBox.warning(self, "下载 adb 失败",
                            "%s\n\n可稍后重试；若网络受限，也可安装 Android SDK 的 platform-tools，"
                            "Toolbox 会自动识别。" % message)

    def restart_server(self):
        self._run("adb kill-server / start-server",
                  lambda: self._server_restart(),
                  self._after_restart)

    def _server_restart(self):
        try:
            adbkit.run_adb(["kill-server"], timeout=15)
            _code, out, err = adbkit.run_adb(["start-server"], timeout=20)
            text = (out + err).strip()
            return ("ok", text or "adb 服务已重启")
        except Exception as exc:
            return ("fail", str(exc)[:300])

    def _after_restart(self, result):
        self._report(result)
        self.refresh_devices()

    # ---------- 设备 ----------
    def refresh_devices(self):
        if not adbkit.adb_path():
            self.device_list.clear()
            self._devices = []
            self.device_hint.setText("还没有 adb：先在上面下载 platform-tools。")
            return
        if self._refreshing:
            return
        self._refreshing = True
        self._run("检测设备", lambda: ("devices",) + self._devices_snapshot(), self._devices_done)

    def _devices_snapshot(self):
        devices, _raw = adbkit.list_devices()
        if not devices:
            return (devices, "未发现设备")
        ready = sum(1 for d in devices if d["state"] == "device")
        if ready == len(devices):
            summary = "已连接 %d 台" % ready
        else:
            summary = "可操作 %d / 共 %d 台" % (ready, len(devices))
        return (devices, summary)

    def _devices_done(self, result):
        self._refreshing = False
        if not isinstance(result, tuple) or result[0] != "devices":
            self._report(result if isinstance(result, tuple) and result[0] != "devices" else ("fail", str(result)))
            return
        devices = result[1]
        summary = result[2]
        self._devices = devices
        self.device_hint.setText(summary)
        selected = self.device_list.currentItem()
        keep = selected.data(Qt.UserRole) if selected is not None else ""
        self.device_list.clear()
        for device in devices:
            label = "%s · %s · %s" % (device["serial"],
                                      device["model"] or device["product"] or "未知型号",
                                      adbkit.state_label(device["state"]))
            item = QListWidgetItem(label)
            item.setData(Qt.UserRole, device["serial"])
            if device["state"] != "device":
                item.setForeground(QColor("#B25000"))
            self.device_list.addItem(item)
            if keep and device["serial"] == keep:
                self.device_list.setCurrentItem(item)

    def _poll_devices(self):
        # 轮询只在窗口可见时跑，避免后台常驻占 CPU
        if not adbkit.adb_path():
            return
        self.refresh_devices()

    def wireless_connect(self):
        address, ok = QInputDialog.getText(self, "无线连接",
                                           "手机地址（先在「开发者选项 → 无线调试」里开启）：",
                                           text="192.168.1.100:5555")
        if not ok or not address.strip():
            return
        host = address.strip()
        pair_address, ok = QInputDialog.getText(
            self, "无线连接", "如果是第一次连 Android 11+ 设备，需要配对：填「无线调试」里的配对地址:端口；\n"
                              "已配对过则直接留空继续。", text="")
        if not ok:
            return
        target = pair_address.strip()
        if target:
            code, ok = QInputDialog.getText(self, "无线连接", "填手机屏幕上显示的 6 位配对码：")
            if not ok or not code.strip():
                return
            self._run("adb pair %s" % target,
                      lambda: adbkit.pair(adbkit.adb_path(), target, code.strip()),
                      self._report)
        self._run("adb connect %s" % host,
                  lambda: adbkit.connect(adbkit.adb_path(), host),
                  self._after_connect)

    def _after_connect(self, result):
        self._report(result)
        self.refresh_devices()

    def wireless_disconnect(self):
        item = self.device_list.currentItem()
        address = item.data(Qt.UserRole) if item is not None else ""
        if address and ":" not in address:
            address = ""
        self._run("adb disconnect %s" % (address or "全部"),
                  lambda: adbkit.disconnect(adbkit.adb_path(), address),
                  self._after_connect)

    def trigger_auth(self):
        self._run("重启 adb 服务并请求调试授权",
                  lambda: adbkit.trigger_auth_dialog(adbkit.adb_path()),
                  self._after_auth)

    def _after_auth(self, result):
        self._report(result)
        self.refresh_devices()

    # ---------- 安装 / 卸载 ----------
    def pick_apk(self):
        path, _filter = QFileDialog.getOpenFileName(self, "选择 APK", "", "Android 安装包 (*.apk)")
        if path:
            self.apk_edit.setText(path)

    def install_apk(self):
        apk = self.apk_edit.text().strip()
        if not apk:
            QMessageBox.information(self, "安装应用", "先点「选择 APK…」挑一个安装包。")
            return
        if not adbkit.adb_path():
            QMessageBox.information(self, "安装应用", "还没有 adb，先在上面下载 platform-tools。")
            return
        serial = self._current_serial()
        if serial is None:
            return
        self._run("adb install %s" % apk,
                  lambda: adbkit.install(adbkit.adb_path(), apk, serial=serial or None,
                                         reinstall=self.reinstall_check.isChecked(),
                                         grant=self.grant_check.isChecked()),
                  self._after_install)

    def _after_install(self, result):
        self._report(result)
        self.refresh_devices()

    def list_packages(self):
        if not adbkit.adb_path():
            QMessageBox.information(self, "列出应用", "还没有 adb，先在上面下载 platform-tools。")
            return
        serial = self._current_serial()
        if serial is None:
            return
        self._run("列出第三方应用",
                  lambda: ("packages", adbkit.packages(adbkit.adb_path(), serial=serial or None)),
                  self._packages_done)

    def _packages_done(self, result):
        if not isinstance(result, tuple) or result[0] != "packages":
            self._report(result)
            return
        names = result[1]
        current = self.pkg_combo.currentText()
        self.pkg_combo.clear()
        self.pkg_combo.addItems(names)
        if current:
            self.pkg_combo.setEditText(current)
        self._log("共 %d 个第三方应用，已填进下拉框，可直接选中后卸载。" % len(names))

    def uninstall_apk(self):
        package = self.pkg_combo.currentText().strip()
        if not package:
            QMessageBox.information(self, "卸载应用", "先填或从下拉框里选一个包名。")
            return
        if not adbkit.adb_path():
            QMessageBox.information(self, "卸载应用", "还没有 adb，先在上面下载 platform-tools。")
            return
        serial = self._current_serial()
        if serial is None:
            return
        self._run("adb uninstall %s" % package,
                  lambda: adbkit.uninstall(adbkit.adb_path(), package, serial=serial or None,
                                           keep_data=self.keep_data_check.isChecked()),
                  self._after_uninstall)

    def _after_uninstall(self, result):
        self._report(result)
        self.refresh_devices()

    # ---------- 录屏 / 截图 ----------
    def _record_folder(self):
        folder = self.save_edit.text().strip() or adbkit.default_record_dir()
        if not os.path.isdir(folder):
            try:
                os.makedirs(folder, exist_ok=True)
            except Exception as exc:
                QMessageBox.warning(self, "保存目录不可用", "%s\n%s" % (folder, exc))
                return ""
        return folder

    def pick_record_dir(self):
        path = QFileDialog.getExistingDirectory(self, "选择保存目录", self.save_edit.text())
        if path:
            self.save_edit.setText(path)

    def toggle_record(self):
        if self._recorder is not None:
            self.stop_record()
        else:
            self.start_record()

    def start_record(self):
        if not adbkit.adb_path():
            QMessageBox.information(self, "开始录屏", "还没有 adb，先在上面下载 platform-tools。")
            return
        serial = self._current_serial()
        if serial is None:
            return
        folder = self._record_folder()
        if not folder:
            return
        size = self.size_combo.currentText()
        size = "" if size == "原尺寸" else size
        seconds = int(self.duration_combo.currentText().split()[0])
        remote = "/sdcard/toolbox-%s.mp4" % time.strftime("%Y%m%d-%H%M%S")
        local = os.path.join(folder, adbkit.record_filename("mp4", serial))
        recorder = adbkit.ScreenRecorder(adbkit.adb_path(), serial=serial, remote=remote,
                                         size=size,
                                         bitrate=self.bitrate_combo.currentText(),
                                         time_limit=seconds)
        try:
            recorder.start()
        except Exception as exc:
            QMessageBox.warning(self, "开始录屏失败", str(exc)[:300])
            return
        self._recorder = recorder
        self._recorder_local = local
        self.record_btn.setText("停止录屏（0s）")
        self._record_timer.start()
        self._log("» 开始录屏：%s × %s，最长 %d 秒" % (size or "原尺寸",
                                                  self.bitrate_combo.currentText(), seconds))

    def _record_tick(self):
        if self._recorder is None:
            self._record_timer.stop()
            return
        if self._recorder.running():
            self.record_btn.setText("停止录屏（%ds）" % self._recorder.elapsed)
        else:
            self._record_timer.stop()
            self.finish_record("时间到，手机端已自动停止")

    def stop_record(self):
        if self._recorder is None:
            return
        self._record_timer.stop()
        self._log("» 停止录屏，等手机端收尾…")
        try:
            self._recorder.stop()
        except Exception as exc:
            self._log("停止时出错：%s" % str(exc)[:200])
        self.finish_record("已手动停止")

    def finish_record(self, reason):
        recorder = self._recorder
        if recorder is None:
            return
        self._recorder = None
        self.record_btn.setText("开始录屏")
        output = recorder.output()
        if output:
            self._log(output[:300])
        local = getattr(self, "_recorder_local", "")
        adb = adbkit.adb_path()
        self._log("» 拉回录像（%s）" % reason)
        status, text = adbkit.pull(adb, serial=recorder.serial, remote=recorder.remote,
                                   local=local)
        self._report((status, text))
        adbkit.remove_remote(adb, serial=recorder.serial, remote=recorder.remote)

    def screenshot(self):
        if not adbkit.adb_path():
            QMessageBox.information(self, "截图", "还没有 adb，先在上面下载 platform-tools。")
            return
        serial = self._current_serial()
        if serial is None:
            return
        folder = self._record_folder()
        if not folder:
            return
        dest = os.path.join(folder, adbkit.record_filename("png", serial))
        self._run("截屏 → %s" % dest,
                  lambda: ("ok", "已保存：%s" % adbkit.screencap(adbkit.adb_path(), serial=serial or None,
                                                                 dest=dest)),
                  self._report)


class ColorWindow(QMainWindow):
    FORMATS = ["HEX", "RGB", "RGBA", "HSL", "HSV", "CMYK"]

    def __init__(self):
        super().__init__()
        self.setWindowTitle("颜色转换")
        self.setGeometry(*tool_win_geometry())
        self.setStyleSheet("QMainWindow { background: #FFFFFF; }")
        self._rgb = None
        self._alpha = 255
        self.init_ui()

    def init_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)
        layout.setContentsMargins(15, 15, 15, 10)
        layout.setSpacing(10)

        # ---- input row ----
        form = QGridLayout()
        form.setHorizontalSpacing(10)
        form.setVerticalSpacing(10)

        in_label = QLabel("颜色输入")
        in_label.setFont(QFont("PingFang SC", 12, QFont.Bold))
        in_label.setStyleSheet("color: #333333;")
        form.addWidget(in_label, 0, 0)

        self.color_edit = QLineEdit()
        self.color_edit.setPlaceholderText("#FF8800 / #F80 / rgb(255,136,0) / hsl(36,100%,50%) / orange …")
        self.color_edit.setStyleSheet("""
            QLineEdit { border: 1px solid #D0D0D0; border-radius: 4px; padding: 6px 8px;
                font-family: "Menlo", "Consolas", monospace; font-size: 13px; }
            QLineEdit:focus { border-color: #1A73E8; }
        """)
        self.color_edit.textChanged.connect(self.convert)
        form.addWidget(self.color_edit, 0, 1, 1, 2)

        pick_btn = QPushButton("调色板")
        pick_btn.setFixedSize(70, 30)
        pick_btn.setCursor(QCursor(Qt.PointingHandCursor))
        pick_btn.setStyleSheet("""
            QPushButton { color: #333333; background: #F0F0F0; border: 1px solid #D0D0D0; border-radius: 4px; font-size: 12px; }
            QPushButton:hover { background: #E0E0E0; }
        """)
        pick_btn.clicked.connect(self.do_pick)
        form.addWidget(pick_btn, 0, 3)

        clear_btn = QPushButton("清空")
        clear_btn.setFixedSize(70, 30)
        clear_btn.setCursor(QCursor(Qt.PointingHandCursor))
        clear_btn.setStyleSheet("""
            QPushButton { color: #333333; background: #F0F0F0; border: 1px solid #D0D0D0; border-radius: 4px; font-size: 12px; }
            QPushButton:hover { background: #E0E0E0; }
        """)
        clear_btn.clicked.connect(self.do_clear)
        form.addWidget(clear_btn, 0, 4)

        layout.addLayout(form)

        # ---- preview + status ----
        preview_row = QHBoxLayout()
        self.swatch = QFrame()
        self.swatch.setFixedSize(48, 48)
        self.swatch.setStyleSheet("border: 1px solid #D0D0D0; border-radius: 6px; background: #FFFFFF;")
        preview_row.addWidget(self.swatch)

        self.status_label = QLabel("输入任意颜色字符串，自动转换为所有格式。")
        self.status_label.setFont(QFont("PingFang SC", 11))
        self.status_label.setStyleSheet("color: #999999;")
        self.status_label.setTextInteractionFlags(Qt.TextSelectableByMouse)
        preview_row.addWidget(self.status_label, 1)
        layout.addLayout(preview_row)

        # ---- format outputs ----
        grid = QGridLayout()
        grid.setHorizontalSpacing(10)
        grid.setVerticalSpacing(8)
        self.value_edits = {}
        for row, fmt in enumerate(self.FORMATS):
            name = QLabel(fmt)
            name.setFont(QFont("Menlo", 12, QFont.Bold))
            name.setStyleSheet("color: #333333;")
            name.setFixedWidth(56)
            grid.addWidget(name, row, 0)

            val = QLineEdit()
            val.setReadOnly(True)
            val.setStyleSheet("""
                QLineEdit { border: none; border-bottom: 1px solid #E0E0E0; padding: 4px 6px;
                    font-family: "Menlo", "Consolas", monospace; font-size: 13px; color: #1A73E8; background: #FFFFFF; }
            """)
            grid.addWidget(val, row, 1)
            self.value_edits[fmt] = val

            copy_btn = QPushButton("复制")
            copy_btn.setFixedSize(56, 26)
            copy_btn.setCursor(QCursor(Qt.PointingHandCursor))
            copy_btn.setStyleSheet("""
                QPushButton { color: #333333; background: #F0F0F0; border: 1px solid #D0D0D0; border-radius: 4px; font-size: 11px; }
                QPushButton:hover { background: #E0E0E0; }
            """)
            copy_btn.clicked.connect(lambda _=False, f=fmt: self.copy_value(f))
            grid.addWidget(copy_btn, row, 2)

        layout.addLayout(grid)
        layout.addStretch()

    def set_status(self, text, ok=True):
        self.status_label.setText(text)
        self.status_label.setStyleSheet("color: %s;" % ("#188038" if ok else "#D93025"))

    def do_clear(self):
        self.color_edit.blockSignals(True)
        self.color_edit.clear()
        self.color_edit.blockSignals(False)
        for fmt in self.FORMATS:
            self.value_edits[fmt].setText("")
        self._rgb = None
        self.swatch.setStyleSheet("border: 1px solid #D0D0D0; border-radius: 6px; background: #FFFFFF;")
        self.status_label.setText("输入任意颜色字符串，自动转换为所有格式。")
        self.status_label.setStyleSheet("color: #999999;")

    def do_pick(self):
        init = QColor(*self._rgb) if self._rgb else QColor("#FFFFFF")
        color = QColorDialog.getColor(init, self, "选择颜色")
        if color.isValid():
            self.color_edit.setText(color.name().upper())

    def copy_value(self, fmt):
        text = self.value_edits[fmt].text()
        if text:
            QApplication.clipboard().setText(text)
            self.set_status(f"已复制 {fmt}: {text}", ok=True)

    # ---- parsing ----
    @staticmethod
    def _num(tok):
        return float(tok[:-1]) if tok.endswith("%") else float(tok)

    def _parse(self, s):
        s = s.strip()
        if not s:
            return None
        m = re.match(r"(rgba?|hsla?|hsva?)\s*\((.+)\)", s, re.I)
        if m:
            kind = m.group(1).lower()
            inner = m.group(2).replace("/", ",")
            toks = [t for t in re.split(r"[,\s]+", inner.strip()) if t]
            nums = [self._num(t.rstrip("deg")) for t in toks]
            if kind.startswith("rgb"):
                if len(nums) < 3:
                    return None
                r = nums[0] * 255 / 100 if "%" in toks[0] else nums[0]
                g = nums[1] * 255 / 100 if "%" in toks[1] else nums[1]
                b = nums[2] * 255 / 100 if "%" in toks[2] else nums[2]
                a = self._alpha_from(toks[3] if len(toks) > 3 else None)
                return self._clamp_rgb(r, g, b), a
            # hsl / hsv
            if len(nums) < 3:
                return None
            h = nums[0] % 360
            sat = nums[1] / 100.0
            lit = nums[2] / 100.0
            a = self._alpha_from(toks[3] if len(toks) > 3 else None)
            if kind.startswith("hsl"):
                r, g, b = colorsys.hls_to_rgb(h / 360.0, lit, sat)
            else:
                r, g, b = colorsys.hsv_to_rgb(h / 360.0, sat, lit)
            return self._clamp_rgb(r * 255, g * 255, b * 255), a

        qc = QColor(s)
        if qc.isValid() and qc.name() != "#000000":
            return (qc.red(), qc.green(), qc.blue()), qc.alpha()
        if s.lower() == "black" or s.replace("#", "").lower() in ("000", "000000"):
            return (0, 0, 0), qc.alpha() if qc.isValid() else 255
        return None

    @staticmethod
    def _alpha_from(tok):
        if tok is None:
            return 255
        val = float(tok[:-1]) / 100.0 if tok.endswith("%") else float(tok)
        if val > 1.0:
            val = val / 255.0
        return int(max(0.0, min(1.0, val)) * 255)

    @staticmethod
    def _clamp_rgb(r, g, b):
        def c(x):
            return int(max(0, min(255, round(x))))
        return c(r), c(g), c(b)

    # ---- conversion output ----
    def convert(self):
        s = self.color_edit.text().strip()
        if not s:
            self.do_clear()
            return
        parsed = self._parse(s)
        if not parsed:
            self.set_status(f"无法识别: {s}", ok=False)
            for fmt in self.FORMATS:
                self.value_edits[fmt].setText("")
            return
        rgb, alpha = parsed
        self._rgb = rgb
        self._alpha = alpha
        r, g, b = rgb
        self.swatch.setStyleSheet(
            "border: 1px solid #D0D0D0; border-radius: 6px; background: rgb(%d,%d,%d);" % (r, g, b))

        h01, l01, s01 = colorsys.rgb_to_hls(r / 255.0, g / 255.0, b / 255.0)
        h_deg = round(h01 * 360) % 360
        hsl_s = round(s01 * 100)
        hsl_l = round(l01 * 100)

        hh01, sv01, vv01 = colorsys.rgb_to_hsv(r / 255.0, g / 255.0, b / 255.0)
        hsv_h = round(hh01 * 360) % 360
        hsv_s = round(sv01 * 100)
        hsv_v = round(vv01 * 100)

        rn, gn, bn = r / 255.0, g / 255.0, b / 255.0
        k = 1 - max(rn, gn, bn)
        if k >= 1.0:
            c, mg, y = 0, 0, 0
        else:
            c = (1 - rn - k) / (1 - k)
            mg = (1 - gn - k) / (1 - k)
            y = (1 - bn - k) / (1 - k)
        cmyk = (round(c * 100), round(mg * 100), round(y * 100), round(k * 100))

        a_norm = round(alpha / 255.0, 3)
        hex_main = "#%02X%02X%02X" % (r, g, b)
        hex_val = hex_main if alpha == 255 else "#%02X%02X%02X%02X" % (r, g, b, alpha)

        self.value_edits["HEX"].setText(hex_val)
        self.value_edits["RGB"].setText("rgb(%d, %d, %d)" % (r, g, b))
        self.value_edits["RGBA"].setText("rgba(%d, %d, %d, %g)" % (r, g, b, a_norm))
        self.value_edits["HSL"].setText("hsl(%d, %d%%, %d%%)" % (h_deg, hsl_s, hsl_l))
        self.value_edits["HSV"].setText("hsv(%d, %d%%, %d%%)" % (hsv_h, hsv_s, hsv_v))
        self.value_edits["CMYK"].setText("cmyk(%d%%, %d%%, %d%%, %d%%)" % cmyk)
        self.set_status(f"解析成功 → {hex_val}", ok=True)

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Escape:
            self.close()


class CronWindow(QMainWindow):
    CRON_EXAMPLES = [
        ("* * * * *", "每分钟"),
        ("*/1 * * * *", "每分钟(显式步长)"),
        ("*/5 * * * *", "每 5 分钟"),
        ("*/10 * * * *", "每 10 分钟"),
        ("*/15 * * * *", "每 15 分钟"),
        ("*/30 * * * *", "每 30 分钟"),
        ("0 * * * *", "每小时整点"),
        ("30 * * * *", "每小时 30 分"),
        ("0 */2 * * *", "每 2 小时整点"),
        ("0 */6 * * *", "每 6 小时整点"),
        ("0 0 * * *", "每天 00:00"),
        ("0 8 * * *", "每天 08:00"),
        ("30 8 * * *", "每天 08:30"),
        ("0 12 * * *", "每天 12:00"),
        ("0 18 * * *", "每天 18:00"),
        ("0 9-18 * * *", "每天 9-18 点整点"),
        ("0 9 * * 1-5", "工作日 09:00"),
        ("0 0 * * 0", "每周日 00:00"),
        ("0 0 * * 1", "每周一 00:00"),
        ("0 12 * * 6", "每周六 12:00"),
        ("0 0 1 * *", "每月 1 号 00:00"),
        ("0 0 15 * *", "每月 15 号 00:00"),
        ("0 0 1 1 *", "每年 1 月 1 日 00:00"),
        ("30 4 1,15 * *", "每月 1、15 号 04:30"),
        ("30 4 * 1,6 *", "1 月和 6 月的 04:30"),
        ("*/10 9-18 * * 1-5", "工作日 9-18 点每 10 分钟"),
        ("0 */30 9-17 * * *", "9-17 点每 30 分钟"),
        ("0 0 1 1,7 *", "1 月和 7 月 1 号 00:00"),
        ("0 0,30 * * * *", "每小时的 0 分和 30 分"),
    ]

    def __init__(self):
        super().__init__()
        self.setWindowTitle("Cron 表达式")
        self.setGeometry(*tool_win_geometry())
        self.setStyleSheet("QMainWindow { background: #FFFFFF; }")
        self.init_ui()

    def init_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)
        layout.setContentsMargins(15, 15, 15, 10)
        layout.setSpacing(10)

        form = QGridLayout()
        form.setHorizontalSpacing(10)
        form.setVerticalSpacing(10)

        expr_label = QLabel("Cron 表达式")
        expr_label.setFont(QFont("PingFang SC", 12, QFont.Bold))
        expr_label.setStyleSheet("color: #333333;")
        form.addWidget(expr_label, 0, 0)

        self.expr_edit = QLineEdit()
        self.expr_edit.setPlaceholderText("分 时 日 月 周   (可含秒: 秒 分 时 日 月 周)，例如  0 9 * * 1-5")
        self.expr_edit.setStyleSheet("""
            QLineEdit { border: 1px solid #D0D0D0; border-radius: 4px; padding: 6px 8px;
                font-family: "Menlo", "Consolas", "PingFang SC", monospace; font-size: 13px; }
            QLineEdit:focus { border-color: #1A73E8; }
        """)
        self.expr_edit.returnPressed.connect(self.do_view)
        form.addWidget(self.expr_edit, 0, 1, 1, 3)

        cnt_label = QLabel("未来次数")
        cnt_label.setFont(QFont("PingFang SC", 12, QFont.Bold))
        cnt_label.setStyleSheet("color: #333333;")
        form.addWidget(cnt_label, 1, 0)

        self.count_spin = QSpinBox()
        self.count_spin.setRange(1, 1000)
        self.count_spin.setValue(10)
        self.count_spin.setFixedWidth(90)
        self.count_spin.setStyleSheet("""
            QSpinBox { border: 1px solid #D0D0D0; border-radius: 4px; padding: 3px;
                font-family: "PingFang SC", monospace; font-size: 13px; }
        """)
        self.count_spin.editingFinished.connect(self.do_view)
        form.addWidget(self.count_spin, 1, 1, Qt.AlignLeft)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(8)

        example_btn = QPushButton("示例")
        example_btn.setFixedSize(70, 30)
        example_btn.setCursor(QCursor(Qt.PointingHandCursor))
        example_btn.setStyleSheet("""
            QPushButton { color: #333333; background: #F0F0F0; border: 1px solid #D0D0D0; border-radius: 4px; font-size: 12px; }
            QPushButton:hover { background: #E0E0E0; }
        """)
        example_btn.clicked.connect(self.do_example)
        btn_row.addWidget(example_btn)

        clear_btn = QPushButton("清空")
        clear_btn.setFixedSize(70, 30)
        clear_btn.setCursor(QCursor(Qt.PointingHandCursor))
        clear_btn.setStyleSheet("""
            QPushButton { color: #333333; background: #F0F0F0; border: 1px solid #D0D0D0; border-radius: 4px; font-size: 12px; }
            QPushButton:hover { background: #E0E0E0; }
        """)
        clear_btn.clicked.connect(self.do_clear)
        btn_row.addWidget(clear_btn)

        btn_row.addStretch()

        view_btn = QPushButton("查看计划")
        view_btn.setFixedSize(90, 30)
        view_btn.setCursor(QCursor(Qt.PointingHandCursor))
        view_btn.setStyleSheet("""
            QPushButton { color: #FFFFFF; background: #1A73E8; border: none; border-radius: 4px; font-size: 12px; }
            QPushButton:hover { background: #1557B0; }
        """)
        view_btn.clicked.connect(self.do_view)
        btn_row.addWidget(view_btn)

        form.addLayout(btn_row, 1, 2, 1, 2)

        preset_label = QLabel("常用表达式")
        preset_label.setFont(QFont("PingFang SC", 12, QFont.Bold))
        preset_label.setStyleSheet("color: #333333;")
        form.addWidget(preset_label, 2, 0)

        self.preset_combo = QComboBox()
        self.preset_combo.addItem("— 选择常用表达式 —", None)
        for expr, desc in self.CRON_EXAMPLES:
            self.preset_combo.addItem(f"{desc}   ·   {expr}", expr)
        self.preset_combo.currentIndexChanged.connect(self.on_preset_selected)
        self.preset_combo.setStyleSheet(_combo_style(size=13, mono=True))
        form.addWidget(self.preset_combo, 2, 1, 1, 3)

        layout.addLayout(form)

        self.status_label = QLabel("输入表达式后点击“查看计划”，将列出当前时间之后的执行时间点。")
        self.status_label.setFont(QFont("PingFang SC", 11))
        self.status_label.setStyleSheet("color: #999999;")
        self.status_label.setTextInteractionFlags(Qt.TextSelectableByMouse)
        layout.addWidget(self.status_label)

        self.output_text = QPlainTextEdit()
        self.output_text.setReadOnly(True)
        self.output_text.setStyleSheet("""
            QPlainTextEdit { border: 1px solid #D0D0D0; border-radius: 4px; padding: 8px;
                font-family: "Menlo", "Consolas", "PingFang SC", monospace; font-size: 13px; background: #FAFAFA; }
        """)

        self.help_text = QTextEdit()
        self.help_text.setReadOnly(True)
        self.help_text.setStyleSheet("""
            QTextEdit { border: 1px solid #D0D0D0; border-radius: 4px; padding: 10px;
                font-family: "PingFang SC", "Microsoft YaHei", sans-serif; font-size: 13px; background: #FFFFFF; }
        """)
        self.help_text.setHtml(self.build_help_html())

        tabs = QTabWidget()
        tabs.setStyleSheet("""
            QTabWidget::tab-bar { alignment: left; }
            QTabBar::tab { font-family: "PingFang SC"; font-size: 12px; padding: 6px 14px;
                color: #333333; background: #F0F0F0; border: 1px solid #D0D0D0; border-bottom: none;
                border-top-left-radius: 4px; border-top-right-radius: 4px; }
            QTabBar::tab:selected { color: #1A73E8; background: #FFFFFF; }
            QTabWidget::pane { border: 1px solid #D0D0D0; border-radius: 4px; }
        """)
        tabs.addTab(self.output_text, "执行计划")
        tabs.addTab(self.help_text, "书写规范")
        layout.addWidget(tabs, 1)

        self._example_idx = 0

    def build_help_html(self):
        rows = []
        for expr, desc in self.CRON_EXAMPLES:
            rows.append(
                "<tr><td><code>%s</code></td><td>%s</td></tr>" % (expr.replace(" ", "&nbsp;"), desc)
            )
        examples_table = "\n".join(rows)
        return """
<div style="font-size:13px; color:#333333; line-height:1.55;">
<p style="margin-bottom:6px;"><b style="color:#1A73E8;">一、字段结构</b></p>
<p>Cron 表达式由 <b>5 个字段</b>（标准 crontab）或 <b>6 个字段</b>（含秒，Spring/Quartz 风格）组成，用空格分隔：</p>
<pre style="background:#F5F7FA; padding:8px; border:1px solid #E0E0E0; font-family:Menlo,Consolas,monospace; font-size:12px;">
 ┌───────────── 分       (0-59)
 │  ┌────────── 时       (0-23)
 │  │  ┌─────── 日       (1-31)   一个月中的哪天
 │  │  │  ┌──── 月       (1-12)
 │  │  │  │  ┌─ 周       (0-6)    0=周日，也接受 7
 *  *  *  *  *          ← 标准 5 字段
 秒 分 时 日 月 周       ← 6 字段时，秒在最前面 (0-59)
</pre>
<p style="margin-top:10px; margin-bottom:6px;"><b style="color:#1A73E8;">二、每个位置的含义</b></p>
<table width="100%%" cellspacing="0" cellpadding="4" style="border:1px solid #D0D0D0; border-collapse:collapse;">
<tr style="background:#F5F7FA;"><th align="left">位置</th><th align="left">字段</th><th align="left">取值范围</th><th align="left">含义</th></tr>
<tr><td>1</td><td>秒（可选）</td><td>0-59</td><td>仅在 6 字段格式中出现，位于最前</td></tr>
<tr><td>1/2</td><td>分 minute</td><td>0-59</td><td>小时中的第几分钟</td></tr>
<tr><td>2/3</td><td>时 hour</td><td>0-23</td><td>一天中的第几小时（24 小时制）</td></tr>
<tr><td>3/4</td><td>日 day-of-month</td><td>1-31</td><td>一个月中的哪一天</td></tr>
<tr><td>4/5</td><td>月 month</td><td>1-12</td><td>一年中的哪个月</td></tr>
<tr><td>5/6</td><td>周 day-of-week</td><td>0-7</td><td>星期几，0 与 7 均表示周日，1=周一</td></tr>
</table>
<p style="margin-top:10px; margin-bottom:6px;"><b style="color:#1A73E8;">三、特殊字符</b></p>
<table width="100%%" cellspacing="0" cellpadding="4" style="border:1px solid #D0D0D0; border-collapse:collapse;">
<tr style="background:#F5F7FA;"><th align="left">字符</th><th align="left">名称</th><th align="left">说明</th><th align="left">示例</th></tr>
<tr><td><code>*</code></td><td>任意</td><td>该字段所有允许值都匹配</td><td><code>* * * * *</code> 每分钟</td></tr>
<tr><td><code>,</code></td><td>列表</td><td>枚举多个离散值</td><td><code>1,3,5</code> → 1、3、5</td></tr>
<tr><td><code>-</code></td><td>区间</td><td>从 a 到 b 的连续值</td><td><code>9-18</code> → 9 到 18</td></tr>
<tr><td><code>/</code></td><td>步长</td><td>按间隔取值，常与 * 或区间搭配</td><td><code>*/10</code>、<code>0/30</code>、<code>1-10/2</code></td></tr>
<tr><td><code>?</code></td><td>不指定</td><td>仅用于“日/周”，等同 *（避免冲突）</td><td><code>0 0 ? * 1</code></td></tr>
</table>
<p style="margin-top:10px; margin-bottom:6px;"><b style="color:#1A73E8;">四、注意事项</b></p>
<ul style="margin-top:0; padding-left:20px;">
<li>“日”和“周”如果<b>同时被限定</b>（都不是 <code>*</code>），按标准 cron 取<b>“或”</b>：任一命中即执行。</li>
<li>周字段 0 和 7 都表示周日；1=周一 … 6=周六。</li>
<li>本工具按<b>分钟</b>粒度计算（6 字段时秒位生效），最多向后查找 5 年。</li>
</ul>
<p style="margin-top:10px; margin-bottom:6px;"><b style="color:#1A73E8;">五、常用表达式速查</b></p>
<table width="100%%" cellspacing="0" cellpadding="4" style="border:1px solid #D0D0D0; border-collapse:collapse;">
<tr style="background:#F5F7FA;"><th align="left">表达式</th><th align="left">含义</th></tr>
%s
</table>
</div>
""" % examples_table

    def set_status(self, text, ok=True):
        self.status_label.setText(text)
        self.status_label.setStyleSheet("color: %s;" % ("#188038" if ok else "#D93025"))

    def do_clear(self):
        self.expr_edit.clear()
        self.output_text.setPlainText("")
        self.status_label.setText("输入表达式后点击“查看计划”，将列出当前时间之后的执行时间点。")
        self.status_label.setStyleSheet("color: #999999;")

    def on_preset_selected(self, index):
        expr = self.preset_combo.itemData(index)
        if not expr:
            return
        self.expr_edit.setText(expr)
        self.do_view()

    def do_example(self):
        expr, desc = self.CRON_EXAMPLES[self._example_idx % len(self.CRON_EXAMPLES)]
        self._example_idx += 1
        self.expr_edit.setText(expr)
        self.do_view(extra=desc)

    def do_view(self, extra=None):
        expr = self.expr_edit.text().strip()
        if not expr:
            self.output_text.setPlainText("")
            self.status_label.setText("请输入 Cron 表达式。")
            self.status_label.setStyleSheet("color: #999999;")
            return
        try:
            plan = cronkit.plan(expr, self.count_spin.value())
        except ValueError as e:
            self.output_text.setPlainText("")
            self.set_status(f"表达式错误: {e}", ok=False)
            return
        now = datetime.datetime.now()
        lines = []
        week = ["周一", "周二", "周三", "周四", "周五", "周六", "周日"]
        for i, dt in enumerate(plan, 1):
            wd = week[dt.isoweekday() - 1]
            lines.append(f"#{i:<3} {dt.strftime('%Y-%m-%d %H:%M:%S')}  {wd}")
        self.output_text.setPlainText("\n".join(lines))
        shown = len(plan)
        head = f"以当前时间 {now.strftime('%Y-%m-%d %H:%M:%S')} 起，共 {shown} 次执行计划"
        if extra:
            head = f"{expr}  ({extra}) —  " + head
        else:
            head = f"{expr} —  " + head
        self.set_status(head, ok=True)

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Escape:
            self.close()


class UrlEncodeWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("URL 编解码")
        self.setGeometry(*tool_win_geometry())
        self.setStyleSheet("QMainWindow { background: #FFFFFF; }")
        self.init_ui()

    def init_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)
        layout.setContentsMargins(15, 15, 15, 10)
        layout.setSpacing(10)

        splitter = QSplitter(Qt.Horizontal)

        left_widget = QWidget()
        left_layout = QVBoxLayout(left_widget)
        left_layout.setContentsMargins(0, 0, 0, 0)

        left_header = QHBoxLayout()
        left_label = QLabel("输入内容")
        left_label.setFont(QFont("PingFang SC", 12, QFont.Bold))
        left_label.setStyleSheet("color: #333333;")
        left_header.addWidget(left_label)
        left_header.addStretch()

        encode_btn = QPushButton("编码")
        encode_btn.setFixedSize(60, 28)
        encode_btn.setCursor(QCursor(Qt.PointingHandCursor))
        encode_btn.setStyleSheet("""
            QPushButton { color: #FFFFFF; background: #1A73E8; border: none; border-radius: 4px; font-size: 12px; }
            QPushButton:hover { background: #1557B0; }
        """)
        encode_btn.clicked.connect(self.do_encode)
        left_header.addWidget(encode_btn)

        decode_btn = QPushButton("解码")
        decode_btn.setFixedSize(60, 28)
        decode_btn.setCursor(QCursor(Qt.PointingHandCursor))
        decode_btn.setStyleSheet("""
            QPushButton { color: #FFFFFF; background: #34A853; border: none; border-radius: 4px; font-size: 12px; }
            QPushButton:hover { background: #2D8E47; }
        """)
        decode_btn.clicked.connect(self.do_decode)
        left_header.addWidget(decode_btn)
        left_layout.addLayout(left_header)

        self.input_text = QPlainTextEdit()
        self.input_text.setStyleSheet("""
            QPlainTextEdit { border: 1px solid #D0D0D0; border-radius: 4px; padding: 8px;
                font-family: "PingFang SC", "Microsoft YaHei", sans-serif; font-size: 13px; }
        """)
        left_layout.addWidget(self.input_text)

        right_widget = QWidget()
        right_layout = QVBoxLayout(right_widget)
        right_layout.setContentsMargins(0, 0, 0, 0)

        right_header = QHBoxLayout()
        right_label = QLabel("结果")
        right_label.setFont(QFont("PingFang SC", 12, QFont.Bold))
        right_label.setStyleSheet("color: #333333;")
        right_header.addWidget(right_label)
        right_header.addStretch()

        swap_btn = QPushButton("交换")
        swap_btn.setFixedSize(60, 28)
        swap_btn.setCursor(QCursor(Qt.PointingHandCursor))
        swap_btn.setStyleSheet("""
            QPushButton { color: #333333; background: #F0F0F0; border: 1px solid #D0D0D0; border-radius: 4px; font-size: 12px; }
            QPushButton:hover { background: #E0E0E0; }
        """)
        swap_btn.clicked.connect(self.do_swap)
        right_header.addWidget(swap_btn)

        copy_btn = QPushButton("复制")
        copy_btn.setFixedSize(60, 28)
        copy_btn.setCursor(QCursor(Qt.PointingHandCursor))
        copy_btn.setStyleSheet("""
            QPushButton { color: #333333; background: #F0F0F0; border: 1px solid #D0D0D0; border-radius: 4px; font-size: 12px; }
            QPushButton:hover { background: #E0E0E0; }
        """)
        copy_btn.clicked.connect(self.do_copy)
        right_header.addWidget(copy_btn)
        right_layout.addLayout(right_header)

        self.output_text = QTextEdit()
        self.output_text.setReadOnly(True)
        self.output_text.setStyleSheet("""
            QTextEdit { border: 1px solid #D0D0D0; border-radius: 4px; padding: 8px;
                font-family: "PingFang SC", "Microsoft YaHei", sans-serif; font-size: 13px; background: #FAFAFA; }
        """)
        right_layout.addWidget(self.output_text)

        splitter.addWidget(left_widget)
        splitter.addWidget(right_widget)
        splitter.setSizes([450, 450])
        layout.addWidget(splitter)

    def do_encode(self):
        raw = self.input_text.toPlainText()
        if not raw:
            self.output_text.setPlainText("")
            return
        try:
            encoded = urllib.parse.quote(raw, safe='')
            self.output_text.setPlainText(encoded)
        except Exception as e:
            self.output_text.setPlainText(f"编码错误:\n{e}")

    def do_decode(self):
        raw = self.input_text.toPlainText().strip()
        if not raw:
            self.output_text.setPlainText("")
            return
        try:
            decoded = urllib.parse.unquote(raw)
            self.output_text.setPlainText(decoded)
        except Exception as e:
            self.output_text.setPlainText(f"解码错误:\n{e}")

    def do_copy(self):
        text = self.output_text.toPlainText()
        if text:
            QApplication.clipboard().setText(text)
            QMessageBox.information(self, "已复制", "已复制到剪贴板", QMessageBox.Ok)

    def do_swap(self):
        input_text = self.input_text.toPlainText()
        output_text = self.output_text.toPlainText()
        self.input_text.setPlainText(output_text)
        self.output_text.setPlainText(input_text)

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Escape:
            self.close()


class HashWindow(QMainWindow):
    MODE_BTN_STYLE = """
        QPushButton { color: #333333; background: #F0F0F0; border: 1px solid #D0D0D0;
            border-radius: 4px; font-size: 12px; }
        QPushButton:hover { background: #E0E0E0; }
        QPushButton:checked { color: #FFFFFF; background: #1A73E8; border: none; }
    """

    def __init__(self):
        super().__init__()
        self.setWindowTitle("哈希计算")
        self.setGeometry(*tool_win_geometry())
        self.setStyleSheet("QMainWindow { background: #FFFFFF; }")
        self.setAcceptDrops(True)
        self.init_ui()

    def init_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)
        layout.setContentsMargins(15, 15, 15, 10)
        layout.setSpacing(10)

        mode_layout = QHBoxLayout()
        self.text_mode_btn = QPushButton("文本哈希")
        self.text_mode_btn.setFixedSize(90, 30)
        self.text_mode_btn.setCheckable(True)
        self.text_mode_btn.setChecked(True)
        self.text_mode_btn.setCursor(QCursor(Qt.PointingHandCursor))
        self.text_mode_btn.setStyleSheet(self.MODE_BTN_STYLE)
        self.text_mode_btn.clicked.connect(lambda: self.switch_mode(0))
        mode_layout.addWidget(self.text_mode_btn)

        self.file_mode_btn = QPushButton("文件哈希")
        self.file_mode_btn.setFixedSize(90, 30)
        self.file_mode_btn.setCheckable(True)
        self.file_mode_btn.setCursor(QCursor(Qt.PointingHandCursor))
        self.file_mode_btn.setStyleSheet(self.MODE_BTN_STYLE)
        self.file_mode_btn.clicked.connect(lambda: self.switch_mode(1))
        mode_layout.addWidget(self.file_mode_btn)
        mode_layout.addStretch()
        layout.addLayout(mode_layout)

        self.stack = QStackedWidget()

        text_page = QWidget()
        text_page_layout = QVBoxLayout(text_page)
        text_page_layout.setContentsMargins(0, 0, 0, 0)
        input_label = QLabel("输入内容")
        input_label.setFont(QFont("PingFang SC", 12, QFont.Bold))
        input_label.setStyleSheet("color: #333333;")
        text_page_layout.addWidget(input_label)
        self.input_text = QPlainTextEdit()
        self.input_text.setStyleSheet("""
            QPlainTextEdit { border: 1px solid #D0D0D0; border-radius: 4px; padding: 8px;
                font-family: "PingFang SC", "Microsoft YaHei", sans-serif; font-size: 13px; }
        """)
        text_page_layout.addWidget(self.input_text)
        calc_btn = QPushButton("计算哈希")
        calc_btn.setFixedSize(100, 32)
        calc_btn.setCursor(QCursor(Qt.PointingHandCursor))
        calc_btn.setStyleSheet("""
            QPushButton { color: #FFFFFF; background: #1A73E8; border: none; border-radius: 4px; font-size: 12px; }
            QPushButton:hover { background: #1557B0; }
        """)
        calc_btn.clicked.connect(self.do_calc)
        text_page_layout.addWidget(calc_btn, alignment=Qt.AlignCenter)

        file_page = QWidget()
        file_page_layout = QVBoxLayout(file_page)
        file_page_layout.setContentsMargins(0, 0, 0, 0)
        file_label = QLabel("选择文件")
        file_label.setFont(QFont("PingFang SC", 12, QFont.Bold))
        file_label.setStyleSheet("color: #333333;")
        file_page_layout.addWidget(file_label)
        self.drop_label = QLabel("将文件拖到此处，或点击下方选择文件")
        self.drop_label.setAlignment(Qt.AlignCenter)
        self.drop_label.setMinimumHeight(120)
        self.drop_label.setStyleSheet("""
            QLabel { color: #666666; font-size: 13px; border: 1px dashed #B0B0B0;
                border-radius: 6px; background: #FAFAFA; }
        """)
        file_page_layout.addWidget(self.drop_label)
        choose_btn = QPushButton("选择文件")
        choose_btn.setFixedSize(100, 32)
        choose_btn.setCursor(QCursor(Qt.PointingHandCursor))
        choose_btn.setStyleSheet("""
            QPushButton { color: #FFFFFF; background: #1A73E8; border: none; border-radius: 4px; font-size: 12px; }
            QPushButton:hover { background: #1557B0; }
        """)
        choose_btn.clicked.connect(self.choose_file)
        file_page_layout.addWidget(choose_btn, alignment=Qt.AlignCenter)

        self.stack.addWidget(text_page)
        self.stack.addWidget(file_page)
        layout.addWidget(self.stack, 1)

        result_label = QLabel("计算结果")
        result_label.setFont(QFont("PingFang SC", 12, QFont.Bold))
        result_label.setStyleSheet("color: #333333;")
        layout.addWidget(result_label)

        self.result_text = QTextEdit()
        self.result_text.setReadOnly(True)
        self.result_text.setMaximumHeight(160)
        self.result_text.setStyleSheet("""
            QTextEdit { border: 1px solid #D0D0D0; border-radius: 4px; padding: 8px;
                font-family: "PingFang SC", "Microsoft YaHei", sans-serif; font-size: 13px; background: #FAFAFA; }
        """)
        layout.addWidget(self.result_text)

    def switch_mode(self, index):
        self.stack.setCurrentIndex(index)
        self.text_mode_btn.setChecked(index == 0)
        self.file_mode_btn.setChecked(index == 1)

    def do_calc(self):
        raw = self.input_text.toPlainText()
        if not raw:
            self.result_text.setPlainText("")
            return
        data = raw.encode('utf-8')
        self._show_hashes(data)

    def _show_hashes(self, data):
        results = []
        for name, func in [("MD5", hashlib.md5), ("SHA1", hashlib.sha1),
                           ("SHA256", hashlib.sha256), ("SHA512", hashlib.sha512)]:
            results.append(f"{name}: {func(data).hexdigest()}")
        self.result_text.setPlainText('\n'.join(results))

    def choose_file(self):
        from PyQt5.QtWidgets import QFileDialog
        path, _ = QFileDialog.getOpenFileName(self, "选择文件")
        if path:
            self.compute_file(path)

    def dragEnterEvent(self, event):
        if self.stack.currentIndex() == 1 and event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dropEvent(self, event):
        for url in event.mimeData().urls():
            self.compute_file(url.toLocalFile())
            break

    def compute_file(self, path):
        self.drop_label.setText(os.path.basename(path))
        try:
            hashes = [hashlib.md5(), hashlib.sha1(), hashlib.sha256(), hashlib.sha512()]
            with open(path, "rb") as f:
                while True:
                    chunk = f.read(65536)
                    if not chunk:
                        break
                    for h in hashes:
                        h.update(chunk)
            size = os.path.getsize(path)
            results = [f"文件: {os.path.basename(path)}  ({size} 字节)"]
            for name, h in zip(["MD5", "SHA1", "SHA256", "SHA512"], hashes):
                results.append(f"{name}: {h.hexdigest()}")
            self.result_text.setPlainText('\n'.join(results))
        except Exception as e:
            self.result_text.setPlainText(f"计算失败:\n{e}")

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Escape:
            self.close()


class _CryptoPage(QWidget):
    """加解密各页共用的布局小工具。"""

    def __init__(self):
        super().__init__()
        self.box = QVBoxLayout(self)
        self.box.setContentsMargins(15, 15, 15, 10)
        self.box.setSpacing(8)

    def label(self, text):
        item = QLabel(text)
        item.setFont(QFont("PingFang SC", 12, QFont.Bold))
        item.setStyleSheet("color: #333333;")
        return item

    def row(self):
        row = QHBoxLayout()
        row.setSpacing(8)
        self.box.addLayout(row)
        return row

    def button(self, text, handler, primary=False, width=84):
        btn = QPushButton(text)
        btn.setFixedSize(width, 28)
        btn.setCursor(QCursor(Qt.PointingHandCursor))
        btn.setStyleSheet(_primary_btn() if primary else _secondary_btn())
        btn.clicked.connect(handler)
        return btn

    def combo(self, items, width=140):
        box = QComboBox()
        box.addItems(list(items))
        box.setFixedWidth(width)
        box.setStyleSheet(_combo_style())
        return box

    def line(self, placeholder=""):
        edit = QLineEdit()
        edit.setStyleSheet(_lineedit_style())
        if placeholder:
            edit.setPlaceholderText(placeholder)
        return edit

    def area(self, height, placeholder=""):
        edit = QPlainTextEdit()
        edit.setFixedHeight(height)
        edit.setStyleSheet(_plain_style())
        if placeholder:
            edit.setPlaceholderText(placeholder)
        return edit

    def output(self):
        view = QTextEdit()
        view.setReadOnly(True)
        view.setStyleSheet(_output_style())
        return view

    def add_status(self):
        self.status_label = QLabel("")
        self.status_label.setWordWrap(True)
        self.box.addWidget(self.status_label)
        self._set_status("")

    def _set_status(self, text, ok=True):
        color = "#188038" if ok is True else ("#9AA0A6" if ok is None else "#D93025")
        self.status_label.setText(text)
        self.status_label.setStyleSheet("color: %s; font-family: 'PingFang SC'; font-size: 11px;" % color)

    def copy_text(self, text, empty="没有可复制的内容。"):
        if not text:
            self._set_status(empty, ok=False)
            return
        QApplication.clipboard().setText(text.strip())
        self._set_status("已复制到剪贴板。")


class _JwtPage(_CryptoPage):
    """JWT 只看内容不安全，所以顺手把 HS*/RS*/PS*/ES* 的签名也验了。"""

    def __init__(self):
        super().__init__()
        self.box.addWidget(self.label("Token"))
        self.token_edit = self.area(110, "粘贴 eyJ... 开头的 JWT")
        self.box.addWidget(self.token_edit)
        self.box.addWidget(self.label("密钥 / 公钥"))
        self.key_edit = self.area(64, "HS* 填共享密钥；RS*/PS*/ES* 填 PEM 公钥")
        self.box.addWidget(self.key_edit)
        row = self.row()
        row.addWidget(self.button("解析", self.do_parse, True, 72))
        row.addWidget(self.button("复制载荷", self.copy_payload))
        row.addWidget(self.button("清空", self.do_clear, width=64))
        row.addStretch()
        self.result_text = self.output()
        self.box.addWidget(self.result_text, 1)
        self.add_status()
        self._payload = ""

    def do_parse(self):
        token = self.token_edit.toPlainText().strip()
        if not token:
            self.result_text.setPlainText("")
            self._set_status("先粘贴一段 JWT。", ok=False)
            return
        try:
            header, payload, signature, signing_input = jwt_parts(token)
        except ValueError as e:
            self.result_text.setPlainText("")
            self._set_status("解析失败：%s" % e, ok=False)
            return
        self._payload = json.dumps(payload, ensure_ascii=False, indent=2)
        head_text = json.dumps(header, ensure_ascii=False, indent=2)
        blocks = ["头部", head_text, "", "载荷", self._payload]
        notes = jwt_claim_notes(payload)
        if notes:
            blocks += ["", "时间声明"] + notes
        verdict, note = jwt_verify(str(header.get("alg", "")), signing_input, signature,
                                  self.key_edit.toPlainText())
        blocks += ["", "签名 " + (b64url_encode(signature) if signature else "（无）"),
                   "验签：" + note]
        self.result_text.setPlainText("\n".join(blocks))
        self._set_status(note, ok=verdict)

    def copy_payload(self):
        self.copy_text(self._payload, "先解析一段 JWT。")

    def do_clear(self):
        self.token_edit.clear()
        self.key_edit.clear()
        self.result_text.setPlainText("")
        self._payload = ""
        self._set_status("")


class _AesPage(_CryptoPage):
    """口令派生的 AES 密文自带模式和盐，解密时不用再猜参数。"""

    def __init__(self):
        super().__init__()
        row = self.row()
        row.addWidget(QLabel("模式"))
        self.mode_combo = self.combo(AES_MODES, 140)
        row.addWidget(self.mode_combo)
        row.addWidget(QLabel("密钥"))
        self.src_combo = self.combo(AES_KEY_SOURCES, 150)
        row.addWidget(self.src_combo)
        row.addWidget(QLabel("输出"))
        self.out_combo = self.combo(("Base64", "Hex"), 90)
        row.addWidget(self.out_combo)
        row.addStretch()
        self.key_line = self.line("口令，或 16/32 字节 Hex 密钥")
        self.box.addWidget(self.key_line)
        self.box.addWidget(self.label("内容"))
        self.input_edit = self.area(90, "加密前放明文，解密时把密文整段粘进来")
        self.box.addWidget(self.input_edit)
        row = self.row()
        row.addWidget(self.button("加密", self.do_encrypt, True, 72))
        row.addWidget(self.button("解密", self.do_decrypt, True, 72))
        row.addWidget(self.button("复制结果", self.copy_result))
        row.addWidget(self.button("清空", self.do_clear, width=64))
        row.addStretch()
        self.result_text = self.output()
        self.box.addWidget(self.result_text, 1)
        self.add_status()
        self.mode_combo.currentTextChanged.connect(self._hint)
        self.src_combo.currentIndexChanged.connect(self._key_placeholder)
        self._key_placeholder()
        self._hint(self.mode_combo.currentText())

    def _key_placeholder(self):
        derived = self.src_combo.currentIndex() == 0
        self.key_line.setPlaceholderText("口令（PBKDF2-SHA256 %d 次派生，每次加密随机盐）" % AES_PBKDF2_ROUNDS
                                        if derived else "原始密钥 Hex，长度要匹配模式")

    def _hint(self, mode):
        if mode.endswith("GCM"):
            self._set_status("%s 自带完整性校验，推荐用这个；密文头已写入模式和盐，解密不用再选。" % mode)
        elif mode.endswith("CBC"):
            self._set_status("%s 没有完整性校验，只用来和别的系统互通；自己的数据选 GCM。" % mode, ok=False)
        else:
            self._set_status("%s 不校验完整性，且同一个密钥下 IV 绝不能复用。" % mode, ok=False)

    def _derive_key(self):
        text = self.key_line.text()
        if self.src_combo.currentIndex() == 0:
            if not text:
                raise ValueError("请输入口令")
            return text, None
        raw = bytes.fromhex("".join(text.split()))
        size = AES_KEY_BYTES[self.mode_combo.currentText()]
        if len(raw) != size:
            raise ValueError("这个模式需要 %d 字节（%d 个 Hex 字符）密钥，当前 %d 字节"
                            % (size, size * 2, len(raw)))
        return None, raw

    def do_encrypt(self):
        data = self.input_edit.toPlainText().encode("utf-8")
        if not data:
            self._set_status("先输入要加密的明文。", ok=False)
            return
        try:
            passphrase, raw_key = self._derive_key()
            blob = aes_encrypt(data, self.mode_combo.currentText(), passphrase, raw_key)
        except ValueError as e:
            self._set_status("加密失败：%s" % e, ok=False)
            return
        self.result_text.setPlainText(encode_blob(blob, self.out_combo.currentText()))
        self._set_status("已加密：%s，密文 %d 字节。" % (self.mode_combo.currentText(), len(blob)))

    def do_decrypt(self):
        try:
            blob = decode_blob(self.input_edit.toPlainText(), self.out_combo.currentText())
            passphrase, raw_key = self._derive_key()
            plain = aes_decrypt(blob, passphrase, raw_key)
        except InvalidTag:
            self._set_status("解密失败：口令/密钥不对，或密文被改过（GCM 校验不通过）。", ok=False)
            return
        except ValueError as e:
            self._set_status("解密失败：%s" % e, ok=False)
            return
        try:
            text = plain.decode("utf-8")
        except UnicodeDecodeError:
            text = encode_blob(plain, self.out_combo.currentText())
            self._set_status("解出来的不是 UTF-8 文本，已按原样给出字节。", ok=False)
        else:
            self._set_status("解密成功：%d 字符。" % len(text))
        self.result_text.setPlainText(text)

    def copy_result(self):
        self.copy_text(self.result_text.toPlainText(), "还没有结果。")

    def do_clear(self):
        self.key_line.clear()
        self.input_edit.clear()
        self.result_text.setPlainText("")
        self._set_status("")


class _RsaKeygenWorker(QThread):
    done = pyqtSignal(str, str, str)

    def __init__(self, bits):
        super().__init__()
        self.bits = bits

    def run(self):
        try:
            key = rsa.generate_private_key(public_exponent=65537, key_size=self.bits)
            priv = key.private_bytes(serialization.Encoding.PEM,
                                    serialization.PrivateFormat.PKCS8,
                                    serialization.NoEncryption()).decode()
            pub = key.public_key().public_bytes(
                serialization.Encoding.PEM,
                serialization.PublicFormat.SubjectPublicKeyInfo).decode()
            self.done.emit(priv, pub, "")
        except Exception as e:
            self.done.emit("", "", "生成失败：%s" % e)


class _RsaPage(_CryptoPage):
    """RSA 用来加密小东西（AES 密钥、签名）；大段内容请回到 AES 页。"""

    def __init__(self):
        super().__init__()
        row = self.row()
        row.addWidget(QLabel("位数"))
        self.bits_combo = self.combo(("2048", "3072", "4096"), 90)
        row.addWidget(self.bits_combo)
        self.gen_btn = self.button("生成密钥对", self.do_keygen, True, 100)
        row.addWidget(self.gen_btn)
        row.addWidget(self.button("清空密钥", self.clear_keys, width=88))
        row.addStretch()
        self.box.addWidget(self.label("私钥（PKCS#8 PEM）"))
        self.priv_edit = self.area(96, "-----BEGIN PRIVATE KEY-----")
        self.box.addWidget(self.priv_edit)
        self.box.addWidget(self.label("公钥（SPKI PEM）"))
        self.pub_edit = self.area(64, "-----BEGIN PUBLIC KEY-----")
        self.box.addWidget(self.pub_edit)
        row = self.row()
        row.addWidget(self.button("复制私钥", lambda: self.copy_text(self.priv_edit.toPlainText())))
        row.addWidget(self.button("复制公钥", lambda: self.copy_text(self.pub_edit.toPlainText())))
        row.addStretch()
        self.box.addWidget(self.label("内容 / 密文"))
        self.input_edit = self.area(64, "加密放明文；解密粘 base64 密文；签名/验签放原文")
        self.box.addWidget(self.input_edit)
        self.sig_line = self.line("验签时把 base64 签名粘到这里")
        self.box.addWidget(self.sig_line)
        row = self.row()
        row.addWidget(self.button("加密", self.do_encrypt, True, 72))
        row.addWidget(self.button("解密", self.do_decrypt, True, 72))
        row.addWidget(self.button("签名", self.do_sign, True, 72))
        row.addWidget(self.button("验签", self.do_verify, True, 72))
        row.addWidget(self.button("复制结果", self.copy_result))
        row.addStretch()
        self.result_text = self.output()
        self.box.addWidget(self.result_text, 1)
        self.add_status()
        self._worker = None
        self._set_status("2048 位 OAEP-SHA256 单次最多加密 %d 字节，更大的内容用 AES。" % rsa_plain_limit(2048))

    def _fail(self, text):
        self._set_status(text, ok=False)

    def do_keygen(self):
        if self._worker is not None and self._worker.isRunning():
            return
        bits = int(self.bits_combo.currentText())
        self.gen_btn.setText("生成中…")
        self.gen_btn.setEnabled(False)
        self._worker = _RsaKeygenWorker(bits)
        self._worker.done.connect(self._keygen_done)
        self._worker.start()

    def _keygen_done(self, priv, pub, error):
        self.gen_btn.setText("生成密钥对")
        self.gen_btn.setEnabled(True)
        if error or not priv:
            self._fail(error or "生成失败：没有取到私钥")
            return
        self.priv_edit.setPlainText(priv)
        self.pub_edit.setPlainText(pub)
        self._set_status("已生成 %d 位密钥对，OAEP-SHA256 单次最多加密 %d 字节。"
                         % (self._worker.bits, rsa_plain_limit(self._worker.bits)))

    def clear_keys(self):
        self.priv_edit.clear()
        self.pub_edit.clear()
        self.result_text.setPlainText("")
        self._set_status("")

    def _key(self, which):
        text = (self.priv_edit if which == "priv" else self.pub_edit).toPlainText()
        if not text.strip():
            raise ValueError("先生成或粘贴%s" % ("私钥" if which == "priv" else "公钥"))
        key = load_pem_key(text)
        return key if which == "priv" else as_public(key)

    def do_encrypt(self):
        try:
            key = self._key("pub")
            data = self.input_edit.toPlainText().encode("utf-8")
            if not data:
                raise ValueError("先输入要加密的明文")
            limit = rsa_plain_limit(key.key_size)
            if len(data) > limit:
                raise ValueError("明文 %d 字节，超过这个密钥的上限 %d 字节；大段数据请用 AES"
                                % (len(data), limit))
            blob = key.encrypt(data, rsa_oaep())
        except (ValueError, TypeError) as e:
            self._fail("加密失败：%s" % e)
            return
        except Exception as e:
            self._fail("加密失败：公钥读不出来（%s）" % e)
            return
        self.result_text.setPlainText(base64.b64encode(blob).decode())
        self._set_status("已加密：%d 字节明文 → %d 字节密文（base64）。" % (len(data), len(blob)))

    def do_decrypt(self):
        try:
            key = self._key("priv")
            blob = base64.b64decode(self.input_edit.toPlainText().strip(), validate=True)
            plain = key.decrypt(blob, rsa_oaep())
        except ValueError as e:
            self._fail("解密失败：密文不是合法 base64 或密钥不对（%s）" % e)
            return
        except Exception as e:
            self._fail("解密失败：%s" % e)
            return
        self.result_text.setPlainText(decode_maybe_text(plain))
        self._set_status("解密完成。")

    def do_sign(self):
        try:
            key = self._key("priv")
            data = self.input_edit.toPlainText().encode("utf-8")
            if not data:
                raise ValueError("先输入要签名的内容")
            sig = key.sign(data, asym_padding.PKCS1v15(), hashes.SHA256())
        except (ValueError, TypeError) as e:
            self._fail("签名失败：%s" % e)
            return
        except Exception as e:
            self._fail("签名失败：私钥读不出来（%s）" % e)
            return
        text = base64.b64encode(sig).decode()
        self.result_text.setPlainText(text)
        self.sig_line.setText(text)
        self._set_status("已用 PKCS1v15 + SHA-256 签名，签名值同时填到了验签框。")

    def do_verify(self):
        try:
            key = self._key("pub")
            data = self.input_edit.toPlainText().encode("utf-8")
            sig = base64.b64decode(self.sig_line.text().strip(), validate=True)
            key.verify(sig, data, asym_padding.PKCS1v15(), hashes.SHA256())
        except InvalidSignature:
            self._fail("验签失败：签名与内容/公钥不匹配")
            return
        except ValueError as e:
            self._fail("验签失败：签名不是合法 base64（%s）" % e)
            return
        except Exception as e:
            self._fail("验签失败：%s" % e)
            return
        self._set_status("验签通过：内容确实由配对的私钥签名。")

    def copy_result(self):
        self.copy_text(self.result_text.toPlainText(), "还没有结果。")


class _HmacPage(_CryptoPage):
    """给一段内容 + 密钥算消息认证码，结果随输入实时刷新。"""

    def __init__(self):
        super().__init__()
        self.box.addWidget(self.label("内容"))
        self.msg_edit = self.area(100, "要签名的消息")
        self.box.addWidget(self.msg_edit)
        row = self.row()
        row.addWidget(QLabel("密钥"))
        self.key_line = self.line("共享密钥")
        row.addWidget(self.key_line, 1)
        row.addWidget(QLabel("算法"))
        self.alg_combo = self.combo(HMAC_ALGS, 120)
        row.addWidget(self.alg_combo)
        row.addWidget(QLabel("输出"))
        self.out_combo = self.combo(("Hex", "Base64"), 90)
        row.addWidget(self.out_combo)
        row2 = self.row()
        row2.addWidget(self.button("复制结果", self.copy_result))
        row2.addWidget(self.button("清空", self.do_clear, width=64))
        row2.addStretch()
        self.result_text = self.output()
        self.box.addWidget(self.result_text, 1)
        self.add_status()
        for widget in (self.msg_edit, self.key_line):
            widget.textChanged.connect(self.do_compute)
        self.alg_combo.currentIndexChanged.connect(self.do_compute)
        self.out_combo.currentIndexChanged.connect(self.do_compute)

    def do_compute(self):
        key = self.key_line.text().encode("utf-8")
        if not self.msg_edit.toPlainText():
            self.result_text.setPlainText("")
            self._set_status("输入内容后自动计算。")
            return
        name = self.alg_combo.currentText()
        digest = hmac.new(key, self.msg_edit.toPlainText().encode("utf-8"),
                          HMAC_ALGS[name]).digest()
        text = encode_blob(digest, self.out_combo.currentText())
        self.result_text.setPlainText(text)
        self._set_status("%s · %d 字节认证码。" % (name, len(digest)))

    def copy_result(self):
        self.copy_text(self.result_text.toPlainText(), "还没有结果。")

    def do_clear(self):
        self.msg_edit.clear()
        self.key_line.clear()
        self.result_text.setPlainText("")
        self._set_status("")


class _PassHashPage(_CryptoPage):
    """存口令用：加盐的 PBKDF2/scrypt，外加一把校验。"""

    def __init__(self):
        super().__init__()
        row = self.row()
        row.addWidget(QLabel("口令"))
        self.pass_line = self.line("要哈希的口令")
        row.addWidget(self.pass_line, 1)
        row.addWidget(QLabel("算法"))
        self.alg_combo = self.combo(PASS_ALGS, 150)
        row.addWidget(self.alg_combo)
        row = self.row()
        row.addWidget(self.button("生成哈希", self.do_hash, True, 92))
        row.addWidget(self.button("复制哈希", self.copy_result))
        row.addWidget(self.button("清空", self.do_clear, width=64))
        row.addStretch()
        self.result_text = self.output()
        self.result_text.setFixedHeight(72)
        self.box.addWidget(self.result_text)
        self.box.addWidget(self.label("校验已有哈希"))
        self.stored_edit = self.area(56, "$pbkdf2-sha256$210000$...$... 或 $scrypt$...")
        self.box.addWidget(self.stored_edit)
        row = self.row()
        row.addWidget(self.button("校验", self.do_verify, True, 72))
        row.addWidget(self.button("取上方结果", self.use_result, width=110))
        row.addStretch()
        self.add_status()
        self._set_status("PBKDF2 用 SHA-256 %d 次；scrypt 用 N=%d, r=%d, p=%d。"
                        % (PASS_ROUNDS, PASS_SCRYPT_N, PASS_SCRYPT_R, PASS_SCRYPT_P))

    def do_hash(self):
        try:
            stored = passhash_make(self.alg_combo.currentText(), self.pass_line.text())
        except ValueError as e:
            self._set_status("生成失败：%s" % e, ok=False)
            return
        self.result_text.setPlainText(stored)
        self._set_status("已生成（salt 随机，每次结果都不同是正常的）。")

    def use_result(self):
        text = self.result_text.toPlainText().strip()
        if not text:
            self._set_status("先生成一个哈希。", ok=False)
            return
        self.stored_edit.setPlainText(text)
        self._set_status("已填入待校验框。")

    def do_verify(self):
        stored = self.stored_edit.toPlainText().strip()
        if not stored:
            self._set_status("先粘贴待校验的哈希。", ok=False)
            return
        try:
            ok = passhash_verify(stored, self.pass_line.text())
        except (ValueError, TypeError) as e:
            self._set_status("校验失败：%s" % e, ok=False)
            return
        self._set_status("口令匹配。" if ok else "口令不匹配。", ok=ok)

    def copy_result(self):
        self.copy_text(self.result_text.toPlainText(), "还没有结果。")

    def do_clear(self):
        self.pass_line.clear()
        self.stored_edit.clear()
        self.result_text.setPlainText("")
        self._set_status("")


class _SecretPage(_CryptoPage):
    """用 secrets 取系统熵，生成密钥、令牌和口令。"""

    TYPES = ("Hex", "Base64", "URL 令牌", "可读密码")
    CONFUSING = "0O1lI|"

    def __init__(self):
        super().__init__()
        row = self.row()
        row.addWidget(QLabel("类型"))
        self.type_combo = self.combo(self.TYPES, 120)
        row.addWidget(self.type_combo)
        row.addWidget(QLabel("长度"))
        self.size_spin = QSpinBox()
        self.size_spin.setRange(8, 256)
        self.size_spin.setValue(32)
        self.size_spin.setStyleSheet(_combo_style())
        row.addWidget(self.size_spin)
        row.addWidget(QLabel("条数"))
        self.count_spin = QSpinBox()
        self.count_spin.setRange(1, 50)
        self.count_spin.setValue(5)
        self.count_spin.setStyleSheet(_combo_style())
        row.addWidget(self.count_spin)
        row.addStretch()
        self.avoid_check = QCheckBox("排除易混字符 0 O 1 l I |")
        self.avoid_check.setStyleSheet("QCheckBox { font-family: 'PingFang SC'; font-size: 12px; }")
        self.avoid_check.setChecked(True)
        self.box.addWidget(self.avoid_check)
        row = self.row()
        row.addWidget(self.button("生成", self.do_generate, True, 72))
        row.addWidget(self.button("复制全部", self.copy_all))
        row.addWidget(self.button("清空", self.do_clear, width=64))
        row.addStretch()
        self.result_text = self.output()
        self.box.addWidget(self.result_text, 1)
        self.add_status()
        self.type_combo.currentIndexChanged.connect(self._hint)
        self._hint()

    def _hint(self):
        password = self.type_combo.currentText() == "可读密码"
        self.size_spin.setSuffix(" 字符" if password else " 字节")
        self._set_status("「可读密码」保证大小写、数字和符号都有；其他类型按字节取随机。"
                        if password else "Hex/Base64/URL 令牌都是系统随机字节，可直接当密钥用。")

    def _one(self):
        kind = self.type_combo.currentText()
        size = self.size_spin.value()
        if kind == "Hex":
            return os.urandom(size).hex()
        if kind == "Base64":
            return base64.b64encode(os.urandom(size)).decode().rstrip("=")
        if kind == "URL 令牌":
            return b64url_encode(os.urandom(size))
        alphabet = "".join(c for c in (string.ascii_letters + string.digits + "!@#$%^&*-_=+")
                          if not (self.avoid_check.isChecked() and c in self.CONFUSING))
        while True:
            text = "".join(secrets.choice(alphabet) for _ in range(size))
            if (any(c.islower() for c in text) and any(c.isupper() for c in text)
                    and any(c.isdigit() for c in text)
                    and any(c in "!@#$%^&*-_=+" for c in text)):
                return text

    def do_generate(self):
        if self.type_combo.currentText() == "可读密码" and self.size_spin.value() < 10:
            self._set_status("可读密码至少要 10 个字符才凑得齐四类字符。", ok=False)
            return
        lines = [self._one() for _ in range(self.count_spin.value())]
        self.result_text.setPlainText("\n".join(lines))
        self._set_status("已生成 %d 条 %s。" % (len(lines), self.type_combo.currentText()))

    def copy_all(self):
        self.copy_text(self.result_text.toPlainText(), "先点生成。")

    def do_clear(self):
        self.result_text.setPlainText("")
        self._set_status("")


class CryptoWindow(QMainWindow):
    """加解密工具箱。页面本身是 widget，所以不走 TabbedToolWindow 的窗口转换。"""

    PAGES = ((_JwtPage, "JWT"), (_AesPage, "AES"), (_RsaPage, "RSA"),
             (_HmacPage, "HMAC"), (_PassHashPage, "口令哈希"), (_SecretPage, "随机密钥"))

    def __init__(self):
        super().__init__()
        self.setWindowTitle("加解密")
        self.setGeometry(*tool_win_geometry())
        self.setStyleSheet("QMainWindow { background: #FFFFFF; }")
        tabs = QTabWidget()
        tabs.setStyleSheet(_tab_style())
        for cls, name in self.PAGES:
            # 每个页签套一层滚动区：RSA / AES 这类字段多的页面自己需要 690 多像素高，
            # 不套滚动区 Qt 会把窗口顶高到 720×692，比其他工具窗口大出一截。
            scroll = QScrollArea()
            scroll.setWidgetResizable(True)
            scroll.setFrameShape(QFrame.NoFrame)
            scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
            scroll.setStyleSheet("QScrollArea { background: #FFFFFF; border: none; }"
                                 "QScrollArea > QWidget > QWidget { background: #FFFFFF; }"
                                 "QScrollBar:vertical { width: 7px; background: transparent; margin: 2px; }"
                                 "QScrollBar::handle:vertical { background: #CAD4E2; border-radius: 3px; min-height: 24px; }"
                                 "QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }")
            scroll.setWidget(cls())
            tabs.addTab(scroll, name)
        self.setCentralWidget(tabs)

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Escape:
            self.close()


class UuidWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("UUID 生成")
        self.setGeometry(*tool_win_geometry())
        self.setStyleSheet("QMainWindow { background: #FFFFFF; }")
        self.init_ui()

    def init_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)
        layout.setContentsMargins(15, 15, 15, 10)
        layout.setSpacing(10)

        opt_layout = QHBoxLayout()
        opt_layout.addWidget(QLabel("版本:"))
        self.version_combo = QComboBox()
        self.version_combo.addItems(["v4 (随机)", "v1 (时间)"])
        self.version_combo.setFixedWidth(120)
        self.version_combo.setStyleSheet(_combo_style())
        opt_layout.addWidget(self.version_combo)

        opt_layout.addWidget(QLabel("数量:"))
        self.count_input = QLineEdit("5")
        self.count_input.setFixedWidth(60)
        self.count_input.setStyleSheet("""
            QLineEdit { border: 1px solid #D0D0D0; border-radius: 4px; padding: 4px 8px; font-size: 12px; }
            QLineEdit:focus { border-color: #1A73E8; }
        """)
        self.count_input.returnPressed.connect(self.do_generate)
        opt_layout.addWidget(self.count_input)

        gen_btn = QPushButton("生成")
        gen_btn.setFixedSize(60, 28)
        gen_btn.setCursor(QCursor(Qt.PointingHandCursor))
        gen_btn.setStyleSheet("""
            QPushButton { color: #FFFFFF; background: #1A73E8; border: none; border-radius: 4px; font-size: 12px; }
            QPushButton:hover { background: #1557B0; }
        """)
        gen_btn.clicked.connect(self.do_generate)
        opt_layout.addWidget(gen_btn)

        copy_btn = QPushButton("复制全部")
        copy_btn.setFixedSize(80, 28)
        copy_btn.setCursor(QCursor(Qt.PointingHandCursor))
        copy_btn.setStyleSheet("""
            QPushButton { color: #1A73E8; background: #FFFFFF; border: 1px solid #1A73E8; border-radius: 4px; font-size: 12px; }
            QPushButton:hover { background: #F0F6FF; }
        """)
        copy_btn.clicked.connect(self.copy_all)
        opt_layout.addWidget(copy_btn)
        opt_layout.addStretch()
        layout.addLayout(opt_layout)

        self.result_text = QTextEdit()
        self.result_text.setReadOnly(True)
        self.result_text.setStyleSheet("""
            QTextEdit { border: 1px solid #D0D0D0; border-radius: 4px; padding: 8px;
                font-family: "PingFang SC", "Microsoft YaHei", sans-serif; font-size: 13px; background: #FAFAFA; }
        """)
        layout.addWidget(self.result_text)

        self.do_generate()

    def do_generate(self):
        try:
            count = int(self.count_input.text().strip())
            count = max(1, min(count, 1000))
        except ValueError:
            count = 5
            self.count_input.setText("5")
        use_v1 = self.version_combo.currentIndex() == 1
        lines = []
        for _ in range(count):
            u = uuid.uuid1() if use_v1 else uuid.uuid4()
            lines.append(str(u))
        self.result_text.setPlainText('\n'.join(lines))

    def copy_all(self):
        text = self.result_text.toPlainText()
        if text:
            QApplication.clipboard().setText(text)
            self.result_text.setToolTip("已复制")

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Escape:
            self.close()


class QrCodeWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("二维码生成")
        self.setGeometry(*tool_win_geometry())
        self.setStyleSheet("QMainWindow { background: #FFFFFF; }")
        self.init_ui()

    def init_ui(self):
        central = QWidget()
        self.setCentralWidget(scroll_host(central))
        layout = QVBoxLayout(central)
        layout.setContentsMargins(15, 15, 15, 10)
        layout.setSpacing(10)

        input_label = QLabel("内容")
        input_label.setFont(QFont("PingFang SC", 12, QFont.Bold))
        input_label.setStyleSheet("color: #333333;")
        layout.addWidget(input_label)

        self.text_input = QPlainTextEdit()
        self.text_input.setFixedHeight(90)
        self.text_input.setPlaceholderText("输入文字或链接，点击“生成”输出二维码")
        self.text_input.setStyleSheet("""
            QPlainTextEdit { border: 1px solid #D0D0D0; border-radius: 4px; padding: 8px;
                font-family: "PingFang SC", "Microsoft YaHei", sans-serif; font-size: 13px; }
        """)
        layout.addWidget(self.text_input)

        btn_layout = QHBoxLayout()
        gen_btn = QPushButton("生成")
        gen_btn.setFixedSize(90, 30)
        gen_btn.setCursor(QCursor(Qt.PointingHandCursor))
        gen_btn.setStyleSheet("""
            QPushButton { color: #FFFFFF; background: #1A73E8; border: none; border-radius: 4px; font-size: 12px; }
            QPushButton:hover { background: #1557B0; }
        """)
        gen_btn.clicked.connect(self.do_generate)
        btn_layout.addWidget(gen_btn)

        paste_btn = QPushButton("粘贴")
        paste_btn.setFixedSize(90, 30)
        paste_btn.setCursor(QCursor(Qt.PointingHandCursor))
        paste_btn.setStyleSheet("""
            QPushButton { color: #333333; background: #F0F0F0; border: 1px solid #D0D0D0; border-radius: 4px; font-size: 12px; }
            QPushButton:hover { background: #E4E4E4; }
        """)
        paste_btn.clicked.connect(self.do_paste)
        btn_layout.addWidget(paste_btn)

        save_btn = QPushButton("保存图片")
        save_btn.setFixedSize(90, 30)
        save_btn.setCursor(QCursor(Qt.PointingHandCursor))
        save_btn.setStyleSheet("""
            QPushButton { color: #1A73E8; background: #FFFFFF; border: 1px solid #1A73E8; border-radius: 4px; font-size: 12px; }
            QPushButton:hover { background: #F0F6FF; }
        """)
        save_btn.clicked.connect(self.save_image)
        btn_layout.addWidget(save_btn)
        btn_layout.addStretch()
        layout.addLayout(btn_layout)

        self.qr_label = QLabel()
        self.qr_label.setAlignment(Qt.AlignCenter)
        self.qr_label.setMinimumHeight(300)
        self.qr_label.setStyleSheet("color: #999999; font-size: 13px;")
        self.qr_label.setText("请输入内容")
        layout.addWidget(self.qr_label, 1)

        self._current_img = None

    def do_paste(self):
        text = QApplication.clipboard().text().strip()
        if text:
            self.text_input.setPlainText(text)
        self.text_input.setFocus()

    def do_generate(self):
        text = self.text_input.toPlainText().strip()
        if not text:
            self.qr_label.setText("请输入内容")
            self._current_img = None
            return
        try:
            qr = qrcode.QRCode(box_size=8, border=2)
            qr.add_data(text)
            qr.make(fit=True)
            img = qr.make_image(fill_color="black", back_color="white")
            buf = io.BytesIO()
            img.save(buf, format="PNG")
            pixmap = QPixmap()
            pixmap.loadFromData(buf.getvalue())
            scaled = pixmap.scaled(self.qr_label.width() or 320, 320,
                                   Qt.KeepAspectRatio, Qt.SmoothTransformation)
            self.qr_label.setPixmap(scaled)
            self._current_img = img
        except Exception as e:
            self.qr_label.setText(f"生成失败: {e}")

    def save_image(self):
        if self._current_img is None:
            QMessageBox.warning(self, "提示", "请先生成二维码", QMessageBox.Ok)
            return
        from PyQt5.QtWidgets import QFileDialog
        path, _ = QFileDialog.getSaveFileName(self, "保存二维码", "qrcode.png", "PNG 图片 (*.png)")
        if path:
            try:
                self._current_img.save(path)
                QMessageBox.information(self, "提示", "已保存", QMessageBox.Ok)
            except Exception as e:
                QMessageBox.warning(self, "错误", f"保存失败: {e}", QMessageBox.Ok)

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Escape:
            self.close()


class BarcodeWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("条形码生成")
        self.setGeometry(*tool_win_geometry())
        self.setStyleSheet("QMainWindow { background: #FFFFFF; }")
        self.init_ui()

    def init_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)
        layout.setContentsMargins(15, 15, 15, 10)
        layout.setSpacing(10)

        input_label = QLabel("内容")
        input_label.setFont(QFont("PingFang SC", 12, QFont.Bold))
        input_label.setStyleSheet("color: #333333;")
        layout.addWidget(input_label)

        self.text_input = QPlainTextEdit()
        self.text_input.setFixedHeight(90)
        self.text_input.setPlaceholderText("输入文字/链接（Code 128，可打印 ASCII）")
        self.text_input.setStyleSheet("""
            QPlainTextEdit { border: 1px solid #D0D0D0; border-radius: 4px; padding: 8px;
                font-family: "PingFang SC", "Microsoft YaHei", sans-serif; font-size: 13px; }
        """)
        layout.addWidget(self.text_input)

        btn_layout = QHBoxLayout()
        gen_btn = QPushButton("生成")
        gen_btn.setFixedSize(90, 30)
        gen_btn.setCursor(QCursor(Qt.PointingHandCursor))
        gen_btn.setStyleSheet("""
            QPushButton { color: #FFFFFF; background: #1A73E8; border: none; border-radius: 4px; font-size: 12px; }
            QPushButton:hover { background: #1557B0; }
        """)
        gen_btn.clicked.connect(self.do_generate)
        btn_layout.addWidget(gen_btn)

        paste_btn = QPushButton("粘贴")
        paste_btn.setFixedSize(90, 30)
        paste_btn.setCursor(QCursor(Qt.PointingHandCursor))
        paste_btn.setStyleSheet("""
            QPushButton { color: #333333; background: #F0F0F0; border: 1px solid #D0D0D0; border-radius: 4px; font-size: 12px; }
            QPushButton:hover { background: #E4E4E4; }
        """)
        paste_btn.clicked.connect(self.do_paste)
        btn_layout.addWidget(paste_btn)

        save_btn = QPushButton("保存图片")
        save_btn.setFixedSize(90, 30)
        save_btn.setCursor(QCursor(Qt.PointingHandCursor))
        save_btn.setStyleSheet("""
            QPushButton { color: #1A73E8; background: #FFFFFF; border: 1px solid #1A73E8; border-radius: 4px; font-size: 12px; }
            QPushButton:hover { background: #F0F6FF; }
        """)
        save_btn.clicked.connect(self.save_image)
        btn_layout.addWidget(save_btn)
        btn_layout.addStretch()
        layout.addLayout(btn_layout)

        self.bar_label = QLabel()
        self.bar_label.setAlignment(Qt.AlignCenter)
        self.bar_label.setMinimumHeight(240)
        self.bar_label.setStyleSheet("color: #999999; font-size: 13px;")
        self.bar_label.setText("请输入内容")
        layout.addWidget(self.bar_label, 1)

        self._current_pix = None

    def do_paste(self):
        text = QApplication.clipboard().text().strip()
        if text:
            self.text_input.setPlainText(text)
        self.text_input.setFocus()

    def do_generate(self):
        text = self.text_input.toPlainText().strip()
        if not text:
            self.bar_label.setText("请输入内容")
            self._current_pix = None
            return
        try:
            pix = render_code128(text)
        except ValueError as e:
            self.bar_label.setText(str(e))
            self._current_pix = None
            return
        self._current_pix = pix
        avail_w = self.bar_label.width() or 600
        avail_h = self.bar_label.height() or 240
        scaled = pix.scaled(max(1, avail_w - 8), max(1, avail_h - 8),
                           Qt.KeepAspectRatio, Qt.FastTransformation)
        self.bar_label.setPixmap(scaled)

    def save_image(self):
        if self._current_pix is None:
            QMessageBox.warning(self, "提示", "请先生成条形码", QMessageBox.Ok)
            return
        from PyQt5.QtWidgets import QFileDialog
        path, _ = QFileDialog.getSaveFileName(self, "保存条形码", "barcode.png", "PNG 图片 (*.png)")
        if path:
            try:
                self._current_pix.save(path, "PNG")
                QMessageBox.information(self, "提示", "已保存", QMessageBox.Ok)
            except Exception as e:
                QMessageBox.warning(self, "错误", f"保存失败: {e}", QMessageBox.Ok)

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Escape:
            self.close()


class RegexWindow(QMainWindow):
    COMMON_PATTERNS = [
        ("常用正则...", ""),
        ("手机号", r"1[3-9]\d{9}"),
        ("邮箱", r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}"),
        ("IP 地址", r"(\d{1,3}\.){3}\d{1,3}"),
        ("URL", r"https?://[\w\-\.]+(:\d+)?(/[^\s]*)?"),
        ("身份证号", r"\d{17}[\dXx]|\d{15}"),
        ("中文字符", r"[\u4e00-\u9fa5]+"),
        ("日期", r"\d{4}[-/]\d{1,2}[-/]\d{1,2}"),
        ("邮政编码", r"[1-9]\d{5}"),
        ("金额", r"\d+\.\d{2}"),
        ("纯数字", r"\d+"),
        ("字母", r"[a-zA-Z]+"),
        ("空白行", r"\n\s*\n"),
        ("HTML 标签", r"<[^>]+>"),
        ("Markdown 链接", r"\[([^\]]+)\]\(([^)]+)\)"),
    ]

    def __init__(self):
        super().__init__()
        self.setWindowTitle("正则测试")
        self.setGeometry(*tool_win_geometry())
        self.setStyleSheet("QMainWindow { background: #FFFFFF; }")
        self.init_ui()

    def init_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)
        layout.setContentsMargins(15, 15, 15, 10)
        layout.setSpacing(10)

        preset_layout = QHBoxLayout()
        preset_layout.addWidget(QLabel("常用:"))
        self.preset_combo = QComboBox()
        for label, pattern in self.COMMON_PATTERNS:
            self.preset_combo.addItem(label)
        self.preset_combo.setFixedWidth(160)
        self.preset_combo.setStyleSheet(_combo_style())
        self.preset_combo.currentIndexChanged.connect(self.on_preset_selected)
        preset_layout.addWidget(self.preset_combo)
        preset_layout.addStretch()
        layout.addLayout(preset_layout)

        regex_layout = QHBoxLayout()
        regex_layout.addWidget(QLabel("正则:"))
        self.regex_input = QLineEdit()
        self.regex_input.setPlaceholderText("如: \\d+")
        self.regex_input.setStyleSheet("""
            QLineEdit { border: 1px solid #D0D0D0; border-radius: 4px; padding: 4px 8px; font-size: 12px; }
            QLineEdit:focus { border-color: #1A73E8; }
        """)
        self.regex_input.returnPressed.connect(self.do_test)
        regex_layout.addWidget(self.regex_input)

        self.test_btn = QPushButton("测试")
        self.test_btn.setFixedSize(60, 28)
        self.test_btn.setCursor(QCursor(Qt.PointingHandCursor))
        self.test_btn.setStyleSheet("""
            QPushButton { color: #FFFFFF; background: #1A73E8; border: none; border-radius: 4px; font-size: 12px; }
            QPushButton:hover { background: #1557B0; }
            QPushButton:disabled { background: #CCCCCC; }
        """)
        self.test_btn.clicked.connect(self.do_test)
        regex_layout.addWidget(self.test_btn)
        layout.addLayout(regex_layout)

        text_label = QLabel("测试文本")
        text_label.setFont(QFont("PingFang SC", 12, QFont.Bold))
        text_label.setStyleSheet("color: #333333;")
        layout.addWidget(text_label)

        self.text_input = QPlainTextEdit()
        self.text_input.setStyleSheet("""
            QPlainTextEdit { border: 1px solid #D0D0D0; border-radius: 4px; padding: 8px;
                font-family: "PingFang SC", "Microsoft YaHei", sans-serif; font-size: 13px; }
        """)
        layout.addWidget(self.text_input)

        result_label = QLabel("匹配结果")
        result_label.setFont(QFont("PingFang SC", 12, QFont.Bold))
        result_label.setStyleSheet("color: #333333;")
        layout.addWidget(result_label)

        self.result_text = QTextEdit()
        self.result_text.setReadOnly(True)
        self.result_text.setStyleSheet("""
            QTextEdit { border: 1px solid #D0D0D0; border-radius: 4px; padding: 8px;
                font-family: "PingFang SC", "Microsoft YaHei", sans-serif; font-size: 13px; background: #FAFAFA; }
        """)
        layout.addWidget(self.result_text)

    def on_preset_selected(self, index):
        if index > 0:
            _, pattern = self.COMMON_PATTERNS[index]
            self.regex_input.setText(pattern)
            self.do_test()

    def do_test(self):
        pattern = self.regex_input.text().strip()
        text = self.text_input.toPlainText()
        if not pattern or not text:
            self.result_text.setPlainText("")
            return
        try:
            matches = re.findall(pattern, text)
            if matches:
                self.result_text.setPlainText(f"找到 {len(matches)} 个匹配:\n" + '\n'.join(str(m) for m in matches))
            else:
                self.result_text.setPlainText("未找到匹配")
        except re.error as e:
            self.result_text.setPlainText(f"正则错误:\n{e}")

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Escape:
            self.close()


class PingWorker(QThread):
    result_ready = pyqtSignal(str)

    def __init__(self, target):
        super().__init__()
        self.target = target

    def run(self):
        system = platform.system()
        try:
            if system == "Windows":
                output = subprocess.check_output(["ping", "-n", "4", self.target], text=True, encoding="gbk", errors="ignore")
            else:
                output = subprocess.check_output(["ping", "-c", "4", self.target], text=True, errors="ignore")
            self.result_ready.emit(output)
        except subprocess.CalledProcessError as e:
            self.result_ready.emit(f"Ping 失败:\n{e.output}")
        except Exception as e:
            self.result_ready.emit(f"错误:\n{e}")


class PingWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.worker = None
        self.setWindowTitle("Ping 测试")
        self.setGeometry(*tool_win_geometry())
        self.setStyleSheet("QMainWindow { background: #FFFFFF; }")
        self.init_ui()

    def init_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)
        layout.setContentsMargins(15, 15, 15, 10)
        layout.setSpacing(10)

        input_layout = QHBoxLayout()
        input_layout.addWidget(QLabel("目标:"))
        self.target_input = QLineEdit()
        self.target_input.setPlaceholderText("如: baidu.com 或 192.168.1.1")
        self.target_input.setStyleSheet("""
            QLineEdit { border: 1px solid #D0D0D0; border-radius: 4px; padding: 4px 8px; font-size: 12px; }
            QLineEdit:focus { border-color: #1A73E8; }
        """)
        self.target_input.returnPressed.connect(self.do_ping)
        input_layout.addWidget(self.target_input)

        self.ping_btn = QPushButton("Ping")
        self.ping_btn.setFixedSize(60, 28)
        self.ping_btn.setCursor(QCursor(Qt.PointingHandCursor))
        self.ping_btn.setStyleSheet("""
            QPushButton { color: #FFFFFF; background: #1A73E8; border: none; border-radius: 4px; font-size: 12px; }
            QPushButton:hover { background: #1557B0; }
            QPushButton:disabled { background: #CCCCCC; }
        """)
        self.ping_btn.clicked.connect(self.do_ping)
        input_layout.addWidget(self.ping_btn)
        layout.addLayout(input_layout)

        self.result_text = QTextEdit()
        self.result_text.setReadOnly(True)
        self.result_text.setStyleSheet("""
            QTextEdit { border: 1px solid #D0D0D0; border-radius: 4px; padding: 8px;
                font-family: "PingFang SC", "Microsoft YaHei", sans-serif; font-size: 13px; background: #FAFAFA; }
        """)
        layout.addWidget(self.result_text)

    def do_ping(self):
        if not self.ping_btn.isEnabled():
            return
        target = self.target_input.text().strip()
        if not target:
            QMessageBox.warning(self, "提示", "请输入目标地址", QMessageBox.Ok)
            return
        self.result_text.setPlainText("正在 Ping...")
        self.ping_btn.setEnabled(False)
        self.worker = PingWorker(target)
        self.worker.result_ready.connect(self.on_ping_done)
        self.worker.start()

    def on_ping_done(self, output):
        self.result_text.setPlainText(output)
        self.ping_btn.setEnabled(True)

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Escape:
            self.close()


class _DnsApplyWorker(QThread):
    """改 DNS 要提权、可能会卡在 UAC 上，扔到后台线程里做。"""

    done = pyqtSignal(bool, str)

    def __init__(self, target, servers=None):
        super().__init__()
        self.target = target
        self.servers = servers          # None 表示恢复自动获取

    def run(self):
        try:
            if self.servers is None:
                dns_reset(self.target)
                message = "已恢复为自动获取（DHCP 下发）"
            else:
                dns_apply(self.target, self.servers)
                message = "已设置 DNS: " + "、".join(self.servers)
            if dns_flush_cache():
                message += "，DNS 缓存已刷新"
            else:
                message += "（缓存刷新失败，可能要多等几秒才生效）"
            self.done.emit(True, message)
        except PermissionError as e:
            self.done.emit(False, str(e))
        except Exception as e:
            self.done.emit(False, str(e) or "设置失败")


class DNSWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("DNS 查询")
        self.setGeometry(*tool_win_geometry())
        self.setStyleSheet("QMainWindow { background: #FFFFFF; }")
        self._interfaces = []
        self._worker = None
        self.init_ui()
        self.reload_interfaces()

    # ---------- 界面 ----------
    def init_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)
        layout.setContentsMargins(15, 15, 15, 10)
        layout.setSpacing(8)

        input_layout = QHBoxLayout()
        input_layout.addWidget(QLabel("域名:"))
        self.domain_input = QLineEdit()
        self.domain_input.setPlaceholderText("如: baidu.com")
        self.domain_input.setStyleSheet("""
            QLineEdit { border: 1px solid #D0D0D0; border-radius: 4px; padding: 4px 8px; font-size: 12px; }
            QLineEdit:focus { border-color: #1A73E8; }
        """)
        self.domain_input.returnPressed.connect(self.do_query)
        input_layout.addWidget(self.domain_input)

        self.query_btn = QPushButton("查询")
        self.query_btn.setFixedSize(60, 28)
        self.query_btn.setCursor(QCursor(Qt.PointingHandCursor))
        self.query_btn.setStyleSheet("""
            QPushButton { color: #FFFFFF; background: #1A73E8; border: none; border-radius: 4px; font-size: 12px; }
            QPushButton:hover { background: #1557B0; }
            QPushButton:disabled { background: #CCCCCC; }
        """)
        self.query_btn.clicked.connect(self.do_query)
        input_layout.addWidget(self.query_btn)
        layout.addLayout(input_layout)

        section = QLabel("本机 DNS")
        section.setStyleSheet("color: #5F6368; font-size: 12px; font-weight: 600; margin-top: 4px;")
        layout.addWidget(section)

        iface_row = QHBoxLayout()
        iface_row.addWidget(QLabel("网卡:"))
        self.iface_combo = QComboBox()
        self.iface_combo.setMinimumHeight(26)
        self.iface_combo.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.iface_combo.setMinimumContentsLength(14)
        self.iface_combo.currentIndexChanged.connect(self._show_current_dns)
        iface_row.addWidget(self.iface_combo, 1)
        self.refresh_btn = QPushButton("刷新")
        self.refresh_btn.setFixedSize(56, 26)
        self.refresh_btn.setCursor(QCursor(Qt.PointingHandCursor))
        self.refresh_btn.setStyleSheet(_secondary_btn())
        self.refresh_btn.clicked.connect(self.reload_interfaces)
        iface_row.addWidget(self.refresh_btn)
        layout.addLayout(iface_row)

        self.current_label = QLabel("正在读取…")
        self.current_label.setWordWrap(True)
        self.current_label.setStyleSheet("color: #1A73E8; font-size: 12px;")
        layout.addWidget(self.current_label)

        preset_row = QHBoxLayout()
        preset_row.addWidget(QLabel("常用:"))
        self.preset_combo = QComboBox()
        self.preset_combo.setMinimumHeight(26)
        for name, _servers in DNS_PRESETS:
            self.preset_combo.addItem(name)
        self.preset_combo.currentIndexChanged.connect(self._on_preset_changed)
        preset_row.addWidget(self.preset_combo, 1)
        layout.addLayout(preset_row)

        addr_row = QHBoxLayout()
        addr_row.addWidget(QLabel("主:"))
        self.primary_edit = QLineEdit()
        self.primary_edit.setPlaceholderText("如 223.5.5.5")
        self.primary_edit.setStyleSheet("""
            QLineEdit { border: 1px solid #D0D0D0; border-radius: 4px; padding: 4px 8px; font-size: 12px; }
            QLineEdit:focus { border-color: #1A73E8; }
            QLineEdit:disabled { background: #F5F5F5; color: #9AA0A6; }
        """)
        addr_row.addWidget(self.primary_edit, 1)
        addr_row.addWidget(QLabel("备:"))
        self.secondary_edit = QLineEdit()
        self.secondary_edit.setPlaceholderText("可留空")
        self.secondary_edit.setStyleSheet(self.primary_edit.styleSheet())
        addr_row.addWidget(self.secondary_edit, 1)
        layout.addLayout(addr_row)

        btn_row = QHBoxLayout()
        self.apply_btn = QPushButton("应用")
        self.apply_btn.setFixedSize(80, 28)
        self.apply_btn.setCursor(QCursor(Qt.PointingHandCursor))
        self.apply_btn.setStyleSheet("""
            QPushButton { color: #FFFFFF; background: #1A73E8; border: none; border-radius: 4px; font-size: 12px; }
            QPushButton:hover { background: #1557B0; }
            QPushButton:disabled { background: #CCCCCC; }
        """)
        self.apply_btn.clicked.connect(self.apply_dns_setting)
        self.reset_btn = QPushButton("恢复自动获取")
        self.reset_btn.setFixedSize(110, 28)
        self.reset_btn.setCursor(QCursor(Qt.PointingHandCursor))
        self.reset_btn.setStyleSheet(_secondary_btn())
        self.reset_btn.clicked.connect(self.reset_dns_setting)
        btn_row.addWidget(self.apply_btn)
        btn_row.addWidget(self.reset_btn)
        btn_row.addStretch()
        layout.addLayout(btn_row)

        self.hint_label = QLabel("改 DNS 需要管理员权限，会弹一次系统授权框；改完自动刷新 DNS 缓存")
        self.hint_label.setWordWrap(True)
        self.hint_label.setStyleSheet("color: #80868B; font-size: 11px;")
        layout.addWidget(self.hint_label)

        self.result_text = QTextEdit()
        self.result_text.setReadOnly(True)
        self.result_text.setStyleSheet("""
            QTextEdit { border: 1px solid #D0D0D0; border-radius: 4px; padding: 8px;
                font-family: "PingFang SC", "Microsoft YaHei", sans-serif; font-size: 13px; background: #FAFAFA; }
        """)
        layout.addWidget(self.result_text, 1)

        self._on_preset_changed(0)

    # ---------- 本机 DNS ----------
    @staticmethod
    def _short_servers(servers, limit=2):
        if not servers:
            return ""
        if len(servers) <= limit:
            return "、".join(servers)
        return "、".join(servers[:limit]) + " 等 %d 个" % len(servers)

    def reload_interfaces(self):
        try:
            items = dns_list()
        except Exception as e:
            self.current_label.setText("读取本机 DNS 失败: %s" % e)
            return
        keep = self._selected_interface()
        keep_name = keep["name"] if keep else ""
        self._interfaces = items
        self.iface_combo.blockSignals(True)
        self.iface_combo.clear()
        for item in items:
            if item.get("auto", True):
                suffix = "自动"
            else:
                suffix = self._short_servers(item["servers"]) or "未设置"
            self.iface_combo.addItem("%s（%s）" % (item["name"], suffix))
        self.iface_combo.blockSignals(False)
        for i, item in enumerate(items):
            if item["name"] == keep_name:
                self.iface_combo.setCurrentIndex(i)
                break
        self._show_current_dns()

    def _selected_interface(self):
        index = self.iface_combo.currentIndex()
        if 0 <= index < len(self._interfaces):
            return self._interfaces[index]
        return None

    def _show_current_dns(self, *_):
        item = self._selected_interface()
        if item is None:
            self.current_label.setText("没有读到网卡信息")
            return
        if item["servers"]:
            text = "当前 DNS: %s" % "、".join(item["servers"])
            if item.get("auto", True):
                text += "\n来源: 自动获取（DHCP 下发）"
            else:
                text += "\n来源: 手动设置"
        elif item.get("auto", True):
            text = "当前 DNS: 自动获取，还没拿到服务器地址（网卡可能没连上）"
        else:
            text = "当前 DNS: 没有设置"
        self.current_label.setText(text)

    def _on_preset_changed(self, index):
        servers = DNS_PRESETS[index][1]
        auto = not servers
        self.primary_edit.clear()
        self.secondary_edit.clear()
        if servers:
            self.primary_edit.setText(servers[0])
            if len(servers) > 1:
                self.secondary_edit.setText(servers[1])
        self.primary_edit.setEnabled(not auto)
        self.secondary_edit.setEnabled(not auto)
        self.apply_btn.setText("恢复自动" if auto else "应用")

    # ---------- 修改 ----------
    def _start_worker(self, target, servers):
        if self._worker is not None and self._worker.isRunning():
            return
        self.apply_btn.setEnabled(False)
        self.reset_btn.setEnabled(False)
        self.hint_label.setStyleSheet("color: #1A73E8; font-size: 11px;")
        self.hint_label.setText("正在应用，可能会弹管理员授权框…")
        self._worker = _DnsApplyWorker(target, servers)
        self._worker.done.connect(self._on_applied)
        self._worker.start()

    def _on_applied(self, ok, message):
        self.apply_btn.setEnabled(True)
        self.reset_btn.setEnabled(True)
        self.hint_label.setStyleSheet("color: %s; font-size: 11px;"
                                      % ("#188038" if ok else "#C5221F"))
        self.hint_label.setText(("✓ " if ok else "✗ ") + message)
        if ok:
            # 顺手把面板刷成真实状态，并提示下一步
            self.result_text.setPlainText(
                "DNS 已更新，并且已自动刷新系统 DNS 缓存。\n"
                "浏览器里如果还显示旧解析，关掉标签页重开即可。")
        self.reload_interfaces()

    def apply_dns_setting(self):
        item = self._selected_interface()
        if item is None:
            return
        if self.preset_combo.currentIndex() == 0:
            self._start_worker(item["index"], None)      # 选的是「自动获取」
            return
        servers = [text.strip() for text in (self.primary_edit.text(), self.secondary_edit.text())
                   if text.strip()]
        if not servers:
            QMessageBox.warning(self, "提示", "请先填写 DNS 地址", QMessageBox.Ok)
            return
        for server in servers:
            if not dns_valid_ipv4(server):
                QMessageBox.warning(self, "提示", "不是合法的 IPv4 地址: %s" % server, QMessageBox.Ok)
                return
        self._start_worker(item["index"], servers)

    def reset_dns_setting(self):
        item = self._selected_interface()
        if item is None:
            return
        self.preset_combo.setCurrentIndex(0)
        self._start_worker(item["index"], None)

    # ---------- 查询 ----------
    def do_query(self):
        if not self.query_btn.isEnabled():
            return
        domain = self.domain_input.text().strip()
        if not domain:
            QMessageBox.warning(self, "提示", "请输入域名", QMessageBox.Ok)
            return
        self.query_btn.setEnabled(False)
        try:
            results = socket.getaddrinfo(domain, None)
            output = f"域名: {domain}\n\n解析结果:\n"
            ips = set()
            for r in results:
                ip = r[4][0]
                if ip not in ips:
                    ips.add(ip)
                    output += f"  {ip}\n"
            self.result_text.setPlainText(output)
        except socket.gaierror as e:
            self.result_text.setPlainText(f"DNS 查询失败:\n{e}")
        except Exception as e:
            self.result_text.setPlainText(f"错误:\n{e}")
        finally:
            self.query_btn.setEnabled(True)

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Escape:
            self.close()


class TracerouteWorker(QThread):
    line_ready = pyqtSignal(str)
    result_ready = pyqtSignal()

    def __init__(self, target):
        super().__init__()
        self.target = target

    def run(self):
        system = platform.system()
        try:
            if system == "Windows":
                cmd = ["tracert", "-d", "-w", "2000", "-h", "20", self.target]
            else:
                cmd = ["traceroute", "-I", "-q", "1", "-w", "2", "-m", "20", self.target]
            proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                    text=True, errors="ignore")
            for line in iter(proc.stdout.readline, ''):
                if line:
                    self.line_ready.emit(line.rstrip())
            proc.wait()
            self.result_ready.emit()
        except Exception as e:
            self.line_ready.emit(f"错误:\n{e}")
            self.result_ready.emit()


class TracerouteWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.worker = None
        self.setWindowTitle("路由追踪")
        self.setGeometry(*tool_win_geometry())
        self.setStyleSheet("QMainWindow { background: #FFFFFF; }")
        self.init_ui()

    def init_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)
        layout.setContentsMargins(15, 15, 15, 10)
        layout.setSpacing(10)

        input_layout = QHBoxLayout()
        input_layout.addWidget(QLabel("目标:"))
        self.target_input = QLineEdit()
        self.target_input.setPlaceholderText("如: baidu.com")
        self.target_input.setStyleSheet("""
            QLineEdit { border: 1px solid #D0D0D0; border-radius: 4px; padding: 4px 8px; font-size: 12px; }
            QLineEdit:focus { border-color: #1A73E8; }
        """)
        self.target_input.returnPressed.connect(self.do_trace)
        input_layout.addWidget(self.target_input)

        self.trace_btn = QPushButton("追踪")
        self.trace_btn.setFixedSize(60, 28)
        self.trace_btn.setCursor(QCursor(Qt.PointingHandCursor))
        self.trace_btn.setStyleSheet("""
            QPushButton { color: #FFFFFF; background: #1A73E8; border: none; border-radius: 4px; font-size: 12px; }
            QPushButton:hover { background: #1557B0; }
            QPushButton:disabled { background: #CCCCCC; }
        """)
        self.trace_btn.clicked.connect(self.do_trace)
        input_layout.addWidget(self.trace_btn)
        layout.addLayout(input_layout)

        self.result_text = QTextEdit()
        self.result_text.setReadOnly(True)
        self.result_text.setStyleSheet("""
            QTextEdit { border: 1px solid #D0D0D0; border-radius: 4px; padding: 8px;
                font-family: "PingFang SC", "Microsoft YaHei", sans-serif; font-size: 13px; background: #FAFAFA; }
        """)
        layout.addWidget(self.result_text)

    def do_trace(self):
        if not self.trace_btn.isEnabled():
            return
        target = self.target_input.text().strip()
        if not target:
            QMessageBox.warning(self, "提示", "请输入目标地址", QMessageBox.Ok)
            return
        self.result_text.setPlainText("正在追踪路由...")
        self.trace_btn.setEnabled(False)
        self.worker = TracerouteWorker(target)
        self.worker.line_ready.connect(self.append_line)
        self.worker.result_ready.connect(self.on_trace_done)
        self.first_line = True
        self.worker.start()

    def append_line(self, line):
        if self.first_line:
            self.result_text.setPlainText(line)
            self.first_line = False
        else:
            self.result_text.append(line)

    def on_trace_done(self):
        self.trace_btn.setEnabled(True)

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Escape:
            self.close()


class PortScanWorker(QThread):
    scan_done = pyqtSignal(list)

    def __init__(self, target, start_port, end_port):
        super().__init__()
        self.target = target
        self.start_port = start_port
        self.end_port = end_port

    def run(self):
        open_ports = []
        for port in range(self.start_port, self.end_port + 1):
            try:
                sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                sock.settimeout(0.5)
                result = sock.connect_ex((self.target, port))
                if result == 0:
                    open_ports.append(port)
                sock.close()
            except Exception:
                pass
        self.scan_done.emit(open_ports)


class PortScanWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.worker = None
        self.setWindowTitle("端口扫描")
        self.setGeometry(*tool_win_geometry())
        self.setStyleSheet("QMainWindow { background: #FFFFFF; }")
        self.init_ui()

    def init_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)
        layout.setContentsMargins(15, 15, 15, 10)
        layout.setSpacing(10)

        input_layout = QHBoxLayout()
        input_layout.addWidget(QLabel("目标:"))
        self.target_input = QLineEdit()
        self.target_input.setPlaceholderText("如: 192.168.1.1")
        self.target_input.setStyleSheet("""
            QLineEdit { border: 1px solid #D0D0D0; border-radius: 4px; padding: 4px 8px; font-size: 12px; }
            QLineEdit:focus { border-color: #1A73E8; }
        """)
        self.target_input.returnPressed.connect(self.do_scan)
        input_layout.addWidget(self.target_input)

        input_layout.addWidget(QLabel("端口范围:"))
        self.port_range = QLineEdit()
        self.port_range.setPlaceholderText("如: 1-1024")
        self.port_range.setFixedWidth(100)
        self.port_range.setStyleSheet("""
            QLineEdit { border: 1px solid #D0D0D0; border-radius: 4px; padding: 4px 8px; font-size: 12px; }
            QLineEdit:focus { border-color: #1A73E8; }
        """)
        self.port_range.returnPressed.connect(self.do_scan)
        input_layout.addWidget(self.port_range)

        self.scan_btn = QPushButton("扫描")
        self.scan_btn.setFixedSize(60, 28)
        self.scan_btn.setCursor(QCursor(Qt.PointingHandCursor))
        self.scan_btn.setStyleSheet("""
            QPushButton { color: #FFFFFF; background: #1A73E8; border: none; border-radius: 4px; font-size: 12px; }
            QPushButton:hover { background: #1557B0; }
            QPushButton:disabled { background: #CCCCCC; }
        """)
        self.scan_btn.clicked.connect(self.do_scan)
        input_layout.addWidget(self.scan_btn)
        layout.addLayout(input_layout)

        self.result_text = QTextEdit()
        self.result_text.setReadOnly(True)
        self.result_text.setStyleSheet("""
            QTextEdit { border: 1px solid #D0D0D0; border-radius: 4px; padding: 8px;
                font-family: "PingFang SC", "Microsoft YaHei", sans-serif; font-size: 13px; background: #FAFAFA; }
        """)
        layout.addWidget(self.result_text)

    def do_scan(self):
        if not self.scan_btn.isEnabled():
            return
        target = self.target_input.text().strip()
        port_range = self.port_range.text().strip()
        if not target:
            QMessageBox.warning(self, "提示", "请输入目标地址", QMessageBox.Ok)
            return
        if not port_range:
            port_range = "1-1024"
        try:
            start, end = map(int, port_range.split('-'))
        except ValueError:
            QMessageBox.warning(self, "提示", "端口范围格式错误，如: 1-1024", QMessageBox.Ok)
            return
        self.result_text.setPlainText(f"正在扫描 {target} 的端口 {start}-{end}...")
        self.scan_btn.setEnabled(False)
        self.worker = PortScanWorker(target, start, end)
        self.worker.scan_done.connect(lambda ports: self.show_scan_result(target, ports))
        self.worker.start()

    def show_scan_result(self, target, open_ports):
        if open_ports:
            output = f"目标: {target}\n开放端口:\n" + '\n'.join(f"  {p}" for p in open_ports)
        else:
            output = f"目标: {target}\n未发现开放端口"
        self.result_text.setPlainText(output)
        self.scan_btn.setEnabled(True)

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Escape:
            self.close()


class _SpeedTestCancelled(Exception):
    """测速过程中被用户取消。"""


class SpeedTestWorker(QThread):
    """网络测速：先量延迟，再多线程跑下载、上传，全程可取消。

    单连接下载会被 TCP 慢启动和单流窗口限制拖死（千兆线路只跑出几十兆），
    所以这里开多路并发，并且丢掉开头 WARMUP 秒的暖机数据再算平均速度。
    """

    speed_done = pyqtSignal(str, str)     # 状态, 结果正文
    progress = pyqtSignal(str)

    DOWN_THREADS = 4
    UP_THREADS = 3
    DOWNLOAD_SECONDS = 8.0
    UPLOAD_SECONDS = 6.0
    WARMUP = 1.5
    CHUNK = 262144
    SOCKET_TIMEOUT = 10
    LATENCY_TRIES = 4
    SMALL_URL = "https://speed.cloudflare.com/__down?bytes=1024"
    # Cloudflare 的 __down 每连接最多给到 50MB，再大直接 403；25MB×4 路够跑满千兆
    DOWN_URL = "https://speed.cloudflare.com/__down?bytes=26214400"
    FALLBACK_DOWN_URL = "https://proof.ovh.net/files/100Mb.dat"
    UP_HOST = "speed.cloudflare.com"
    UP_PATH = "/__up"
    UP_PAYLOAD = 4 * 1024 * 1024

    def __init__(self):
        super().__init__()
        self._cancelled = False
        self._lock = threading.Lock()
        self._bytes = 0

    def cancel(self):
        self._cancelled = True

    # ---------- 计数 ----------
    def _reset(self):
        with self._lock:
            self._bytes = 0

    def _add(self, n):
        with self._lock:
            self._bytes += n

    def _total(self):
        with self._lock:
            return self._bytes

    @staticmethod
    def _mbps(nbytes, seconds):
        return (nbytes * 8.0) / 1048576.0 / seconds if seconds > 0 else 0.0

    # 常见宽带档位（运营商标的 1000M 就是 1000 Mbps 下行）
    PLAN_TIERS = (10, 20, 30, 50, 100, 200, 300, 500, 800, 1000, 2000, 3000, 5000, 10000)

    @classmethod
    def _plan_tier(cls, mbps):
        """按实测下行速度猜最接近的宽带档位；太慢就返回 0。"""
        if mbps is None or mbps < 8:
            return 0
        return min(cls.PLAN_TIERS, key=lambda t: abs(mbps - t) / float(t))

    # ---------- 主流程 ----------
    def run(self):
        try:
            self.progress.emit("正在测延迟…")
            latency = self._measure_latency()

            self.progress.emit("正在测下载…")
            down = None
            for url in (self.DOWN_URL, self.FALLBACK_DOWN_URL):
                try:
                    down = self._measure_download(url)
                except RuntimeError:
                    down = None
                    continue
                if down[1] >= 0.5:      # 拿到过半 MB 就算这个节点能用
                    break
                down = None
            if down is None:
                raise RuntimeError("下载测速没拿到数据（节点不通或被限速）")

            self.progress.emit("正在测上传…")
            try:
                up = self._measure_upload()
            except RuntimeError:
                up = None          # 有的网络拦 POST，上传单独失败不影响整份结果
        except _SpeedTestCancelled:
            self.speed_done.emit("已取消", "")
            return
        except Exception as e:
            self.speed_done.emit("测速失败", "错误: %s\n可以稍后再试，或检查代理/防火墙是否拦了 speed.cloudflare.com" % e)
            return
        tier = self._plan_tier(down[0])
        lines = ["延迟: %s" % latency,
                 "下载: %.1f Mbps（%.1f MB / %.1f 秒）" % (down[0], down[1], down[2]),
                 "上传: " + ("%.1f Mbps（%.1f MB / %.1f 秒）" % (up[0], up[1], up[2]) if up
                            else "拿不到数据（网络可能拦了上传）"),
                 ("宽带: 大约 %dM（按下载速度估算，实际以签约为准）" % tier) if tier
                 else "宽带: 10M 以下（按下载速度估算）"]
        self.speed_done.emit("测速完成 · 大约 %dM 宽带" % tier if tier else "测速完成",
                             "\n".join(lines))

    # ---------- 延迟 ----------
    def _measure_latency(self):
        req = urllib.request.Request(self.SMALL_URL,
                                     headers={"User-Agent": "Mozilla/5.0", "Cache-Control": "no-store"})
        times = []
        for _ in range(self.LATENCY_TRIES):
            if self._cancelled:
                raise _SpeedTestCancelled()
            started = time.perf_counter()
            try:
                resp = urllib.request.urlopen(req, timeout=self.SOCKET_TIMEOUT,
                                              context=https_context())
                resp.read()
                resp.close()
            except Exception:
                if not times:
                    raise
                break
            times.append((time.perf_counter() - started) * 1000.0)
            time.sleep(0.15)
        if not times:
            raise RuntimeError("连不上测速节点")
        times.sort()
        mean = sum(times) / len(times)
        jitter = (sum((t - mean) ** 2 for t in times) / len(times)) ** 0.5
        return "%.0f ms（抖动 %.1f ms）" % (times[0], jitter)

    # ---------- 下载 ----------
    def _down_worker(self, url, stop):
        req = urllib.request.Request(url,
                                     headers={"User-Agent": "Mozilla/5.0", "Cache-Control": "no-store"})
        try:
            resp = urllib.request.urlopen(req, timeout=self.SOCKET_TIMEOUT, context=https_context())
        except Exception:
            return
        try:
            while not stop.is_set() and not self._cancelled:
                chunk = resp.read(self.CHUNK)
                if not chunk:
                    break
                self._add(len(chunk))
        except Exception:
            pass
        finally:
            try:
                resp.close()
            except Exception:
                pass

    def _measure_download(self, url=None):
        url = url or self.DOWN_URL
        self._reset()
        stop = threading.Event()
        workers = [threading.Thread(target=self._down_worker, args=(url, stop), daemon=True)
                   for _ in range(self.DOWN_THREADS)]
        for t in workers:
            t.start()
        started = time.perf_counter()
        warm_bytes = None
        warm_at = None
        last_report = -1.0
        try:
            while True:
                now = time.perf_counter() - started
                if self._cancelled or now >= self.DOWNLOAD_SECONDS:
                    break
                if all(not t.is_alive() for t in workers):
                    break
                if warm_bytes is None and now >= self.WARMUP:
                    warm_bytes, warm_at = self._total(), now
                if now - last_report >= 0.5:
                    last_report = now
                    total = self._total()
                    base = warm_bytes or 0
                    span = (now - warm_at) if warm_at is not None else max(now, 0.05)
                    self.progress.emit("下载 %s Mbps（已下载 %.1f MB）" % (
                        "%.1f" % self._mbps(total - base, span), total / 1048576.0))
                stop.wait(0.1)
        finally:
            elapsed = time.perf_counter() - started    # 收工时刻要在等线程退出之前记，否则被阻塞的线程会把时长拉长
            stop.set()
            for t in workers:
                t.join(timeout=2)
        if self._cancelled:
            raise _SpeedTestCancelled()
        total = self._total()
        if total <= 0:
            raise RuntimeError("下载测速没拿到数据")
        base = warm_bytes or 0
        span = (elapsed - warm_at) if warm_at is not None else elapsed
        if span < 0.3:          # 网速太快，8MB 还没过暖机就跑完了，直接按全程算
            base, span = 0, max(elapsed, 0.3)
        return self._mbps(total - base, span), total / 1048576.0, span

    # ---------- 上传 ----------
    def _up_worker(self, stop):
        block = b"\0" * self.CHUNK
        try:
            conn = http.client.HTTPSConnection(self.UP_HOST, timeout=self.SOCKET_TIMEOUT,
                                               context=https_context())
            conn.putrequest("POST", self.UP_PATH)
            conn.putheader("Content-Type", "application/octet-stream")
            conn.putheader("User-Agent", "Mozilla/5.0")
            conn.putheader("Content-Length", str(self.UP_PAYLOAD))
            conn.endheaders()
            sent = 0
            while sent < self.UP_PAYLOAD and not stop.is_set() and not self._cancelled:
                size = min(self.CHUNK, self.UP_PAYLOAD - sent)
                conn.send(block if size == self.CHUNK else block[:size])
                sent += size
                self._add(size)
            try:
                conn.getresponse().read()
            except Exception:
                pass
            conn.close()
        except Exception:
            pass

    def _measure_upload(self):
        self._reset()
        stop = threading.Event()
        workers = [threading.Thread(target=self._up_worker, args=(stop,), daemon=True)
                   for _ in range(self.UP_THREADS)]
        for t in workers:
            t.start()
        started = time.perf_counter()
        last_report = -1.0
        try:
            while True:
                now = time.perf_counter() - started
                if self._cancelled or now >= self.UPLOAD_SECONDS:
                    break
                if all(not t.is_alive() for t in workers):
                    break
                if now - last_report >= 0.5:
                    last_report = now
                    total = self._total()
                    self.progress.emit("上传 %s Mbps（已上传 %.1f MB）" % (
                        "%.1f" % self._mbps(total, max(now, 0.05)), total / 1048576.0))
                stop.wait(0.1)
        finally:
            elapsed = time.perf_counter() - started    # 同上：先记时长再等线程
            stop.set()
            for t in workers:
                t.join(timeout=2)
        if self._cancelled:
            raise _SpeedTestCancelled()
        total = self._total()
        if total <= 0:
            raise RuntimeError("上传测速没拿到数据")
        span = max(elapsed, 0.3)
        return self._mbps(total, span), total / 1048576.0, span


class SpeedTestWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.worker = None
        self.setWindowTitle("网络测速")
        self.setGeometry(*tool_win_geometry())
        self.setStyleSheet("QMainWindow { background: #FFFFFF; }")
        self.init_ui()

    def init_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)
        layout.setContentsMargins(20, 20, 20, 10)
        layout.setSpacing(15)

        title = QLabel("网络测速")
        title.setFont(QFont("PingFang SC", 16, QFont.Bold))
        title.setStyleSheet("color: #333333;")
        title.setAlignment(Qt.AlignCenter)
        layout.addWidget(title)

        layout.addSpacing(20)

        self.status_label = QLabel("点击开始测速")
        self.status_label.setFont(QFont("PingFang SC", 12))
        self.status_label.setStyleSheet("color: #666666;")
        self.status_label.setAlignment(Qt.AlignCenter)
        layout.addWidget(self.status_label)

        self.result_label = QLabel("")
        self.result_label.setFont(QFont("PingFang SC", 14, QFont.Bold))
        self.result_label.setStyleSheet("color: #1A73E8;")
        self.result_label.setAlignment(Qt.AlignCenter)
        self.result_label.setWordWrap(True)
        self.result_label.setTextInteractionFlags(Qt.TextSelectableByMouse)
        layout.addWidget(self.result_label)

        layout.addStretch()

        self.test_btn = QPushButton("开始测速")
        self.test_btn.setFixedSize(120, 40)
        self.test_btn.setCursor(QCursor(Qt.PointingHandCursor))
        self.test_btn.setStyleSheet("""
            QPushButton { color: #FFFFFF; background: #1A73E8; border: none; border-radius: 6px; font-size: 14px; }
            QPushButton:hover { background: #1557B0; }
            QPushButton:pressed { background: #0D47A1; }
            QPushButton:disabled { background: #CCCCCC; }
        """)
        self.test_btn.clicked.connect(self.do_test)
        layout.addWidget(self.test_btn, alignment=Qt.AlignCenter)

        layout.addStretch()

    def do_test(self):
        if self.worker is not None and self.worker.isRunning():
            self.worker.cancel()
            self.status_label.setText("正在取消...")
            return
        self.status_label.setText("正在连接测速节点...")
        self.result_label.setText("")
        self.test_btn.setText("取消")
        self.worker = SpeedTestWorker()
        self.worker.speed_done.connect(self.show_speed_result)
        self.worker.progress.connect(self.status_label.setText)
        self.worker.start()

    def show_speed_result(self, status, result):
        self.status_label.setText(status)
        self.result_label.setText(result)
        self.test_btn.setText("开始测速")

    def closeEvent(self, event):
        if self.worker is not None and self.worker.isRunning():
            self.worker.cancel()
            self.worker.wait(3000)
        super().closeEvent(event)

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Escape:
            self.close()


class BaseConvertWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("进制转换")
        self.setGeometry(*tool_win_geometry())
        self.setStyleSheet("QMainWindow { background: #FFFFFF; }")
        self.init_ui()

    def init_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)
        layout.setContentsMargins(15, 15, 15, 10)
        layout.setSpacing(12)

        combo_layout = QHBoxLayout()
        combo_layout.addWidget(QLabel("源格式:"))
        self.src_combo = QComboBox()
        for label, _ in BASES:
            self.src_combo.addItem(label)
        self.src_combo.currentIndexChanged.connect(self.do_convert)
        self.src_combo.setStyleSheet(_combo_style())
        combo_layout.addWidget(self.src_combo)

        self.swap_btn = QPushButton("⇄ 交换格式")
        self.swap_btn.setFixedHeight(28)
        self.swap_btn.setCursor(QCursor(Qt.PointingHandCursor))
        self.swap_btn.setStyleSheet(self._btn_style("#F0F0F0", "#333333", "#E0E0E0"))
        self.swap_btn.clicked.connect(self.do_swap)
        combo_layout.addWidget(self.swap_btn)

        combo_layout.addWidget(QLabel("目标格式:"))
        self.dst_combo = QComboBox()
        for label, _ in BASES:
            self.dst_combo.addItem(label)
        self.dst_combo.setCurrentText("二进制")
        self.dst_combo.currentIndexChanged.connect(self.do_convert)
        self.dst_combo.setStyleSheet(_combo_style())
        combo_layout.addWidget(self.dst_combo)
        layout.addLayout(combo_layout)

        self.input_text = QLineEdit()
        self.input_text.setPlaceholderText("输入数值...")
        self.input_text.setStyleSheet(self._input_style())
        self.input_text.textChanged.connect(self.do_convert)
        layout.addWidget(self.input_text)

        btn_layout = QHBoxLayout()
        clear_btn = QPushButton("清空")
        clear_btn.setFixedSize(80, 30)
        clear_btn.setCursor(QCursor(Qt.PointingHandCursor))
        clear_btn.setStyleSheet(self._btn_style("#F0F0F0", "#333333", "#E0E0E0"))
        clear_btn.clicked.connect(self.do_clear)
        btn_layout.addWidget(clear_btn)
        btn_layout.addStretch()
        layout.addLayout(btn_layout)

        out_label = QLabel("转换结果")
        out_label.setFont(QFont("PingFang SC", 12, QFont.Bold))
        out_label.setStyleSheet("color: #333333;")
        layout.addWidget(out_label)

        self.output_text = QLineEdit()
        self.output_text.setReadOnly(True)
        self.output_text.setStyleSheet(self._input_style() + "QLineEdit { background: #FAFAFA; }")
        layout.addWidget(self.output_text)

    def _input_style(self):
        return """
            QLineEdit { border: 1px solid #D0D0D0; border-radius: 4px; padding: 6px 8px;
                font-family: "PingFang SC", "Microsoft YaHei", sans-serif; font-size: 13px; }
            QLineEdit:focus { border-color: #1A73E8; }
        """

    def _btn_style(self, bg, color, hover):
        return f"""
            QPushButton {{ color: {color}; background: {bg}; border: none;
                border-radius: 4px; font-size: 12px; padding: 0 10px; }}
            QPushButton:hover {{ background: {hover}; }}
        """

    def do_convert(self):
        raw = self.input_text.text().strip()
        if not raw:
            self.output_text.setText("")
            return
        src_base = BASES[self.src_combo.currentIndex()][1]
        dst_base = BASES[self.dst_combo.currentIndex()][1]
        try:
            result = base_convert(raw, src_base, dst_base)
        except ValueError:
            self.output_text.setText(f"输入不是合法的{BASES[self.src_combo.currentIndex()][0]}数值")
            return
        self.output_text.setText(result)

    def do_swap(self):
        src_idx = self.src_combo.currentIndex()
        dst_idx = self.dst_combo.currentIndex()
        self.src_combo.setCurrentIndex(dst_idx)
        self.dst_combo.setCurrentIndex(src_idx)
        out_text = self.output_text.text()
        if out_text:
            self.input_text.setText(out_text)
            self.output_text.setText("")

    def do_clear(self):
        self.input_text.setText("")
        self.output_text.setText("")

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Escape:
            self.close()


class DivModWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("商余计算")
        self.setGeometry(*tool_win_geometry())
        self.setStyleSheet("QMainWindow { background: #FFFFFF; }")
        self.init_ui()

    def init_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)
        layout.setContentsMargins(15, 15, 15, 10)
        layout.setSpacing(12)

        input_layout = QHBoxLayout()
        input_layout.addWidget(QLabel("被除数:"))
        self.dividend_input = QLineEdit()
        self.dividend_input.setPlaceholderText("如: 17")
        self.dividend_input.setStyleSheet(self._input_style())
        self.dividend_input.returnPressed.connect(self.do_calc)
        input_layout.addWidget(self.dividend_input)

        input_layout.addWidget(QLabel("除数:"))
        self.divisor_input = QLineEdit()
        self.divisor_input.setPlaceholderText("如: 5")
        self.divisor_input.setStyleSheet(self._input_style())
        self.divisor_input.returnPressed.connect(self.do_calc)
        input_layout.addWidget(self.divisor_input)
        layout.addLayout(input_layout)

        btn_layout = QHBoxLayout()
        calc_btn = QPushButton("计算")
        calc_btn.setFixedSize(80, 30)
        calc_btn.setCursor(QCursor(Qt.PointingHandCursor))
        calc_btn.setStyleSheet("""
            QPushButton { color: #FFFFFF; background: #1A73E8; border: none;
                border-radius: 4px; font-size: 12px; }
            QPushButton:hover { background: #1557B0; }
        """)
        calc_btn.clicked.connect(self.do_calc)
        btn_layout.addWidget(calc_btn)

        clear_btn = QPushButton("清除")
        clear_btn.setFixedSize(80, 30)
        clear_btn.setCursor(QCursor(Qt.PointingHandCursor))
        clear_btn.setStyleSheet("""
            QPushButton { color: #333333; background: #F0F0F0; border: 1px solid #D0D0D0;
                border-radius: 4px; font-size: 12px; }
            QPushButton:hover { background: #E0E0E0; }
        """)
        clear_btn.clicked.connect(self.do_clear)
        btn_layout.addWidget(clear_btn)
        btn_layout.addStretch()
        layout.addLayout(btn_layout)

        result_label = QLabel("计算结果")
        result_label.setFont(QFont("PingFang SC", 12, QFont.Bold))
        result_label.setStyleSheet("color: #333333;")
        layout.addWidget(result_label)

        self.result_text = QTextEdit()
        self.result_text.setReadOnly(True)
        self.result_text.setStyleSheet("""
            QTextEdit { border: 1px solid #D0D0D0; border-radius: 4px; padding: 8px;
                font-family: "PingFang SC", "Microsoft YaHei", sans-serif; font-size: 13px; background: #FAFAFA; }
        """)
        layout.addWidget(self.result_text)

    def _input_style(self):
        return """
            QLineEdit { border: 1px solid #D0D0D0; border-radius: 4px; padding: 6px 8px;
                font-family: "PingFang SC", "Microsoft YaHei", sans-serif; font-size: 13px; }
            QLineEdit:focus { border-color: #1A73E8; }
        """

    def do_calc(self):
        try:
            dividend = int(self.dividend_input.text().strip())
            divisor = int(self.divisor_input.text().strip())
        except ValueError:
            self.result_text.setPlainText("请输入整数")
            return
        if divisor == 0:
            self.result_text.setPlainText("除数不能为 0")
            return
        quotient, remainder = divmod(dividend, divisor)
        self.result_text.setPlainText(
            f"商: {quotient}\n余数: {remainder}\n\n{dividend} ÷ {divisor} = {quotient} ... {remainder}")

    def do_clear(self):
        self.dividend_input.setText("")
        self.divisor_input.setText("")
        self.result_text.setPlainText("")

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Escape:
            self.close()


class JsonYamlWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("JSON ↔ YAML")
        self.setGeometry(*tool_win_geometry())
        self.setStyleSheet("QMainWindow { background: #FFFFFF; }")
        self.init_ui()

    def init_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)
        layout.setContentsMargins(15, 15, 15, 10)
        layout.setSpacing(10)

        tool_layout = QHBoxLayout()
        tool_layout.setSpacing(8)
        tools = [
            ("JSON → YAML", self.json_to_yaml),
            ("YAML → JSON", self.yaml_to_json),
            ("清空", self.do_clear),
        ]
        for text, handler in tools:
            b = QPushButton(text)
            b.setFixedHeight(28)
            b.setCursor(QCursor(Qt.PointingHandCursor))
            b.setStyleSheet("""
                QPushButton { color: #FFFFFF; background: #1A73E8; border: none;
                    border-radius: 4px; font-size: 12px; padding: 0 12px; }
                QPushButton:hover { background: #1557B0; }
            """)
            b.clicked.connect(handler)
            tool_layout.addWidget(b)
        tool_layout.addStretch()
        layout.addLayout(tool_layout)

        edit_layout = QHBoxLayout()
        left_col = QVBoxLayout()
        left_col.addWidget(QLabel("输入"))
        self.input_text = QPlainTextEdit()
        self.input_text.setStyleSheet(_plain_style())
        left_col.addWidget(self.input_text)
        edit_layout.addLayout(left_col)

        right_col = QVBoxLayout()
        right_col.addWidget(QLabel("输出"))
        self.output_text = QTextEdit()
        self.output_text.setReadOnly(True)
        self.output_text.setStyleSheet(_output_style())
        right_col.addWidget(self.output_text)
        edit_layout.addLayout(right_col)
        layout.addLayout(edit_layout)

    def json_to_yaml(self):
        raw = self.input_text.toPlainText().strip()
        if not raw:
            self.output_text.setPlainText("")
            return
        try:
            data = json.loads(raw)
            self.output_text.setPlainText(yaml.dump(data, allow_unicode=True, default_flow_style=False, sort_keys=False))
        except Exception as e:
            self.output_text.setPlainText(f"JSON 解析错误:\n{e}")

    def yaml_to_json(self):
        raw = self.input_text.toPlainText().strip()
        if not raw:
            self.output_text.setPlainText("")
            return
        try:
            data = yaml.safe_load(raw)
            self.output_text.setPlainText(json.dumps(data, indent=2, ensure_ascii=False))
        except Exception as e:
            self.output_text.setPlainText(f"YAML 解析错误:\n{e}")

    def do_clear(self):
        self.input_text.setPlainText("")
        self.output_text.setPlainText("")

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Escape:
            self.close()



class _ProcessEnvPage(QWidget):
    """当前进程看到的环境变量快照，只读。"""

    def __init__(self):
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(15, 15, 15, 10)
        layout.setSpacing(10)

        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("搜索变量名或值...")
        self.search_input.setStyleSheet(_lineedit_style())
        self.search_input.textChanged.connect(self.filter_vars)
        layout.addWidget(self.search_input)

        self.result_text = QTextEdit()
        self.result_text.setReadOnly(True)
        self.result_text.setStyleSheet(_output_style())
        layout.addWidget(self.result_text)

        self._all_vars = dict(os.environ)
        self.filter_vars()

    def filter_vars(self):
        keyword = self.search_input.text().strip().lower()
        lines = []
        for k in sorted(self._all_vars.keys()):
            v = self._all_vars[k]
            if not keyword or keyword in k.lower() or keyword in v.lower():
                lines.append(f"{k} = {v}")
        self.result_text.setPlainText('\n'.join(lines) if lines else "无匹配变量")


class _UserEnvPage(QWidget):
    """增删改用户级环境变量：Windows 落到注册表，macOS/Linux 写入 env.sh 并由 shell 加载。"""

    def __init__(self):
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(15, 15, 15, 10)
        layout.setSpacing(10)

        row = QHBoxLayout()
        for text, slot, primary in (("添加", self.do_add, True), ("修改", self.do_edit, False),
                                    ("删除", self.do_delete, False), ("终端查看", self.open_terminal, False),
                                    ("刷新", self.refresh, False)):
            btn = QPushButton(text)
            btn.setFixedSize(72, 30)
            btn.setCursor(QCursor(Qt.PointingHandCursor))
            btn.setStyleSheet(_primary_btn() if primary else _secondary_btn())
            btn.clicked.connect(slot)
            row.addWidget(btn)
        row.addStretch()
        location = QLabel("保存位置: " + user_env_location())
        location.setStyleSheet("color: #999999; font-family: 'PingFang SC'; font-size: 11px;")
        row.addWidget(location)
        layout.addLayout(row)

        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("搜索变量名或值...")
        self.search_input.setStyleSheet(_lineedit_style())
        self.search_input.textChanged.connect(self.refresh)
        layout.addWidget(self.search_input)

        self.list_widget = QListWidget()
        self.list_widget.setStyleSheet("""
            QListWidget { border: 1px solid #D0D0D0; border-radius: 6px; background: #FAFAFA;
                font-family: "Menlo", "Consolas", monospace; font-size: 12px; color: #333333; }
            QListWidget::item { padding: 4px 8px; }
            QListWidget::item:selected { background: #E8F0FE; color: #1A73E8; }
        """)
        layout.addWidget(self.list_widget)

        self.status_label = QLabel("双击条目可直接修改。")
        self.status_label.setStyleSheet("color: #999999; font-family: 'PingFang SC'; font-size: 12px;")
        layout.addWidget(self.status_label)

        self._items = {}
        self.list_widget.itemDoubleClicked.connect(lambda _i: self.do_edit())
        self.refresh()

    def _set_status(self, text, color):
        self.status_label.setText(text)
        self.status_label.setStyleSheet("color: %s; font-family: 'PingFang SC'; font-size: 12px;" % color)

    def refresh(self):
        self._items = load_user_env()
        keyword = self.search_input.text().strip().lower()
        self.list_widget.clear()
        for name in sorted(self._items, key=str.upper):
            value = self._items[name]
            if keyword and keyword not in name.lower() and keyword not in value.lower():
                continue
            item = QListWidgetItem("%s = %s" % (name, value))
            item.setData(Qt.UserRole, name)
            self.list_widget.addItem(item)
        if not self.list_widget.count():
            self.list_widget.addItem(QListWidgetItem("无匹配变量"))

    def _selected_name(self):
        item = self.list_widget.currentItem()
        if item is None:
            return None
        return item.data(Qt.UserRole)

    def do_add(self):
        name, ok = QInputDialog.getText(self, "添加环境变量", "变量名 (如 MY_TOOL):")
        name = name.strip()
        if not ok or not self._check_name(name):
            return
        if name in self._items:
            answer = QMessageBox.question(
                self, "已存在", "%s 已存在，覆盖其值？" % name,
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
            if answer != QMessageBox.Yes:
                return
        value = self._ask_value(name, self._items.get(name, ""))
        if value is None:
            return
        self._apply(name, value, "已保存")

    def do_edit(self):
        name = self._selected_name()
        if not name:
            self._set_status("请先选中一个变量。", "#D93025")
            return
        value = self._ask_value(name, self._items.get(name, ""))
        if value is None:
            return
        self._apply(name, value, "已更新")

    def do_delete(self):
        name = self._selected_name()
        if not name:
            self._set_status("请先选中一个变量。", "#D93025")
            return
        answer = QMessageBox.question(
            self, "删除确认",
            "从用户环境变量中删除 %s？\n已打开的程序不会立即感知，需要重启。" % name,
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        if answer != QMessageBox.Yes:
            return
        try:
            remove_user_env(name)
        except Exception as e:
            self._fail("删除失败", e)
            return
        self.refresh()
        self._set_status("已删除 %s。" % name, "#188038")

    def open_terminal(self):
        name, ok = QInputDialog.getText(
            self, "在终端中查看", "变量名:", QLineEdit.Normal, self._selected_name() or "")
        name = name.strip()
        if not ok or not name:
            return
        if not ENV_NAME_RE.match(name):
            self._set_status("变量名不合法，无法传给终端。", "#D93025")
            return
        try:
            self._launch_terminal(name)
        except OSError as e:
            self._set_status("打开终端失败: %s" % e, "#D93025")
            QMessageBox.warning(self, "打开终端失败", str(e), QMessageBox.Ok)
        else:
            self._set_status("已在新终端中展示 %s。" % name, "#188038")

    def _launch_terminal(self, name):
        if os.name == "nt":
            # The new console inherits this process's snapshot, so pull the
            # persistent values in first; otherwise vars set elsewhere look unset.
            os.environ.update(load_user_env())
            return subprocess.Popen(["cmd.exe", "/k", self._cmd_show(name)],
                                    creationflags=subprocess.CREATE_NEW_CONSOLE)
        command = '%s; exec "${SHELL:-bash}" -i' % self._shell_show(name)
        if sys.platform == "darwin":
            script = command.replace("\\", "\\\\").replace('"', '\\"')
            return subprocess.Popen(["osascript", "-e",
                                     'tell application "Terminal" to do script "%s"' % script,
                                     "-e", 'tell application "Terminal" to activate'])
        for term in ("x-terminal-emulator", "gnome-terminal", "konsole", "xterm"):
            if shutil.which(term):
                flag = "--" if term == "gnome-terminal" else "-e"
                return subprocess.Popen([term, flag, "sh", "-c", command])
        raise OSError("未找到可用的终端程序，请手动执行: %s" % command)

    @staticmethod
    def _cmd_show(name):
        # "if %NAME%==""" cannot detect an undefined variable here: on cmd's command
        # line an undefined %NAME% stays literal instead of expanding to empty.
        return ('@echo off & title 环境变量 %s & '
                'if defined %s (echo %s = %%%s%%) else (echo %s 未在此终端的环境中)'
                % (name, name, name, name, name))

    @staticmethod
    def _shell_show(name):
        return ('. %s 2>/dev/null; echo "%s = $%s"'
                % (shlex.quote(POSIX_ENV_FILE), name, name))

    def _path_mode(self):
        box = QMessageBox(self)
        box.setWindowTitle("PATH 处理")
        box.setText("已有用户级 PATH。\n追加＝把新值拼到末尾；整条覆盖＝用新值替换整个 PATH。")
        append_btn = box.addButton("追加到末尾", QMessageBox.AcceptRole)
        overwrite_btn = box.addButton("整条覆盖", QMessageBox.DestructiveRole)
        box.addButton("取消", QMessageBox.RejectRole)
        box.setDefaultButton(append_btn)
        box.exec_()
        clicked = box.clickedButton()
        if clicked is append_btn:
            return "append"
        if clicked is overwrite_btn:
            return "overwrite"
        return None

    def _ask_value(self, name, current):
        mode = "set"
        prefill = current
        if name.upper() == "PATH" and current:
            mode = self._path_mode()
            if mode is None:
                return None
            if mode == "append":
                prefill = ""
        text, ok = QInputDialog.getText(self, "变量值", "%s 的值:" % name, QLineEdit.Normal, prefill)
        if not ok:
            return None
        if mode == "append":
            if not text.strip():
                return current
            return current.rstrip(os.pathsep) + os.pathsep + text.strip().strip(os.pathsep)
        return text

    def _apply(self, name, value, verb):
        if "\n" in value:
            self._set_status("变量值不能包含换行。", "#D93025")
            return
        try:
            save_user_env(name, value)
        except Exception as e:
            self._fail("保存失败", e)
            return
        self.refresh()
        self._set_status("%s %s = %s（%s）" % (verb, name, value, user_env_location()), "#188038")

    def _check_name(self, name):
        if not name:
            return False
        if not ENV_NAME_RE.match(name):
            self._set_status("变量名只能由字母、数字、下划线组成，且不能以数字开头。", "#D93025")
            return False
        return True

    def _fail(self, title, error):
        self._set_status("%s: %s" % (title, error), "#D93025")
        QMessageBox.warning(self, title, str(error), QMessageBox.Ok)


class _GitConfigPage(QWidget):
    """全局 Git 配置：查看、设置、删除写进 ~/.gitconfig 的键值。"""

    def __init__(self):
        super().__init__()
        self.init_ui()
        self.refresh()

    def init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(15, 15, 15, 10)
        layout.setSpacing(10)

        row = QHBoxLayout()
        for text, slot, primary in (
                ("设置身份", self.set_identity, True),
                ("添加配置项", self.do_add, False),
                ("删除选中", self.do_delete, False),
                ("刷新", self.refresh, False),
                ("下载 Git", self.open_git_download, False)):
            btn = QPushButton(text)
            btn.setFixedHeight(30)
            btn.setCursor(QCursor(Qt.PointingHandCursor))
            btn.setStyleSheet(_primary_btn() if primary else _secondary_btn())
            btn.clicked.connect(slot)
            row.addWidget(btn)
        row.addStretch()
        location = QLabel("保存位置: " + git_global_path())
        location.setStyleSheet("color: #999999; font-family: 'PingFang SC'; font-size: 11px;")
        row.addWidget(location)
        layout.addLayout(row)

        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("搜索配置项或值...")
        self.search_input.setStyleSheet(_lineedit_style())
        self.search_input.textChanged.connect(self.refresh)
        layout.addWidget(self.search_input)

        self.list_widget = QListWidget()
        self.list_widget.setStyleSheet("""
            QListWidget { border: 1px solid #D0D0D0; border-radius: 6px; background: #FAFAFA;
                font-family: "Menlo", "Consolas", monospace; font-size: 12px; color: #333333; }
            QListWidget::item { padding: 4px 8px; }
            QListWidget::item:selected { background: #E8F0FE; color: #1A73E8; }
        """)
        layout.addWidget(self.list_widget)

        self.status_label = QLabel("")
        self.status_label.setStyleSheet("color: #999999; font-family: 'PingFang SC'; font-size: 12px;")
        layout.addWidget(self.status_label)

        self.list_widget.itemDoubleClicked.connect(lambda _i: self.do_edit())

    def _set_status(self, text, color):
        self.status_label.setText(text)
        self.status_label.setStyleSheet("color: %s; font-family: 'PingFang SC'; font-size: 12px;" % color)

    def open_git_download(self):
        QDesktopServices.openUrl(QUrl("https://git-scm.com/downloads"))

    def refresh(self):
        try:
            entries = git_global_list()
        except RuntimeError as e:
            self._entries = []
            self.list_widget.clear()
            self.list_widget.addItem(QListWidgetItem(str(e)))
            self._set_status(str(e), "#D93025")
            return
        self._entries = entries
        keyword = self.search_input.text().strip().lower()
        self.list_widget.clear()
        for key, value in entries:
            if keyword and keyword not in key.lower() and keyword not in value.lower():
                continue
            item = QListWidgetItem("%s = %s" % (key, value))
            item.setData(Qt.UserRole, key)
            self.list_widget.addItem(item)
        if not self.list_widget.count():
            self.list_widget.addItem(QListWidgetItem("全局配置中没有匹配项"))
        self._set_status("共 %d 项配置。双击条目可直接修改。" % len(entries), "#999999")

    def _current_of(self, key):
        value = ""
        for name, raw in self._entries:
            if name == key:
                value = raw
        return value

    def _selected_key(self):
        item = self.list_widget.currentItem()
        return None if item is None else item.data(Qt.UserRole)

    def set_key(self, key):
        current = self._current_of(key)
        value, ok = QInputDialog.getText(self, "设置 %s" % key, "%s 的值:" % key,
                                        QLineEdit.Normal, current)
        if not ok:
            return
        if not value.strip():
            self._set_status("%s 不能为空。" % key, "#D93025")
            return
        if key == "user.email" and "@" not in value:
            answer = QMessageBox.question(
                self, "确认邮箱", "%s 不含 @，看起来不像邮箱地址。\n仍要保存吗？" % value,
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
            if answer != QMessageBox.Yes:
                return
        self._write(key, value)

    def set_identity(self):
        """一次性设置 user.name 和 user.email。"""
        dlg = QDialog(self)
        dlg.setWindowTitle("设置 Git 身份")
        dlg.setFixedWidth(360)
        form = QFormLayout(dlg)
        form.setContentsMargins(16, 16, 16, 12)
        form.setSpacing(10)

        name_edit = QLineEdit(self._current_of("user.name"))
        name_edit.setPlaceholderText("如 Zhang San")
        name_edit.setStyleSheet(_lineedit_style())
        form.addRow("用户名 (user.name)", name_edit)

        email_edit = QLineEdit(self._current_of("user.email"))
        email_edit.setPlaceholderText("如 zhangsan@example.com")
        email_edit.setStyleSheet(_lineedit_style())
        form.addRow("邮箱 (user.email)", email_edit)

        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(dlg.accept)
        buttons.rejected.connect(dlg.reject)
        form.addRow(buttons)

        if dlg.exec_() != QDialog.Accepted:
            return

        name = name_edit.text().strip()
        email = email_edit.text().strip()

        if not name:
            self._set_status("用户名不能为空。", "#D93025")
            return
        if not email:
            self._set_status("邮箱不能为空。", "#D93025")
            return
        if "@" not in email:
            answer = QMessageBox.question(
                self, "确认邮箱", "%s 不含 @，看起来不像邮箱地址。\n仍要保存吗？" % email,
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
            if answer != QMessageBox.Yes:
                return

        try:
            git_global_set("user.name", name)
            git_global_set("user.email", email)
        except RuntimeError as e:
            self._fail("保存失败", e)
            return
        self.refresh()
        self._set_status("已保存 user.name = %s，user.email = %s（%s）"
                         % (name, email, git_global_path()), "#188038")

    def do_add(self):
        key, ok = QInputDialog.getText(self, "添加配置项", "配置项 (如 core.editor):")
        key = key.strip()
        if not ok or not key:
            return
        if not GIT_KEY_RE.match(key):
            self._set_status("配置项格式不对，应形如 core.editor 或 url.<base>.insteadOf。", "#D93025")
            return
        self.set_key(key)

    def do_edit(self):
        key = self._selected_key()
        if not key:
            self._set_status("请先选中一个配置项。", "#D93025")
            return
        self.set_key(key)

    def do_delete(self):
        key = self._selected_key()
        if not key:
            self._set_status("请先选中要删除的配置项。", "#D93025")
            return
        answer = QMessageBox.question(
            self, "删除确认", "从全局配置中删除 %s？\n该文件里所有同名条目都会被移除。" % key,
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        if answer != QMessageBox.Yes:
            return
        try:
            git_global_unset(key)
        except RuntimeError as e:
            self._fail("删除失败", e)
            return
        self.refresh()
        self._set_status("已删除 %s。" % key, "#188038")

    def _write(self, key, value):
        if "\n" in value:
            self._set_status("配置值不能包含换行。", "#D93025")
            return
        try:
            git_global_set(key, value)
        except RuntimeError as e:
            self._fail("保存失败", e)
            return
        self.refresh()
        self._set_status("已保存 %s = %s（%s）" % (key, value, git_global_path()), "#188038")

    def _fail(self, title, error):
        self._set_status("%s: %s" % (title, error), "#D93025")
        QMessageBox.warning(self, title, str(error), QMessageBox.Ok)


class _UnitConvertPage(QWidget):
    """一个换算类别：输入数值和源单位，一次列出该类别下所有单位的结果。"""

    def __init__(self, units, to_base, from_base, default_unit=None):
        super().__init__()
        self._units = units
        self._to_base = to_base
        self._from_base = from_base

        layout = QVBoxLayout(self)
        layout.setContentsMargins(15, 15, 15, 10)
        layout.setSpacing(10)

        row = QHBoxLayout()
        row.addWidget(QLabel("数值:"))
        self.value_input = QLineEdit()
        self.value_input.setPlaceholderText("输入数值...")
        self.value_input.setStyleSheet(_lineedit_style())
        self.value_input.textChanged.connect(self.do_convert)
        row.addWidget(self.value_input, 1)
        self.src_combo = QComboBox()
        self.src_combo.addItems(units)
        if default_unit in units:
            self.src_combo.setCurrentIndex(units.index(default_unit))
        self.src_combo.setStyleSheet(_combo_style())
        self.src_combo.currentIndexChanged.connect(self.do_convert)
        row.addWidget(self.src_combo)
        layout.addLayout(row)

        result_label = QLabel("换算结果")
        result_label.setFont(QFont("PingFang SC", 12, QFont.Bold))
        result_label.setStyleSheet("color: #333333;")
        layout.addWidget(result_label)

        self.result_text = QTextEdit()
        self.result_text.setReadOnly(True)
        self.result_text.setStyleSheet(_output_style())
        layout.addWidget(self.result_text)

        clear_btn = QPushButton("清空")
        clear_btn.setFixedSize(80, 30)
        clear_btn.setCursor(QCursor(Qt.PointingHandCursor))
        clear_btn.setStyleSheet(_secondary_btn())
        clear_btn.clicked.connect(self.do_clear)
        layout.addWidget(clear_btn)

    def do_convert(self):
        raw = self.value_input.text().strip()
        if not raw:
            self.result_text.setPlainText("")
            return
        try:
            val = float(raw)
        except ValueError:
            self.result_text.setPlainText("请输入有效数字")
            return
        total = self._to_base[self.src_combo.currentIndex()](val)
        lines = ["%s %s" % (unit_format(self._from_base[i](total)), unit)
                 for i, unit in enumerate(self._units)]
        self.result_text.setPlainText("\n".join(lines))

    def do_clear(self):
        self.value_input.clear()
        self.result_text.setPlainText("")


class UnitConvertWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("单位转换")
        self.setGeometry(*tool_win_geometry())
        self.setStyleSheet("QMainWindow { background: #FFFFFF; }")
        self.init_ui()

    def init_ui(self):
        tabs = QTabWidget()
        tabs.setStyleSheet(_tab_style())
        for name, units, factors, default_unit in UNIT_CATEGORIES:
            tabs.addTab(_UnitConvertPage(units, *ratio_converters(factors), default_unit), name)
        tabs.addTab(_UnitConvertPage(TEMP_UNITS, *temp_converters()), "温度")
        self.setCentralWidget(tabs)

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Escape:
            self.close()


class RandomWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("随机数生成")
        self.setGeometry(*tool_win_geometry())
        self.setStyleSheet("QMainWindow { background: #FFFFFF; }")
        self.init_ui()

    def init_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)
        layout.setContentsMargins(15, 15, 15, 10)
        layout.setSpacing(12)

        range_layout = QHBoxLayout()
        range_layout.addWidget(QLabel("最小:"))
        self.min_input = QLineEdit("1")
        self.min_input.setStyleSheet(_lineedit_style())
        range_layout.addWidget(self.min_input)
        range_layout.addWidget(QLabel("最大:"))
        self.max_input = QLineEdit("100")
        self.max_input.setStyleSheet(_lineedit_style())
        range_layout.addWidget(self.max_input)
        range_layout.addWidget(QLabel("个数:"))
        self.count_input = QLineEdit("5")
        self.count_input.setStyleSheet(_lineedit_style())
        range_layout.addWidget(self.count_input)
        layout.addLayout(range_layout)

        opt_layout = QHBoxLayout()
        self.repeat_check = QCheckBox("可重复")
        self.repeat_check.setStyleSheet("QCheckBox { font-size: 12px; }")
        opt_layout.addWidget(self.repeat_check)
        opt_layout.addStretch()
        layout.addLayout(opt_layout)

        btn_layout = QHBoxLayout()
        gen_btn = QPushButton("生成")
        gen_btn.setFixedHeight(30)
        gen_btn.setCursor(QCursor(Qt.PointingHandCursor))
        gen_btn.setStyleSheet(_primary_btn())
        gen_btn.clicked.connect(self.do_generate)
        btn_layout.addWidget(gen_btn)
        copy_btn = QPushButton("复制")
        copy_btn.setFixedHeight(30)
        copy_btn.setCursor(QCursor(Qt.PointingHandCursor))
        copy_btn.setStyleSheet(_secondary_btn())
        copy_btn.clicked.connect(self.copy_all)
        btn_layout.addWidget(copy_btn)
        clear_btn = QPushButton("清空")
        clear_btn.setFixedHeight(30)
        clear_btn.setCursor(QCursor(Qt.PointingHandCursor))
        clear_btn.setStyleSheet(_secondary_btn())
        clear_btn.clicked.connect(self.do_clear)
        btn_layout.addWidget(clear_btn)
        btn_layout.addStretch()
        layout.addLayout(btn_layout)

        self.result_text = QTextEdit()
        self.result_text.setReadOnly(True)
        self.result_text.setStyleSheet(_output_style())
        layout.addWidget(self.result_text)

    def do_generate(self):
        try:
            lo = int(self.min_input.text().strip())
            hi = int(self.max_input.text().strip())
            count = int(self.count_input.text().strip())
        except ValueError:
            self.result_text.setPlainText("请输入有效整数")
            return
        if lo > hi:
            lo, hi = hi, lo
        if count < 1:
            count = 1
        count = min(count, 10000)
        if self.repeat_check.isChecked():
            nums = [random.randint(lo, hi) for _ in range(count)]
        else:
            span = hi - lo + 1
            if count > span:
                self.result_text.setPlainText(f"不重复个数超出范围（最多 {span} 个）")
                return
            nums = random.sample(range(lo, hi + 1), count)
        self.result_text.setPlainText(', '.join(str(n) for n in nums))

    def copy_all(self):
        text = self.result_text.toPlainText()
        if text:
            QApplication.clipboard().setText(text)

    def do_clear(self):
        self.result_text.setPlainText("")

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Escape:
            self.close()


class MatrixRainOverlay(QWidget):
    """全屏黑客帝国代码雨覆盖层，置顶并覆盖菜单栏；ESC 或双击任意处关闭。"""

    def __init__(self, on_close=None):
        super().__init__()
        self._on_close = on_close
        self._canvas = None
        self._drops = []
        self._cols = 0
        self._rows = 0
        self._cw = 18
        self._ch = 22
        self._chars = ["0", "1"]
        self._font = QFont("Menlo", 15)
        self._font.setStyleHint(QFont.Monospace)
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self.setAttribute(Qt.WA_DeleteOnClose, False)
        self.setFocusPolicy(Qt.StrongFocus)
        self._timer = QTimer(self)
        self._timer.setInterval(50)
        self._timer.timeout.connect(self._step)

    def start(self):
        screen = QApplication.primaryScreen().geometry()
        self.setGeometry(screen)
        self._rebuild_canvas()
        self.show()
        self.raise_()
        self.activateWindow()
        self.setFocus()
        if platform.system() == "Darwin" and QApplication.platformName() == "cocoa":
            try:
                _mac_cover_menu_bar(self)
            except Exception:
                pass
        self._timer.start()

    def stop(self):
        self._timer.stop()
        self.hide()

    def _rebuild_canvas(self):
        w = max(self.width(), 1)
        h = max(self.height(), 1)
        self._canvas = QPixmap(w, h)
        p = QPainter(self._canvas)
        p.fillRect(self._canvas.rect(), QColor(0, 0, 0))
        p.end()
        self._cols = w // self._cw + 1
        self._rows = h // self._ch + 1
        self._drops = [random.randint(0, self._rows) for _ in range(self._cols)]

    def resizeEvent(self, e):
        if self._canvas is not None:
            self._rebuild_canvas()

    def _step(self):
        if self._canvas is None:
            return
        p = QPainter(self._canvas)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(0, 0, 0, 40))
        p.drawRect(self._canvas.rect())
        p.setFont(self._font)
        for i in range(self._cols):
            ch = random.choice(self._chars)
            x = i * self._cw
            y = self._drops[i] * self._ch
            p.setPen(QColor(180, 255, 180))
            p.drawText(x, y, ch)
            self._drops[i] += 1
            if y > self.height() and random.random() > 0.975:
                self._drops[i] = random.randint(0, 2)
        p.end()
        self.update()

    def paintEvent(self, e):
        if self._canvas is None:
            return
        p = QPainter(self)
        p.drawPixmap(0, 0, self._canvas)
        p.end()

    def keyPressEvent(self, e):
        if e.key() == Qt.Key_Escape:
            self._dismiss()
        else:
            super().keyPressEvent(e)

    def mouseDoubleClickEvent(self, e):
        if e.button() == Qt.LeftButton:
            self._dismiss()

    def _dismiss(self):
        self._timer.stop()
        if self._on_close:
            self._on_close()
        self.hide()


COMMAND_ITEMS = [
    # ---------- Docker ----------
    ("docker login", "登录 Docker Hub / 私有仓库", "Docker"),
    ("docker login -u 用户名 registry.example.com", "登录指定私有仓库", "Docker"),
    ("docker logout", "退出仓库登录并清除凭据", "Docker"),
    ("docker search nginx", "在 Docker Hub 搜索镜像", "Docker"),
    ("docker info", "查看引擎信息（含已登录仓库地址）", "Docker"),
    ("docker version", "查看客户端与服务端版本", "Docker"),
    ("docker ps", "查看运行中的容器", "Docker"),
    ("docker ps -a", "查看所有容器（含已停止）", "Docker"),
    ("docker images", "列出本地镜像", "Docker"),
    ("docker pull nginx", "拉取镜像", "Docker"),
    ("docker run -d --name web -p 8080:80 nginx", "后台启动容器并映射端口", "Docker"),
    ("docker exec -it 容器ID bash", "进入容器交互式 shell", "Docker"),
    ("docker logs -f 容器ID", "实时查看容器日志", "Docker"),
    ("docker stop 容器ID", "停止容器", "Docker"),
    ("docker rm 容器ID", "删除容器", "Docker"),
    ("docker rmi 镜像名", "删除镜像", "Docker"),
    ("docker build -t myimage .", "用当前目录 Dockerfile 构建镜像", "Docker"),
    ("docker compose up -d", "后台启动 compose 编排的服务", "Docker"),
    ("docker compose down", "停止并移除 compose 服务", "Docker"),
    ("docker compose ps", "查看 compose 服务状态", "Docker"),
    ("docker inspect 容器ID", "查看容器详细配置（JSON）", "Docker"),
    ("docker network ls", "列出 Docker 网络", "Docker"),
    ("docker volume ls", "列出数据卷", "Docker"),
    ("docker system df", "查看 Docker 磁盘占用", "Docker"),
    ("docker system prune -a", "清理未使用的镜像/容器/网络", "Docker"),
    ("docker cp 容器ID:/path ./local", "从容器复制文件到主机", "Docker"),
    ("docker run -v /data:/data -e KEY=val 镜像", "挂载卷并传入环境变量启动", "Docker"),
    ("docker stats", "实时查看各容器 CPU/内存", "Docker"),
    ("docker stats 容器ID", "查看指定容器资源占用", "Docker"),
    ("docker compose logs -f", "跟踪 compose 服务日志", "Docker"),
    ("docker compose build", "重新构建 compose 服务镜像", "Docker"),
    ("docker start 容器ID", "启动已停止的容器", "Docker"),
    ("docker restart 容器ID", "重启容器", "Docker"),
    ("docker tag 镜像 仓库/名:tag", "给镜像打标签准备推送", "Docker"),
    ("docker push 仓库/名:tag", "推送镜像到远程仓库", "Docker"),
    ("docker save -o a.tar 镜像", "把镜像导出为 tar 包", "Docker"),
    ("docker load -i a.tar", "从 tar 包导入镜像", "Docker"),
    ("docker commit 容器ID 新镜像", "把容器当前状态保存为镜像", "Docker"),
    ("docker history 镜像", "查看镜像各层构建历史", "Docker"),
    ("docker attach 容器ID", "附着到容器主进程终端", "Docker"),
    # ---------- Linux ----------
    ("ls -lh", "以易读大小列出文件", "Linux"),
    ("cd /var/log", "切换目录", "Linux"),
    ("pwd", "显示当前工作目录", "Linux"),
    ("cp -r src dst", "递归复制目录", "Linux"),
    ("mv old new", "移动 / 重命名", "Linux"),
    ("rm -rf dir", "递归强制删除（危险）", "Linux"),
    ("mkdir -p a/b/c", "递归创建多级目录", "Linux"),
    ("cat file", "查看文件内容", "Linux"),
    ("less file", "分页查看文件", "Linux"),
    ("tail -f app.log", "实时跟踪日志末尾", "Linux"),
    ("head -n 20 file", "查看文件前 20 行", "Linux"),
    ("grep -rn \"text\" .", "递归搜索文本并显示行号", "Linux"),
    ("find . -name \"*.log\"", "按名称查找文件", "Linux"),
    ("chmod +x script.sh", "赋予执行权限", "Linux"),
    ("chown user:group file", "修改属主属组", "Linux"),
    ("sudo -i", "以 root 身份进入登录 shell", "Linux"),
    ("sudo -s", "切到 root 但沿用当前环境变量", "Linux"),
    ("su -", "切到 root 并加载 root 的环境", "Linux"),
    ("su - 用户名", "切换到其他用户并加载其环境", "Linux"),
    ("sudo !!", "用 sudo 重新执行上一条命令", "Linux"),
    ("sudo -u 用户名 命令", "以指定用户身份执行一条命令", "Linux"),
    ("sudo -l", "查看当前用户能 sudo 哪些命令", "Linux"),
    ("visudo", "安全地编辑 sudoers 授权文件", "Linux"),
    ("whoami", "查看当前是哪个用户", "Linux"),
    ("id", "查看当前用户的 UID/GID 和所属组", "Linux"),
    ("passwd", "改当前用户密码（root 下可改任何人）", "Linux"),
    ("exit 或 Ctrl+D", "退出 root / 当前 shell", "Linux"),
    ("ps aux | grep nginx", "查找指定进程", "Linux"),
    ("top", "实时查看进程与资源占用", "Linux"),
    ("df -h", "查看磁盘空间使用", "Linux"),
    ("du -sh dir", "查看目录总大小", "Linux"),
    ("free -h", "查看内存使用", "Linux"),
    ("systemctl status nginx", "查看服务状态", "Linux"),
    ("systemctl restart nginx", "重启服务", "Linux"),
    ("journalctl -u nginx -f", "跟踪某服务日志", "Linux"),
    ("ss -tulpn", "查看监听端口与进程", "Linux"),
    ("sudo ufw status verbose", "查看 ufw 防火墙规则", "Linux"),
    ("sudo ufw status numbered", "带编号查看，方便按编号删", "Linux"),
    ("sudo ufw allow 8080/tcp", "开放 8080 端口", "Linux"),
    ("sudo ufw allow from 192.168.1.0/24 to any port 22 proto tcp", "只给某网段开放 22", "Linux"),
    ("sudo ufw delete allow 8080/tcp", "删除对应的放行规则", "Linux"),
    ("sudo ufw delete 3", "按编号删除规则（先 status numbered）", "Linux"),
    ("sudo ufw enable", "启用 ufw（开机自启）", "Linux"),
    ("sudo ufw disable", "临时关闭 ufw", "Linux"),
    ("sudo ufw reload", "改完规则后重载", "Linux"),
    ("sudo firewall-cmd --add-port=8080/tcp --permanent", "firewalld 永久开放端口", "Linux"),
    ("sudo firewall-cmd --remove-port=8080/tcp --permanent", "firewalld 永久关闭端口", "Linux"),
    ("sudo firewall-cmd --reload", "firewalld 重载，--permanent 才生效", "Linux"),
    ("sudo firewall-cmd --list-all", "查看当前区域的规则", "Linux"),
    ("sudo iptables -L -n -v", "查看 iptables 规则和包计数", "Linux"),
    ("sudo iptables -A INPUT -p tcp --dport 8080 -j ACCEPT", "放行 8080 入站", "Linux"),
    ("sudo iptables -D INPUT -p tcp --dport 8080 -j ACCEPT", "删除那条放行规则", "Linux"),
    ("sudo iptables-save | sudo tee /etc/iptables/rules.v4", "保存 iptables 规则，重启不丢", "Linux"),
    ("sudo nft list ruleset", "查看 nftables 规则（新版默认后端）", "Linux"),
    ("nc -zv host 8080", "测试目标端口通不通", "Linux"),
    ("nc -l 8080", "本地监听端口，做连通性测试", "Linux"),
    ("tar -czf a.tar.gz dir/", "打包压缩目录", "Linux"),
    ("tar -xzf a.tar.gz", "解压 tar.gz", "Linux"),
    ("kill -9 PID", "强制结束进程", "Linux"),
    ("nohup cmd &", "后台运行且退出终端不中断", "Linux"),
    ("rm 文件.txt", "删除单个文件", "Linux"),
    ("rm -f 文件.txt", "强制删除文件，不存在也不报错", "Linux"),
    ("rm -i 文件.txt", "删除前逐个确认", "Linux"),
    ("rm *.log", "删除当前目录所有 .log 文件", "Linux"),
    ("rm -r 目录/", "递归删除目录及其内容", "Linux"),
    ("rm -rf ./目录/*", "清空目录内容但保留目录本身（危险）", "Linux"),
    ("rmdir 空目录", "删除空目录", "Linux"),
    ("find . -name \"*.tmp\" -delete", "按名称批量删除匹配文件", "Linux"),
    ("unlink 文件.txt", "删除单个文件（底层系统调用）", "Linux"),
    ("nano 文件.txt", "用 nano 打开 / 新建文件", "Linux"),
    ("nano +65 文件.txt", "打开并跳转到第 65 行", "Linux"),
    ("nano -m 文件.txt", "保存时不自动折行", "Linux"),
    ("nano -B 文件.txt", "保存时生成 .bak 备份", "Linux"),
    ("Ctrl+O 回车", "nano 保存（写入）文件", "Linux"),
    ("Ctrl+X", "nano 退出", "Linux"),
    ("Ctrl+K", "nano 剪切（删除）当前行", "Linux"),
    ("Ctrl+U", "nano 粘贴刚剪切的内容", "Linux"),
    ("Ctrl+W", "nano 搜索文本", "Linux"),
    ("Ctrl+\\ (或 Ctrl+R)", "nano 查找并替换", "Linux"),
    ("Ctrl+A / Ctrl+E", "nano 跳到行首 / 行尾", "Linux"),
    ("Ctrl+D", "nano 删除光标处字符", "Linux"),
    ("Ctrl+_ (或 Ctrl+3)", "nano 跳转到指定行号", "Linux"),
    ("Ctrl+J", "nano 切换自动换行", "Linux"),
    ("Ctrl+G", "nano 查看帮助", "Linux"),
    ("Alt+U / Alt+E", "nano 撤销 / 重做", "Linux"),
    ("pkill -f nginx", "按名称结束进程", "Linux"),
    ("killall 进程名", "结束同名所有进程", "Linux"),
    ("lsof -i :8080", "查看占用 8080 端口的进程", "Linux"),
    ("fuser -k 8080/tcp", "结束占用该端口的进程", "Linux"),
    ("ln -s 目标路径 链接名", "创建软链接", "Linux"),
    ("crontab -l", "列出当前用户的定时任务", "Linux"),
    ("crontab -e", "编辑当前用户的定时任务", "Linux"),
    ("sed -i 's/foo/bar/g' f.txt", "原地批量替换文本", "Linux"),
    ("awk '{print $1}' f.txt", "按列提取文本", "Linux"),
    ("sort f.txt | uniq -c", "排序并统计每行出现次数", "Linux"),
    ("cut -d: -f1 /etc/passwd", "按分隔符取字段", "Linux"),
    ("zip -r a.zip 目录/", "递归压缩为 zip", "Linux"),
    ("unzip a.zip -d 目标目录", "解压 zip 到指定目录", "Linux"),
    ("source ~/.bashrc", "重新加载 shell 配置", "Linux"),
    ("uname -a", "查看内核与系统信息", "Linux"),
    ("env | grep PATH", "查看环境变量", "Linux"),
    ("chmod 755 目录/", "设置目录权限 rwxr-xr-x", "Linux"),
    ("history", "查看命令历史", "Linux"),
    ("which python3", "查看命令所在路径", "Linux"),
    ("echo \"文本\" >> f.txt", "追加内容到文件末尾", "Linux"),
    ("touch f.txt", "新建空文件 / 更新修改时间", "Linux"),
    ("stat f.txt", "查看大小、权限和三个时间戳", "Linux"),
    ("file f.txt", "查看文件真实类型", "Linux"),
    ("wc -l f.txt", "统计行数（-w 词数 / -c 字节）", "Linux"),
    ("tree -L 2", "树形查看两层目录结构", "Linux"),
    ("diff a.txt b.txt", "比较两个文件的差异", "Linux"),
    ("cp -a src/ dst/", "递归复制并保留权限与时间", "Linux"),
    ("readlink -f 链接名", "查看软链接指向的真实路径", "Linux"),
    ("split -l 1000 big.log part_", "按行数切分大文件", "Linux"),
    ("cmd | tee f.log", "输出到屏幕的同时写入文件", "Linux"),
    ("rsync -av src/ user@host:/path/", "增量同步目录，只传改动部分", "Linux"),
    ("find . -name \"*.log\" -print0 | xargs -0 rm", "按名称查找并批量删除", "Linux"),
    # ---------- SSH ----------
    ("ssh user@host", "远程登录", "SSH"),
    ("ssh root@host", "以 root 直接登录（多数发行版默认禁止）", "SSH"),
    ("ssh -p 2222 user@host", "指定端口登录", "SSH"),
    ("ssh user@host \"命令\"", "远程执行一条命令后退出", "SSH"),
    ("ssh-keygen -t ed25519 -C \"邮箱\"", "生成 ed25519 密钥对", "SSH"),
    ("ssh-copy-id user@host", "把公钥装到远程，之后免密登录", "SSH"),
    ("ssh-add ~/.ssh/id_ed25519", "把私钥交给 ssh-agent 管理", "SSH"),
    ("ssh -v user@host", "打印握手过程，排查连不上", "SSH"),
    ("ssh -L 8080:localhost:80 user@host", "本地端口转发（本地 8080 → 远端 80）", "SSH"),
    ("ssh -R 8080:localhost:80 user@host", "远程端口转发（远端 8080 → 本地 80）", "SSH"),
    ("ssh -D 1080 user@host", "开一个 SOCKS5 代理", "SSH"),
    ("ssh -J 跳板机 user@内网主机", "经跳板机连内网机器", "SSH"),
    ("scp file user@host:/path", "远程复制文件", "SSH"),
    ("scp -r 目录/ user@host:/path", "递归复制整个目录", "SSH"),
    ("sftp user@host", "交互式传输文件（get / put）", "SSH"),
    ("cat ~/.ssh/known_hosts", "查看已信任的主机指纹", "SSH"),
    ("ssh-keygen -R host", "删掉某主机的旧指纹（重装后报错时用）", "SSH"),
    # ---------- Vim ----------
    ("vim f.txt", "打开或新建文件", "Vim"),
    ("vim +65 f.txt", "打开并跳到第 65 行", "Vim"),
    ("vim -R f.txt", "只读方式打开", "Vim"),
    ("i", "在光标前插入", "Vim"),
    ("a", "在光标后插入", "Vim"),
    ("o / O", "在下方 / 上方新开一行插入", "Vim"),
    ("Esc", "回到普通模式", "Vim"),
    ("v / V / Ctrl+V", "选字符 / 选整行 / 列块选择", "Vim"),
    (":w", "保存", "Vim"),
    (":wq 或 ZZ", "保存并退出", "Vim"),
    (":q", "退出（没改动时）", "Vim"),
    (":q!", "放弃改动强制退出", "Vim"),
    (":w !sudo tee %", "没权限时用 sudo 保存", "Vim"),
    ("gg / G", "跳到文件开头 / 末尾", "Vim"),
    ("65G 或 :65", "跳到第 65 行", "Vim"),
    ("0 / $", "跳到行首 / 行尾", "Vim"),
    ("w / b", "按词向前 / 向后跳", "Vim"),
    ("Ctrl+f / Ctrl+b", "向下一页 / 上一页", "Vim"),
    ("%", "在成对括号间跳转", "Vim"),
    ("dd", "删除当前行", "Vim"),
    ("5dd", "删除 5 行", "Vim"),
    ("yy / 5yy", "复制当前行 / 5 行", "Vim"),
    ("p / P", "粘贴到下一行 / 上一行", "Vim"),
    ("x / r", "删除光标字符 / 替换为另一个字符", "Vim"),
    ("u / Ctrl+r", "撤销 / 重做", "Vim"),
    (">> / <<", "当前行缩进 / 反缩进", "Vim"),
    ("J", "把下一行接到当前行末尾", "Vim"),
    ("/关键字", "向下搜索", "Vim"),
    ("?关键字", "向上搜索", "Vim"),
    ("n / N", "跳到下一个 / 上一个匹配", "Vim"),
    (":%s/旧/新/g", "全文替换", "Vim"),
    (":%s/旧/新/gc", "全文替换并逐个确认", "Vim"),
    (":noh", "取消搜索高亮", "Vim"),
    (":set nu / :set nonu", "显示 / 关闭行号", "Vim"),
    (":set paste", "粘贴前关闭自动缩进，避免阶梯", "Vim"),
    (":sp 文件", "上下分屏打开另一个文件", "Vim"),
    (":vsp 文件", "左右分屏打开另一个文件", "Vim"),
    ("Ctrl+w w", "在分屏窗口之间切换", "Vim"),
    (":e 文件", "在当前窗口编辑另一个文件", "Vim"),
    # ---------- Windows ----------
    ("ipconfig /all", "查看完整网络配置", "Windows"),
    ("ping 8.8.8.8", "测试网络连通", "Windows"),
    ("tracert baidu.com", "路由追踪", "Windows"),
    ("netstat -ano", "查看所有连接与监听端口（含 PID）", "Windows"),
    ("netstat -ano | findstr :8080", "查 8080 端口被哪个 PID 占用", "Windows"),
    ("netsh advfirewall show allprofiles state", "查看防火墙是否开启", "Windows"),
    ("netsh advfirewall set allprofiles state on", "打开所有配置文件的防火墙（管理员）", "Windows"),
    ("netsh advfirewall firewall add rule name=\"开放8080\" dir=in action=allow protocol=TCP localport=8080", "放行入站端口（管理员）", "Windows"),
    ("netsh advfirewall firewall delete rule name=\"开放8080\"", "删除这条放行规则（管理员）", "Windows"),
    ("New-NetFirewallRule -DisplayName 开放8080 -Direction Inbound -LocalPort 8080 -Protocol TCP -Action Allow", "PowerShell 加入站放行（管理员）", "Windows"),
    ("Remove-NetFirewallRule -DisplayName 开放8080", "PowerShell 删除该规则（管理员）", "Windows"),
    ("netsh interface portproxy show all", "查看已有的端口转发规则", "Windows"),
    ("netsh interface portproxy add v4tov4 listenport=8080 connectport=80 connectaddress=127.0.0.1", "把 8080 转发到本机 80（管理员）", "Windows"),
    ("tasklist", "列出运行中的进程", "Windows"),
    ("taskkill /PID 1234 /F", "强制结束指定进程", "Windows"),
    ("systeminfo", "查看系统详细信息", "Windows"),
    ("sfc /scannow", "扫描并修复系统文件（管理员）", "Windows"),
    ("chkdsk C: /f", "检查并修复磁盘（管理员）", "Windows"),
    ("shutdown /s /t 0", "立即关机", "Windows"),
    ("shutdown /r /t 0", "立即重启", "Windows"),
    ("nslookup baidu.com", "DNS 查询", "Windows"),
    ("route print", "查看路由表", "Windows"),
    ("dir", "列出目录内容（cmd）", "Windows"),
    ("Get-Process", "查看进程（PowerShell）", "Windows"),
    ("Get-Service", "查看服务（PowerShell）", "Windows"),
    ("Get-NetIPAddress", "查看 IP 地址（PowerShell）", "Windows"),
    ("Get-CimInstance Win32_OperatingSystem", "查看操作系统信息（PowerShell）", "Windows"),
    ("Set-ExecutionPolicy RemoteSigned", "允许运行脚本（管理员，PowerShell）", "Windows"),
    ("winget install 包名", "用 winget 安装软件", "Windows"),
    ("Get-ChildItem", "列出目录内容（PowerShell 版 dir）", "Windows"),
    ("New-Item -ItemType Directory 名", "新建文件夹（PowerShell）", "Windows"),
    ("Remove-Item -Recurse -Force 路径", "递归强制删除（PowerShell，危险）", "Windows"),
    ("Select-String \"text\" *.log", "在文件中搜索文本（PowerShell 版 grep）", "Windows"),
    ("Stop-Process -Name firefox -Force", "按名称强制结束进程（PowerShell）", "Windows"),
    ("Test-NetConnection 1.1.1.1 -Port 443", "测试主机端口连通（PowerShell）", "Windows"),
    ("Resolve-DnsName baidu.com", "DNS 解析（PowerShell）", "Windows"),
    ("Get-Service | Where Status -eq 'Running'", "列出正在运行的服务（PowerShell）", "Windows"),
    ("DISM /Online /Cleanup-Image /RestoreHealth", "修复系统镜像（管理员）", "Windows"),
    ("schtasks /create /tn 任务 /tr cmd /sc daily /st 09:00", "创建每日计划任务", "Windows"),
    ("reg query HKCU\\Software", "查询注册表项", "Windows"),
    ("gpupdate /force", "强制刷新组策略", "Windows"),
    ("wsl --install", "安装 Windows Subsystem for Linux", "Windows"),
    ("powercfg /batteryreport", "生成电池健康报告", "Windows"),
    ("net user", "查看本机用户列表", "Windows"),
    # ---------- Git ----------
    ("git config --global user.name \"你的名字\"", "设置全局提交名字", "Git"),
    ("git config --global user.email \"you@example.com\"", "设置全局提交邮箱", "Git"),
    ("git config --global --list", "查看全部全局配置", "Git"),
    ("git config --global user.name", "只看全局提交名字", "Git"),
    ("git init", "初始化仓库", "Git"),
    ("git clone <url>", "克隆远程仓库", "Git"),
    ("git status", "查看工作区状态", "Git"),
    ("git add .", "暂存所有改动", "Git"),
    ("git commit -m \"msg\"", "提交改动", "Git"),
    ("git log --oneline --graph", "简洁查看提交历史", "Git"),
    ("git diff", "查看未暂存的差异", "Git"),
    ("git branch", "列出本地分支", "Git"),
    ("git checkout -b feature", "新建并切换到分支", "Git"),
    ("git switch main", "切换分支（新语法）", "Git"),
    ("git merge feature", "合并分支到当前分支", "Git"),
    ("git pull", "拉取并合并远程更新", "Git"),
    ("git push origin main", "推送到远程", "Git"),
    ("git stash", "暂存当前未提交改动", "Git"),
    ("git stash pop", "恢复最近一次暂存", "Git"),
    ("git reset --soft HEAD~1", "撤销上次提交但保留改动", "Git"),
    ("git reset --hard HEAD", "丢弃工作区改动（危险）", "Git"),
    ("git revert <commitID>", "生成一次反做提交", "Git"),
    ("git remote -v", "查看远程仓库地址", "Git"),
    ("git tag -a v1.0 -m \"note\"", "打一个带说明的标签", "Git"),
    ("git rebase -i HEAD~3", "交互式改写最近 3 次提交", "Git"),
    ("git commit --amend -m \"新信息\"", "修改上一次提交", "Git"),
    ("git add -p", "分块（逐段）暂存改动", "Git"),
    ("git cherry-pick <commitID>", "把某次提交应用到当前分支", "Git"),
    ("git restore 文件", "丢弃工作区某文件的改动", "Git"),
    ("git restore --staged 文件", "把已暂存文件退回工作区", "Git"),
    ("git clean -fd", "删除未跟踪的文件和目录（危险）", "Git"),
    ("git push -u origin 分支", "首次推送并设置上游跟踪", "Git"),
    ("git push --force-with-lease", "较安全的强制推送", "Git"),
    ("git branch -d 分支", "删除已合并的分支", "Git"),
    ("git branch -D 分支", "强制删除分支", "Git"),
    ("git fetch --all", "拉取所有远程的更新（不合并）", "Git"),
    ("git blame 文件", "逐行查看代码最后修改者", "Git"),
    ("git shortlog -sn", "统计各作者提交数", "Git"),
    ("git stash list", "查看暂存记录列表", "Git"),
    ("git push origin --delete 分支", "删除远程分支", "Git"),
    # ---------- ADB ----------
    ("adb devices", "列出已连接设备（序列号与状态）", "ADB"),
    ("adb devices -l", "列出设备型号、传输方式等详细信息", "ADB"),
    ("adb -s 序列号 shell", "多设备时指定某台设备执行命令", "ADB"),
    ("adb connect 192.168.1.100:5555", "无线连接已开启 tcpip 调试的设备", "ADB"),
    ("adb disconnect 192.168.1.100:5555", "断开无线调试连接", "ADB"),
    ("adb tcpip 5555", "把 USB 连接切到无线调试端口 5555", "ADB"),
    ("adb pair 192.168.1.100:37000", "Android 11+ 无线调试配对（随后输入配对码）", "ADB"),
    ("adb kill-server", "结束 adb 服务进程（设备掉线时先试它）", "ADB"),
    ("adb start-server", "启动 adb 服务进程", "ADB"),
    ("adb root", "以 root 身份重启 adbd（需可调试系统镜像）", "ADB"),
    ("adb remount", "重新挂载 /system 为可写", "ADB"),
    ("adb reboot", "重启设备", "ADB"),
    ("adb reboot bootloader", "重启到 bootloader / fastboot 模式", "ADB"),
    ("adb reboot recovery", "重启到 recovery 模式", "ADB"),
    ("adb install app.apk", "安装 APK", "ADB"),
    ("adb install -r app.apk", "覆盖安装（保留原有数据）", "ADB"),
    ("adb install -d app.apk", "允许降级安装", "ADB"),
    ("adb install -g app.apk", "安装并授予全部运行时权限", "ADB"),
    ("adb uninstall com.example.app", "卸载应用", "ADB"),
    ("adb uninstall -k com.example.app", "卸载但保留数据与缓存", "ADB"),
    ("adb shell pm list packages", "列出所有已安装应用的包名", "ADB"),
    ('adb shell pm list packages -3', "只列第三方应用", "ADB"),
    ('adb shell pm list packages -s', "只列系统应用", "ADB"),
    ('adb shell pm list packages | grep 关键字', "按关键字过滤包名", "ADB"),
    ("adb shell pm path com.example.app", "查看应用 APK 的实际路径", "ADB"),
    ("adb shell dumpsys package com.example.app", "查看版本号、权限、Activity 等详情", "ADB"),
    ("adb shell pm clear com.example.app", "清除应用数据（相当于恢复出厂设置该应用）", "ADB"),
    ("adb shell am force-stop com.example.app", "强制停止应用", "ADB"),
    ("adb shell am start -n com.example.app/.MainActivity", "启动指定 Activity", "ADB"),
    ('adb shell am start -a android.intent.action.VIEW -d "https://example.com"', "用默认浏览器打开链接", "ADB"),
    ("adb shell monkey -p com.example.app -v 500", "对该应用做 500 次随机操作压测", "ADB"),
    ("adb logcat", "实时输出全部日志", "ADB"),
    ("adb logcat -c", "清空日志缓冲区", "ADB"),
    ("adb logcat -s TAG", "只看指定 TAG 的日志", "ADB"),
    ("adb logcat -v time > log.txt", "带时间戳把日志写到电脑文件", "ADB"),
    ("adb logcat | grep 关键字", "按关键字过滤日志", "ADB"),
    ('adb shell dumpsys window | grep mCurrentFocus', "查看当前前台 Activity / 窗口", "ADB"),
    ("adb bugreport", "生成完整诊断报告 zip（体积较大）", "ADB"),
    ('adb exec-out screencap -p > screen.png', "直接截图存到电脑（推荐，不会损坏 PNG）", "ADB"),
    ("adb shell screencap -p /sdcard/s.png", "在设备上截图", "ADB"),
    ("adb pull /sdcard/s.png ~/Desktop", "把设备上的文件拉到电脑", "ADB"),
    ("adb push local.txt /sdcard/", "把电脑文件推送到设备", "ADB"),
    ("adb shell screenrecord /sdcard/r.mp4", "录屏（默认最长 180 秒）", "ADB"),
    ("adb shell screenrecord --time-limit 30 /sdcard/r.mp4", "录制 30 秒屏幕", "ADB"),
    ('adb shell input text "hello"', "向当前焦点输入框输入文本", "ADB"),
    ("adb shell input keyevent 3", "按键事件：3=Home，4=返回，26=电源", "ADB"),
    ("adb shell input tap 500 1000", "在屏幕坐标处点击", "ADB"),
    ("adb shell input swipe 500 1500 500 500 300", "滑动：起点、终点、时长（毫秒）", "ADB"),
    ("adb shell getprop ro.product.model", "查看设备型号", "ADB"),
    ("adb shell getprop ro.build.version.release", "查看 Android 版本", "ADB"),
    ("adb shell wm size", "查看屏幕分辨率", "ADB"),
    ("adb shell wm density", "查看屏幕密度", "ADB"),
    ("adb shell dumpsys battery", "查看电量与充电状态", "ADB"),
    ("adb shell dumpsys meminfo com.example.app", "查看应用内存占用", "ADB"),
    ("adb shell df -h", "查看设备存储空间", "ADB"),
    ("adb forward tcp:8080 tcp:8080", "端口转发：电脑 8080 → 设备 8080", "ADB"),
    ("adb reverse tcp:8080 tcp:8080", "反向转发：设备 8080 → 电脑 8080（真机调本地接口）", "ADB"),
    # ---------- Nginx ----------
    ("nginx -t", "检查配置文件语法（改完配置先跑这个再 reload）", "Nginx"),
    ("nginx -T", "打印合并 include 后的完整生效配置", "Nginx"),
    ("nginx -s reload", "平滑重载配置，不断已有连接", "Nginx"),
    ("nginx -s quit", "优雅退出：处理完现有请求再停", "Nginx"),
    ("nginx -s stop", "立即停止", "Nginx"),
    ("nginx -s reopen", "重开日志文件（日志轮转后执行）", "Nginx"),
    ("nginx -v", "查看版本号", "Nginx"),
    ("nginx -V", "查看版本 + 编译参数与已装模块", "Nginx"),
    ("nginx -c /etc/nginx/nginx.conf", "指定配置文件启动", "Nginx"),
    ("systemctl reload nginx", "systemd 平滑重载", "Nginx"),
    ("systemctl restart nginx", "重启服务（会断开现有连接）", "Nginx"),
    ("systemctl status nginx", "查看运行状态与最近日志", "Nginx"),
    ("tail -f /var/log/nginx/access.log", "实时看访问日志", "Nginx"),
    ("tail -f /var/log/nginx/error.log", "实时看错误日志（502/504 先看它）", "Nginx"),
    ("awk '{print $1}' access.log | sort | uniq -c | sort -r | head -10", "统计访问量前十的客户端 IP", "Nginx"),
    ("awk '$9==404' access.log | wc -l", "统计 404 请求条数", "Nginx"),
    ("ss -lntp | grep -E ':(80|443)'", "确认 80/443 端口是否真的在监听", "Nginx"),
    ("ps -ef | grep nginx", "查看 master / worker 进程", "Nginx"),
    ("proxy_pass http://127.0.0.1:8080;", "反向代理到本地后端服务", "Nginx"),
    ("proxy_set_header Host $host;", "转发原始域名（后端拼跳转地址时必须）", "Nginx"),
    ("proxy_set_header X-Real-IP $remote_addr;", "把真实客户端 IP 传给后端", "Nginx"),
    ("proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;", "追加代理链上的客户端 IP", "Nginx"),
    ("proxy_set_header X-Forwarded-Proto $scheme;", "告诉后端原始协议是 http 还是 https", "Nginx"),
    ("proxy_read_timeout 60s;", "后端响应超时，慢接口调大（默认 60s）", "Nginx"),
    ("client_max_body_size 100m;", "放开上传体积限制（默认只有 1m）", "Nginx"),
    ("try_files $uri $uri/ /index.html;", "SPA 前端路由回退到 index.html", "Nginx"),
    ("return 301 https://$host$request_uri;", "全站 301 跳到 HTTPS", "Nginx"),
    ("rewrite ^/old/(.*)$ /new/$1 permanent;", "路径重写并 301 到新地址", "Nginx"),
    ("gzip on; gzip_types text/css application/javascript application/json;", "开 gzip 并指定要压缩的类型", "Nginx"),
    ("limit_req_zone $binary_remote_addr zone=api:10m rate=10r/s;", "按客户端 IP 声明限流区（放在 http 块）", "Nginx"),
    ("limit_req zone=api burst=20 nodelay;", "在 location 里启用限流", "Nginx"),
    ("ssl_certificate /etc/nginx/ssl/fullchain.pem;", "HTTPS 证书链", "Nginx"),
    ("ssl_certificate_key /etc/nginx/ssl/privkey.pem;", "HTTPS 私钥", "Nginx"),
    ("nginx.exe -s reload", "Windows 下平滑重载", "Nginx"),
    ("tasklist | findstr nginx", "Windows 下查看 nginx 进程", "Nginx"),
]

COMMAND_CAT_COLORS = {
    "Docker": "#1D63ED",
    "Linux": "#E8590C",
    "Windows": "#1A7F37",
    "Git": "#D81E06",
    "ADB": "#0C9A55",
    "Nginx": "#0B7A45",
    "SSH": "#6950C8",
    "Vim": "#00838F",
}


class CommandRow(QWidget):
    def __init__(self, cmd, desc, cat, on_copy):
        super().__init__()
        self._cmd = cmd
        self._on_copy = on_copy
        self.setObjectName("cmdRow")
        self.setCursor(QCursor(Qt.PointingHandCursor))
        self.setMinimumHeight(46)

        outer = QHBoxLayout(self)
        outer.setContentsMargins(12, 6, 12, 6)
        outer.setSpacing(10)

        text_box = QVBoxLayout()
        text_box.setSpacing(2)
        cmd_label = QLabel(cmd)
        mono = QFont("Menlo", 13)
        mono.setStyleHint(QFont.TypeWriter)
        cmd_label.setFont(mono)
        cmd_label.setStyleSheet("color: #1A73E8; background: transparent;")
        cmd_label.setTextInteractionFlags(Qt.NoTextInteraction)
        desc_label = QLabel(desc)
        desc_label.setFont(QFont("PingFang SC", 12))
        desc_label.setStyleSheet("color: #555555; background: transparent;")
        desc_label.setWordWrap(True)
        text_box.addWidget(cmd_label)
        text_box.addWidget(desc_label)
        outer.addLayout(text_box, 1)

        cat_label = QLabel(cat)
        cat_label.setFont(QFont("PingFang SC", 11, QFont.Bold))
        cat_label.setStyleSheet(
            "color: %s; background: transparent;" % COMMAND_CAT_COLORS.get(cat, "#999999"))
        outer.addWidget(cat_label)

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._on_copy(self._cmd)


class DeveloperReferenceWindow(QMainWindow):
    CATEGORIES = ["全部", "Docker", "Linux", "SSH", "Vim", "Windows", "Git", "ADB", "Nginx", "HTTP"]

    def __init__(self):
        super().__init__()
        self.setWindowTitle("开发速查")
        self._items = COMMAND_ITEMS + [(f"{code} {en}", f"{zh} · {desc}", "HTTP")
                                       for code, en, zh, desc in HTTP_STATUS_CODES]
        self.setGeometry(*tool_win_geometry())
        self._current_cat = "全部"
        self.setStyleSheet("""
            QMainWindow { background: #FFFFFF; }
            #cmdRow { background: transparent; border-radius: 6px; }
            #cmdRow:hover { background: #F3F8FF; }
        """)
        self.init_ui()
        self.apply_filter()

    def init_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)
        layout.setContentsMargins(15, 15, 15, 10)
        layout.setSpacing(10)

        self.search_edit = QLineEdit()
        self.search_edit.setClearButtonEnabled(True)
        self.search_edit.setPlaceholderText("搜索命令、HTTP 状态码或说明，例如 容器、分支、404、超时…")
        self.search_edit.setStyleSheet("""
            QLineEdit { border: 1px solid #D0D0D0; border-radius: 4px; padding: 7px 10px;
                font-family: "PingFang SC", "Microsoft YaHei", sans-serif; font-size: 13px; }
            QLineEdit:focus { border-color: #1A73E8; }
        """)
        self.search_edit.textChanged.connect(self.apply_filter)
        layout.addWidget(self.search_edit)

        cat_bar = QHBoxLayout()
        cat_bar.setSpacing(8)
        self._cat_buttons = []
        for cat in self.CATEGORIES:
            btn = QPushButton(cat)
            btn.setCheckable(True)
            btn.setCursor(QCursor(Qt.PointingHandCursor))
            btn.setChecked(cat == "全部")
            btn.setStyleSheet("""
                QPushButton { color: #222; background: #FFFFFF; border: 1px solid #CFCFCF;
                    border-radius: 4px; padding: 6px 12px; font-size: 12px; font-weight: 500;
                    font-family: "PingFang SC", "Microsoft YaHei", sans-serif; }
                QPushButton:hover { border-color: #1A73E8; color: #1A73E8; }
                QPushButton:checked { color: #FFFFFF; background: #1A73E8; border-color: #1A73E8; }
            """)
            btn.clicked.connect(lambda checked, c=cat: self.select_category(c))
            cat_bar.addWidget(btn)
            self._cat_buttons.append(btn)
        cat_bar.addStretch()
        layout.addLayout(cat_bar)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self._results = QWidget()
        self._results_layout = QVBoxLayout(self._results)
        self._results_layout.setContentsMargins(0, 4, 8, 4)
        self._results_layout.setSpacing(4)
        self._results_layout.addStretch()
        scroll.setWidget(self._results)
        layout.addWidget(scroll, 1)

        self.status_label = QLabel("")
        self.status_label.setFont(QFont("PingFang SC", 11))
        self.status_label.setStyleSheet("color: #999999;")
        layout.addWidget(self.status_label)

    def select_category(self, cat):
        self._current_cat = cat
        for btn in self._cat_buttons:
            btn.setChecked(btn.text() == cat)
        self.apply_filter()

    def _clear_results(self):
        while self._results_layout.count():
            item = self._results_layout.takeAt(0)
            w = item.widget()
            if w:
                # 只 deleteLater 不够：出栈的控件仍是可见子控件，新行铺上来会叠影，
                # 先隐藏并脱离父级，等事件循环再真正销毁。
                w.hide()
                w.setParent(None)
                w.deleteLater()

    def apply_filter(self):
        query = self.search_edit.text().strip().lower()
        self._clear_results()
        count = 0
        for cmd, desc, cat in self._items:
            if self._current_cat != "全部" and cat != self._current_cat:
                continue
            if query and query not in cmd.lower() and query not in desc.lower() and query not in cat.lower():
                continue
            row = CommandRow(cmd, desc, cat, self.copy_command)
            self._results_layout.addWidget(row)
            count += 1
        if count == 0:
            empty = QLabel("没有匹配的速查条目")
            empty.setFont(QFont("PingFang SC", 12))
            empty.setStyleSheet("color: #999999; padding: 30px;")
            empty.setAlignment(Qt.AlignCenter)
            self._results_layout.addWidget(empty)
        self._results_layout.addStretch()
        self.status_label.setText("共 %d 条 · 点击条目复制命令或状态码" % count)

    def copy_command(self, cmd):
        QApplication.clipboard().setText(cmd)
        self.status_label.setText("已复制：%s" % cmd)
        self.status_label.setStyleSheet("color: #1A73E8;")
        QTimer.singleShot(1500, self._reset_status)

    def _reset_status(self):
        self.status_label.setStyleSheet("color: #999999;")
        self.apply_filter()

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Escape:
            self.close()


SSH_KEY_NAMES = ["id_ed25519", "id_rsa", "id_ecdsa", "id_dsa"]


def find_ssh_pubkey():
    ssh_dir = os.path.join(os.path.expanduser("~"), ".ssh")
    for name in SSH_KEY_NAMES:
        pub = os.path.join(ssh_dir, name + ".pub")
        if os.path.isfile(pub):
            try:
                with open(pub, "r", encoding="utf-8", errors="ignore") as f:
                    return pub, f.read().strip()
            except OSError:
                continue
    return None, None


def create_ssh_keypair(email, algorithm="ed25519"):
    ssh_dir = os.path.join(os.path.expanduser("~"), ".ssh")
    os.makedirs(ssh_dir, exist_ok=True)
    priv = os.path.join(ssh_dir, "id_" + algorithm)
    if os.path.exists(priv):
        priv = os.path.join(ssh_dir, "id_%s_%s" % (algorithm, str(int(time.time()))[-6:]))
    if not shutil.which("ssh-keygen"):
        raise RuntimeError("未找到 ssh-keygen，请安装 OpenSSH（Windows：设置 → 可选功能 → 添加 OpenSSH 客户端）")
    cmd = ["ssh-keygen", "-t", algorithm, "-f", priv, "-N", "", "-C", email]
    if platform.system() == "Windows":
        cmd = subprocess.list2cmdline(cmd)
    proc = subprocess.run(cmd, shell=False, capture_output=True, text=True,
                          errors="ignore", **win_no_console())
    if proc.returncode != 0:
        raise RuntimeError("生成失败: %s" % (proc.stderr or "").strip())
    return priv + ".pub"


class _SshPubkeyPage(QWidget):
    def __init__(self):
        super().__init__()
        self.pub_path = None
        self.pub_text = None
        self.init_ui()
        self.refresh()

    def init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(15, 15, 15, 10)
        layout.setSpacing(10)

        header = QHBoxLayout()
        header.setSpacing(8)

        gen_btn = QPushButton("生成密钥")
        gen_btn.setFixedSize(70, 28)
        gen_btn.setCursor(QCursor(Qt.PointingHandCursor))
        gen_btn.setStyleSheet("""
            QPushButton { color: #FFFFFF; background: #1A73E8; border: none; border-radius: 4px; font-size: 12px; }
            QPushButton:hover { background: #1557B0; }
        """)
        gen_btn.clicked.connect(self.do_generate)
        header.addWidget(gen_btn)

        open_btn = QPushButton("打开目录")
        open_btn.setFixedSize(70, 28)
        open_btn.setCursor(QCursor(Qt.PointingHandCursor))
        open_btn.setStyleSheet("""
            QPushButton { color: #333333; background: #F0F0F0; border: 1px solid #D0D0D0; border-radius: 4px; font-size: 12px; }
            QPushButton:hover { background: #E0E0E0; }
        """)
        open_btn.clicked.connect(self.open_ssh_dir)
        header.addWidget(open_btn)

        refresh_btn = QPushButton("刷新")
        refresh_btn.setFixedSize(60, 28)
        refresh_btn.setCursor(QCursor(Qt.PointingHandCursor))
        refresh_btn.setStyleSheet("""
            QPushButton { color: #333333; background: #F0F0F0; border: 1px solid #D0D0D0; border-radius: 4px; font-size: 12px; }
            QPushButton:hover { background: #E0E0E0; }
        """)
        refresh_btn.clicked.connect(self.refresh)
        header.addWidget(refresh_btn)

        copy_btn = QPushButton("复制")
        copy_btn.setFixedSize(60, 28)
        copy_btn.setCursor(QCursor(Qt.PointingHandCursor))
        copy_btn.setStyleSheet("""
            QPushButton { color: #333333; background: #F0F0F0; border: 1px solid #D0D0D0; border-radius: 4px; font-size: 12px; }
            QPushButton:hover { background: #E0E0E0; }
        """)
        copy_btn.clicked.connect(self.do_copy)
        header.addWidget(copy_btn)
        layout.addLayout(header)

        self.result_text = QTextEdit()
        self.result_text.setReadOnly(True)
        self.result_text.setStyleSheet("""
            QTextEdit { border: 1px solid #D0D0D0; border-radius: 4px; padding: 8px;
                font-family: "Consolas", "Menlo", monospace; font-size: 12px; background: #FAFAFA; }
        """)
        layout.addWidget(self.result_text)

        self.status_label = QLabel()
        self.status_label.setFont(QFont("PingFang SC", 11))
        self.status_label.setStyleSheet("color: #999999; font-size: 11px;")
        layout.addWidget(self.status_label)

    def set_status(self, text, ok=True):
        self.status_label.setText(text)
        self.status_label.setStyleSheet("color: %s; font-size: 11px;" % ("#188038" if ok else "#D93025"))

    def refresh(self):
        self.pub_path, self.pub_text = find_ssh_pubkey()
        if self.pub_text:
            self.result_text.setPlainText(self.pub_text)
            self.set_status("公钥文件：%s" % self.pub_path, ok=True)
        else:
            self.result_text.clear()
            self.set_status("未找到公钥，点击「生成密钥」创建", ok=False)

    def do_copy(self):
        if not self.pub_text:
            self.set_status("没有可复制的公钥", ok=False)
            return
        QApplication.clipboard().setText(self.pub_text)
        self.set_status("已复制到剪贴板", ok=True)

    def open_ssh_dir(self):
        try:
            reveal_in_folder(user_path(".ssh"))
        except (RuntimeError, OSError) as e:
            self.set_status(str(e), ok=False)
            return
        self.set_status("已打开目录：%s" % user_path(".ssh"), ok=True)

    def do_generate(self):
        existing_path, existing_text = find_ssh_pubkey()
        if existing_text:
            self.result_text.setPlainText(existing_text)
            self.set_status("已存在公钥：%s" % existing_path, ok=True)
            return
        email, ok = QInputDialog.getText(self, "生成 SSH 密钥", "邮箱（用作密钥备注，可留空）:",
                                         QLineEdit.Normal, "")
        if not ok:
            return
        email = email.strip()
        if not email:
            email = "%s@%s" % (os.path.expanduser("~").split(os.sep)[-1], platform.node())
        try:
            pub = create_ssh_keypair(email)
            with open(pub, "r", encoding="utf-8", errors="ignore") as f:
                self.pub_path, self.pub_text = pub, f.read().strip()
        except Exception as e:
            self.result_text.setPlainText(str(e))
            self.set_status("生成失败", ok=False)
            return
        self.result_text.setPlainText(self.pub_text)
        self.set_status("已生成密钥：%s" % pub, ok=True)


def reveal_in_folder(path):
    """Reveal a config file by opening the folder that should already hold it."""
    target = path if os.path.isdir(path) else os.path.dirname(path)
    if not os.path.isdir(target):
        raise RuntimeError("目录不存在：%s（先生成或手动创建）" % target)
    system = platform.system()
    if system == "Windows":
        os.startfile(target)
    elif system == "Darwin":
        subprocess.Popen(["open", target])
    else:
        subprocess.Popen(["xdg-open", target])


class _MirrorPage(QWidget):
    """一键切换各包管理器的国内镜像；写入前把原文件备份成 .bak。"""

    def __init__(self):
        super().__init__()
        self._targets = mirror_targets()
        self._combos = []
        self._values = []
        self.init_ui()
        self.refresh()

    def init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(15, 15, 15, 10)
        layout.setSpacing(10)

        top = QHBoxLayout()
        refresh_btn = QPushButton("刷新")
        refresh_btn.setFixedSize(64, 28)
        refresh_btn.setCursor(QCursor(Qt.PointingHandCursor))
        refresh_btn.setStyleSheet(_secondary_btn())
        refresh_btn.clicked.connect(self.refresh)
        top.addWidget(refresh_btn)
        hint = QLabel("选择即写入对应配置文件，原文件备份为同名 .bak")
        hint.setStyleSheet("color: #999999; font-size: 11px;")
        top.addWidget(hint)
        top.addStretch()
        layout.addLayout(top)

        grid = QGridLayout()
        grid.setHorizontalSpacing(10)
        grid.setVerticalSpacing(8)
        for row, target in enumerate(self._targets):
            name = QLabel(target.name)
            name.setFont(QFont("PingFang SC", 12, QFont.Bold))
            name.setFixedWidth(96)
            grid.addWidget(name, row, 0)

            combo = QComboBox()
            combo.setFixedWidth(230)
            combo.setStyleSheet(_combo_style())
            for label, url in target.options:
                combo.addItem(label, url)
            combo.addItem("自定义…", CUSTOM_MIRROR)
            combo.activated.connect(lambda index, t=target: self.apply_choice(t, index))
            grid.addWidget(combo, row, 1)
            self._combos.append(combo)

            value = QLabel("")
            value.setStyleSheet("color: #666666; font-family: 'Menlo', 'Consolas', monospace; font-size: 11px;")
            value.setTextInteractionFlags(Qt.TextSelectableByMouse)
            grid.addWidget(value, row, 2)
            self._values.append(value)

            open_btn = QPushButton("打开")
            open_btn.setFixedSize(52, 26)
            open_btn.setCursor(QCursor(Qt.PointingHandCursor))
            open_btn.setStyleSheet(_secondary_btn())
            open_btn.clicked.connect(lambda _c, t=target: self.reveal(t))
            grid.addWidget(open_btn, row, 3)

            note = QLabel(target.note)
            note.setStyleSheet("color: #AAAAAA; font-size: 10px;")
            grid.addWidget(note, row, 4)
        grid.setColumnStretch(2, 1)
        grid.setColumnStretch(4, 1)
        layout.addLayout(grid)

        layout.addStretch()
        self.status_label = QLabel("")
        self.status_label.setStyleSheet("color: #999999; font-size: 12px; font-family: 'PingFang SC';")
        layout.addWidget(self.status_label)

    def _set_status(self, text, color="#999999"):
        self.status_label.setText(text)
        self.status_label.setStyleSheet("color: %s; font-size: 12px; font-family: 'PingFang SC';" % color)

    def refresh(self):
        for target, combo, value in zip(self._targets, self._combos, self._values):
            path = target.path_of()
            try:
                current = target.read()
            except (ValueError, RuntimeError, OSError) as e:
                current = None
                value.setText("读取失败：%s" % e)
                value.setStyleSheet("color: #D93025; font-size: 11px;")
            else:
                shown = current if current else "未设置（用官方默认）"
                value.setText("%s  ·  %s" % (shown, path))
                value.setStyleSheet("color: #666666; font-family: 'Menlo', 'Consolas', monospace; font-size: 11px;")
            index = combo.findData(current)
            if index < 0:
                index = combo.findData(CUSTOM_MIRROR) if current else 0
            combo.setCurrentIndex(index)

    def apply_choice(self, target, index):
        combo = self._combos[self._targets.index(target)]
        choice = combo.itemData(index)
        if choice == CUSTOM_MIRROR:
            try:
                current = target.read() or ""
            except (ValueError, RuntimeError, OSError):
                current = ""
            text, ok = QInputDialog.getText(self, "自定义镜像地址",
                                           "%s 的镜像 URL（留空＝去掉覆盖）:" % target.name,
                                           QLineEdit.Normal, current)
            if not ok:
                self.refresh()
                return
            choice = text.strip() or None
        try:
            target.write(choice)
        except (RuntimeError, OSError, ValueError) as e:
            self._set_status("%s: %s" % (target.name, e), "#D93025")
            QMessageBox.warning(self, "写入失败", "%s\n\n%s" % (target.name, e), QMessageBox.Ok)
            self.refresh()
            return
        self.refresh()
        if choice:
            self._set_status("已切换 %s → %s" % (target.name, choice), "#188038")
        else:
            self._set_status("已清除 %s 的镜像覆盖，恢复官方默认" % target.name, "#188038")

    def reveal(self, target):
        path = target.path_of()
        try:
            reveal_in_folder(path)
        except (RuntimeError, OSError) as e:
            self._set_status("%s（%s）" % (e, path), "#D93025")
            return
        self._set_status("已打开 %s" % os.path.dirname(path), "#188038")


class _SshConfigPage(QWidget):
    """~/.ssh/config 的图形化编辑：别名、跳转、密钥路径，不用再手抠缩进。"""

    def __init__(self):
        super().__init__()
        self._preamble = []
        self._blocks = []
        self._locked = False
        self._index = None
        self.init_ui()
        self.refresh()

    def init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(15, 15, 15, 10)
        layout.setSpacing(8)

        top = QHBoxLayout()
        for text, slot, primary in (("添加主机", self.new_entry, True), ("保存", self.save, True),
                                    ("删除", self.delete_entry, False), ("复制 ssh 命令", self.copy_command, False),
                                    ("打开目录", self.reveal, False), ("刷新", self.refresh, False)):
            btn = QPushButton(text)
            btn.setFixedHeight(28)
            btn.setCursor(QCursor(Qt.PointingHandCursor))
            btn.setStyleSheet(_primary_btn() if primary else _secondary_btn())
            btn.clicked.connect(slot)
            top.addWidget(btn)
        top.addStretch()
        layout.addLayout(top)

        self.path_label = QLabel(ssh_config_path())
        self.path_label.setStyleSheet("color: #999999; font-size: 11px; font-family: 'Menlo', 'Consolas', monospace;")
        layout.addWidget(self.path_label)

        body = QHBoxLayout()
        self.list_widget = QListWidget()
        self.list_widget.setFixedWidth(210)
        self.list_widget.setStyleSheet("""
            QListWidget { border: 1px solid #D0D0D0; border-radius: 6px; background: #FAFAFA;
                font-family: "Menlo", "Consolas", monospace; font-size: 12px; }
            QListWidget::item { padding: 6px 8px; }
            QListWidget::item:selected { background: #E8F0FE; color: #1A73E8; }
        """)
        self.list_widget.currentRowChanged.connect(self.load_form)
        body.addWidget(self.list_widget)

        form = QGridLayout()
        form.setHorizontalSpacing(8)
        form.setVerticalSpacing(8)
        self.field_edits = {}
        fields = (("别名", "Host", "prod，可空格写多个别名"),
                  ("主机地址", "HostName", "10.0.0.8 或 example.com"),
                  ("用户名", "User", "deploy"),
                  ("端口", "Port", "22"),
                  ("密钥文件", "IdentityFile", "~/.ssh/id_ed25519"),
                  ("跳转主机", "ProxyJump", "prod"))
        for row, (label, key, placeholder) in enumerate(fields):
            name = QLabel(label + ":")
            name.setStyleSheet("font-family: 'PingFang SC'; font-size: 12px; color: #333333;")
            form.addWidget(name, row, 0)
            edit = QLineEdit()
            edit.setPlaceholderText(placeholder)
            edit.setStyleSheet(_lineedit_style())
            form.addWidget(edit, row, 1)
            self.field_edits[key] = edit
            if key == "IdentityFile":
                browse = QPushButton("浏览…")
                browse.setFixedWidth(56)
                browse.setCursor(QCursor(Qt.PointingHandCursor))
                browse.setStyleSheet(_secondary_btn())
                browse.clicked.connect(self.browse_key)
                form.addWidget(browse, row, 2)
        extras = QLabel("其他选项:")
        extras.setStyleSheet("font-family: 'PingFang SC'; font-size: 12px; color: #333333;")
        form.addWidget(extras, len(fields), 0)
        self.extras_edit = QPlainTextEdit()
        self.extras_edit.setPlaceholderText("每行一条，如 ForwardAgent yes")
        self.extras_edit.setStyleSheet(_plain_style())
        self.extras_edit.setFixedHeight(70)
        form.addWidget(self.extras_edit, len(fields), 1, 2, 2)
        form.setColumnStretch(1, 1)
        body.addLayout(form, 2)
        layout.addLayout(body, 1)

        self.status_label = QLabel("")
        self.status_label.setStyleSheet("color: #999999; font-size: 12px; font-family: 'PingFang SC';")
        layout.addWidget(self.status_label)

    def _set_status(self, text, color="#999999"):
        self.status_label.setText(text)
        self.status_label.setStyleSheet("color: %s; font-size: 12px; font-family: 'PingFang SC';" % color)

    def refresh(self):
        text = _read_text(ssh_config_path())
        try:
            self._preamble, self._blocks, self._locked = ssh_parse_config(text)
        except Exception as e:
            self._set_status("读取失败: %s" % e, "#D93025")
            return
        self.list_widget.blockSignals(True)
        self.list_widget.clear()
        for block in self._blocks:
            self.list_widget.addItem("%s\n%s" % (" ".join(block["host"]), ssh_summary(block)))
        self.list_widget.blockSignals(False)
        if self._locked:
            self._set_status("文件里有 Match 配置，本工具只按 Host 分组，请手动编辑：%s" % ssh_config_path(), "#D93025")
        elif text is None:
            self._set_status("还没有 %s，点「添加主机」创建。" % ssh_config_path(), "#999999")
        else:
            self._set_status("共 %d 个 Host 条目。" % len(self._blocks), "#999999")
        if self._blocks:
            self.list_widget.setCurrentRow(0)
        else:
            self.new_entry()

    def current_block(self):
        row = self.list_widget.currentRow()
        if row < 0 or row >= len(self._blocks):
            return None
        return self._blocks[row]

    def load_form(self, row):
        block = self._blocks[row] if 0 <= row < len(self._blocks) else None
        if block is None:
            return
        self._index = row
        opts = {}
        extras = []
        for key, value in block["opts"]:
            if key == "#":
                if value.strip():
                    extras.append(value.strip())
                continue
            canonical = _ssh_canonical(key)
            if canonical in SSH_CONFIG_KEYS:
                opts[canonical] = value
            else:
                extras.append("%s %s" % (key, value))
        for key, edit in self.field_edits.items():
            edit.setText(" ".join(block["host"]) if key == "Host" else opts.get(key, ""))
        self.extras_edit.setPlainText("\n".join(extras))

    def new_entry(self):
        self._index = None
        self.list_widget.clearSelection()
        for edit in self.field_edits.values():
            edit.setText("")
        self.extras_edit.setPlainText("")
        self.field_edits["Host"].setFocus()
        self._set_status("填写别名和地址后点「保存」。", "#1A73E8")

    def _form_values(self):
        return {key: edit.text().strip() for key, edit in self.field_edits.items()}

    def save(self):
        if self._locked:
            self._set_status("检测到 Match 配置，已停止自动写入，请手动编辑。", "#D93025")
            return
        values = self._form_values()
        aliases = values["Host"].split()
        if not aliases:
            self._set_status("别名不能为空，例如 prod。", "#D93025")
            return
        bad = [a for a in aliases if not SSH_ALIAS_RE.match(a)]
        if bad:
            self._set_status("别名含有非法字符：%s" % " ".join(bad), "#D93025")
            return
        if not values["HostName"] and not any("." in a or "*" in a for a in aliases):
            self._set_status("别名不是域名或通配符时必须填 HostName。", "#D93025")
            return
        clash = [b for i, b in enumerate(self._blocks)
                 if i != self._index and set(b["host"]) & set(aliases)]
        if clash:
            self._set_status("别名 %s 已存在，ssh 只会用第一条，请换个名字。"
                             % " ".join(clash[0]["host"]), "#D93025")
            return
        if values["Port"] and not values["Port"].isdigit():
            self._set_status("端口只能是数字。", "#D93025")
            return
        extras = self._parse_extras(self.extras_edit.toPlainText())
        if isinstance(extras, tuple):
            self._set_status(extras[0], "#D93025")
            return
        managed = {k: v for k, v in values.items() if k != "Host"}
        if self._index is None:
            block = {"host": aliases,
                     "opts": [(k, v) for k, v in managed.items() if v] + extras}
            self._blocks.append(block)
        else:
            block = self._blocks[self._index]
            block["host"] = aliases
            block["opts"] = _ssh_merge_opts(block["opts"], managed, extras)
        self._write()

    @staticmethod
    def _parse_extras(text):
        extras = []
        for line in text.splitlines():
            s = line.strip()
            if not s or s.startswith("#"):
                if s:
                    extras.append(("#", s))
                continue
            match = re.match(r"^(\S+?)\s*=\s*(.*)$", s) or re.match(r"^(\S+)\s+(.*)$", s)
            if not match:
                return "其他选项每行应是「键 值」或「键=值」：%s" % s
            extras.append((match.group(1), match.group(2).strip()))
        return extras

    def _write(self):
        path = ssh_config_path()
        try:
            _write_text(path, ssh_dump(self._preamble, self._blocks), key_file=True)
        except OSError as e:
            self._set_status("写入失败: %s" % e, "#D93025")
            return
        self.refresh()
        self._set_status("已写入 %d 个 Host 条目到 %s" % (len(self._blocks), path), "#188038")

    def delete_entry(self):
        if self._locked:
            self._set_status("检测到 Match 配置，已停止自动写入，请手动编辑。", "#D93025")
            return
        block = self.current_block()
        if block is None:
            self._set_status("请先选中要删除的主机。", "#D93025")
            return
        answer = QMessageBox.question(
            self, "删除确认", "从 %s 中删除 Host %s？" % (ssh_config_path(), " ".join(block["host"])),
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        if answer != QMessageBox.Yes:
            return
        self._blocks.remove(block)
        self._write()

    def copy_command(self):
        block = self.current_block()
        if block is None:
            self._set_status("请先选中一个主机。", "#D93025")
            return
        QApplication.clipboard().setText("ssh %s" % block["host"][0])
        self._set_status("已复制：ssh %s" % block["host"][0], "#188038")

    def browse_key(self):
        path, _selected = QFileDialog.getOpenFileName(self, "选择私钥/公钥文件",
                                                     user_path(".ssh"), "All files (*)")
        if path:
            self.field_edits["IdentityFile"].setText(path)

    def reveal(self):
        try:
            reveal_in_folder(ssh_config_path())
        except (RuntimeError, OSError) as e:
            self._set_status(str(e), "#D93025")


VISIBILITY_ROWS = (
    {"id": "hidden", "label": "显示隐藏文件",
     "win": ("Hidden", 1, 2), "mac": ("com.apple.finder", "AppleShowAllFiles"),
     "note": "Windows 存注册表 HKCU\\%s\\Hidden；macOS 是 Finder 的 AppleShowAllFiles" % WIN_ADVANCED_SUBKEY},
    {"id": "ext", "label": "显示文件扩展名",
     "win": ("HideFileExt", 0, 1), "mac": ("NSGlobalDomain", "AppleShowAllExtensions"),
     "note": "扩展名打开后一眼看出 report.pdf.exe"},
    {"id": "super", "label": "显示受保护的系统文件",
     "win": ("ShowSuperHidden", 1, 0), "mac": None,
     "note": "仅 Windows：bootmgr、pagefile.sys 这类"},
)


class _VisibilityPage(QWidget):
    """文件夹显示开关：隐藏文件、扩展名、受保护的系统文件。"""

    def __init__(self):
        super().__init__()
        self._rows = []
        self._loading = False
        self.init_ui()
        self.refresh()

    def init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(15, 15, 15, 10)
        layout.setSpacing(10)

        if platform.system() not in ("Windows", "Darwin"):
            hint = QLabel("Linux 的显示开关在各文件管理器的首选项里，本工具只提供 Windows 和 macOS。")
            hint.setFont(QFont("PingFang SC", 12))
            hint.setStyleSheet("color: #999999;")
            layout.addWidget(hint)
            layout.addStretch()
            return

        for row in VISIBILITY_ROWS:
            if platform.system() == "Darwin" and not row["mac"]:
                continue
            box = QCheckBox(row["label"])
            box.setFont(QFont("PingFang SC", 12))
            box.setStyleSheet("QCheckBox { color: #333333; }")
            box.toggled.connect(lambda checked, r=row, b=box: self.apply(r, b, checked))
            layout.addWidget(box)
            detail = QLabel("")
            detail.setStyleSheet("color: #AAAAAA; font-size: 11px; font-family: 'PingFang SC';")
            layout.addWidget(detail)
            self._rows.append((row, box, detail))
        layout.addStretch()

        self.status_label = QLabel("勾选即生效，写入的都是当前用户的设置，不需要管理员权限。")
        self.status_label.setStyleSheet("color: #999999; font-size: 12px; font-family: 'PingFang SC';")
        layout.addWidget(self.status_label)

    def _set_status(self, text, color="#999999"):
        self.status_label.setText(text)
        self.status_label.setStyleSheet("color: %s; font-size: 12px; font-family: 'PingFang SC';" % color)

    def refresh(self):
        self._loading = True
        for row, box, detail in self._rows:
            state = visibility_read(row)
            box.setChecked(bool(state))
            stored = "未设置（用系统默认）" if state is None else ("已显示" if state else "已隐藏")
            detail.setText("%s · %s" % (stored, row["note"]))
        self._loading = False

    def apply(self, row, box, checked):
        if self._loading:
            return
        if platform.system() == "Darwin" and checked:
            answer = QMessageBox.question(
                self, "重启访达", "macOS 需要重启访达（Finder）才能看到变化，现在重启？",
                QMessageBox.Yes | QMessageBox.No, QMessageBox.Yes)
            if answer != QMessageBox.Yes:
                self._loading = True
                box.setChecked(False)
                self._loading = False
                self._set_status("已取消，未改动设置。", "#999999")
                return
        try:
            message = visibility_write(row, checked)
        except (RuntimeError, OSError) as e:
            self._set_status("%s" % e, "#D93025")
            self.refresh()
            return
        self.refresh()
        self._set_status("%s：%s（%s）" % (row["label"], "显示" if checked else "隐藏", message), "#188038")


class ConfigWindow(QMainWindow):
    """环境变量、Git、镜像源、SSH、显示开关合成一个入口，每类配置一个标签。"""

    def __init__(self):
        super().__init__()
        self.setWindowTitle("配置")
        self.setGeometry(*tool_win_geometry())
        self.setStyleSheet("QMainWindow { background: #FFFFFF; }")
        tabs = QTabWidget()
        tabs.setStyleSheet(_tab_style())
        tabs.addTab(_UserEnvPage(), "环境变量")
        tabs.addTab(_ProcessEnvPage(), "进程内变量")
        tabs.addTab(_GitConfigPage(), "Git 配置")
        tabs.addTab(_MirrorPage(), "镜像源")
        tabs.addTab(_SshPubkeyPage(), "SSH 密钥")
        tabs.addTab(_SshConfigPage(), "SSH 主机")
        tabs.addTab(_VisibilityPage(), "显示开关")
        self.setCentralWidget(scroll_host(tabs))

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Escape:
            self.close()


class MortgageWindow(QMainWindow):
    """房贷计算：等额本息 / 等额本金。"""

    def __init__(self):
        super().__init__()
        self.setWindowTitle("房贷计算器")
        self.setGeometry(*tool_win_geometry())
        self.setStyleSheet("QMainWindow { background: #FFFFFF; }")
        self.init_ui()

    def init_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)
        layout.setContentsMargins(15, 15, 15, 10)
        layout.setSpacing(10)

        form = QGridLayout()
        form.setHorizontalSpacing(8)
        form.setVerticalSpacing(10)
        self.amount_input = QLineEdit()
        self.amount_input.setPlaceholderText("如: 100")
        self.rate_input = QLineEdit()
        self.rate_input.setPlaceholderText("如: 3.6")
        self.years_input = QLineEdit()
        self.years_input.setPlaceholderText("如: 30")
        for edit in (self.amount_input, self.rate_input, self.years_input):
            edit.setStyleSheet(_lineedit_style())
        self.mode_combo = QComboBox()
        self.mode_combo.addItems(["等额本息", "等额本金"])
        self.mode_combo.setStyleSheet(_combo_style())

        rows = [("贷款金额(万元)", self.amount_input),
                ("年利率(%)", self.rate_input),
                ("贷款年限(年)", self.years_input),
                ("还款方式", self.mode_combo)]
        for i, (label, widget) in enumerate(rows):
            form.addWidget(QLabel(label), i, 0)
            form.addWidget(widget, i, 1)
        form.setColumnStretch(1, 1)
        layout.addLayout(form)

        btn_row = QHBoxLayout()
        calc_btn = QPushButton("计算")
        calc_btn.setFixedSize(70, 30)
        calc_btn.setCursor(QCursor(Qt.PointingHandCursor))
        calc_btn.setStyleSheet(_primary_btn())
        calc_btn.clicked.connect(self.do_calc)
        btn_row.addWidget(calc_btn)

        clear_btn = QPushButton("清空")
        clear_btn.setFixedSize(70, 30)
        clear_btn.setCursor(QCursor(Qt.PointingHandCursor))
        clear_btn.setStyleSheet(_secondary_btn())
        clear_btn.clicked.connect(self.do_clear)
        btn_row.addWidget(clear_btn)
        btn_row.addStretch()
        layout.addLayout(btn_row)

        result_label = QLabel("计算结果")
        result_label.setFont(QFont("PingFang SC", 12, QFont.Bold))
        result_label.setStyleSheet("color: #333333;")
        layout.addWidget(result_label)

        self.result_text = QTextEdit()
        self.result_text.setReadOnly(True)
        self.result_text.setStyleSheet(_output_style())
        layout.addWidget(self.result_text)

    def do_calc(self):
        try:
            principal = float(self.amount_input.text().strip()) * 10000
            rate = float(self.rate_input.text().strip()) / 100
            years = float(self.years_input.text().strip())
        except ValueError:
            self.result_text.setPlainText("请输入有效数字")
            return
        if principal <= 0 or years <= 0 or rate < 0:
            self.result_text.setPlainText("贷款金额和年限需大于 0，年利率不能为负")
            return

        n = int(round(years * 12))
        monthly_rate = rate / 12
        base_monthly = principal / n
        lines = ["贷款本金: %s 元" % format(principal, ",.2f"),
                 "年利率: %s%%   期数: %d 期" % (format(rate * 100, ".4g"), n)]

        if self.mode_combo.currentIndex() == 0:
            if monthly_rate == 0:
                monthly = base_monthly
            else:
                factor = (1 + monthly_rate) ** n
                monthly = principal * monthly_rate * factor / (factor - 1)
            total = monthly * n
            lines += ["每月还款: %s 元" % format(monthly, ",.2f"),
                      "还款总额: %s 元" % format(total, ",.2f"),
                      "利息总额: %s 元" % format(total - principal, ",.2f")]
        else:
            if monthly_rate == 0:
                first = last = base_monthly
                interest = 0.0
            else:
                first = base_monthly + principal * monthly_rate
                last = base_monthly * (1 + monthly_rate)
                interest = principal * monthly_rate * (n + 1) / 2
            lines += ["首月还款: %s 元（每月递减 %s 元）" % (
                          format(first, ",.2f"), format(base_monthly * monthly_rate, ",.2f")),
                      "末月还款: %s 元" % format(last, ",.2f"),
                      "还款总额: %s 元" % format(principal + interest, ",.2f"),
                      "利息总额: %s 元" % format(interest, ",.2f")]

        self.result_text.setPlainText("\n".join(lines))

    def do_clear(self):
        for edit in (self.amount_input, self.rate_input, self.years_input):
            edit.clear()
        self.result_text.setPlainText("")

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Escape:
            self.close()


HTTP_STATUS_CODES = [
    (100, "Continue", "继续", "客户端应继续发送请求主体"),
    (101, "Switching Protocols", "切换协议", "服务器同意切换协议，如 WebSocket"),
    (200, "OK", "成功", "请求成功，最常见的成功状态码"),
    (201, "Created", "已创建", "资源创建成功，常用于 POST 后"),
    (202, "Accepted", "已接受", "请求已接受但未处理完成，异步任务"),
    (204, "No Content", "无内容", "请求成功但无返回内容，常用于 DELETE"),
    (301, "Moved Permanently", "永久重定向", "资源已永久移动到新 URL"),
    (302, "Found", "临时重定向", "资源临时移动到新 URL"),
    (304, "Not Modified", "未修改", "缓存有效，可使用本地缓存"),
    (400, "Bad Request", "错误请求", "请求语法错误，服务器无法理解"),
    (401, "Unauthorized", "未授权", "需要身份验证，如登录"),
    (403, "Forbidden", "禁止访问", "已认证但无权限访问资源"),
    (404, "Not Found", "未找到", "请求的资源不存在"),
    (405, "Method Not Allowed", "方法不允许", "请求方法不支持，如用 POST 访问只支持 GET 的接口"),
    (408, "Request Timeout", "请求超时", "服务器等待请求超时"),
    (409, "Conflict", "冲突", "请求与资源状态冲突，如重复创建"),
    (410, "Gone", "已删除", "资源已永久删除"),
    (413, "Payload Too Large", "载荷过大", "请求主体超过服务器限制"),
    (414, "URI Too Long", "URI 过长", "请求 URL 超过服务器限制"),
    (415, "Unsupported Media Type", "不支持的媒体类型", "请求格式不支持"),
    (429, "Too Many Requests", "请求过多", "触发限流，请稍后重试"),
    (500, "Internal Server Error", "服务器内部错误", "服务器遇到未预期的错误"),
    (501, "Not Implemented", "未实现", "服务器不支持请求的功能"),
    (502, "Bad Gateway", "错误网关", "网关或代理服务器收到无效响应"),
    (503, "Service Unavailable", "服务不可用", "服务器过载或维护中"),
    (504, "Gateway Timeout", "网关超时", "网关或代理服务器未及时收到响应"),
]


class ChmodWindow(QMainWindow):
    """chmod 权限计算器：八进制 ↔ 符号表示互转，可视化 9 个权限位。"""

    PERM_BITS = [
        ("所有者", ["读 (r)", "写 (w)", "执行 (x)"]),
        ("用户组", ["读 (r)", "写 (w)", "执行 (x)"]),
        ("其他人", ["读 (r)", "写 (w)", "执行 (x)"]),
    ]

    def __init__(self):
        super().__init__()
        self.setWindowTitle("chmod 权限计算器")
        self.setGeometry(*tool_win_geometry())
        self.setStyleSheet("QMainWindow { background: #FFFFFF; }")
        self.checkboxes = []
        self.init_ui()
        self.update_from_octal("755")

    def init_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)
        layout.setContentsMargins(15, 15, 15, 10)
        layout.setSpacing(12)

        input_layout = QHBoxLayout()
        input_layout.addWidget(QLabel("八进制:"))
        self.octal_input = QLineEdit("755")
        self.octal_input.setFixedWidth(80)
        self.octal_input.setStyleSheet(_lineedit_style())
        self.octal_input.textChanged.connect(self.on_octal_changed)
        input_layout.addWidget(self.octal_input)
        input_layout.addSpacing(20)
        input_layout.addWidget(QLabel("符号:"))
        self.symbolic_label = QLabel("rwxr-xr-x")
        self.symbolic_label.setFont(QFont("Menlo", 14))
        self.symbolic_label.setStyleSheet("color: #1A73E8; padding: 4px 8px; background: #F0F7FF; border-radius: 4px;")
        input_layout.addWidget(self.symbolic_label)
        input_layout.addStretch()
        layout.addLayout(input_layout)

        grid = QGridLayout()
        grid.setSpacing(10)
        for group_idx, (group_name, perms) in enumerate(self.PERM_BITS):
            group_label = QLabel(group_name)
            group_label.setFont(QFont("PingFang SC", 12, QFont.Bold))
            group_label.setStyleSheet("color: #333333;")
            grid.addWidget(group_label, group_idx, 0)
            for perm_idx, perm_name in enumerate(perms):
                cb = QCheckBox(perm_name)
                cb.setStyleSheet("QCheckBox { font-size: 12px; }")
                cb.stateChanged.connect(self.on_checkbox_changed)
                grid.addWidget(cb, group_idx, perm_idx + 1)
                self.checkboxes.append(cb)
        layout.addLayout(grid)

        cmd_layout = QHBoxLayout()
        cmd_layout.addWidget(QLabel("chmod 命令:"))
        self.cmd_label = QLabel("chmod 755 file")
        self.cmd_label.setFont(QFont("Menlo", 13))
        self.cmd_label.setStyleSheet("color: #333333; background: #F5F5F5; padding: 6px 10px; border-radius: 4px;")
        self.cmd_label.setTextInteractionFlags(Qt.TextSelectableByMouse)
        cmd_layout.addWidget(self.cmd_label, 1)
        copy_btn = QPushButton("复制")
        copy_btn.setFixedSize(60, 28)
        copy_btn.setCursor(QCursor(Qt.PointingHandCursor))
        copy_btn.setStyleSheet(_secondary_btn())
        copy_btn.clicked.connect(self.copy_command)
        cmd_layout.addWidget(copy_btn)
        layout.addLayout(cmd_layout)

        layout.addStretch()

    def on_octal_changed(self, text):
        text = text.strip()
        if not text or not text.isdigit():
            return
        try:
            value = int(text)
            if value < 0 or value > 777:
                return
            self.update_from_octal(text)
        except ValueError:
            pass

    def on_checkbox_changed(self):
        octal = self.compute_octal()
        self.octal_input.blockSignals(True)
        self.octal_input.setText(octal)
        self.octal_input.blockSignals(False)
        self.update_display(octal)

    def update_from_octal(self, octal_str):
        value = int(octal_str, 8)
        bits = []
        for i in range(8, -1, -1):
            bits.append(bool(value & (1 << i)))
        for cb, bit in zip(self.checkboxes, bits):
            cb.blockSignals(True)
            cb.setChecked(bit)
            cb.blockSignals(False)
        self.update_display(octal_str)

    def compute_octal(self):
        value = 0
        for i, cb in enumerate(self.checkboxes):
            if cb.isChecked():
                value |= (1 << (8 - i))
        return oct(value)[2:].zfill(3)

    def update_display(self, octal_str):
        value = int(octal_str, 8)
        symbolic = ""
        for i in range(8, -1, -1):
            bit = value & (1 << i)
            pos = 8 - i
            if pos % 3 == 0:
                symbolic += "r" if bit else "-"
            elif pos % 3 == 1:
                symbolic += "w" if bit else "-"
            else:
                symbolic += "x" if bit else "-"
        self.symbolic_label.setText(symbolic)
        self.cmd_label.setText(f"chmod {octal_str} file")

    def copy_command(self):
        QApplication.clipboard().setText(self.cmd_label.text())

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Escape:
            self.close()


class DateTimeWindow(QMainWindow):
    """日期时间：时间戳转换、日期计算、时区转换。"""

    def __init__(self):
        super().__init__()
        self.setWindowTitle("日期时间")
        self.setGeometry(*tool_win_geometry())
        self.setStyleSheet("QMainWindow { background: #FFFFFF; }")
        self._ns = None
        self._clock = QTimer(self)
        self._clock.timeout.connect(self._tick)
        tabs = QTabWidget()
        tabs.setStyleSheet(_tab_style())
        tabs.addTab(self._build_convert_tab(), "时间戳转换")
        tabs.addTab(self._build_calc_tab(), "日期计算")
        tabs.addTab(self._build_zone_tab(), "时区转换")
        container = QWidget()
        outer = QVBoxLayout(container)
        outer.setContentsMargins(10, 10, 10, 10)
        outer.addWidget(tabs)
        self.setCentralWidget(scroll_host(container))
        self.input_edit.setText(str(int(time.time())))
        self._tick()

    # ---------- 通用 ----------
    def _small_btn(self, text, slot, primary=False):
        btn = QPushButton(text)
        btn.setFixedHeight(26)
        btn.setCursor(QCursor(Qt.PointingHandCursor))
        btn.setStyleSheet(_primary_btn() if primary else _secondary_btn())
        btn.clicked.connect(slot)
        return btn

    def _copy(self, btn, text):
        if not text:
            return
        QApplication.clipboard().setText(text)
        if btn is not None:
            old = btn.text()
            btn.setText("已复制")
            QTimer.singleShot(900, lambda: btn.setText(old))

    def _value_field(self):
        field = QLineEdit()
        field.setReadOnly(True)
        field.setFont(_dt_mono())
        field.setStyleSheet("QLineEdit { border: 1px solid #E3E6EA; border-radius: 4px;"
                            " padding: 3px 6px; background: #FAFBFC; color: #202124; }")
        return field

    def _zone_combo(self, default_index=0):
        combo = QComboBox()
        for i in range(len(DT_ZONES)):
            combo.addItem(_dt_zone_label(i))
        combo.setCurrentIndex(default_index)
        combo.setStyleSheet(_combo_style())
        return combo

    def _dt_edit(self):
        edit = QDateTimeEdit(QDateTime.currentDateTime())
        edit.setCalendarPopup(True)
        edit.setDisplayFormat("yyyy-MM-dd HH:mm:ss")
        edit.setStyleSheet("QDateTimeEdit { border: 1px solid #D0D0D0; border-radius: 4px;"
                           " padding: 4px 6px; font-size: 13px; }")
        return edit

    @staticmethod
    def _scroll_grid():
        host = QWidget()
        host.setObjectName("dtGrid")
        host.setStyleSheet("#dtGrid { background: #FFFFFF; }")
        grid = QGridLayout(host)
        grid.setContentsMargins(0, 0, 6, 0)
        grid.setAlignment(Qt.AlignTop)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setStyleSheet("QScrollArea { background: #FFFFFF; }")
        scroll.setWidget(host)
        return host, grid, scroll

    @staticmethod
    def _section_title(text):
        label = QLabel(text)
        label.setStyleSheet("color: #5F6368; font-size: 12px; font-weight: bold;")
        return label

    def showEvent(self, event):
        super().showEvent(event)
        self._tick()
        self._clock.start(1000)

    def hideEvent(self, event):
        super().hideEvent(event)
        self._clock.stop()

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Escape:
            self.close()

    # ---------- 时间戳转换 ----------
    def _build_convert_tab(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(12, 12, 12, 8)
        layout.setSpacing(8)

        now_row = QHBoxLayout()
        now_row.addWidget(self._section_title("当前"))
        self.now_label = QLabel("")
        self.now_label.setFont(_dt_mono())
        self.now_label.setStyleSheet("color: #1A73E8;")
        self.now_label.setTextInteractionFlags(Qt.TextSelectableByMouse)
        now_row.addWidget(self.now_label, 1)
        self.copy_now_s = self._small_btn("复制秒", lambda: self._copy(self.copy_now_s, str(time.time_ns() // 10 ** 9)))
        self.copy_now_ms = self._small_btn("复制毫秒", lambda: self._copy(self.copy_now_ms, str(time.time_ns() // 10 ** 6)))
        now_row.addWidget(self.copy_now_s)
        now_row.addWidget(self.copy_now_ms)
        now_row.addWidget(self._small_btn("填入", lambda: self.input_edit.setText(str(int(time.time())))))
        layout.addLayout(now_row)

        in_row = QHBoxLayout()
        self.input_edit = QLineEdit()
        self.input_edit.setPlaceholderText("时间戳或日期，如 1731552000 / 1731552000123 / 2026-11-14 12:00:00 / 2026-11-14T04:00:00Z")
        self.input_edit.setStyleSheet(_lineedit_style())
        self.input_edit.setFont(_dt_mono())
        self.input_edit.setClearButtonEnabled(True)
        self.input_edit.textChanged.connect(self._convert)
        in_row.addWidget(self.input_edit, 1)
        self.unit_combo = QComboBox()
        for name, _ in DT_UNITS:
            self.unit_combo.addItem(name)
        self.unit_combo.setStyleSheet(_combo_style())
        self.unit_combo.setToolTip("时间戳单位：自动识别按数值大小判断秒 / 毫秒 / 微秒 / 纳秒")
        self.unit_combo.currentIndexChanged.connect(self._convert)
        in_row.addWidget(self.unit_combo)
        self.zone_combo = self._zone_combo()
        self.zone_combo.setToolTip("无时区的输入按此时区解析，结果也按此时区显示")
        self.zone_combo.currentIndexChanged.connect(self._convert)
        in_row.addWidget(self.zone_combo)
        layout.addLayout(in_row)

        self.hint_label = QLabel("")
        self.hint_label.setStyleSheet("font-size: 12px;")
        layout.addWidget(self.hint_label)

        grid_host, grid, scroll = self._scroll_grid()
        grid.setHorizontalSpacing(8)
        grid.setVerticalSpacing(5)
        grid.setColumnStretch(1, 1)
        self.out_fields = {}
        rows = ["Unix 秒", "Unix 毫秒", "日期时间", "ISO 8601", "UTC", "自定义", "相对时间",
                "日历", "RFC 2822", "HTTP Date", "Unix 微秒", "Unix 纳秒"]
        for r, key in enumerate(rows):
            if key == "自定义":
                self.pattern_combo = QComboBox()
                self.pattern_combo.setEditable(True)
                self.pattern_combo.addItems(DT_PRESET_PATTERNS)
                self.pattern_combo.setStyleSheet(_combo_style())
                self.pattern_combo.setFixedWidth(150)
                self.pattern_combo.setToolTip("yyyy 年 MM 月 dd 日 HH 时 mm 分 ss 秒 SSS 毫秒 "
                                              "EEE 星期 a 上下午 Z/XXX 时区，'文字' 原样输出")
                self.pattern_combo.currentTextChanged.connect(self._convert)
                grid.addWidget(self.pattern_combo, r, 0)
            else:
                label = QLabel(key)
                label.setStyleSheet("color: #5F6368; font-size: 12px;")
                grid.addWidget(label, r, 0)
            field = self._value_field()
            grid.addWidget(field, r, 1)
            btn = QPushButton("复制")
            btn.setFixedSize(52, 24)
            btn.setCursor(QCursor(Qt.PointingHandCursor))
            btn.setStyleSheet(_secondary_btn())
            btn.clicked.connect(lambda _=False, f=field, b=btn: self._copy(b, f.text()))
            grid.addWidget(btn, r, 2)
            self.out_fields[key] = field
        layout.addWidget(scroll, 1)
        return page

    def _tick(self):
        ns = time.time_ns()
        local = dt_in_zone(dt_from_ns(ns), dt_zone(self.zone_combo.currentIndex()))
        self.now_label.setText(f"{ns // 10 ** 9}   {ns // 10 ** 6}   {dt_format(local, 'yyyy-MM-dd HH:mm:ss')}")
        if self._ns is not None:
            self.out_fields["相对时间"].setText(dt_relative(self._ns, ns))

    def _convert(self):
        text = self.input_edit.text().strip()
        tz = dt_zone(self.zone_combo.currentIndex())
        if not text:
            self._show_result(None, "", tz)
            return
        try:
            ns, label = dt_parse(text, tz, DT_UNITS[self.unit_combo.currentIndex()][1])
            self._show_result(ns, label, tz)
        except (ValueError, ArithmeticError) as e:
            self._show_result(None, str(e) or "无法识别", tz, error=True)

    def _show_result(self, ns, label, tz, error=False):
        self._ns = ns
        color = "#D93025" if error else "#188038"
        self.hint_label.setStyleSheet(f"color: {color}; font-size: 12px;")
        self.hint_label.setText(("✗ " if error else "✓ 识别为 ") + label if label else "")
        if ns is None:
            for field in self.out_fields.values():
                field.clear()
            return
        utc = dt_from_ns(ns)
        local = dt_in_zone(utc, tz)
        iso_frac = "" if ns % 10 ** 9 == 0 else ".SSS"
        year = local.year
        leap = year % 4 == 0 and (year % 100 != 0 or year % 400 == 0)
        iso_year, iso_week, _ = local.isocalendar()
        try:
            rfc = email.utils.format_datetime(local)
            http = email.utils.format_datetime(utc, usegmt=True)
        except (ValueError, OverflowError):
            rfc = http = ""
        values = {
            "Unix 秒": str(ns // 10 ** 9),
            "Unix 毫秒": str(ns // 10 ** 6),
            "Unix 微秒": str(ns // 10 ** 3),
            "Unix 纳秒": str(ns),
            "日期时间": dt_format(local, "yyyy-MM-dd HH:mm:ss" + iso_frac),
            "ISO 8601": dt_format(local, f"yyyy-MM-dd'T'HH:mm:ss{iso_frac}XXX"),
            "UTC": dt_format(utc, f"yyyy-MM-dd'T'HH:mm:ss{iso_frac}'Z'"),
            "RFC 2822": rfc,
            "HTTP Date": http,
            "自定义": dt_format(local, self.pattern_combo.currentText()),
            "相对时间": dt_relative(ns),
            "日历": (f"星期{DT_WEEKDAYS[local.weekday()]} · 第 {local.timetuple().tm_yday} 天"
                     f" · ISO {iso_year}-W{iso_week:02d} · 第 {(local.month - 1) // 3 + 1} 季度"
                     f" · {'闰年' if leap else '平年'}"),
        }
        for key, value in values.items():
            self.out_fields[key].setText(value)
            self.out_fields[key].setCursorPosition(0)

    # ---------- 日期计算 ----------
    def _build_calc_tab(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(12, 12, 12, 8)
        layout.setSpacing(8)

        layout.addWidget(self._section_title("时间间隔"))
        row = QHBoxLayout()
        self.span_start = self._dt_edit()
        self.span_end = self._dt_edit()
        self.span_end.setDateTime(QDateTime.currentDateTime().addDays(30))
        row.addWidget(QLabel("从"))
        row.addWidget(self.span_start, 1)
        row.addWidget(self._small_btn("⇄", self._swap_span))
        row.addWidget(QLabel("到"))
        row.addWidget(self.span_end, 1)
        row.addWidget(self._small_btn("现在", lambda: self.span_start.setDateTime(QDateTime.currentDateTime())))
        layout.addLayout(row)
        self.span_result = QLabel("")
        self.span_result.setFont(ui_font(14, 16, bold=True))
        self.span_result.setStyleSheet("color: #1A73E8;")
        self.span_result.setTextInteractionFlags(Qt.TextSelectableByMouse)
        layout.addWidget(self.span_result)
        self.span_detail = QLabel("")
        self.span_detail.setStyleSheet("color: #5F6368; font-size: 12px;")
        self.span_detail.setWordWrap(True)
        self.span_detail.setTextInteractionFlags(Qt.TextSelectableByMouse)
        layout.addWidget(self.span_detail)
        self.span_start.dateTimeChanged.connect(self._calc_span)
        self.span_end.dateTimeChanged.connect(self._calc_span)

        sep = QFrame()
        sep.setFrameShape(QFrame.HLine)
        sep.setStyleSheet("color: #E0E0E0;")
        layout.addWidget(sep)

        layout.addWidget(self._section_title("时间加减"))
        row2 = QHBoxLayout()
        self.shift_base = self._dt_edit()
        row2.addWidget(self.shift_base, 1)
        row2.addWidget(self._small_btn("现在", lambda: self.shift_base.setDateTime(QDateTime.currentDateTime())))
        self.shift_amount = QSpinBox()
        self.shift_amount.setRange(-999999, 999999)
        self.shift_amount.setValue(7)
        self.shift_amount.setPrefix("+ ")
        self.shift_amount.setFixedWidth(110)
        self.shift_amount.setStyleSheet("QSpinBox { border: 1px solid #D0D0D0; border-radius: 4px;"
                                        " padding: 4px 6px; font-size: 13px; }")
        self.shift_amount.valueChanged.connect(
            lambda v: self.shift_amount.setPrefix("+ " if v >= 0 else ""))
        row2.addWidget(self.shift_amount)
        self.shift_unit = QComboBox()
        self.shift_unit.addItems(["秒", "分钟", "小时", "天", "周", "月", "年"])
        self.shift_unit.setCurrentText("天")
        self.shift_unit.setStyleSheet(_combo_style())
        row2.addWidget(self.shift_unit)
        layout.addLayout(row2)
        res_row = QHBoxLayout()
        self.shift_result = self._value_field()
        res_row.addWidget(self.shift_result, 1)
        self.shift_copy = self._small_btn("复制", lambda: self._copy(self.shift_copy, self.shift_result.text()))
        res_row.addWidget(self.shift_copy)
        layout.addLayout(res_row)
        self.shift_detail = QLabel("")
        self.shift_detail.setStyleSheet("color: #5F6368; font-size: 12px;")
        self.shift_detail.setTextInteractionFlags(Qt.TextSelectableByMouse)
        layout.addWidget(self.shift_detail)
        self.shift_base.dateTimeChanged.connect(self._calc_shift)
        self.shift_amount.valueChanged.connect(self._calc_shift)
        self.shift_unit.currentIndexChanged.connect(self._calc_shift)
        layout.addStretch()

        self._calc_span()
        self._calc_shift()
        return page

    def _swap_span(self):
        a, b = self.span_start.dateTime(), self.span_end.dateTime()
        self.span_start.setDateTime(b)
        self.span_end.setDateTime(a)

    def _calc_span(self):
        start = self.span_start.dateTime().toPyDateTime().replace(microsecond=0)
        end = self.span_end.dateTime().toPyDateTime().replace(microsecond=0)
        total = int((end - start).total_seconds())
        lo, hi = (start, end) if total >= 0 else (end, start)
        secs = abs(total)
        d, rest = divmod(secs, 86400)
        h, rest = divmod(rest, 3600)
        m, s = divmod(rest, 60)
        parts = [f"{v} {u}" for v, u in ((d, "天"), (h, "小时"), (m, "分"), (s, "秒")) if v]
        text = "相差 " + (" ".join(parts) if parts else "0 秒")
        if total < 0:
            text += "（结束早于开始）"
        self.span_result.setText(text)
        y, mo, dd = dt_calendar_diff(lo.date(), hi.date())
        cal = " ".join(f"{v} {u}" for v, u in ((y, "年"), (mo, "个月"), (dd, "天")) if v) or "0 天"
        self.span_detail.setText(
            f"按日历：{cal}  ·  共 {secs / 86400:,.2f} 天 / {secs / 3600:,.2f} 小时 / "
            f"{secs // 60:,} 分钟 / {secs:,} 秒  ·  {secs / 604800:,.2f} 周  ·  "
            f"工作日（周一至周五）{dt_workdays(lo.date(), hi.date())} 天")

    def _calc_shift(self):
        base = self.shift_base.dateTime()
        n = self.shift_amount.value()
        unit = self.shift_unit.currentText()
        if unit == "月":
            result = base.addMonths(n)
        elif unit == "年":
            result = base.addYears(n)
        elif unit in ("天", "周"):
            result = base.addDays(n * (7 if unit == "周" else 1))
        else:
            result = base.addSecs(n * {"秒": 1, "分钟": 60, "小时": 3600}[unit])
        if not result.isValid():
            self.shift_result.setText("超出范围")
            self.shift_detail.setText("")
            return
        py = result.toPyDateTime()
        self.shift_result.setText(result.toString("yyyy-MM-dd HH:mm:ss"))
        ts = result.toSecsSinceEpoch()
        self.shift_detail.setText(f"星期{DT_WEEKDAYS[py.weekday()]}  ·  Unix 秒 {ts}  ·  毫秒 {ts * 1000}"
                                  f"  ·  {dt_relative(ts * 10 ** 9)}")

    # ---------- 时区转换 ----------
    def _build_zone_tab(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(12, 12, 12, 8)
        layout.setSpacing(8)

        row = QHBoxLayout()
        self.zone_time = self._dt_edit()
        row.addWidget(self.zone_time, 1)
        row.addWidget(self._small_btn("现在", lambda: self.zone_time.setDateTime(QDateTime.currentDateTime())))
        row.addWidget(QLabel("所在时区"))
        self.zone_src = self._zone_combo(2)
        row.addWidget(self.zone_src)
        layout.addLayout(row)
        note = QLabel("按真实时区规则换算，自动处理夏令时；“+1 天”表示与源时区不在同一天")
        note.setStyleSheet("color: #9AA0A6; font-size: 11px;")
        layout.addWidget(note)

        grid_host, grid, scroll = self._scroll_grid()
        grid.setHorizontalSpacing(18)
        grid.setVerticalSpacing(4)
        grid.setColumnStretch(4, 1)
        self.zone_rows = []
        for i, (name, _, _) in enumerate(DT_ZONES):
            cells = [QLabel(name), QLabel(""), QLabel(""), QLabel("")]
            for c, cell in enumerate(cells):
                cell.setTextInteractionFlags(Qt.TextSelectableByMouse)
                if c in (1, 2):
                    cell.setFont(_dt_mono())
                grid.addWidget(cell, i, c)
            self.zone_rows.append(cells)
        layout.addWidget(scroll, 1)

        self.zone_time.dateTimeChanged.connect(self._calc_zones)
        self.zone_src.currentIndexChanged.connect(self._calc_zones)
        self._calc_zones()
        return page

    def _calc_zones(self):
        src_index = self.zone_src.currentIndex()
        naive = self.zone_time.dateTime().toPyDateTime().replace(microsecond=0)
        src = dt_localize(naive, dt_zone(src_index))
        for i, cells in enumerate(self.zone_rows):
            dt = dt_in_zone(src, dt_zone(i))
            day_diff = (dt.date() - src.date()).days
            cells[1].setText(dt_format(dt, "yyyy-MM-dd HH:mm:ss") + f"  周{DT_WEEKDAYS[dt.weekday()]}")
            cells[2].setText("UTC" + _dt_offset(dt))
            cells[3].setText(f"{day_diff:+d} 天" if day_diff else "")
            style = "color: #1A73E8; font-weight: bold;" if i == src_index else "color: #202124;"
            for cell in cells[:3]:
                cell.setStyleSheet(style)
            cells[3].setStyleSheet("color: #E37400; font-size: 12px;")


class _ClipImagePreview(QLabel):
    """剪贴板窗口右侧的图片预览：双击可以打开大图查看。"""

    double_clicked = pyqtSignal()

    def mouseDoubleClickEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.double_clicked.emit()
            return
        super().mouseDoubleClickEvent(event)


class _ClipImageView(QGraphicsView):
    """大图显示区：滚轮缩放（以鼠标位置为中心）、按住拖动平移、双击关闭。"""

    close_requested = pyqtSignal()
    zoom_changed = pyqtSignal(float)      # 当前显示比例（相对原图）

    MAX_ZOOM = 8.0

    def __init__(self, pixmap, parent=None):
        super().__init__(parent)
        self._pix = pixmap
        self._scene = QGraphicsScene(self)
        self.setScene(self._scene)
        self._item = QGraphicsPixmapItem(pixmap)
        self._item.setTransformationMode(Qt.SmoothTransformation)
        self._scene.addItem(self._item)
        self._scale = 1.0
        self._fit_scale = 1.0
        self._auto_fit = True          # 没手动缩放过，就一直跟着窗口大小自适配
        self.setFrameShape(QFrame.NoFrame)
        self.setStyleSheet("QGraphicsView { background: #202124; border: none; }")
        self.setDragMode(QGraphicsView.ScrollHandDrag)       # 放大后按住就能拖着看
        self.setTransformationAnchor(QGraphicsView.AnchorUnderMouse)
        self.setResizeAnchor(QGraphicsView.AnchorViewCenter)
        self.setRenderHints(QPainter.SmoothPixmapTransform | QPainter.Antialiasing)
        self.setAlignment(Qt.AlignCenter)
        self.setFocusPolicy(Qt.StrongFocus)

    # ---------- 缩放 ----------
    def _apply_scale(self, scale, recenter=True):
        self._scale = scale
        self.setTransform(QTransform().scale(scale, scale))
        if recenter:
            self.centerOn(self._item)
        self.zoom_changed.emit(scale)

    def fit_to_window(self):
        """整图塞进可视区；小图最多先放到 3 倍，再大就只剩模糊了。"""
        vw = max(1, self.viewport().width())
        vh = max(1, self.viewport().height())
        pw = max(1, self._pix.width())
        ph = max(1, self._pix.height())
        self._fit_scale = max(0.02, min(min(vw / pw, vh / ph), 3.0))
        self._auto_fit = True
        self._apply_scale(self._fit_scale)

    def zoom(self, factor):
        low = min(self._fit_scale, 1.0) * 0.25
        target = max(low, min(self._scale * factor, self.MAX_ZOOM))
        if abs(target - self._scale) < 1e-6:
            return
        self._auto_fit = False        # 手动缩放过就别再被窗口大小带着跑
        self._apply_scale(target, recenter=False)

    # ---------- 事件 ----------
    def wheelEvent(self, event):
        step = event.angleDelta().y() or event.angleDelta().x()
        if not step:
            return
        self.zoom(1.25 if step > 0 else 1 / 1.25)
        event.accept()

    def mouseDoubleClickEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.close_requested.emit()
            return
        super().mouseDoubleClickEvent(event)

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Escape:
            self.close_requested.emit()
            return
        if event.key() in (Qt.Key_0, Qt.Key_F):
            self.fit_to_window()
            return
        super().keyPressEvent(event)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if self._auto_fit:
            self.fit_to_window()
        else:
            self.zoom_changed.emit(self._scale)   # 只刷新百分比文字

    def showEvent(self, event):
        super().showEvent(event)
        if self._auto_fit:
            self.fit_to_window()


class ClipImageViewer(QDialog):
    """剪贴板图片的大图窗口：窗口可自由拉伸，滚轮缩放、拖动平移，双击或 Esc 关闭。"""

    def __init__(self, pixmap, info="", parent=None):
        super().__init__(parent)
        self.setWindowTitle("查看图片" + ((" · " + info) if info else ""))
        self.setStyleSheet("QDialog { background: #202124; }")
        self._pix = pixmap
        self._info = info
        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 6)
        layout.setSpacing(4)
        self.view = _ClipImageView(pixmap, self)
        self.view.close_requested.connect(self.accept)
        self.view.zoom_changed.connect(self._update_hint)
        layout.addWidget(self.view, 1)
        self.hint = QLabel("")
        self.hint.setAlignment(Qt.AlignCenter)
        self.hint.setStyleSheet("color: #9AA0A6; font-size: 12px;")
        layout.addWidget(self.hint)

        screen = QApplication.desktop().availableGeometry(self)
        area = QSize(int(screen.width() * 0.88), int(screen.height() * 0.88))
        # 默认跟按钮点开的工具窗口一样大（同一套几何），从小图到大图都从一个尺寸开始看
        gx, gy, gw, gh = tool_win_geometry()
        self.setGeometry(gx, gy, min(gw, area.width()), min(gh, area.height()))
        self.setMinimumSize(320, 240)      # 想拉多大拉多大，但别小到看不清
        self._update_hint()                # 百分比等窗口显示后由视图的 fit 补上
        self.view.setFocus()

    def _update_hint(self, scale=None):
        parts = ["滚轮缩放 · 按住拖动平移 · 双击或 Esc 关闭"]
        if scale is not None:
            parts.append("显示 %d%%" % round(scale * 100))
        if self._info:
            parts.append("原图 " + self._info)
        self.hint.setText(" · ".join(parts))

    def mouseDoubleClickEvent(self, event):
        # 双击到底部提示条这类非图片区域也当关闭，和以前一样随手就能退出
        if event.button() == Qt.LeftButton:
            self.accept()
            return
        super().mouseDoubleClickEvent(event)

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Escape:
            self.accept()
            return
        super().keyPressEvent(event)


class _TranslateWorker(QThread):
    """调接口是网络 IO，扔后台线程，别让窗口卡住。"""

    done = pyqtSignal(str, str)          # (译文, 错误信息)

    def __init__(self, text, target, settings):
        super().__init__()
        self.text = text
        self.target = target
        self.settings = settings

    def run(self):
        try:
            self.done.emit(translate_text(self.text, self.target, self.settings), "")
        except TranslateError as exc:
            self.done.emit("", str(exc))
        except Exception as exc:                 # 网络、解析、编码兜底
            self.done.emit("", "翻译失败：%s" % exc)


class TranslateSettingsDialog(QDialog):
    """接口地址 / 模型 / API Key。只存本机，不随任何请求外发。"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("翻译设置")
        self.setMinimumWidth(480)
        self.settings = translate_load_settings()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 12)
        layout.setSpacing(10)

        form = QFormLayout()
        form.setSpacing(8)
        self.base_edit = QLineEdit(self.settings.get("base_url", ""))
        self.base_edit.setPlaceholderText("https://api.deepseek.com/v1")
        self.base_edit.setStyleSheet(_lineedit_style())
        self.model_edit = QLineEdit(self.settings.get("model", ""))
        self.model_edit.setPlaceholderText("deepseek-chat")
        self.model_edit.setStyleSheet(_lineedit_style())
        self.key_edit = QLineEdit(self.settings.get("api_key", ""))
        self.key_edit.setPlaceholderText("sk-...")
        self.key_edit.setEchoMode(QLineEdit.Password)
        self.key_edit.setStyleSheet(_lineedit_style())
        self.timeout_spin = QSpinBox()
        self.timeout_spin.setRange(5, 300)
        self.timeout_spin.setSuffix(" 秒")
        self.timeout_spin.setValue(int(self.settings.get("timeout") or 40))
        form.addRow("接口地址", self.base_edit)
        form.addRow("模型", self.model_edit)
        form.addRow("API Key", self.key_edit)
        form.addRow("超时", self.timeout_spin)
        layout.addLayout(form)

        hint = QLabel(TRANSLATE_PROVIDERS_HINT +
                      "\n这份配置是公共的：文字识别选「大模型识别」时用的也是它，改一处两边同步。\n"
                      "保存在本机 ~/.personal_toolbox/llm_settings.json（设置 → 大模型 里也能改）")
        hint.setWordWrap(True)
        hint.setStyleSheet("color: #80868B; font-size: 11px;")
        layout.addWidget(hint)

        buttons = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        buttons.button(QDialogButtonBox.Save).setText("保存")
        buttons.button(QDialogButtonBox.Save).setStyleSheet(_primary_btn())
        buttons.button(QDialogButtonBox.Cancel).setText("取消")
        buttons.button(QDialogButtonBox.Cancel).setStyleSheet(_secondary_btn())
        buttons.accepted.connect(self.save)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def save(self):
        data = {"base_url": self.base_edit.text().strip(),
                "model": self.model_edit.text().strip(),
                "api_key": self.key_edit.text().strip(),
                "target": self.settings.get("target") or "自动",
                "timeout": self.timeout_spin.value()}
        if not data["base_url"] or not data["model"]:
            QMessageBox.warning(self, "提示", "接口地址和模型不能为空", QMessageBox.Ok)
            return
        try:
            self.settings = translate_save_settings(data)
        except OSError as exc:
            QMessageBox.warning(self, "保存失败", str(exc), QMessageBox.Ok)
            return
        self.accept()


class TranslateWindow(QMainWindow):
    """翻译窗口：左边原文（可编辑），右边译文。

    入口有三处：主界面「翻译」、剪贴板条目右键「翻译这条」、全局快捷键翻译当前剪贴板。
    """

    def __init__(self):
        super().__init__()
        self.setWindowTitle("翻译")
        self.setGeometry(*tool_win_geometry())
        self.setStyleSheet("QMainWindow { background: #FFFFFF; }")
        self._worker = None
        self._discard_pending = False
        self._settings = translate_load_settings()
        self.init_ui()

    def init_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)
        layout.setContentsMargins(15, 15, 15, 10)
        layout.setSpacing(8)

        top = QHBoxLayout()
        top.setSpacing(8)
        top.addWidget(QLabel("翻成:"))
        self.lang_combo = QComboBox()
        self.lang_combo.addItems(TRANSLATE_LANGUAGES)
        self.lang_combo.setMinimumHeight(26)
        self.lang_combo.setFixedHeight(28)
        self.lang_combo.setMinimumWidth(90)
        target = self._settings.get("target") or "自动"
        if target in TRANSLATE_LANGUAGES:
            self.lang_combo.setCurrentText(target)
        top.addWidget(self.lang_combo)
        self.go_btn = QPushButton("翻译")
        self.go_btn.setFixedSize(76, 28)
        self.go_btn.setCursor(QCursor(Qt.PointingHandCursor))
        self.go_btn.setStyleSheet("""
            QPushButton { color: #FFFFFF; background: #1A73E8; border: none; border-radius: 4px; font-size: 12px; }
            QPushButton:hover { background: #1557B0; }
            QPushButton:disabled { background: #B9C6DA; }
        """)
        self.go_btn.clicked.connect(self.translate_now)
        top.addWidget(self.go_btn)
        self.settings_btn = QPushButton("设置")
        self.settings_btn.setFixedSize(56, 28)
        self.settings_btn.setCursor(QCursor(Qt.PointingHandCursor))
        self.settings_btn.setStyleSheet(_secondary_btn())
        self.settings_btn.clicked.connect(self.open_settings)
        top.addWidget(self.settings_btn)
        self.clear_btn = QPushButton("清空")
        self.clear_btn.setFixedSize(56, 28)
        self.clear_btn.setCursor(QCursor(Qt.PointingHandCursor))
        self.clear_btn.setStyleSheet(_secondary_btn())
        self.clear_btn.setToolTip("清空原文和译文，方便换一段内容")
        self.clear_btn.clicked.connect(self.clear_all)
        top.addWidget(self.clear_btn)
        self.status_label = QLabel("")
        self.status_label.setStyleSheet("color: #80868B; font-size: 11px;")
        top.addWidget(self.status_label, 1)
        layout.addLayout(top)

        split = QSplitter(Qt.Horizontal)
        self.source_edit = QPlainTextEdit()
        self.source_edit.setPlaceholderText("粘贴或输入要翻译的内容，Ctrl+Enter 翻译")
        self.source_edit.setStyleSheet(_plain_style() + """
            QPlainTextEdit { font-family: "PingFang SC", "Microsoft YaHei", sans-serif;
                font-size: 13px; background: #FFFFFF; }
        """)
        split.addWidget(self.source_edit)
        self.result_edit = QPlainTextEdit()
        self.result_edit.setReadOnly(True)
        self.result_edit.setPlaceholderText("译文会显示在这里")
        self.result_edit.setStyleSheet(_plain_style() + """
            QPlainTextEdit { font-family: "PingFang SC", "Microsoft YaHei", sans-serif;
                font-size: 13px; background: #FAFAFA; }
        """)
        split.addWidget(self.result_edit)
        split.setSizes([340, 340])
        layout.addWidget(split, 1)

        bottom = QHBoxLayout()
        bottom.setSpacing(8)
        self.hint_label = QLabel("DeepSeek / 豆包方舟 / OpenAI 兼容接口均可 · 剪贴板条目右键可翻译")
        self.hint_label.setStyleSheet("color: #9AA0A6; font-size: 11px;")
        self.hint_label.setWordWrap(True)
        bottom.addWidget(self.hint_label, 1)
        self.copy_btn = QPushButton("复制译文")
        self.copy_btn.setFixedSize(90, 28)
        self.copy_btn.setCursor(QCursor(Qt.PointingHandCursor))
        self.copy_btn.setStyleSheet(_secondary_btn())
        self.copy_btn.clicked.connect(self.copy_result)
        bottom.addWidget(self.copy_btn)
        layout.addLayout(bottom)

        action = QAction(self)
        action.setShortcut(QKeySequence("Ctrl+Return"))
        action.triggered.connect(self.translate_now)
        self.addAction(action)

    # ---------- 交互 ----------
    def set_source(self, text, auto=False):
        self.source_edit.setPlainText(text or "")
        if not (text or "").strip():
            return
        target = translate_pick_target(text, "自动")
        self.lang_combo.setCurrentText("自动")
        self._status("检测到原文，准备翻成%s" % target)
        if auto:
            self.translate_now()

    def _status(self, text, error=False):
        self.status_label.setStyleSheet("color: %s; font-size: 11px;"
                                        % ("#C5221F" if error else "#80868B"))
        self.status_label.setText(text)

    def translate_now(self):
        if self._worker is not None and self._worker.isRunning():
            return
        text = self.source_edit.toPlainText().strip()
        if not text:
            self._status("先输入或粘贴要翻译的内容", error=True)
            return
        settings = translate_load_settings()
        self._settings = settings
        if not (settings.get("api_key") or "").strip():
            self._status("还没配置 API Key", error=True)
            self.open_settings()
            return
        target = self.lang_combo.currentText()
        if settings.get("target") != target:
            settings = dict(settings, target=target)
            try:
                translate_save_settings(settings)
            except OSError:
                pass
        self._status("翻译中…")
        self.go_btn.setEnabled(False)
        self.result_edit.setPlaceholderText("翻译中…")
        self._worker = _TranslateWorker(text, target, settings)
        self._worker.done.connect(self._on_translated)
        self._worker.start()

    def _on_translated(self, text, error):
        self.go_btn.setEnabled(True)
        if getattr(self, "_discard_pending", False):
            self._discard_pending = False
            return
        if error:
            self._status(error, error=True)
            self.result_edit.setPlaceholderText("译文会显示在这里")
            return
        self.result_edit.setPlainText(text)
        self._status("完成 · 已缓存，同样内容再翻不花钱")

    def copy_result(self):
        text = self.result_edit.toPlainText().strip()
        if not text:
            self._status("还没有译文", error=True)
            return
        QApplication.clipboard().setText(text)
        self._status("译文已复制")

    def clear_all(self):
        """清空原文和译文；翻译还没回来时把结果丢掉，免得清空后又自己冒出来。"""
        self._discard_pending = self._worker is not None and self._worker.isRunning()
        self.source_edit.clear()
        self.result_edit.setPlainText("")
        self.result_edit.setPlaceholderText("译文会显示在这里")
        self.go_btn.setEnabled(True)
        self._status("已清空")
        self.source_edit.setFocus()

    def open_settings(self):
        dialog = TranslateSettingsDialog(self)
        if dialog.exec_() == QDialog.Accepted:
            self._settings = dialog.settings
            self._status("设置已保存")


_translate_window = None


def _forget_translate_window(*_args):
    global _translate_window
    _translate_window = None


def open_translate_window(text="", parent=None, auto=False):
    """全局唯一的翻译窗口；带 text 时顺手填进原文框。"""
    global _translate_window
    window = _translate_window
    if window is not None:
        try:
            window.windowTitle()
        except RuntimeError:                # 底层 C++ 对象已经被销毁
            window = None
    if window is None:
        window = TranslateWindow()
        window.destroyed.connect(_forget_translate_window)
        _translate_window = window
    if text:
        window.set_source(text, auto=auto)
    window.show()
    window.raise_()
    window.activateWindow()
    return window


def _win_key(vk, up=False):
    """按下 / 松开一个虚拟键（只用于模拟一次 Ctrl+C）。"""
    ctypes.windll.user32.keybd_event(vk, 0, 2 if up else 0, 0)


def grab_selected_text(timeout=1.0):
    """抓当前应用的选中文字，且不占用你的剪贴板。

    做法：先把剪贴板内容整份备份 → 模拟一次 Ctrl+C → 读到文字后立刻把原内容放回去。
    返回 (text, error)；text 为空时 error 是要提示给用户的原因。
    """
    if platform.system() != "Windows":
        return "", "「翻译选中文字」目前只支持 Windows；mac 可以先复制再按翻译剪贴板的快捷键"
    clipboard = QApplication.clipboard()
    mime = clipboard.mimeData()
    saved = {}
    if mime is not None:
        for fmt in mime.formats():
            saved[fmt] = QByteArray(mime.data(fmt))
    mark = clipboard_sequence()
    # 触发快捷键时 Alt / Shift / Win 还按着，不松开的话目标应用收到的是 Ctrl+Alt+C
    for vk in (0x12, 0x10, 0x5B, 0x5C):
        _win_key(vk, up=True)
    time.sleep(0.04)
    _win_key(0xA2)          # 左 Ctrl 按下（物理上还按着，这里只是保证状态一致）
    _win_key(0x43)          # C
    _win_key(0x43, up=True)
    _win_key(0xA2, up=True)
    text = ""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        QApplication.processEvents()
        seq = clipboard_sequence()
        if seq is not None and seq != mark:
            current = clipboard.mimeData()
            if current is not None and current.hasText():
                text = current.text()
            break
        time.sleep(0.02)
    if saved:                                   # 把剪贴板原样还原（文字、图片、富文本格式都带上）
        restore = QMimeData()
        for fmt, payload in saved.items():
            restore.setData(fmt, payload)
        clipboard.setMimeData(restore)
    if not (text or "").strip():
        return "", "没抓到选中的文字（这个应用可能不支持模拟复制）"
    return text, ""


def _translate_popup(text, parent=None):
    """翻译窗口贴着鼠标弹出，不挡右键菜单也不跑到屏幕外。"""
    window = open_translate_window(text, parent, auto=True)
    cursor = QCursor.pos()
    screen = QApplication.screenAt(cursor) or QApplication.primaryScreen()
    area = screen.availableGeometry() if screen is not None else QRect(0, 0, 1280, 800)
    width = min(window.width() or 720, area.width() - 40)
    height = min(window.height() or 480, area.height() - 40)
    x = min(max(area.left() + 12, cursor.x() + 16), area.right() - width - 12)
    y = min(max(area.top() + 12, cursor.y() + 16), area.bottom() - height - 12)
    window.resize(width, height)
    window.move(x, y)
    window.raise_()
    window.activateWindow()
    return window


class ClipboardHistoryWindow(QMainWindow):
    """剪贴板：记录复制过的文字和图片，可搜索、预览、一键复制回去。

    macOS 和 Windows 都没有开放「读系统剪贴板历史」的接口，所以只能在工具箱运行
    期间自己记录（窗口关掉、缩到托盘也在记，因为监听挂在窗口对象上）。记录落盘
    到 ~/.personal_toolbox/clipboard_history.json，图片与长文本单独存文件。
    """

    MAX_ITEMS = 300          # 最多保留多少条
    INLINE_LIMIT = 4000      # 文字超过这个长度就单独存文件，历史索引保持轻量
    PREVIEW_LIMIT = 200000   # 预览区最多灌这么多字符，再长会拖慢界面

    def __init__(self):
        super().__init__()
        self.setWindowTitle("剪贴板")
        self.setGeometry(*tool_win_geometry())
        self.setStyleSheet("QMainWindow { background: #FFFFFF; }")
        root = os.path.join(os.path.expanduser("~"), ".personal_toolbox")
        self.data_dir = os.path.join(root, "clipboard")
        self.index_path = os.path.join(root, "clipboard_history.json")
        self.items = []          # 最新的在最前面
        self.rows = []           # 搜索过滤后的下标
        self._last_key = None
        self._capturing = False
        self._pix = None
        self._save_timer = QTimer(self)
        self._save_timer.setSingleShot(True)
        self._save_timer.setInterval(800)
        self._save_timer.timeout.connect(self.save)
        self.init_ui()
        self.load()
        self.refresh_list()
        QApplication.clipboard().dataChanged.connect(self._on_clipboard_changed)
        self._last_seq = clipboard_sequence()
        # 「翻译选中文字」会临时借一次剪贴板，期间不要把它记进历史
        self._suppress_until = 0.0
        # macOS 上别的程序复制不会发 dataChanged，所以再按变更序号轻量轮询
        self._poll = QTimer(self)
        self._poll.setInterval(600)
        self._poll.timeout.connect(self._poll_sequence)
        self._poll.start()
        QTimer.singleShot(400, self.capture_now)   # 打开时先把当前剪贴板收进来

    # ---------- 界面 ----------
    def init_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)
        layout.setContentsMargins(12, 12, 12, 10)
        layout.setSpacing(10)

        top = QHBoxLayout()
        top.setSpacing(8)
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("搜索文字内容")
        self.search_input.setStyleSheet(_lineedit_style())
        self.search_input.textChanged.connect(self.refresh_list)
        self.pause_box = QCheckBox("暂停记录")
        self.pause_box.setStyleSheet("QCheckBox { color: #5F6368; font-size: 12px; }")
        clear_btn = QPushButton("清空")
        clear_btn.setStyleSheet(_secondary_btn())
        clear_btn.setFixedHeight(28)
        clear_btn.clicked.connect(self.clear_all)
        top.addWidget(self.search_input, 1)
        top.addWidget(self.pause_box)
        top.addWidget(clear_btn)
        layout.addLayout(top)

        split = QSplitter(Qt.Horizontal)
        self.list = QListWidget()
        self.list.setIconSize(QSize(52, 52))
        self.list.setUniformItemSizes(False)
        self.list.setTextElideMode(Qt.ElideRight)
        self.list.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.list.setStyleSheet("""
            QListWidget { border: 1px solid #E0E0E0; border-radius: 4px; background: #FFFFFF; }
            QListWidget::item { padding: 6px 8px; border-bottom: 1px solid #F1F1F1; }
            QListWidget::item:selected { background: #E8F0FE; color: #202124; }
        """)
        self.list.currentRowChanged.connect(self.show_preview)
        self.list.itemDoubleClicked.connect(lambda _item: self.copy_selected())
        self.list.setContextMenuPolicy(Qt.CustomContextMenu)
        self.list.customContextMenuRequested.connect(self.show_context_menu)
        split.addWidget(self.list)

        right = QWidget()
        right_layout = QVBoxLayout(right)
        right_layout.setContentsMargins(0, 0, 0, 0)
        right_layout.setSpacing(0)
        self.text_view = QPlainTextEdit()
        self.text_view.setReadOnly(True)
        self.text_view.setLineWrapMode(QPlainTextEdit.NoWrap)
        self.text_view.setStyleSheet(_plain_style() + """
            QPlainTextEdit { font-family: "Menlo", "Consolas", "PingFang SC", monospace;
                font-size: 12px; background: #FAFAFA; }
        """)
        self.image_view = _ClipImagePreview("选中左侧一条记录查看预览")
        self.image_view.setAlignment(Qt.AlignCenter)
        self.image_view.setStyleSheet("border: 1px solid #E0E0E0; border-radius: 4px;"
                                      " background: #FAFAFA; color: #9AA0A6; font-size: 12px;")
        self.image_view.setMinimumSize(120, 120)
        self.image_view.double_clicked.connect(self.open_image_preview)
        right_layout.addWidget(self.text_view, 1)
        right_layout.addWidget(self.image_view, 1)
        split.addWidget(right)
        split.setStretchFactor(0, 0)
        split.setStretchFactor(1, 1)
        split.setSizes([320, 440])
        layout.addWidget(split, 1)

        bottom = QHBoxLayout()
        bottom.setSpacing(8)
        self.info_label = QLabel("")
        self.info_label.setStyleSheet("color: #9AA0A6; font-size: 12px;")
        self.info_label.setTextInteractionFlags(Qt.TextSelectableByMouse)
        copy_btn = QPushButton("复制到剪贴板")
        copy_btn.setStyleSheet(_primary_btn())
        copy_btn.setFixedHeight(30)
        copy_btn.clicked.connect(self.copy_selected)
        del_btn = QPushButton("删除这条")
        del_btn.setStyleSheet(_secondary_btn())
        del_btn.setFixedHeight(30)
        del_btn.clicked.connect(self.delete_selected)
        bottom.addWidget(self.info_label, 1)
        bottom.addWidget(del_btn)
        bottom.addWidget(copy_btn)
        layout.addLayout(bottom)
        self.show_text_preview(True)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if self._pix is not None and self.image_view.isVisible():
            self._fit_image()

    def show_text_preview(self, text_mode):
        self.text_view.setVisible(text_mode)
        self.image_view.setVisible(not text_mode)

    def _fit_image(self):
        if self._pix is None:
            return
        area = self.image_view.size() - QSize(8, 8)
        if area.width() <= 0 or area.height() <= 0:
            return
        pix = self._pix
        if pix.width() > area.width() or pix.height() > area.height():
            pix = pix.scaled(area, Qt.KeepAspectRatio, Qt.SmoothTransformation)
        self.image_view.setPixmap(pix)

    # ---------- 记录 ----------
    def _suppressed(self):
        return time.monotonic() < self._suppress_until

    def _on_clipboard_changed(self):
        if self._capturing or self._suppressed():
            return
        self.capture_now()

    def _poll_sequence(self):
        if self._capturing or self.pause_box.isChecked() or self._suppressed():
            return
        seq = clipboard_sequence()
        if seq is None or seq == self._last_seq:
            return
        self._last_seq = seq
        self.capture_now()

    def capture_now(self):
        """读一次当前剪贴板，是图片或文字就记一条（重复内容会跳过）。"""
        if self.pause_box.isChecked() or self._suppressed():
            return
        cb = QApplication.clipboard()
        data = cb.mimeData()
        if data is None:
            return
        self._capturing = True
        self._last_seq = clipboard_sequence()
        try:
            if data.hasImage():
                img = cb.image()
                if not img.isNull():
                    self._add_image(img)
                    return
            if data.hasText():
                self._add_text(data.text())
        except RuntimeError:
            pass                              # 剪贴板被别的程序抢走时的瞬间异常
        finally:
            self._capturing = False

    def _add_text(self, text):
        if not text or not text.strip():
            return
        digest = hashlib.sha1(text.encode("utf-8", "replace")).hexdigest()
        if digest == self._last_key:
            return
        self._last_key = digest
        entry = {"kind": "text", "ts": int(time.time()), "size": len(text),
                 "preview": text[:120]}
        if len(text) > self.INLINE_LIMIT:
            entry["file"] = self._write_blob(text, ".txt")
        else:
            entry["text"] = text
        self._push(entry)

    def _add_image(self, img):
        self._ensure_dir()
        name = "img_%d_%s.png" % (int(time.time()), uuid.uuid4().hex[:8])
        path = os.path.join(self.data_dir, name)
        if not img.save(path, "PNG"):
            return
        try:
            with open(path, "rb") as f:
                digest = hashlib.sha1(f.read()).hexdigest()
        except OSError:
            return
        if digest == self._last_key:
            try:
                os.remove(path)
            except OSError:
                pass
            return
        self._last_key = digest
        self._push({"kind": "image", "ts": int(time.time()), "file": name,
                    "w": img.width(), "h": img.height(),
                    "size": os.path.getsize(path), "preview": "图片 %d×%d" % (img.width(), img.height())})

    def _write_blob(self, text, ext):
        self._ensure_dir()
        name = "txt_%d_%s%s" % (int(time.time()), uuid.uuid4().hex[:8], ext)
        try:
            with open(os.path.join(self.data_dir, name), "w", encoding="utf-8") as f:
                f.write(text)
        except OSError:
            return ""
        return name

    def _ensure_dir(self):
        try:
            os.makedirs(self.data_dir, exist_ok=True)
        except OSError:
            pass

    def _entry_path(self, entry):
        return os.path.join(self.data_dir, entry.get("file", ""))

    def entry_text(self, entry):
        if entry.get("kind") != "text":
            return ""
        if entry.get("text") is not None:
            return entry["text"]
        name = entry.get("file")
        if not name:
            return ""
        try:
            with open(self._entry_path(entry), "r", encoding="utf-8", errors="replace") as f:
                return f.read()
        except OSError:
            return ""

    def _push(self, entry):
        self.items.insert(0, entry)
        dropped = self.items[self.MAX_ITEMS:]
        del self.items[self.MAX_ITEMS:]
        for old in dropped:
            self._drop_files(old)
        self.refresh_list()
        if self.rows:
            self.list.setCurrentRow(0)
        self._save_timer.start()

    def _drop_files(self, entry):
        name = entry.get("file")
        if not name:
            return
        try:
            os.remove(self._entry_path(entry))
        except OSError:
            pass

    # ---------- 列表 ----------
    def refresh_list(self):
        keyword = self.search_input.text().strip().lower()
        self.rows = []
        self.list.blockSignals(True)
        self.list.clear()
        for index, entry in enumerate(self.items):
            hay = (entry.get("preview") or "").lower()
            if keyword and keyword not in hay:
                continue
            self.rows.append(index)
            stamp = time.localtime(entry.get("ts", 0))
            when = (time.strftime("%H:%M:%S", stamp) if time.strftime("%Y%m%d", stamp) == time.strftime("%Y%m%d")
                    else time.strftime("%m-%d %H:%M", stamp))
            kind = "图片" if entry.get("kind") == "image" else "文字"
            preview = (entry.get("preview") or "").replace("\n", " ").replace("\r", " ")
            preview = " ".join(preview.split())
            if len(preview) > 34:
                preview = preview[:34] + "…"
            item = QListWidgetItem("%s  %s  %s" % (when, kind, preview or "（空）"))
            item.setToolTip((entry.get("preview") or "")[:400])
            icon = self._entry_icon(entry)
            if icon is not None:
                item.setIcon(icon)
            self.list.addItem(item)
        self.list.blockSignals(False)
        if self.rows:
            self.list.setCurrentRow(min(self.list.currentRow() if self.list.currentRow() >= 0 else 0,
                                       len(self.rows) - 1))
            self.show_preview(self.list.currentRow())
        else:
            self._pix = None
            self.text_view.setPlainText("")
            self.image_view.setPixmap(QPixmap())
            self.image_view.setText("还没有记录。复制一段文字或一张图片就会出现在这里。")
            self.image_view.setToolTip("")
            self.show_text_preview(False)
            self.info_label.setText("共 0 条")

    def _entry_icon(self, entry):
        if entry.get("kind") != "image":
            return None
        path = self._entry_path(entry)
        if not os.path.exists(path):
            return None
        pix = QPixmap(path)
        if pix.isNull():
            return None
        return QIcon(pix.scaled(52, 52, Qt.KeepAspectRatio, Qt.SmoothTransformation))

    def _selected_entry(self):
        row = self.list.currentRow()
        if row < 0 or row >= len(self.rows):
            return None
        return self.items[self.rows[row]]

    def open_image_preview(self):
        """双击右侧预览：把当前图片按屏幕大小放大看，文字记录没有可放大的东西。"""
        entry = self._selected_entry()
        if entry is None or entry.get("kind") != "image":
            return
        if self._pix is None or self._pix.isNull():
            return
        info = "%d×%d" % (self._pix.width(), self._pix.height())
        ClipImageViewer(self._pix, info, self).exec_()

    def show_preview(self, row):
        entry = self._selected_entry()
        if entry is None:
            return
        when = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(entry.get("ts", 0)))
        size = entry.get("size") or 0
        if entry.get("kind") == "image":
            path = self._entry_path(entry)
            self._pix = QPixmap(path) if os.path.exists(path) else None
            if self._pix is not None and not self._pix.isNull():
                self.image_view.setText("")
                self.image_view.setToolTip("双击查看大图（可滚轮缩放）")
                self.show_text_preview(False)
                self._fit_image()
            else:
                self.image_view.setText("图片文件已丢失")
                self.image_view.setToolTip("")
                self.show_text_preview(False)
            self.info_label.setText("图片 · %d×%d · %.1f KB · %s · 共 %d 条"
                                    % (entry.get("w", 0), entry.get("h", 0), size / 1024.0,
                                       when.replace("-", "/"), len(self.items)))
            return
        text = self.entry_text(entry)
        shown = text[:self.PREVIEW_LIMIT]
        if len(text) > self.PREVIEW_LIMIT:
            shown += "\n\n…（预览到 %d 字符，复制时仍按完整内容）" % self.PREVIEW_LIMIT
        self.text_view.setPlainText(shown)
        self._pix = None
        self.show_text_preview(True)
        self.info_label.setText("文字 · %d 字符 · %s · 共 %d 条"
                                % (len(text), when.replace("-", "/"), len(self.items)))

    # ---------- 操作 ----------
    def copy_selected(self):
        entry = self._selected_entry()
        if entry is None:
            QMessageBox.information(self, "剪贴板", "先选一条记录。")
            return
        if self.copy_entry(entry):
            self.info_label.setText("已复制到剪贴板 · 共 %d 条" % len(self.items))

    def show_context_menu(self, pos):
        """右键：复制 / 翻译这条 / 删除。"""
        item = self.list.itemAt(pos)
        entry = None
        if item is not None:
            self.list.setCurrentItem(item)
            entry = self._selected_entry()
        menu = QMenu(self)
        copy_action = menu.addAction("复制到剪贴板")
        translate_action = menu.addAction("翻译这条…")
        menu.addSeparator()
        delete_action = menu.addAction("删除这条")
        if entry is None:
            for action in (copy_action, translate_action, delete_action):
                action.setEnabled(False)
        elif entry.get("kind") == "image":
            translate_action.setEnabled(False)
            translate_action.setText("翻译这条…（图片不支持）")
        chosen = menu.exec_(self.list.viewport().mapToGlobal(pos))
        if chosen is None:
            return
        if chosen is copy_action:
            self.copy_selected()
        elif chosen is translate_action:
            text = self.entry_text(entry)
            if text and text.strip():
                open_translate_window(text, self, auto=True)
            else:
                self.info_label.setText("这条内容读不到了，无法翻译")
        elif chosen is delete_action:
            self.delete_selected()

    def copy_entry(self, entry, quiet=False):
        """把指定条目写回系统剪贴板；返回是否成功。quiet 时不弹提示框（快选面板用）。"""
        if not entry:
            return False
        cb = QApplication.clipboard()
        self._capturing = True
        try:
            if entry.get("kind") == "image":
                path = self._entry_path(entry)
                pix = QPixmap(path) if os.path.exists(path) else QPixmap()
                if pix.isNull():
                    if not quiet:
                        QMessageBox.warning(self, "剪贴板", "图片文件不存在了。")
                    return False
                cb.setPixmap(pix)
                self._last_key = self._file_digest(path)
            else:
                text = self.entry_text(entry)
                if not text:
                    if not quiet:
                        QMessageBox.warning(self, "剪贴板", "这条记录的内容读不到了。")
                    return False
                cb.setText(text)
                # 记下这次写的指纹，免得监听又把它当成新内容存一遍
                self._last_key = hashlib.sha1(text.encode("utf-8", "replace")).hexdigest()
        finally:
            self._capturing = False
        return True

    @staticmethod
    def _file_digest(path):
        try:
            with open(path, "rb") as f:
                return hashlib.sha1(f.read()).hexdigest()
        except OSError:
            return None

    def delete_selected(self):
        entry = self._selected_entry()
        if entry is None:
            return
        row = self.list.currentRow()
        self._drop_files(entry)
        self.items.remove(entry)
        self.refresh_list()
        if self.rows:
            self.list.setCurrentRow(min(row, len(self.rows) - 1))
        self._save_timer.start()

    def clear_all(self):
        if not self.items:
            return
        if QMessageBox.question(self, "剪贴板", "清空全部 %d 条记录？" % len(self.items),
                                QMessageBox.Yes | QMessageBox.No, QMessageBox.No) != QMessageBox.Yes:
            return
        for entry in self.items:
            self._drop_files(entry)
        self.items = []
        self.refresh_list()
        self.save()

    # ---------- 落盘 ----------
    def load(self):
        try:
            with open(self.index_path, "r", encoding="utf-8") as f:
                data = json.load(f)
        except (OSError, ValueError):
            return
        entries = data.get("items") if isinstance(data, dict) else None
        if not isinstance(entries, list):
            return
        valid = []
        for entry in entries[:self.MAX_ITEMS]:
            if not isinstance(entry, dict) or entry.get("kind") not in ("text", "image"):
                continue
            if entry.get("file") and not os.path.exists(self._entry_path(entry)):
                continue
            valid.append(entry)
        self.items = valid

    def save(self):
        try:
            os.makedirs(os.path.dirname(self.index_path), exist_ok=True)
            payload = json.dumps({"items": self.items}, ensure_ascii=False)
            _write_text(self.index_path, payload)
        except (OSError, ValueError):
            pass


def _palette_log(msg):
    """快选面板的排查日志：快捷键按了没反应时，先看 ~/.personal_toolbox/palette.log。"""
    try:
        path = os.path.join(os.path.expanduser("~"), ".personal_toolbox", "palette.log")
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "a", encoding="utf-8") as f:
            f.write("%s %s\n" % (time.strftime("%Y-%m-%d %H:%M:%S"), msg))
    except OSError:
        pass


def paste_entry_to_app(history, entry, prev_target=None, on_result=None):
    """把快选出来的条目写回剪贴板并粘贴到刚才的应用；复制失败返回 False。"""
    if not history.copy_entry(entry, quiet=True):
        return False
    activated = True
    if prev_target:
        try:
            if platform.system() == "Darwin":
                _mac_reactivate(prev_target)
            elif platform.system() == "Windows":
                activated = activate_window(prev_target)
                _palette_log("激活目标 ok=%s hwnd=%s" % (activated, prev_target))
        except Exception:
            activated = False

    def _send():
        ok = False
        if platform.system() == "Windows":
            # 抢前台可能被系统拦一次，发 Ctrl+V 前再确认一遍，避免粘到别的应用里
            if not activated and prev_target:
                activated_retry = activate_window(prev_target)
                _palette_log("重试激活 ok=%s" % activated_retry)
                if activated_retry:
                    ok = bool(simulate_paste())
            else:
                ok = bool(simulate_paste())
            try:
                _palette_log("粘贴后前台 hwnd=%s 目标=%s" % (foreground_window(), prev_target))
            except Exception:
                pass
        else:
            ok = bool(simulate_paste())
        if on_result is not None:
            on_result(bool(ok))

    # 等系统把前台交还给目标应用再发按键，否则 ⌘V 会落在工具箱自己身上
    QTimer.singleShot(220, _send)
    return True


class ClipboardPalette(QDialog):
    """快捷键呼出的剪贴板快选：浮在鼠标位置，但不激活应用、不切前台。

    因为不抢前台就拿不到键盘焦点，所以主路径是鼠标点一条即粘；想搜关键词时
    点一下搜索框（这属于用户主动操作，系统才允许激活），之后键盘走 Qt 正常处理。
    """

    picked = pyqtSignal(object)
    MAX_ROWS = 40

    def __init__(self, history, parent=None):
        super().__init__(parent)
        self.history = history
        self.entries = []
        self._cg = None
        self._mouse_prev = False
        self._poller = None
        self._picking = False
        self._hidden_windows = []
        self.setWindowFlags(Qt.Tool | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setFixedWidth(380)
        self.setStyleSheet(
            "QDialog { background: #FFFFFF; border: 1px solid #D6DEE8; }"
            "QLineEdit { background: #F5F7FA; border: 1px solid #E3E9F1; border-radius: 6px;"
            " padding: 7px 9px; font-size: 13px; color: #202124; }"
            "QLineEdit:focus { border: 1px solid #1A73E8; background: #FFFFFF; }"
            "QListWidget { border: none; background: transparent; font-size: 12px; color: #202124; }"
            "QListWidget::item { padding: 5px 4px; border-radius: 5px; }"
            "QListWidget::item:selected { background: #E8F0FE; color: #174EA6; }"
        )
        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 10, 10, 8)
        layout.setSpacing(8)
        self.search = QLineEdit(self)
        self.search.setPlaceholderText("点这里可输入关键词…")
        self.search.textChanged.connect(self._fill)
        self.search.installEventFilter(self)
        layout.addWidget(self.search)
        self.list = QListWidget(self)
        self.list.setIconSize(QSize(28, 28))
        self.list.setVerticalScrollMode(QListWidget.ScrollPerPixel)
        self.list.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.list.setWordWrap(False)
        self.list.setTextElideMode(Qt.ElideRight)
        self.list.setFixedHeight(300)
        self.list.setMouseTracking(True)
        self.list.itemEntered.connect(self._preview_item)
        self.list.viewport().setMouseTracking(True)
        self.list.viewport().installEventFilter(self)
        self.list.currentRowChanged.connect(self._preview_row)
        self.list.itemClicked.connect(lambda _item: self.choose())
        layout.addWidget(self.list)
        self.hint = QLabel("↑↓ 选择 · 回车粘贴 · Esc 关闭", self)
        self.hint.setStyleSheet("color: #8A94A6; font-size: 11px;")
        layout.addWidget(self.hint)
        self.image_preview = QFrame(None, Qt.Tool | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint)
        self.image_preview.setAttribute(Qt.WA_ShowWithoutActivating)
        self.image_preview.setFixedSize(440, 340)
        self.image_preview.setStyleSheet("QFrame { background: #FFFFFF; border: 1px solid #CBD5E1; }")
        preview_layout = QVBoxLayout(self.image_preview)
        preview_layout.setContentsMargins(10, 10, 10, 10)
        self.preview_image = QLabel()
        self.preview_image.setAlignment(Qt.AlignCenter)
        self.preview_image.setStyleSheet("border: none;")
        self.preview_image.setFixedSize(418, 318)
        self.preview_text = QPlainTextEdit()
        self.preview_text.setReadOnly(True)
        self.preview_text.setLineWrapMode(QPlainTextEdit.WidgetWidth)
        self.preview_text.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.preview_text.setStyleSheet("border: none; color: #202124; font-size: 13px;")
        preview_layout.addWidget(self.preview_image)
        preview_layout.addWidget(self.preview_text)

    def _preview_item(self, item):
        self._show_image_preview(self.list.row(item))

    def _preview_row(self, row):
        self._show_image_preview(row)

    def _show_image_preview(self, row):
        if row < 0 or row >= len(self.entries) or not self.isVisible():
            self.image_preview.hide()
            return
        entry = self.entries[row]
        if entry.get("kind") == "image":
            path = self.history._entry_path(entry)
            pixmap = QPixmap(path) if path and os.path.exists(path) else QPixmap()
            if pixmap.isNull():
                self.image_preview.hide()
                return
            self.preview_text.hide()
            self.preview_image.show()
            self.preview_image.setPixmap(pixmap.scaled(418, 318, Qt.KeepAspectRatio, Qt.SmoothTransformation))
        else:
            self.preview_image.clear()
            self.preview_image.hide()
            self.preview_text.show()
            content = entry.get("text") or entry.get("preview") or "(空文本)"
            if entry.get("file"):
                try:
                    with open(self.history._entry_path(entry), "r", encoding="utf-8") as stream:
                        content = stream.read(5000)
                except (OSError, UnicodeError):
                    pass
            self.preview_text.setPlainText(content)
        pos = self.mapToGlobal(QPoint(self.width() + 8, 0))
        screen = QApplication.screenAt(pos) or QApplication.primaryScreen()
        if screen and pos.x() + self.image_preview.width() > screen.availableGeometry().right():
            pos = self.mapToGlobal(QPoint(-self.image_preview.width() - 8, 0))
        self.image_preview.move(pos)
        self.image_preview.show()

    @staticmethod
    def _stamp(entry):
        try:
            return time.strftime("%H:%M", time.localtime(int(entry.get("ts") or 0)))
        except (TypeError, ValueError, OSError):
            return "--:--"

    def _fill(self):
        keyword = self.search.text().strip().casefold()
        self.list.clear()
        self.entries = []
        for entry in self.history.items:
            if len(self.entries) >= self.MAX_ROWS:
                break
            preview = (entry.get("preview") or "").replace("\n", " ").replace("\r", " ").strip()
            if entry.get("kind") == "image":
                label = "图片 %d×%d" % (int(entry.get("w") or 0), int(entry.get("h") or 0))
            else:
                label = preview or "(空文本)"
            if keyword and keyword not in (label + " " + preview).casefold():
                continue
            self.entries.append(entry)
            icon = self.history._entry_icon(entry)
            stamp = "%s  ·  " % self._stamp(entry)
            # 自己算省略宽度：列表项的 ElideRight 对长中文仍然会硬切
            metrics = QFontMetrics(self.list.font())
            room = self.width() - 26 - (34 if icon is not None else 0) - metrics.width(stamp) - 10
            shown = metrics.elidedText(label, Qt.ElideRight, max(48, room))
            item = QListWidgetItem(stamp + shown)
            if icon is not None:
                item.setIcon(icon)
            item.setToolTip(preview[:600])
            self.list.addItem(item)
        if self.entries:
            self.list.setCurrentRow(0)
        # 只有几条记录时不撑满 300px，避免面板下半截空一块
        self.list.setFixedHeight(max(60, min(300, self.list.count() * 30 + 8)))
        self.hint.setText("共 %d 条 · ↑↓ 选择 · 回车粘贴 · Esc 关闭" % len(self.entries)
                          if self.entries else "没有匹配的记录 · 点面板外收起")

    def popup_at(self, pos):
        self._picking = False
        self.search.clear()
        self._fill()
        self.adjustSize()
        screen = QApplication.screenAt(pos) or QApplication.primaryScreen()
        area = screen.availableGeometry()
        width, height = self.width(), self.sizeHint().height()
        x = min(max(area.left() + 4, pos.x()), area.right() - width - 4)
        y = pos.y() + 8
        if y + height > area.bottom() - 4:
            y = pos.y() - height - 8
        y = max(area.top() + 4, y)
        self.move(x, y)
        if platform.system() == "Darwin":
            # 先把应用切成「附件型」（无 Dock 图标、不换菜单栏），再激活并让面板成为
            # key window：这样键盘焦点能进面板，但主窗口不会被拉到前台。
            self._hide_other_windows()
            self.show()
            mac_float_window(self)
            mac_app_policy(True)
            mac_activate_app(True)
            mac_make_key_window(self)
            # 激活是异步的，隔一小会儿再抢一次 key，否则面板仍然是「只画不接键盘」
            QTimer.singleShot(80, self._grab_keyboard)
        else:
            self.show()
            self.raise_()
            self.activateWindow()
        self.search.setFocus()
        self._start_mouse_poll()

    def _hide_other_windows(self):
        """激活应用会把已打开的窗口一起顶到前面，先把它们收起来，关掉面板再还回去。"""
        self._hidden_windows = []
        try:
            for widget in QApplication.topLevelWidgets():
                if widget is self or not widget.isWindow():
                    continue
                if widget.isVisible():
                    widget.hide()
                    self._hidden_windows.append(widget)
        except Exception:
            self._hidden_windows = []

    def _restore_later(self):
        if getattr(self, "_prev_pid", None):
            try:
                _mac_reactivate(self._prev_pid)
            except Exception:
                pass
        QTimer.singleShot(80, self._restore_other_windows)

    def _restore_other_windows(self):
        windows = getattr(self, "_hidden_windows", None) or []
        self._hidden_windows = []
        for widget in windows:
            try:
                widget.show()
            except Exception:
                pass

    def _grab_keyboard(self):
        """再抢一次键盘焦点（应用激活有延迟，一次不够）。"""
        if not self.isVisible():
            return
        if platform.system() == "Darwin":
            mac_activate_app(True)
            mac_make_key_window(self)
        self.search.setFocus()
        _palette_log("抢焦点 activeWin=%s" % self.isActiveWindow())

    def choose(self):
        row = self.list.currentRow()
        if row < 0 or row >= len(self.entries):
            return
        entry = self.entries[row]
        self._picking = True
        self.hide()
        self.picked.emit(entry)

    def _mouse_down(self):
        if platform.system() == "Darwin":
            return mac_mouse_button_down()
        if platform.system() == "Windows":
            return bool(ctypes.windll.user32.GetAsyncKeyState(0x01) & 0x8000)
        return False

    def _start_mouse_poll(self):
        if self._poller is None:
            self._poller = QTimer(self)
            self._poller.setInterval(60)
            self._poller.timeout.connect(self._poll_mouse)
        self._mouse_prev = self._mouse_down()
        self._poller.start()

    def _poll_mouse(self):
        if not self.isVisible():
            self._poller.stop()
            return
        pressed = self._mouse_down()
        if pressed and not self._mouse_prev:
            pos = QCursor.pos()
            if not self.geometry().contains(pos):
                self.close()
                return
            # 应用没激活时，macOS 会把手一次点击吃掉去激活窗口，控件收不到点击；
            # 这里自己判定点在哪一行，点中就直接选走。
            if not self.isActiveWindow():
                row = self.list.itemAt(self.list.viewport().mapFromGlobal(pos))
                if row is not None:
                    self.list.setCurrentRow(self.list.row(row))
                    self.choose()
                    return
        self._mouse_prev = pressed

    def hideEvent(self, event):
        self.image_preview.hide()
        if self._poller is not None:
            self._poller.stop()
        if platform.system() == "Darwin":
            mac_app_policy(False)
            if not getattr(self, "_picking", False):
                # 没选中就收起：先把焦点还给原应用，再把临时收起的窗口放回来，
                # 否则工具箱会把焦点抢回去，看起来像「点了没反应」。
                QTimer.singleShot(80, self._restore_later)
        super().hideEvent(event)

    def eventFilter(self, obj, event):
        if obj is self.list.viewport() and event.type() == QEvent.Leave:
            self.image_preview.hide()
        if obj is self.search and event.type() == QEvent.KeyPress:
            key = event.key()
            if key in (Qt.Key_Down, Qt.Key_Up):
                self.list.setFocus()
                step = 1 if key == Qt.Key_Down else -1
                self.list.setCurrentRow(max(0, min(len(self.entries) - 1,
                                                   self.list.currentRow() + step)))
                return True
            if key in (Qt.Key_Return, Qt.Key_Enter):
                self.choose()
                return True
            if key == Qt.Key_Escape:
                self.close()
                return True
        return super().eventFilter(obj, event)

    def keyPressEvent(self, event):
        key = event.key()
        if key == Qt.Key_Escape:
            self.close()
            return
        if key in (Qt.Key_Return, Qt.Key_Enter):
            self.choose()
            return
        super().keyPressEvent(event)


# 首页按钮的悬停说明：直接列出工具内部的页签或主要功能，省得一个个点开找。
TOOL_TIPS = {
    "网络诊断": "页签：Ping 测试 / 路由追踪 / DNS 查询 / 端口扫描 / 网络测速 · 目标地址跨页签同步",
    "剪贴板": "功能：记录复制过的文字和图片 · 搜索 · 预览（文字 / 图片）· 一键复制回去 · 删除 / 清空 · 可暂停记录",
    "进程管理": "功能：进程列表 · 按名称/PID/窗口标题搜索 · 按端口过滤 · 结束进程",
    "配置": "页签：环境变量 / 进程内变量 / Git 配置 / 镜像源 / SSH 密钥 / SSH 主机 / 显示开关",
    "JSON 格式化": "功能：多标签各自独立输入与结果 · 结果可折叠树 · 双击标签重命名 · 结果逐行右键复制 · 压缩 / 转义 / 中文符号转英文",
    "翻译": "功能：原文/译文对照 · 目标语言可选（自动判断方向）· 剪贴板条目右键「翻译这条」· 全局快捷键翻剪贴板 · 结果可复制 · 接 DeepSeek / 豆包 / OpenAI 兼容接口，Key 只存本机",
    "数据格式": "页签：XML / JSON ↔ YAML · 格式化 · 校验 · 转换",
    "编解码": "页签：Base64 / URL / Unicode 转义",
    "加解密": "页签：JWT / AES / RSA / HMAC / 口令哈希 / 随机密钥",
    "正则测试": "功能：常用正则预设 · 实时匹配与高亮",
    "生成器": "页签：二维码 / 条形码 / UUID / 随机数",
    "颜色转换": "功能：颜色选择器 · HEX / RGB / RGBA / HSL / HSV / CMYK 互转",
    "截图": "功能：区域截屏 · 识别文字 · 一键翻译所选英文（中文直接盖在原文位置）· 识别后框内拖选即复制 · 像素放大镜 · HEX / RGB 取色 · 复制颜色 · 调整选区 · 矩形 / 箭头 / 画笔 / 文字标注 · 截图自动复制 · 剪贴板贴图 · 桌面置顶 · 缩放 / 透明度 · 隐藏显示全部贴图",
    "长截图": "功能：框选区域后自动滚动逐帧抓拍并拼成长图 · 可暂停自动滚动自己滚，空格抓拍 · 回车完成 · Esc 取消 · 结果可复制或保存 PNG",
    "文本工具": "页签：处理与统计（排序 · 去重 · uniq -c · 命名风格 · 合并拆分 · SQL IN · 选区实时统计 · 编码字节 · 不可见字符）/ 文本对比（行内高亮 · 忽略空白/大小写 · 差异跳转 · unified diff）",
    "Cron 表达式": "页签：执行计划 / 书写规范",
    "哈希计算": "页签：文本哈希 / 文件哈希（MD5 / SHA1 / SHA256 / SHA512）",
    "开发速查": "分类：Docker / Linux / SSH / Vim / Windows / Git / ADB（安卓调试）/ Nginx 命令速查 / HTTP 状态码 · 统一搜索 · 点击复制",
    "ADB 调试": "功能：检测手机连接 · 无线连接 / 配对 · 安装 APK · 卸载应用 · 触发手机调试授权弹窗 · 日志输出 · 首次使用自动下载 Google 官方 platform-tools",
    "chmod 权限": "功能：八进制 ↔ 符号表示互转，可视化 9 个权限位",
    "日期时间": "页签：时间戳转换（秒/毫秒/微秒/纳秒自动识别 · ISO 8601 / RFC 2822 / 自定义格式）/ 日期计算（间隔 · 工作日 · 加减）/ 时区转换（夏令时）",
    "提醒事项": "功能：定时弹框提醒（如上下班打卡）· 每天 / 工作日 / 每 N 天·周·月 / 仅一次 · 新建与修改 · 稍后再提醒 · 提示音",
    "房贷计算器": "功能：等额本息 / 等额本金",
    "图片处理": "页签：转 Base64 / 格式转换 / 缩放压缩",
    "文字雨": "功能：桌面字符雨特效，开启时自动防黑屏（开关）",
    "对象存储": "功能：连自己的 MinIO · 列桶与目录、上传/下载、预览、复制直链、删除 · 配置与密钥只存本机",
    "模拟锁屏": "功能：模仿 Windows / macOS 的全屏锁屏界面（时间日期 · 点击解锁），人走后挡住桌面，同时让电脑保持唤醒、后台程序继续运行",
    "数字转换": "页签：进制转换（二进制 / 八进制 / 十进制 / 十六进制）/ 罗马数字 / 金额大写",
    "商余计算": "功能：求整除的商和余数",
    "单位转换": "页签：字节 / 时间 / 长度 / 重量 / 面积 / 体积 / 速度 / 温度",
}

# 拼音搜索映射：支持输入拼音匹配工具（不增加依赖的轻量方案）
PINYIN_MAP = {
    "jiantieban": ["剪贴板"],
    "jiantie": ["剪贴板"],
    "clipboard": ["剪贴板"],
    "fanyi": ["翻译"],
    "translate": ["翻译"],
    "translation": ["翻译"],
    "fanyifanyi": ["翻译"],
    "niantie": ["剪贴板"],
    "jincheng": ["进程管理"],
    "duankou": ["网络诊断"],
    "ping": ["网络诊断"],
    "dns": ["网络诊断"],
    "luyou": ["网络诊断"],
    "wangluo": ["网络诊断"],
    "zhenduan": ["网络诊断"],
    "cesu": ["网络诊断"],
    "peizhi": ["配置"],
    "huanjing": ["配置"],
    "bianma": ["编解码"],
    "base64": ["编解码"],
    "url": ["编解码"],
    "unicode": ["编解码"],
    "jiami": ["加解密"],
    "jwt": ["加解密"],
    "aes": ["加解密"],
    "rsa": ["加解密"],
    "hmac": ["加解密"],
    "zhengze": ["正则测试"],
    "regex": ["正则测试"],
    "shengcheng": ["生成器"],
    "erweima": ["生成器"],
    "tiaoxingma": ["生成器"],
    "uuid": ["生成器"],
    "geshi": ["数据格式"],
    "shuju": ["数据格式"],
    "yanse": ["颜色转换"],
    "yansezhuanhuan": ["颜色转换"],
    "quse": ["截图"],
    "quseqi": ["截图"],
    "fangdajing": ["截图"],
    "xiangsu": ["截图"],
    "wenzishibie": ["截图"],
    "shibie": ["截图"],
    "pingmu": ["截图"],
    "jietu": ["截图"],
    "jieping": ["截图"],
    "tietu": ["截图"],
    "jietutietu": ["截图"],
    "quwenzi": ["截图"],
    "zhuawen": ["截图"],
    "changjietu": ["长截图"],
    "gundongjietu": ["长截图"],
    "scrollshot": ["长截图"],
    "shijianchuo": ["日期时间"],
    "timestamp": ["日期时间"],
    "unix": ["日期时间"],
    "json": ["JSON 格式化", "数据格式"],
    "xml": ["数据格式"],
    "yaml": ["数据格式"],
    "wenben": ["文本工具"],
    "tongji": ["文本工具"],
    "duibi": ["文本工具"],
    "diff": ["文本工具"],
    "paixu": ["文本工具"],
    "quchong": ["文本工具"],
    "zishu": ["文本工具"],
    "cron": ["Cron 表达式"],
    "hash": ["哈希计算"],
    "md5": ["哈希计算"],
    "sha": ["哈希计算"],
    "mingling": ["开发速查"],
    "kaifa": ["开发速查"],
    "sucha": ["开发速查"],
    "docker": ["开发速查"],
    "linux": ["开发速查"],
    "ssh": ["开发速查", "配置"],
    "vim": ["开发速查"],
    "windows": ["开发速查"],
    "git": ["开发速查", "配置"],
    "http": ["开发速查"],
    "adb": ["ADB 调试", "开发速查"],
    "nginx": ["开发速查"],
    "fuwuqi": ["开发速查"],
    "android": ["ADB 调试", "开发速查"],
    "anzhuo": ["ADB 调试", "开发速查"],
    "shouji": ["ADB 调试", "开发速查"],
    "tiaoshi": ["ADB 调试"],
    "zhuangtai": ["开发速查"],
    "chmod": ["chmod 权限"],
    "quanxian": ["chmod 权限"],
    "riqi": ["日期时间"],
    "shijian": ["日期时间"],
    "shiqu": ["日期时间"],
    "shizhong": ["日期时间"],
    "tixing": ["提醒事项"],
    "tixingshixiang": ["提醒事项"],
    "shixiang": ["提醒事项"],
    "daka": ["提醒事项"],
    "shangban": ["提醒事项"],
    "xiaban": ["提醒事项"],
    "fangdai": ["房贷计算器"],
    "tupian": ["图片处理"],
    "wenziyu": ["文字雨"],
    "yu": ["文字雨"],
    
    "monisuoping": ["模拟锁屏"],
    "suoping": ["模拟锁屏"],
    "lock": ["模拟锁屏"],
    
    
    "jinzhi": ["数字转换"],
    "shuzi": ["数字转换"],
    "eryuan": ["商余计算"],
    "shangyu": ["商余计算"],
    "danwei": ["单位转换"],
    "wendu": ["单位转换"],
    "changdu": ["单位转换"],
    "zhongliang": ["单位转换"],
    "suijishu": ["生成器"],
    "suiji": ["生成器"],
    "jine": ["数字转换"],
    "daxie": ["数字转换"],
    "renminbi": ["数字转换"],
    "luoma": ["数字转换"],
}


# ---- 提醒事项 -------------------------------------------------------------
LAUNCH_AGENT_PATH = os.path.join(os.path.expanduser("~"), "Library",
                                 "LaunchAgents", "com.personal.toolbox.plist")
LAUNCH_AGENT_LABEL = "com.personal.toolbox"
WIN_RUN_SUBKEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
WIN_RUN_KEY = r"HKCU" + "\\" + WIN_RUN_SUBKEY
WIN_RUN_NAME = "PersonalToolbox"


def reminder_repeat_label(rule):
    """规则重复方式的可读文案：每天 / 工作日 / 每 2 周 · 自 11-19 / 仅一次 11-20。"""
    repeat = rule.get("repeat", REPEAT_DAILY)
    if repeat == REPEAT_INTERVAL:
        fields = interval_fields(rule)
        if fields is None:
            return REPEAT_INTERVAL
        anchor, every, unit = fields
        return "每 %d %s · 自 %s" % (every, unit, anchor.toString("MM-dd"))
    if repeat == REPEAT_ONCE:
        day = QDate.fromString(rule.get("date", ""), "yyyy-MM-dd")
        if day.isValid():
            return "%s · %s" % (repeat, day.toString("MM-dd"))
    return repeat


def play_alert_sound():
    """用系统自带能力发声，不引入依赖；环境不配合时静默。"""
    system = platform.system()
    try:
        if system == "Darwin":
            subprocess.Popen(["afplay", "/System/Library/Sounds/Glass.aiff"],
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        elif system == "Windows":
            import winsound
            winsound.MessageBeep(winsound.MB_ICONEXCLAMATION)
    except (OSError, ImportError):
        pass


def app_launch_path():
    """自启指向的目标：打包后是 .app/exe，源码运行是 python + 脚本。"""
    if getattr(sys, "frozen", False):
        exe = sys.executable
        if platform.system() == "Darwin" and "/Contents/MacOS/" in exe:
            return exe[:exe.index("/Contents/MacOS/")]
        return exe
    return os.path.abspath(__file__)


def autostart_programs():
    if getattr(sys, "frozen", False) and platform.system() == "Darwin":
        return ["/usr/bin/open", "-a", app_launch_path()]
    if getattr(sys, "frozen", False):
        return [app_launch_path()]
    return [sys.executable, app_launch_path()]


def win_run_command():
    """写进 HKCU Run 的命令行：路径带引号，避免安装路径里有空格时被拆开。"""
    return '"%s"' % app_launch_path()


def win_autostart_value():
    """读 HKCU Run 里本应用的自启命令；没有则返回 None。

    这里用 winreg 而不是 reg.exe：有些机器在 HKCU\\Software\\Microsoft\\Windows\\
    CurrentVersion\\Policies\\System 里设了 DisableRegistryTools=1，reg/regedit 会直接
    报 "Registry editing has been disabled by your administrator" 并退出 1，而注册表
    写入 API 仍然可用。顺带也躲开了 reg.exe 不在 PATH 里的情况。
    """
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, WIN_RUN_SUBKEY) as key:
            value, _ = winreg.QueryValueEx(key, WIN_RUN_NAME)
    except OSError:
        return None
    return str(value) if value else None


def win_write_autostart(command):
    import winreg
    with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, WIN_RUN_SUBKEY, 0,
                            winreg.KEY_SET_VALUE) as key:
        winreg.SetValueEx(key, WIN_RUN_NAME, 0, winreg.REG_SZ, command)


def win_remove_autostart():
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, WIN_RUN_SUBKEY, 0,
                            winreg.KEY_SET_VALUE) as key:
            winreg.DeleteValue(key, WIN_RUN_NAME)
    except FileNotFoundError:
        pass


def autostart_status():
    if platform.system() == "Darwin":
        if not os.path.exists(LAUNCH_AGENT_PATH):
            return False
        # plist 在、但里面记的目标已经不存在（换过安装位置）时不能算开启，
        # 否则界面显示"已开启"而登录时 open -a 直接失败。
        import plistlib
        try:
            with open(LAUNCH_AGENT_PATH, "rb") as f:
                payload = plistlib.load(f)
            target = (payload.get("ProgramArguments") or [None])[-1]
        except (OSError, ValueError, AttributeError):
            return False
        return bool(target) and os.path.exists(target)
    if platform.system() == "Windows":
        value = win_autostart_value()
        if not value:
            return False
        # 记录的路径已经不是当前这份程序（移动过安装位置 / 换过版本）时不算开启，
        # 否则界面显示"已开启"而开机时指向一个不存在的 exe。
        return os.path.normcase(app_launch_path()) in os.path.normcase(value)
    return False


def repair_autostart_target():
    """自启项里记录的目标路径和「当前应用所在位置」不一致时（应用被移动/改名，
    或当初是源码运行、后来换成 .app），就地改写 plist，避免登录时 open -a 指向
    不存在的路径导致开机自启静默失效。返回是否改写过。"""
    if platform.system() != "Darwin":
        return False
    if not os.path.exists(LAUNCH_AGENT_PATH):
        return False
    import plistlib
    try:
        with open(LAUNCH_AGENT_PATH, "rb") as f:
            payload = plistlib.load(f)
    except (OSError, ValueError):
        return False
    if not isinstance(payload, dict):
        return False
    expected = autostart_programs()
    if payload.get("ProgramArguments") == expected:
        return False
    payload["ProgramArguments"] = expected
    payload["RunAtLoad"] = True
    try:
        with open(LAUNCH_AGENT_PATH, "wb") as f:
            plistlib.dump(payload, f)
        os.chmod(LAUNCH_AGENT_PATH, 0o600)
    except OSError:
        return False
    write_startup_log("开机自启目标已更新：%s" % " ".join(expected))
    return True


def set_autostart(enable):
    """写入或移除开机自启项，返回给用户核对的说明文字。"""
    system = platform.system()
    if system == "Darwin":
        import plistlib
        if enable:
            payload = {"Label": LAUNCH_AGENT_LABEL,
                       "ProgramArguments": autostart_programs(),
                       "RunAtLoad": True,
                       "KeepAlive": False}
            os.makedirs(os.path.dirname(LAUNCH_AGENT_PATH), exist_ok=True)
            with open(LAUNCH_AGENT_PATH, "wb") as f:
                plistlib.dump(payload, f)
            os.chmod(LAUNCH_AGENT_PATH, 0o600)
            uid = os.getuid()
            # 只卸载旧任务、不 bootstrap：bootstrap 会按 RunAtLoad 立刻拉起一个新实例，
            # 而新实例撞上单实例守卫，等于给用户自己弹一次"重复打开"。plist 留着，下次登录生效。
            subprocess.run(["launchctl", "bootout", "gui/%d/%s" % (uid, LAUNCH_AGENT_LABEL)],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return "已开启：%s\n下次登录生效，启动命令：%s" % (
                LAUNCH_AGENT_PATH, " ".join(autostart_programs()))
        uid = os.getuid()
        subprocess.run(["launchctl", "bootout", "gui/%d/%s" % (uid, LAUNCH_AGENT_LABEL)],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            os.remove(LAUNCH_AGENT_PATH)
        except OSError:
            pass
        return "已关闭：删除 %s" % LAUNCH_AGENT_PATH

    if system == "Windows":
        if enable:
            command = win_run_command()
            win_write_autostart(command)
            return "已开启：HKCU 启动项 %s = %s" % (WIN_RUN_NAME, command)
        win_remove_autostart()
        return "已关闭：删除启动项 %s" % WIN_RUN_NAME

    return "当前平台不支持开机自启，请保持应用运行（含最小化到托盘）"


_FULLSCREEN_OVERLAY_PROVIDER = {"fn": None}


def set_fullscreen_overlay_provider(fn):
    """由主窗口登记：当前是否有全屏覆盖层（模拟锁屏 / 文字雨）正盖着屏幕。"""
    _FULLSCREEN_OVERLAY_PROVIDER["fn"] = fn


def fullscreen_overlay_active():
    fn = _FULLSCREEN_OVERLAY_PROVIDER.get("fn")
    if fn is None:
        return False
    try:
        return bool(fn())
    except Exception:
        return False


class ReminderCard(QWidget):
    """屏幕正中的置顶提醒卡片。

    外层窗口透明，只为阴影留出空间；白底圆角画在内层 body 上。裸 QWidget 不加
    WA_StyledBackground 时样式表的 background 不会被绘制，整张卡片就是透明的。
    """

    snoozed = pyqtSignal()
    dismissed = pyqtSignal()

    CARD_W = 420
    CARD_H = 190
    SHADOW_MARGIN = 22

    def __init__(self, title, subtitle, note):
        # 不用 Qt.Tool/Qt.Dialog：这类面板在 macOS 上会随应用失焦被收起，
        # 用户就只有"切回工具箱"时才能看到提醒。普通窗口 + AppKit 抬层级才常驻最上层。
        super().__init__(None, Qt.Window | Qt.FramelessWindowHint |
                         Qt.WindowStaysOnTopHint)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setFixedSize(self.CARD_W + 2 * self.SHADOW_MARGIN,
                          self.CARD_H + 2 * self.SHADOW_MARGIN)
        # 卡片出现时用户正在用的 app；关闭后把前台还给它（必须在 show 之前记录）
        self._prev_pid = _mac_frontmost_pid()

        body = QWidget(self)
        body.setObjectName("reminderCardBody")
        body.setAttribute(Qt.WA_StyledBackground, True)
        body.setFixedSize(self.CARD_W, self.CARD_H)
        body.move(self.SHADOW_MARGIN, self.SHADOW_MARGIN)
        body.setStyleSheet("""
            QWidget#reminderCardBody { background: #FFFFFF; border: 1px solid #D0D0D0;
                border-radius: 10px; }
        """)
        shadow = QGraphicsDropShadowEffect(body)
        shadow.setBlurRadius(40)
        shadow.setOffset(0, 6)
        shadow.setColor(QColor(0, 0, 0, 70))
        body.setGraphicsEffect(shadow)

        layout = QVBoxLayout(body)
        layout.setContentsMargins(24, 22, 24, 18)
        layout.setSpacing(6)

        title_label = QLabel(title)
        title_label.setFont(QFont("PingFang SC", 20, QFont.Bold))
        title_label.setStyleSheet("color: #1F2328; border: none;")
        layout.addWidget(title_label)

        sub_label = QLabel(subtitle)
        sub_label.setStyleSheet("color: #57606A; font-size: 13px; border: none;")
        layout.addWidget(sub_label)

        if note:
            note_label = QLabel(note)
            note_label.setStyleSheet("color: #CF222E; font-size: 12px; border: none;")
            layout.addWidget(note_label)

        layout.addStretch()

        btn_row = QHBoxLayout()
        btn_row.setSpacing(8)
        done_btn = QPushButton("完成")
        done_btn.setFixedSize(110, 34)
        done_btn.setCursor(QCursor(Qt.PointingHandCursor))
        done_btn.setStyleSheet(_primary_btn() + "QPushButton { font-size: 13px; }")
        done_btn.clicked.connect(self.close)
        btn_row.addWidget(done_btn)

        snooze_btn = QPushButton("稍后 %d 分钟" % SNOOZE_MINUTES)
        snooze_btn.setFixedSize(130, 34)
        snooze_btn.setCursor(QCursor(Qt.PointingHandCursor))
        snooze_btn.setStyleSheet(_secondary_btn() + "QPushButton { font-size: 13px; }")
        snooze_btn.clicked.connect(self._do_snooze)
        btn_row.addWidget(snooze_btn)
        btn_row.addStretch()
        layout.addLayout(btn_row)

        self._place_bottom_right()

    def _do_snooze(self):
        self.snoozed.emit()
        self.close()

    def _place_bottom_right(self):
        """贴在鼠标所在那块屏幕的右下角，让开 Dock / 任务栏。"""
        screen = QApplication.screenAt(QCursor.pos()) or QApplication.primaryScreen()
        geo = screen.availableGeometry()
        self.move(geo.x() + geo.width() - self.width() - 18,
                  geo.y() + geo.height() - self.height() - 12)

    def reposition(self):
        self._place_bottom_right()

    def showEvent(self, event):
        super().showEvent(event)
        self.raise_()
        self.activateWindow()
        self.setFocus()
        # 抬到菜单栏之上并关掉 hidesOnDeactivate：这样切在别的应用里也能弹出来
        if _mac_is_cocoa():
            try:
                _mac_cover_menu_bar(self)
            except Exception:
                pass

    def closeEvent(self, event):
        self.dismissed.emit()
        super().closeEvent(event)
        # 点按钮会让 macOS 顺手激活工具箱，这里立刻把前台还给提醒弹出时用户在用的 app
        if self._prev_pid:
            _mac_reactivate(self._prev_pid)
            self._prev_pid = None

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Escape:
            self.close()
        else:
            super().keyPressEvent(event)


class ReminderEngine(QObject):
    """20 秒轮询一次：到点弹框，顺带覆盖睡眠唤醒后错过的提醒。"""

    changed = pyqtSignal()

    def __init__(self, state, parent=None):
        super().__init__(parent)
        self.state = state
        self.card = None
        self.card_rule = None
        self.card_info = None      # 当前卡片的 (rule, key, now, missed, again)，收回时要用
        self.pending = None        # 被全屏层挡住、等层退掉再弹的那条提醒
        self.snoozes = []
        self._timer = QTimer(self)
        self._timer.setInterval(20000)
        self._timer.timeout.connect(self.tick)
        self._timer.start()
        self.tick()

    def rules(self):
        return self.state["rules"]

    def forget(self, rule):
        # 稍后再提醒的队列持有规则对象本身，删除或停用规则时必须一起清掉，否则仍会再弹
        self.snoozes = [s for s in self.snoozes if s[1] is not rule]
        if self.card is not None and self.card_rule is rule:
            self.card.close()

    def remove_rule(self, rule):
        self.forget(rule)
        self.state["rules"] = [r for r in self.rules() if r is not rule]
        save_reminders(self.state)
        self.changed.emit()

    def tick(self):
        # 全屏层（模拟锁屏 / 文字雨）在的时候，提醒不弹到它上面去
        if self.card is not None:
            if fullscreen_overlay_active():
                self.dismiss_for_overlay()
            return
        if self.pending is not None:
            if fullscreen_overlay_active():
                self._timer.setInterval(1500)      # 有积压就勤快点，层一退马上补弹
                return
            self._timer.setInterval(20000)
            rule, key, now, missed, again = self.pending
            self.pending = None
            self._show_card(rule, key, now, missed=missed, again=again)
            return
        self._timer.setInterval(20000)
        now = QDateTime.currentDateTime()

        due = [s for s in self.snoozes if s[0] <= now]
        if due:
            due.sort(key=lambda s: s[0])
            when, rule, key = due[0]
            self.snoozes.remove(due[0])
            self._popup(rule, key, now, again=True)
            return

        for rule in self.rules():
            if not rule.get("enabled", True):
                continue
            occ = reminder_occurrence(rule, now)
            if occ is None:
                continue
            key = occ.toString("yyyy-MM-dd HH:mm")
            if rule.get("last_fired") == key:
                continue
            elapsed = occ.secsTo(now)
            if elapsed > MISSED_QUIET_SECONDS:
                # 太久以前：不打扰，也不写"上次触发"；仅一次的规则顺手停用，避免悬着
                if rule.get("repeat") == REPEAT_ONCE:
                    rule["enabled"] = False
                    save_reminders(self.state)
                    self.changed.emit()
                continue
            rule["last_fired"] = key
            if rule.get("repeat") == REPEAT_ONCE:
                rule["enabled"] = False
            save_reminders(self.state)
            self.changed.emit()
            self._popup(rule, key, now, missed=elapsed > 120)
            return

    def _popup(self, rule, key, now, missed=False, again=False):
        if fullscreen_overlay_active():
            # 有人正看着锁屏 / 文字雨，先攒着；等层退掉再弹，别糊在人家脸上
            self.pending = (rule, key, now, missed, again)
            self._timer.setInterval(1500)
            return
        self._show_card(rule, key, now, missed=missed, again=again)

    def _show_card(self, rule, key, now, missed=False, again=False):
        subtitle = "%s · %s" % (rule.get("time", ""), reminder_repeat_label(rule))
        note = ""
        if missed:
            note = "已错过 %s（现在 %s）" % (key.split(" ")[1], now.toString("HH:mm"))
        elif again:
            note = "上次提醒后你选择了稍后再提醒"
        self.card = ReminderCard(rule.get("name", "提醒"), subtitle, note)
        self.card_rule = rule
        self.card_info = (rule, key, now, missed, again)
        self.card.snoozed.connect(lambda: self._add_snooze(rule, key))
        self.card.dismissed.connect(self._clear_card)
        if self.state.get("sound", True):
            play_alert_sound()
        self.card.show()

    def dismiss_for_overlay(self):
        """全屏层起来时，把已经弹着的卡片收回去，等层退掉再补弹，避免压在锁屏上面。"""
        if self.card is None:
            return
        info = self.card_info
        try:
            self.card.close()
        except Exception:
            pass
        self.card = None
        self.card_rule = None
        self.card_info = None
        if info is not None:
            self.pending = info
            self._timer.setInterval(1500)

    def _add_snooze(self, rule, key):
        when = QDateTime.currentDateTime().addSecs(SNOOZE_MINUTES * 60)
        self.snoozes.append((when, rule, key))

    def _clear_card(self):
        if self.card is not None:
            self.card.deleteLater()
            self.card = None
            self.card_rule = None
            self.card_info = None


class _EventHotKeyID(ctypes.Structure):
    _fields_ = [("signature", ctypes.c_uint32), ("id", ctypes.c_uint32)]


class _EventTypeSpec(ctypes.Structure):
    _fields_ = [("eventClass", ctypes.c_uint32), ("eventKind", ctypes.c_uint32)]


_CARBON_HANDLER = ctypes.CFUNCTYPE(ctypes.c_int32, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p)


SHORTCUT_ACTIONS = {"clipboard_menu": "剪贴板快选",
                    "capture": "截屏",
                    "capture_copy": "截屏并自动复制",
                    "paste_image": "贴图", "toggle_pins": "隐藏 / 显示所有贴图",
                    "long_capture": "长截图",
                    "translate_clip": "翻译（选中文字 / 剪贴板）",
                    "rain": "文字雨", "lock": "模拟锁屏"}


def default_shortcuts():
    modifier = "Meta+Alt+" if platform.system() == "Darwin" else "Ctrl+Alt+"
    # Qt 的 PortableText 在 macOS 上把 Control 映射成 Command、Meta 映射成物理 Control，
    # 所以「⌘⇧V」要写成 Ctrl+Shift+V（Windows 上也正好是 Ctrl+Shift+V）。
    paste_modifier = "Ctrl+Shift+"
    # 剪贴板快选占 ⌘⇧V / Ctrl+Shift+V（跟系统「粘贴」只差一个 Shift，好按也好记）
    # 翻译占 ⌘⌥P / Ctrl+Alt+P；贴图原来也是这个键，挪到 Y 让位
    return {"clipboard_menu": paste_modifier + "V",
            "capture": modifier + "S",
            "capture_copy": modifier + "Shift+S", "long_capture": modifier + "L",
            "paste_image": modifier + "Y", "toggle_pins": modifier + "H",
            "translate_clip": modifier + "P",
            "rain": modifier + "O", "lock": modifier + "K"}


def shortcut_native(sequence, system=None):
    system = system or platform.system()
    seq = QKeySequence(sequence, QKeySequence.PortableText)
    if seq.count() != 1:
        raise ValueError("请设置单组快捷键，不支持连续多组按键")
    chord = seq[0]
    mods = chord & int(Qt.KeyboardModifierMask)
    key = chord & ~int(Qt.KeyboardModifierMask)
    allowed = int(Qt.ControlModifier | Qt.AltModifier | Qt.ShiftModifier | Qt.MetaModifier)
    if mods & ~allowed or (not mods and not Qt.Key_F1 <= key <= Qt.Key_F12):
        raise ValueError("F1～F12 可单独使用，其他按键请搭配修饰键（Ctrl、Alt、Shift 或 Win / Command）")
    if system == "Windows":
        keys = {Qt.Key_Space: 0x20, Qt.Key_Return: 0x0D, Qt.Key_Tab: 0x09,
                Qt.Key_Backspace: 0x08, Qt.Key_Delete: 0x2E, Qt.Key_Insert: 0x2D,
                Qt.Key_Home: 0x24, Qt.Key_End: 0x23, Qt.Key_PageUp: 0x21,
                Qt.Key_PageDown: 0x22, Qt.Key_Left: 0x25, Qt.Key_Up: 0x26,
                Qt.Key_Right: 0x27, Qt.Key_Down: 0x28}
        keys.update({k: k for k in range(Qt.Key_A, Qt.Key_Z + 1)})
        keys.update({k: k for k in range(Qt.Key_0, Qt.Key_9 + 1)})
        keys.update({Qt.Key_F1 + i: 0x70 + i for i in range(12)})
        flags = ((0x02 if mods & Qt.ControlModifier else 0) |
                 (0x01 if mods & Qt.AltModifier else 0) |
                 (0x04 if mods & Qt.ShiftModifier else 0) |
                 (0x08 if mods & Qt.MetaModifier else 0))
    elif system == "Darwin":
        letters = [0, 11, 8, 2, 14, 3, 5, 4, 34, 38, 40, 37, 46,
                   45, 31, 35, 12, 15, 1, 17, 32, 9, 13, 7, 16, 6]
        digits = [29, 18, 19, 20, 21, 23, 22, 26, 28, 25]
        functions = [122, 120, 99, 118, 96, 97, 98, 100, 101, 109, 103, 111]
        keys = {Qt.Key_Space: 49, Qt.Key_Return: 36, Qt.Key_Tab: 48,
                Qt.Key_Backspace: 51, Qt.Key_Delete: 117, Qt.Key_Home: 115,
                Qt.Key_End: 119, Qt.Key_PageUp: 116, Qt.Key_PageDown: 121,
                Qt.Key_Left: 123, Qt.Key_Up: 126, Qt.Key_Right: 124, Qt.Key_Down: 125}
        keys.update({Qt.Key_A + i: k for i, k in enumerate(letters)})
        keys.update({Qt.Key_0 + i: k for i, k in enumerate(digits)})
        keys.update({Qt.Key_F1 + i: k for i, k in enumerate(functions)})
        # Qt 在 macOS 上把 Control 映射为 Command、Meta 映射为物理 Control。
        flags = ((0x0100 if mods & Qt.ControlModifier else 0) |
                 (0x0800 if mods & Qt.AltModifier else 0) |
                 (0x0200 if mods & Qt.ShiftModifier else 0) |
                 (0x1000 if mods & Qt.MetaModifier else 0))
    else:
        raise ValueError("当前系统暂不支持全局快捷键")
    if key not in keys:
        raise ValueError("支持字母、数字、F1–F12、空格、回车及方向 / 编辑键")
    return flags, keys[key]


def load_shortcuts():
    result = default_shortcuts()
    try:
        with open(SHORTCUTS_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
        saved = data.get(platform.system(), {}) if isinstance(data, dict) else {}
        for action in result:
            value = saved.get(action) if isinstance(saved, dict) else None
            if isinstance(value, str):
                try:
                    if value:
                        shortcut_native(value)
                    result[action] = value
                except ValueError:
                    continue
    except (OSError, ValueError):
        pass
    # 剪贴板快选的默认键从 ⌘⌥V / Ctrl+Alt+V 换成 ⌘⇧V / Ctrl+Shift+V：
    # 老配置里存着旧默认值的（自己没改过）跟着换，改过的保持用户的选择
    old_defaults = ("Meta+Alt+V", "Ctrl+Alt+V", "Meta+Shift+V")
    if result.get("clipboard_menu") in old_defaults:
        result["clipboard_menu"] = "Ctrl+Shift+V"
    # 「贴图」老默认 ⌘⌥V，会和剪贴板快选撞车：把贴图挪到 P
    if result.get("clipboard_menu") and result.get("paste_image") == result.get("clipboard_menu"):
        modifier = "Meta+Alt+" if platform.system() == "Darwin" else "Ctrl+Alt+"
        result["paste_image"] = modifier + "P"
    # 「翻译」默认键从 ⌘⌥T / Ctrl+Alt+T 改成 P：配置里还是旧默认值的自动跟随，改过的保持
    if result.get("translate_clip") in ("Meta+Alt+T", "Ctrl+Alt+T"):
        modifier = "Meta+Alt+" if platform.system() == "Darwin" else "Ctrl+Alt+"
        result["translate_clip"] = modifier + "P"
    # 翻译占了 P，贴图要是还停在默认的 P 就让到 Y（自己改过的不动）
    modifier = "Meta+Alt+" if platform.system() == "Darwin" else "Ctrl+Alt+"
    if result.get("translate_clip") == result.get("paste_image"):
        if result.get("paste_image") == modifier + "P":
            result["paste_image"] = modifier + "Y"
    return result


def save_shortcuts(bindings):
    try:
        with open(SHORTCUTS_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError):
        data = {}
    if not isinstance(data, dict):
        data = {}
    data[platform.system()] = bindings
    os.makedirs(os.path.dirname(SHORTCUTS_PATH), exist_ok=True)
    temporary = SHORTCUTS_PATH + ".tmp"
    try:
        with open(temporary, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        os.replace(temporary, SHORTCUTS_PATH)
    finally:
        if os.path.exists(temporary):
            os.remove(temporary)


class _WindowsHotkeyFilter(QAbstractNativeEventFilter):
    def __init__(self, owner):
        super().__init__()
        self.owner = owner

    def nativeEventFilter(self, event_type, message):
        from ctypes import wintypes
        if event_type in (b"windows_generic_MSG", b"windows_dispatcher_MSG"):
            msg = wintypes.MSG.from_address(int(message))
            action = self.owner._ids.get(msg.wParam)
            if msg.message == 0x0312 and action is not None:
                self.owner.triggered.emit(action)
                return True, 0
        return False, 0


class GlobalHotkey(QObject):
    triggered = pyqtSignal(str)
    status_changed = pyqtSignal()

    def __init__(self):
        super().__init__()
        self.bindings = load_shortcuts()
        self.errors = {}
        self.error = ""
        self.suspended = False
        self._ids = {}
        self._refs = {}
        self._filter = None
        self._carbon = None
        self._handler_ref = None
        self._handler_cb = None
        self._pump = None

    def start(self):
        if self.suspended or self._filter is not None or self._handler_ref is not None:
            return
        self.errors = {}
        try:
            if platform.system() == "Windows":
                self._filter = _WindowsHotkeyFilter(self)
                QApplication.instance().installNativeEventFilter(self._filter)
            elif platform.system() == "Darwin":
                self._start_mac()
            for index, (action, value) in enumerate(self.bindings.items(), 1):
                if not value:
                    continue
                try:
                    mods, key = shortcut_native(value)
                    hotkey_id = 0xB000 + index
                    if platform.system() == "Windows":
                        if not ctypes.windll.user32.RegisterHotKey(None, hotkey_id, mods | 0x4000, key):
                            raise ValueError("被系统或其他程序占用，请换一个组合")
                    else:
                        ref = ctypes.c_void_p()
                        status = self._carbon.RegisterEventHotKey(
                            key, mods, _EventHotKeyID(0x68746B31, hotkey_id),
                            self._carbon.GetApplicationEventTarget(), 0, ctypes.byref(ref))
                        if status != 0:
                            raise ValueError("注册失败（%s），可能被系统或其他程序占用" % status)
                        self._refs[hotkey_id] = ref
                    self._ids[hotkey_id] = action
                except ValueError as exc:
                    self.errors[action] = str(exc)
        except (OSError, ValueError) as exc:
            self.errors = {a: str(exc) for a, v in self.bindings.items() if v}
            self.stop()
        self.error = "；".join("%s：%s" % (SHORTCUT_ACTIONS[a], e) for a, e in self.errors.items())
        self.status_changed.emit()

    def _start_mac(self):
        carbon = ctypes.cdll.LoadLibrary("/System/Library/Frameworks/Carbon.framework/Carbon")
        carbon.GetApplicationEventTarget.restype = ctypes.c_void_p
        carbon.RegisterEventHotKey.argtypes = [
            ctypes.c_uint32, ctypes.c_uint32, _EventHotKeyID,
            ctypes.c_void_p, ctypes.c_uint32, ctypes.POINTER(ctypes.c_void_p)]
        carbon.RegisterEventHotKey.restype = ctypes.c_int32
        carbon.InstallEventHandler.argtypes = [
            ctypes.c_void_p, ctypes.c_void_p, ctypes.c_uint32,
            ctypes.POINTER(_EventTypeSpec), ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p)]
        carbon.InstallEventHandler.restype = ctypes.c_int32
        carbon.RunCurrentEventLoop.argtypes = [ctypes.c_double]
        carbon.UnregisterEventHotKey.argtypes = [ctypes.c_void_p]
        carbon.RemoveEventHandler.argtypes = [ctypes.c_void_p]
        carbon.GetEventParameter.argtypes = [ctypes.c_void_p, ctypes.c_uint32, ctypes.c_uint32,
                                             ctypes.c_void_p, ctypes.c_uint32,
                                             ctypes.c_void_p, ctypes.c_void_p]
        carbon.GetEventParameter.restype = ctypes.c_int32
        self._carbon = carbon
        spec = _EventTypeSpec(0x6B657962, 5)
        self._handler_cb = _CARBON_HANDLER(self._on_carbon_hotkey)
        href = ctypes.c_void_p()
        status = carbon.InstallEventHandler(
            carbon.GetApplicationEventTarget(), ctypes.cast(self._handler_cb, ctypes.c_void_p),
            1, ctypes.byref(spec), None, ctypes.byref(href))
        if status != 0:
            raise ValueError("macOS 快捷键监听失败（%s）" % status)
        self._handler_ref = href
        if self._pump is None:
            self._pump = QTimer(self)
            self._pump.timeout.connect(lambda: carbon.RunCurrentEventLoop(0.0))
        self._pump.start(50)

    def _on_carbon_hotkey(self, next_handler, event, user_data):
        hotkey = _EventHotKeyID()
        status = self._carbon.GetEventParameter(
            event, 0x2D2D2D2D, 0x686B6964, None, ctypes.sizeof(hotkey), None, ctypes.byref(hotkey))
        action = self._ids.get(hotkey.id)
        if status == 0 and hotkey.signature == 0x68746B31 and action is not None:
            self.triggered.emit(action)
        return 0

    def stop(self):
        if self._filter is not None:
            QApplication.instance().removeNativeEventFilter(self._filter)
            for hotkey_id in self._ids:
                ctypes.windll.user32.UnregisterHotKey(None, hotkey_id)
            self._filter = None
        if self._pump is not None:
            self._pump.stop()
        if self._carbon is not None:
            for ref in self._refs.values():
                self._carbon.UnregisterEventHotKey(ref)
            if self._handler_ref is not None:
                self._carbon.RemoveEventHandler(self._handler_ref)
                self._handler_ref = None
        self._ids.clear()
        self._refs.clear()

    def set_suspended(self, suspended):
        if suspended == self.suspended:
            return
        self.suspended = suspended
        if suspended:
            self.stop()
        else:
            self.start()

    def apply(self, bindings):
        normalized = {}
        seen = {}
        for action in SHORTCUT_ACTIONS:
            value = bindings[action]
            if value:
                native = shortcut_native(value)
                if native in seen:
                    raise ValueError("%s与%s不能使用相同的快捷键" % (SHORTCUT_ACTIONS[seen[native]], SHORTCUT_ACTIONS[action]))
                seen[native] = action
                value = QKeySequence(value, QKeySequence.PortableText).toString(QKeySequence.PortableText)
            normalized[action] = value
        previous = self.bindings
        suspended = self.suspended
        self.stop()
        self.bindings = normalized
        self.suspended = False
        self.start()
        try:
            if self.errors:
                raise ValueError(self.error)
            save_shortcuts(normalized)
        except (OSError, ValueError):
            self.stop()
            self.bindings = previous
            self.start()
            raise
        finally:
            self.set_suspended(suspended)


class ReminderWindow(QMainWindow):
    """提醒事项：新建、启用/停用、删除提醒，提示音开关。"""

    PRESETS = (("上班打卡", 9, 0), ("午休", 12, 0), ("下班打卡", 18, 0))

    def __init__(self, engine):
        super().__init__()
        self.engine = engine
        self.setWindowTitle("提醒事项")
        self.setGeometry(*tool_win_geometry())
        self.setStyleSheet("QMainWindow { background: #FFFFFF; }"
                           ' QWidget { font-family: "PingFang SC", "Microsoft YaHei", sans-serif; }')
        self._loading = False
        self._editing_index = None
        self.init_ui()
        self.engine.changed.connect(self.refresh)
        self.refresh()

    def _title(self, text):
        label = QLabel(text)
        label.setFont(ui_font(13, 14, bold=True))
        label.setStyleSheet("color: #222222;")
        return label

    def _field_label(self, text):
        label = QLabel(text)
        label.setStyleSheet("color: #57606A; font-size: 12px;")
        return label

    def init_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)
        layout.setContentsMargins(18, 16, 18, 12)
        layout.setSpacing(12)

        form_card = QFrame()
        form_card.setObjectName("reminderForm")
        form_card.setStyleSheet("QFrame#reminderForm { background: #F8FAFC; border: 1px solid #E8EDF3; border-radius: 8px; }")
        form = QVBoxLayout(form_card)
        form.setContentsMargins(14, 12, 14, 12)
        form.setSpacing(10)

        head = QHBoxLayout()
        head.setSpacing(6)
        self.form_title = self._title("新建提醒")
        head.addWidget(self.form_title)
        head.addStretch()
        head.addWidget(self._field_label("快速填写"))
        chip_style = """
            QPushButton { color: #1A73E8; background: #FFFFFF; border: 1px solid #D6E4FA;
                border-radius: 13px; font-size: 12px; padding: 0 10px; }
            QPushButton:hover { background: #EEF4FE; }
        """
        for name, hour, minute in self.PRESETS:
            chip = QPushButton("%s %02d:%02d" % (name, hour, minute))
            chip.setFixedHeight(26)
            chip.setCursor(QCursor(Qt.PointingHandCursor))
            chip.setStyleSheet(chip_style)
            chip.clicked.connect(lambda _=False, n=name, h=hour, m=minute: self.fill_preset(n, h, m))
            head.addWidget(chip)
        form.addLayout(head)

        self.name_input = QLineEdit()
        self.name_input.setPlaceholderText("提醒内容，如 上班打卡、喝水、开会")
        self.name_input.setMaxLength(40)
        self.name_input.setStyleSheet(_lineedit_style())
        self.name_input.returnPressed.connect(self.submit_rule)
        self.name_input.textChanged.connect(lambda _: self.form_message.hide())
        form.addWidget(self.name_input)

        row = QHBoxLayout()
        row.setSpacing(8)
        row.addWidget(self._field_label("时间"))
        self.time_input = QTimeEdit(QTime(9, 0))
        self.time_input.setDisplayFormat("HH:mm")
        self.time_input.setFixedSize(84, 32)
        self.time_input.setStyleSheet(_lineedit_style().replace("QLineEdit", "QTimeEdit"))
        row.addWidget(self.time_input)
        row.addSpacing(8)
        row.addWidget(self._field_label("重复"))
        self.repeat_input = QComboBox()
        self.repeat_input.addItems(REPEAT_CHOICES)
        self.repeat_input.setCurrentText(REPEAT_WEEKDAY)
        self.repeat_input.setFixedSize(96, 32)
        self.repeat_input.setStyleSheet(_combo_style())
        row.addWidget(self.repeat_input)
        row.addSpacing(8)
        self.date_label = self._field_label("日期")
        row.addWidget(self.date_label)
        self.date_input = QDateEdit(QDate.currentDate())
        self.date_input.setDisplayFormat("yyyy-MM-dd")
        self.date_input.setCalendarPopup(True)
        self.date_input.setMinimumDate(QDate.currentDate())
        self.date_input.setFixedSize(124, 32)
        self.date_input.setStyleSheet(_lineedit_style().replace("QLineEdit", "QDateEdit"))
        row.addWidget(self.date_input)
        row.addStretch()
        self.cancel_btn = QPushButton("取消修改")
        self.cancel_btn.setFixedSize(84, 32)
        self.cancel_btn.setCursor(QCursor(Qt.PointingHandCursor))
        self.cancel_btn.setStyleSheet(_secondary_btn() + "QPushButton { font-size: 13px; }")
        self.cancel_btn.clicked.connect(self.cancel_edit)
        self.cancel_btn.hide()
        row.addWidget(self.cancel_btn)
        add_btn = QPushButton("添加提醒")
        add_btn.setFixedSize(96, 32)
        add_btn.setCursor(QCursor(Qt.PointingHandCursor))
        add_btn.setStyleSheet(_primary_btn() + "QPushButton { font-size: 13px; }")
        add_btn.clicked.connect(self.submit_rule)
        row.addWidget(add_btn)
        self.add_btn = add_btn
        form.addLayout(row)

        # 间隔重复专用一行：每 N 天/周/月 · 起算日 · 下几次预览
        self.interval_card = QWidget()
        interval_row = QHBoxLayout(self.interval_card)
        interval_row.setContentsMargins(0, 0, 0, 0)
        interval_row.setSpacing(8)
        interval_row.addWidget(self._field_label("每"))
        self.every_input = QSpinBox()
        self.every_input.setRange(1, INTERVAL_MAX)
        self.every_input.setValue(2)
        self.every_input.setFixedSize(64, 32)
        self.every_input.setStyleSheet(_lineedit_style().replace("QLineEdit", "QSpinBox"))
        interval_row.addWidget(self.every_input)
        self.unit_input = QComboBox()
        self.unit_input.addItems(UNIT_CHOICES)
        self.unit_input.setFixedSize(72, 32)
        self.unit_input.setStyleSheet(_combo_style())
        interval_row.addWidget(self.unit_input)
        interval_row.addSpacing(8)
        interval_row.addWidget(self._field_label("起算日"))
        self.anchor_input = QDateEdit(QDate.currentDate())
        self.anchor_input.setDisplayFormat("yyyy-MM-dd")
        self.anchor_input.setCalendarPopup(True)
        self.anchor_input.setFixedSize(124, 32)
        self.anchor_input.setStyleSheet(_lineedit_style().replace("QLineEdit", "QDateEdit"))
        interval_row.addWidget(self.anchor_input)
        interval_row.addSpacing(8)
        self.preview_label = QLabel("")
        self.preview_label.setStyleSheet("color: #57606A; font-size: 12px;")
        interval_row.addWidget(self.preview_label, 1)
        self.interval_card.hide()
        form.addWidget(self.interval_card)

        self.repeat_input.currentTextChanged.connect(self._sync_repeat_fields)
        self.every_input.valueChanged.connect(lambda _: self._update_interval_preview())
        self.unit_input.currentTextChanged.connect(lambda _: self._update_interval_preview())
        self.anchor_input.dateChanged.connect(lambda _: self._update_interval_preview())
        self.time_input.timeChanged.connect(lambda _: self._update_interval_preview())
        self._sync_repeat_fields(self.repeat_input.currentText())

        self.form_message = QLabel("")
        self.form_message.setStyleSheet("color: #CF222E; font-size: 12px;")
        self.form_message.hide()
        form.addWidget(self.form_message)
        layout.addWidget(form_card)

        list_head = QHBoxLayout()
        list_head.setSpacing(8)
        list_head.addWidget(self._title("我的提醒"))
        self.count_label = self._field_label("")
        list_head.addWidget(self.count_label)
        list_head.addStretch()
        self.edit_btn = QPushButton("修改")
        self.edit_btn.setFixedSize(72, 28)
        self.edit_btn.setCursor(QCursor(Qt.PointingHandCursor))
        self.edit_btn.setToolTip("把选中的提醒填回上方表单修改（也可直接双击）")
        self.edit_btn.setStyleSheet(_secondary_btn() + """
            QPushButton:disabled { color: #A0A8B4; background: #F6F8FA; border-color: #E4E8EE; }
        """)
        self.edit_btn.clicked.connect(lambda: self.start_edit())
        list_head.addWidget(self.edit_btn)
        self.delete_btn = QPushButton("删除")
        self.delete_btn.setFixedSize(72, 28)
        self.delete_btn.setCursor(QCursor(Qt.PointingHandCursor))
        self.delete_btn.setToolTip("删除选中的提醒（Delete 键）")
        self.delete_btn.setStyleSheet(_secondary_btn() + """
            QPushButton:disabled { color: #A0A8B4; background: #F6F8FA; border-color: #E4E8EE; }
        """)
        self.delete_btn.clicked.connect(self.delete_rule)
        list_head.addWidget(self.delete_btn)
        layout.addLayout(list_head)

        self.table = QTreeWidget()
        self.table.setHeaderLabels(["提醒", "时间", "重复", "下次提醒"])
        self.table.setRootIsDecorated(False)
        self.table.setUniformRowHeights(True)
        self.table.setSelectionMode(QTreeWidget.SingleSelection)
        self.table.setStyleSheet("""
            QTreeWidget { border: 1px solid #E4EAF2; border-radius: 6px; outline: none;
                font-family: "PingFang SC", "Microsoft YaHei", sans-serif; font-size: 13px; }
            QTreeWidget::item { height: 34px; }
            QTreeWidget::item:selected { background: #E8F0FE; color: #1F2328; }
            QHeaderView::section { background: #FAFBFC; color: #697386; border: none;
                border-bottom: 1px solid #E4EAF2; padding: 6px 8px; font-size: 12px; }
        """)
        header = self.table.header()
        header.setStretchLastSection(False)
        header.setSectionResizeMode(0, QHeaderView.Stretch)
        for column, width in ((1, 80), (2, 130), (3, 140)):
            header.setSectionResizeMode(column, QHeaderView.Fixed)
            self.table.setColumnWidth(column, width)
        self.table.itemChanged.connect(self.on_item_changed)
        self.table.itemSelectionChanged.connect(self._sync_delete_btn)
        self.table.itemDoubleClicked.connect(
            lambda item, _col: self.start_edit(self.table.indexOfTopLevelItem(item)))
        layout.addWidget(self.table, 1)

        self.empty_label = QLabel("还没有提醒\n在上方填写内容和时间，点击“添加提醒”")
        self.empty_label.setAlignment(Qt.AlignCenter)
        self.empty_label.setStyleSheet("color: #8290A5; font-size: 13px; background: #FBFCFD;"
                                       " border: 1px dashed #D6DEE8; border-radius: 6px;")
        layout.addWidget(self.empty_label, 1)

        footer = QHBoxLayout()
        self.sound_check = QCheckBox("提醒时播放提示音")
        self.sound_check.setChecked(bool(self.engine.state.get("sound", True)))
        self.sound_check.toggled.connect(self.on_sound_toggled)
        footer.addWidget(self.sound_check)
        footer.addStretch()
        self.next_label = QLabel("")
        self.next_label.setStyleSheet("color: #1F2328; font-size: 12px;")
        footer.addWidget(self.next_label)
        layout.addLayout(footer)

        hint = QLabel("工具箱运行时（包括最小化到托盘）才会提醒，错过的提醒在 3 小时内补弹；"
                      "提醒删除或停用后不会再弹出。双击一条提醒可直接修改。")
        hint.setWordWrap(True)
        hint.setStyleSheet("color: #8290A5; font-size: 11px;")
        layout.addWidget(hint)

    def _sync_repeat_fields(self, repeat=None):
        repeat = repeat or self.repeat_input.currentText()
        once = repeat == REPEAT_ONCE
        interval = repeat == REPEAT_INTERVAL
        self.date_label.setVisible(once)
        self.date_input.setVisible(once)
        self.interval_card.setVisible(interval)
        if once and QDateTime(self.date_input.date(), self.time_input.time()) <= QDateTime.currentDateTime():
            self.date_input.setDate(QDate.currentDate().addDays(1))
        self._update_interval_preview()

    def _update_interval_preview(self):
        if self.repeat_input.currentText() != REPEAT_INTERVAL:
            self.preview_label.setText("")
            return
        points = interval_points(self.anchor_input.date(), self.every_input.value(),
                                 self.unit_input.currentText(),
                                 self.time_input.time().toString("HH:mm"),
                                 QDateTime.currentDateTime(), 3)
        if not points:
            self.preview_label.setText("起算日之后才会有提醒")
            return
        today = QDate.currentDate()
        self.preview_label.setText("下 %d 次：%s" % (
            len(points), "、".join(p.toString("MM-dd") if p.date().year() == today.year()
                                   else p.toString("yyyy-MM-dd") for p in points)))

    def _form_error(self, text):
        self.form_message.setText(text)
        self.form_message.show()

    def fill_preset(self, name, hour, minute):
        self.name_input.setText(name)
        self.time_input.setTime(QTime(hour, minute))
        self.repeat_input.setCurrentText(REPEAT_WEEKDAY)
        self.form_message.hide()
        self.name_input.setFocus()

    def _selected_index(self):
        items = self.table.selectedItems()
        return self.table.indexOfTopLevelItem(items[0]) if items else -1

    def start_edit(self, index=None):
        """把选中的规则填回上方表单，进入「修改」状态。"""
        if index is None or index < 0:
            index = self._selected_index()
        rules = self.engine.rules()
        if not (0 <= index < len(rules)):
            return
        rule = rules[index]
        self._editing_index = index
        self.name_input.setText(rule.get("name", ""))
        parsed = QTime.fromString(rule.get("time", ""), "HH:mm")
        if parsed.isValid():
            self.time_input.setTime(parsed)
        self.repeat_input.setCurrentText(rule.get("repeat", REPEAT_DAILY))
        if rule.get("repeat") == REPEAT_ONCE:
            day = QDate.fromString(rule.get("date", ""), "yyyy-MM-dd")
            if day.isValid():
                self.date_input.setDate(day)
        elif rule.get("repeat") == REPEAT_INTERVAL:
            fields = interval_fields(rule)
            if fields is not None:
                anchor, every, unit = fields
                self.anchor_input.setDate(anchor)
                self.every_input.setValue(every)
                self.unit_input.setCurrentText(unit)
        self.form_title.setText("修改提醒")
        self.add_btn.setText("保存修改")
        self.cancel_btn.setVisible(True)
        self.form_message.hide()
        self.name_input.setFocus()
        self.name_input.selectAll()

    def cancel_edit(self):
        self._editing_index = None
        self.form_title.setText("新建提醒")
        self.add_btn.setText("添加提醒")
        self.cancel_btn.hide()
        self.form_message.hide()
        self.name_input.clear()
        self.every_input.setValue(2)
        self.unit_input.setCurrentText(UNIT_CHOICES[0])
        self.anchor_input.setDate(QDate.currentDate())

    def submit_rule(self):
        """新建或保存修改：同一套校验，修改时跳过自己那条的重复检查。"""
        name = self.name_input.text().strip()
        if not name:
            self._form_error("请填写提醒内容")
            self.name_input.setFocus()
            return
        rule = {"name": name,
                "time": self.time_input.time().toString("HH:mm"),
                "repeat": self.repeat_input.currentText(),
                "enabled": True}
        if rule["repeat"] == REPEAT_ONCE:
            rule["date"] = self.date_input.date().toString("yyyy-MM-dd")
            if reminder_upcoming(rule, QDateTime.currentDateTime()) is None:
                self._form_error("这个时间已经过去了，请选择之后的日期或时间")
                return
        elif rule["repeat"] == REPEAT_INTERVAL:
            rule["every"] = int(self.every_input.value())
            rule["unit"] = self.unit_input.currentText()
            rule["anchor"] = self.anchor_input.date().toString("yyyy-MM-dd")
            if reminder_upcoming(rule, QDateTime.currentDateTime()) is None:
                self._form_error("这组间隔算不出下次提醒，请检查间隔和起算日")
                return
        rules = self.engine.rules()
        editing = self._editing_index
        same = ("name", "time", "repeat", "date", "every", "unit", "anchor")
        for i, other in enumerate(rules):
            if editing is not None and i == editing:
                continue
            if all(other.get(k) == rule.get(k) for k in same):
                self._form_error("已经有一条相同的提醒")
                return

        now = QDateTime.currentDateTime()
        if editing is not None and 0 <= editing < len(rules):
            target = rules[editing]
            enabled = target.get("enabled", True)
            if rule["repeat"] == REPEAT_ONCE and not enabled:
                enabled = True       # 改成新的时间点，已提醒过的「仅一次」应当重新生效
            target.update(rule)      # 覆盖内容/时间/重复（含 date）
            if rule["repeat"] != REPEAT_ONCE:
                target.pop("date", None)
            if rule["repeat"] != REPEAT_INTERVAL:
                target.pop("every", None)
                target.pop("unit", None)
                target.pop("anchor", None)
            target["enabled"] = enabled
            occ = reminder_occurrence(target, now)
            if occ is None:
                target.pop("last_fired", None)
            elif occ.secsTo(now) <= MISSED_QUIET_SECONDS:
                # 只把「刚过点不久」的这一班记为已触发，免得改个名字就补弹一次；
                # 早就过完的旧班次不去写，否则会把昨天时刻记成已提醒
                target["last_fired"] = occ.toString("yyyy-MM-dd HH:mm")
            self.engine.forget(target)      # 旧时刻排队的「稍后再提醒」一并作废
            save_reminders(self.engine.state)
            self.cancel_edit()
            self.refresh()
            item = self.table.topLevelItem(editing)
            if item is not None:
                self.table.setCurrentItem(item)
                self.table.scrollToItem(item)
            return

        rules.append(rule)
        save_reminders(self.engine.state)
        self.name_input.clear()
        self.form_message.hide()
        self.refresh()
        self.table.scrollToItem(self.table.topLevelItem(self.table.topLevelItemCount() - 1))

    def delete_rule(self):
        items = self.table.selectedItems()
        if not items:
            return
        index = self.table.indexOfTopLevelItem(items[0])
        rules = self.engine.rules()
        if 0 <= index < len(rules):
            if self._editing_index == index:
                self.cancel_edit()
            self.table.clearSelection()
            self.engine.remove_rule(rules[index])

    def _repeat_text(self, rule):
        return reminder_repeat_label(rule)

    def _next_text(self, rule, now):
        if not rule.get("enabled", True):
            if rule.get("repeat") == REPEAT_ONCE and rule.get("last_fired"):
                return "已提醒"
            return "已停用"
        when = reminder_upcoming(rule, now)
        return reminder_when_text(when, now) if when else "已过期"

    def _fill_item(self, item, rule, now):
        enabled = rule.get("enabled", True)
        item.setText(0, rule.get("name", ""))
        item.setCheckState(0, Qt.Checked if enabled else Qt.Unchecked)
        item.setToolTip(0, "勾选启用，取消勾选停用")
        item.setText(1, rule.get("time", ""))
        item.setText(2, self._repeat_text(rule))
        item.setText(3, self._next_text(rule, now))
        color = QColor("#1F2328") if enabled else QColor("#9AA4B2")
        for column in range(4):
            item.setForeground(column, QBrush(color))

    def refresh(self):
        now = QDateTime.currentDateTime()
        selected = self.table.selectedItems()
        selected_index = self.table.indexOfTopLevelItem(selected[0]) if selected else -1
        rules = self.engine.rules()
        self._loading = True
        self.table.clear()
        for rule in rules:
            item = QTreeWidgetItem()
            item.setFlags(item.flags() | Qt.ItemIsUserCheckable)
            self._fill_item(item, rule, now)
            self.table.addTopLevelItem(item)
        if 0 <= selected_index < len(rules):
            self.table.topLevelItem(selected_index).setSelected(True)
        self._loading = False
        self.table.setVisible(bool(rules))
        self.empty_label.setVisible(not rules)
        self._update_summary(now)

    def _update_summary(self, now):
        rules = self.engine.rules()
        enabled = sum(1 for r in rules if r.get("enabled", True))
        self.count_label.setText("共 %d 条 · 启用 %d 条" % (len(rules), enabled) if rules else "")
        name, when = next_reminder(rules, now)
        self.next_label.setText("下一条：%s · %s" % (name, reminder_when_text(when, now))
                                if when else "暂无待提醒的事项")
        self._sync_delete_btn()

    def _sync_delete_btn(self):
        has_selection = bool(self.table.selectedItems())
        self.delete_btn.setEnabled(has_selection)
        self.edit_btn.setEnabled(has_selection)

    def on_item_changed(self, item, column):
        if self._loading or column != 0:
            return
        index = self.table.indexOfTopLevelItem(item)
        if not (0 <= index < len(self.engine.rules())):
            return
        rule = self.engine.rules()[index]
        enabled = item.checkState(0) == Qt.Checked
        if rule.get("enabled", True) == enabled:
            return
        rule["enabled"] = enabled
        if not enabled:
            self.engine.forget(rule)
        save_reminders(self.engine.state)
        now = QDateTime.currentDateTime()
        self._loading = True
        self._fill_item(item, rule, now)
        self._loading = False
        self._update_summary(now)

    def on_sound_toggled(self, checked):
        self.engine.state["sound"] = checked
        save_reminders(self.engine.state)

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Escape:
            self.close()
        elif event.key() in (Qt.Key_Delete, Qt.Key_Backspace) and self.table.hasFocus():
            self.delete_rule()
        else:
            super().keyPressEvent(event)


class _DragTree(QTreeWidget):
    """拖动排序用的树：移动完成后通知一次，界面据此保存新顺序。"""

    orderChanged = pyqtSignal()

    def dropEvent(self, event):
        super().dropEvent(event)
        self.orderChanged.emit()


class SectionOrderWindow(QMainWindow):
    """大类/工具排序：拖动大类调整顺序，拖动工具在类内排序或换到别的大类。"""

    def __init__(self, main):
        super().__init__()
        self.main = main
        self.setWindowTitle("大类排序")
        self.setGeometry(*tool_win_geometry())
        self.setStyleSheet("QMainWindow { background: #FFFFFF; }")
        central = QWidget()
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)
        layout.setContentsMargins(15, 12, 15, 12)
        layout.setSpacing(8)

        hint = QLabel("拖动大类调整顺序；展开大类后拖动工具可在类内排序，或拖到别的大类上换类；也可选中后用右侧上移 / 下移微调。调整后立即生效并保存。")
        hint.setStyleSheet("color: #57606A; font-size: 12px;")
        hint.setWordWrap(True)
        layout.addWidget(hint)

        mid = QHBoxLayout()
        mid.setSpacing(8)
        self.tree = _DragTree()
        self.tree.setHeaderHidden(True)
        self.tree.setIndentation(20)
        self.tree.setDragDropMode(QAbstractItemView.InternalMove)
        self.tree.setDragEnabled(True)
        self.tree.setAcceptDrops(True)
        self.tree.setDropIndicatorShown(True)
        self.tree.setDefaultDropAction(Qt.MoveAction)
        self.tree.setSelectionMode(QAbstractItemView.SingleSelection)
        self.tree.setStyleSheet("""
            QTreeWidget { border: 1px solid #E5E7EB; border-radius: 8px; background: #FFFFFF; outline: 0; }
            QTreeWidget::item { height: 30px; color: #1F2328; font-size: 13px; }
            QTreeWidget::item:selected { background: transparent; color: #1F2328; }
            QTreeWidget::item:hover { background: #F5F8FC; }
        """)
        pal = self.tree.palette()
        pal.setColor(QPalette.Highlight, Qt.transparent)
        pal.setColor(QPalette.HighlightedText, QColor("#1F2328"))
        self.tree.setPalette(pal)
        self.tree.orderChanged.connect(self._sync_from_tree)
        self.tree.currentItemChanged.connect(self._update_move_buttons)
        mid.addWidget(self.tree, 1)

        side = QVBoxLayout()
        side.setSpacing(6)
        self.up_btn = QPushButton("上移")
        self.down_btn = QPushButton("下移")
        for b in (self.up_btn, self.down_btn):
            b.setFixedSize(56, 30)
            b.setCursor(QCursor(Qt.PointingHandCursor))
            b.setStyleSheet(_secondary_btn() + "QPushButton { font-size: 12px; }")
        self.up_btn.clicked.connect(lambda: self._move(-1))
        self.down_btn.clicked.connect(lambda: self._move(1))
        side.addWidget(self.up_btn)
        side.addWidget(self.down_btn)
        side.addStretch()
        mid.addLayout(side)
        layout.addLayout(mid, 1)

        btn_row = QHBoxLayout()
        reset_btn = QPushButton("恢复默认")
        reset_btn.setFixedSize(90, 30)
        reset_btn.setCursor(QCursor(Qt.PointingHandCursor))
        reset_btn.setStyleSheet(_secondary_btn() + "QPushButton { font-size: 12px; }")
        reset_btn.clicked.connect(self._reset)
        btn_row.addWidget(reset_btn)
        btn_row.addStretch()
        done_btn = QPushButton("完成")
        done_btn.setFixedSize(80, 30)
        done_btn.setCursor(QCursor(Qt.PointingHandCursor))
        done_btn.setStyleSheet(_primary_btn() + "QPushButton { font-size: 12px; }")
        done_btn.clicked.connect(self.close)
        btn_row.addWidget(done_btn)
        layout.addLayout(btn_row)

        self.refresh()

    def refresh(self):
        self.tree.clear()
        for cat in self.main.section_order:
            ci = QTreeWidgetItem([cat])
            self.tree.addTopLevelItem(ci)
            for name in self.main.tool_order.get(cat, []):
                ci.addChild(QTreeWidgetItem([name]))
            ci.setExpanded(False)
        self._update_move_buttons()

    def _sync_from_tree(self):
        root = self.tree.invisibleRootItem()
        cat_set = set(self.main.section_order)
        all_tools = set(self.main.all_buttons.keys())
        cats, tools, seen = [], {}, set()
        valid = True
        for i in range(root.childCount()):
            ci = root.child(i)
            cat = ci.text(0)
            if cat not in cat_set or cat in cats:
                valid = False
                break
            cats.append(cat)
            lst = []
            for j in range(ci.childCount()):
                ti = ci.child(j)
                name = ti.text(0)
                if ti.childCount() or name not in all_tools or name in seen:
                    valid = False
                    break
                seen.add(name)
                lst.append(name)
            if not valid:
                break
            tools[cat] = lst
        if valid and set(cats) == cat_set and seen == all_tools:
            self.main.section_order = cats
            self.main.tool_order = tools
            self.main.apply_section_order()
            self.main.apply_tool_order()
        else:
            # 非法落点（工具变成顶层 / 大类嵌套等）回退到当前生效顺序
            self.refresh()
        self._update_move_buttons()

    def _move(self, delta):
        item = self.tree.currentItem()
        if item is None:
            return
        parent = item.parent() or self.tree.invisibleRootItem()
        idx = parent.indexOfChild(item)
        target = idx + delta
        if not 0 <= target < parent.childCount():
            return
        parent.takeChild(idx)
        parent.insertChild(target, item)
        self.tree.setCurrentItem(item)
        self._sync_from_tree()

    def _update_move_buttons(self, *args):
        item = self.tree.currentItem()
        if item is None:
            self.up_btn.setEnabled(False)
            self.down_btn.setEnabled(False)
            return
        parent = item.parent() or self.tree.invisibleRootItem()
        idx = parent.indexOfChild(item)
        self.up_btn.setEnabled(idx > 0)
        self.down_btn.setEnabled(idx < parent.childCount() - 1)

    def _reset(self):
        self.main.reset_section_order()
        self.refresh()

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Escape:
            self.close()
        else:
            super().keyPressEvent(event)


class _LlmProbeWorker(QThread):
    """设置页「测试连通」：发一句话让模型翻一下，确认地址 / Key / 模型都能用。"""

    result_ready = pyqtSignal(bool, str)

    def __init__(self, settings, parent=None):
        super().__init__(parent)
        self._settings = settings

    def run(self):
        try:
            reply = translate_text("Hello, this is a connection test.", "中文", dict(self._settings))
        except Exception as exc:
            self.result_ready.emit(False, "失败 · %s" % exc)
            return
        reply = (reply or "").strip().replace("\n", " ")
        self.result_ready.emit(True, "通过 · 模型 %s 回了「%s」" % (self._settings.get("model") or "-",
                                                             reply[:24] or "-"))


class SettingsWindow(QMainWindow):

    REPO_URL = "https://github.com/FantasyEngineer/personal_tool"

    def __init__(self, main):
        super().__init__()
        self.main = main
        self.setWindowTitle("设置")
        self.setGeometry(*tool_win_geometry())
        self.resize(660, 590)
        self.setMinimumSize(590, 540)
        self.setStyleSheet("""
            QMainWindow { background: #FFFFFF; }
            QScrollBar:vertical { width: 7px; background: transparent; margin: 2px; }
            QScrollBar::handle:vertical { background: #CAD4E2; border-radius: 3px; min-height: 24px; }
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
        """)
        central = QWidget()
        central.setStyleSheet("background: #F5F7FB;")
        self.setCentralWidget(central)
        outer = QVBoxLayout(central)
        outer.setContentsMargins(22, 18, 22, 18)
        outer.setSpacing(10)
        self.tabs = QTabWidget()
        self.tabs.setUsesScrollButtons(True)
        self.tabs.setStyleSheet("""
            QTabWidget { background: transparent; }
            QTabWidget::pane { background: #F5F7FB; border: none; top: -1px; }
            QTabBar { background: #F5F7FB; border: none; }
            QTabWidget::tab-bar { alignment: left; }
            QTabBar::tab { background: #EAF0F8; color: #718096; font-size: 12px;
                padding: 8px 15px; margin: 0 5px 0 0; border: 1px solid #EAF0F8;
                border-radius: 8px; min-height: 18px; }
            QTabBar::tab:selected { background: #FFFFFF; color: #315BE8;
                border-color: #DFE6F0; }
            QTabBar::tab:hover:!selected { background: #F1F5FB; color: #315BE8; }
        """)
        outer.addWidget(self.tabs, 1)
        general = QWidget()
        general.setStyleSheet("background: #FFFFFF; border-radius: 12px;")
        self.tabs.addTab(general, "通用")
        general_outer = QVBoxLayout(general)
        general_outer.setContentsMargins(0, 14, 0, 0)
        general_outer.setSpacing(0)
        general_scroll = QScrollArea()
        general_scroll.setWidgetResizable(True)
        general_scroll.setFrameShape(QFrame.NoFrame)
        general_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        general_content = QWidget()
        general_content.setStyleSheet("background: #FFFFFF;")
        layout = QVBoxLayout(general_content)
        layout.setContentsMargins(16, 14, 16, 24)
        layout.setSpacing(14)

        layout.addWidget(self._group_title("开机自启"))
        self.autostart_check = QCheckBox("开机自动启动工具箱")
        self.autostart_check.setContentsMargins(14, 0, 0, 0)
        self.autostart_check.setChecked(autostart_status())
        self.autostart_check.toggled.connect(self.on_autostart_toggled)
        layout.addWidget(self.autostart_check)
        self.autostart_status = QLabel("已开启，下次登录生效" if autostart_status() else "未开启")
        self.autostart_status.setWordWrap(True)
        self.autostart_status.setContentsMargins(14, 0, 0, 0)
        self.autostart_status.setStyleSheet("color: #57606A; font-size: 12px;")
        layout.addWidget(self.autostart_status)

        layout.addWidget(self._group_title("防黑屏"))
        self.awake_check = QCheckBox("阻止系统休眠与屏幕关闭")
        self.awake_check.setContentsMargins(14, 0, 0, 0)
        self.awake_check.setChecked(bool(getattr(self.main, "_awake_on", False)))
        self.awake_check.toggled.connect(self.on_awake_toggled)
        layout.addWidget(self.awake_check)
        self.awake_status = QLabel(
            ("屏幕不会自动变黑，适合演示、跑长任务、看日志。macOS 用 caffeinate -d -i -u 实现，退出应用或取消勾选即恢复。"
             if platform.system() == "Darwin"
             else "屏幕不会自动变黑，适合演示、跑长任务、看日志。退出应用或取消勾选即恢复。"))
        self.awake_status.setWordWrap(True)
        self.awake_status.setContentsMargins(14, 0, 0, 0)
        self.awake_status.setStyleSheet("color: #57606A; font-size: 12px;")
        layout.addWidget(self.awake_status)

        layout.addWidget(self._group_title("首页排序"))
        sort_row = QHBoxLayout()
        sort_row.setContentsMargins(14, 0, 0, 0)
        sort_row.setSpacing(8)
        sort_hint = QLabel("调整大类与工具在首页的展示顺序")
        sort_hint.setStyleSheet("color: #57606A; font-size: 12px;")
        sort_row.addWidget(sort_hint, 1)
        open_sort = QPushButton("打开")
        open_sort.setFixedSize(70, 28)
        open_sort.setCursor(QCursor(Qt.PointingHandCursor))
        open_sort.setStyleSheet(_secondary_btn() + "QPushButton { font-size: 12px; }")
        open_sort.clicked.connect(self.main.show_section_order)
        sort_row.addWidget(open_sort)
        layout.addLayout(sort_row)

        layout.addWidget(self._group_title("缓存目录"))
        cache_row = QHBoxLayout()
        cache_row.setContentsMargins(14, 0, 0, 0)
        cache_row.setSpacing(8)
        cache_path = QLabel(os.path.join(os.path.expanduser("~"), ".personal_toolbox"))
        cache_path.setStyleSheet("color: #57606A; font-size: 12px;")
        cache_row.addWidget(cache_path, 1)
        open_cache = QPushButton("打开")
        open_cache.setFixedSize(70, 28)
        open_cache.setCursor(QCursor(Qt.PointingHandCursor))
        open_cache.setStyleSheet(_secondary_btn() + "QPushButton { font-size: 12px; }")
        open_cache.clicked.connect(self.main._open_cache_dir)
        cache_row.addWidget(open_cache)
        layout.addLayout(cache_row)

        layout.addWidget(self._group_title("源码仓库"))
        repo_row = QHBoxLayout()
        repo_row.setContentsMargins(14, 0, 0, 0)
        repo_row.setSpacing(8)
        repo_label = QLabel(self.REPO_URL)
        repo_label.setStyleSheet("color: #57606A; font-size: 12px;")
        repo_row.addWidget(repo_label, 1)
        open_repo = QPushButton("打开")
        open_repo.setFixedSize(70, 28)
        open_repo.setCursor(QCursor(Qt.PointingHandCursor))
        open_repo.setStyleSheet(_secondary_btn() + "QPushButton { font-size: 12px; }")
        open_repo.clicked.connect(lambda: QDesktopServices.openUrl(QUrl(self.REPO_URL)))
        repo_row.addWidget(open_repo)
        layout.addLayout(repo_row)

        layout.addStretch()
        general_scroll.setWidget(general_content)
        general_outer.addWidget(general_scroll)
        self._llm_probe = None
        self._build_shortcuts_page()
        self._build_llm_page()
        self._build_ocr_page()
        self._build_s3_page()
        self.tabs.currentChanged.connect(self._sync_hotkeys)
        self.main.hotkey.status_changed.connect(self._refresh_shortcut_status)

    def on_awake_toggled(self, checked):
        self.main.set_awake(bool(checked))
        self.awake_check.blockSignals(True)
        self.awake_check.setChecked(bool(getattr(self.main, "_awake_on", False)))
        self.awake_check.blockSignals(False)

    def sync_awake(self, on):
        """文字雨等联动改了防黑屏状态时，同步这里的勾选。"""
        try:
            self.awake_check.blockSignals(True)
            self.awake_check.setChecked(bool(on))
            self.awake_check.blockSignals(False)
        except Exception:
            pass

    def _build_s3_page(self):
        page = QWidget()
        page.setStyleSheet("background: #FFFFFF; border-radius: 12px;")
        self.tabs.addTab(page, "对象存储")
        page_layout = QVBoxLayout(page)
        page_layout.setContentsMargins(18, 16, 18, 14)
        page_layout.setSpacing(10)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        content = QWidget()
        content.setStyleSheet("background: #FFFFFF;")
        layout = QVBoxLayout(content)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)
        scroll.setWidget(content)
        page_layout.addWidget(scroll, 1)
        layout.addWidget(self._group_title("S3 / MinIO 接入"))
        hint = QLabel("填好 MinIO（本机或局域网）的服务地址与密钥，就能在这个工具箱里上传、浏览文件。\n"
                      "配置保存在 ~/.personal_toolbox/s3_settings.json，密钥以明文存放，只留在本机，别同步到仓库里。")
        hint.setWordWrap(True)
        hint.setContentsMargins(14, 0, 0, 0)
        hint.setStyleSheet("color: #697386; font-size: 12px;")
        layout.addWidget(hint)

        form = QVBoxLayout()
        form.setContentsMargins(14, 0, 0, 0)
        form.setSpacing(10)
        self.s3_endpoint_edit = QLineEdit()
        self.s3_endpoint_edit.setPlaceholderText("http://192.168.1.12:9000")
        self.s3_region_edit = QLineEdit()
        self.s3_region_edit.setPlaceholderText("us-east-1")
        self.s3_key_edit = QLineEdit()
        self.s3_secret_edit = QLineEdit()
        self.s3_secret_edit.setEchoMode(QLineEdit.Password)
        self.s3_bucket_edit = QLineEdit()
        self.s3_bucket_edit.setPlaceholderText("例如 toolbox")
        for label, widget in (("服务地址", self.s3_endpoint_edit), ("区域", self.s3_region_edit),
                              ("Access Key", self.s3_key_edit), ("Secret Key", self.s3_secret_edit),
                              ("Bucket", self.s3_bucket_edit)):
            form.addWidget(self._settings_field(label, widget))
        layout.addLayout(form)

        self.s3_path_style_check = QCheckBox("使用 path-style 寻址（MinIO 默认；虚拟主机风格才取消）")
        self.s3_path_style_check.setContentsMargins(14, 0, 0, 0)
        self.s3_path_style_check.setChecked(True)
        layout.addWidget(self.s3_path_style_check)
        self.s3_verify_check = QCheckBox("校验 HTTPS 证书（局域网自签证书访问不通时可取消）")
        self.s3_verify_check.setContentsMargins(14, 0, 0, 0)
        self.s3_verify_check.setChecked(True)
        layout.addWidget(self.s3_verify_check)

        self.s3_feedback = QLabel("")
        self.s3_feedback.setWordWrap(True)
        self.s3_feedback.setContentsMargins(14, 0, 0, 0)
        self.s3_feedback.setStyleSheet("color: #697386; font-size: 12px;")
        layout.addWidget(self.s3_feedback)

        buttons = QHBoxLayout()
        buttons.setContentsMargins(14, 0, 0, 0)
        buttons.setSpacing(8)
        test_btn = QPushButton("测试连接")
        test_btn.setFixedSize(96, 30)
        test_btn.setCursor(QCursor(Qt.PointingHandCursor))
        test_btn.setStyleSheet(_secondary_btn())
        test_btn.clicked.connect(self._test_s3)
        buttons.addWidget(test_btn)
        browse_btn = QPushButton("浏览对象")
        browse_btn.setFixedSize(88, 30)
        browse_btn.setCursor(QCursor(Qt.PointingHandCursor))
        browse_btn.setStyleSheet(_primary_btn())
        browse_btn.clicked.connect(self._open_s3_browser)
        buttons.addWidget(browse_btn)
        buttons.addStretch()
        save = QPushButton("保存")
        save.setFixedSize(88, 30)
        save.setStyleSheet(_primary_btn())
        save.setCursor(QCursor(Qt.PointingHandCursor))
        save.clicked.connect(self._save_s3)
        buttons.addWidget(save)
        layout.addStretch()
        page_layout.addLayout(buttons)
        self._load_s3()

    def _current_s3_settings(self):
        return {
            "endpoint": self.s3_endpoint_edit.text().strip(),
            "region": self.s3_region_edit.text().strip() or "us-east-1",
            "access_key": self.s3_key_edit.text().strip(),
            "secret_key": self.s3_secret_edit.text().strip(),
            "bucket": self.s3_bucket_edit.text().strip(),
            "path_style": self.s3_path_style_check.isChecked(),
            "verify_ssl": self.s3_verify_check.isChecked(),
        }

    def _load_s3(self):
        settings = load_s3_settings()
        self.s3_endpoint_edit.setText(settings["endpoint"])
        self.s3_region_edit.setText(settings["region"])
        self.s3_key_edit.setText(settings["access_key"])
        self.s3_secret_edit.setText(settings["secret_key"])
        self.s3_bucket_edit.setText(settings["bucket"])
        self.s3_path_style_check.setChecked(settings["path_style"])
        self.s3_verify_check.setChecked(settings["verify_ssl"])
        self.s3_feedback.setText("未配置" if not settings["endpoint"] else "已配置")

    def _save_s3(self):
        settings = save_s3_settings(self._current_s3_settings())
        self.s3_feedback.setText("已保存到 %s" % S3_SETTINGS_PATH
                                 if settings["endpoint"] else "已保存（服务地址为空）")
        # 对象浏览窗口如果开着，按新配置立刻重新列桶，不用手动点刷新
        main = getattr(self, "main", None)
        browser = getattr(main, "s3_window", None) if main else None
        if browser is not None:
            browser.load_buckets(select=browser._bucket or settings.get("bucket"))

    def _test_s3(self):
        QApplication.setOverrideCursor(QCursor(Qt.WaitCursor))
        try:
            ok, message = s3_test(self._current_s3_settings())
        finally:
            QApplication.restoreOverrideCursor()
        self.s3_feedback.setText(("通过 · " if ok else "失败 · ") + message)

    def _open_s3_browser(self):
        """先把当前填的配置落盘，再打开对象浏览器（同一个窗口只开一份）。"""
        try:
            save_s3_settings(self._current_s3_settings())
        except Exception as exc:
            self.s3_feedback.setText("配置保存失败：%s" % exc)
            return
        main = getattr(self, "main", None)
        if main is None or not hasattr(main, "show_s3_browser"):
            self.s3_feedback.setText("当前窗口打不开对象浏览器")
            return
        main.show_s3_browser()

    def _build_llm_page(self):
        """大模型的接口配置：文字识别（大模型）与翻译共用这一份。"""
        page = QWidget()
        page.setStyleSheet("background: #FFFFFF; border-radius: 12px;")
        self.llm_page = page
        self.tabs.addTab(page, "大模型")
        page_layout = QVBoxLayout(page)
        page_layout.setContentsMargins(18, 16, 18, 14)
        page_layout.setSpacing(10)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        content = QWidget()
        content.setStyleSheet("background: #FFFFFF;")
        layout = QVBoxLayout(content)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)
        scroll.setWidget(content)
        page_layout.addWidget(scroll, 1)

        layout.addWidget(self._group_title("大模型接口"))
        hint = QLabel("一份配置两处共用：「文字识别 → 大模型识别」和「翻译」都走这里，改一次两边同时生效。\n"
                      "配置存在本机 ~/.personal_toolbox/llm_settings.json，API Key 明文保存，别同步到仓库里。")
        hint.setWordWrap(True)
        hint.setContentsMargins(14, 0, 0, 0)
        hint.setStyleSheet("color: #697386; font-size: 12px;")
        layout.addWidget(hint)

        form = QVBoxLayout()
        form.setContentsMargins(14, 0, 0, 0)
        form.setSpacing(10)
        self.llm_base_edit = QLineEdit()
        self.llm_base_edit.setPlaceholderText("https://api.deepseek.com/v1")
        self.llm_model_edit = QLineEdit()
        self.llm_model_edit.setPlaceholderText("deepseek-chat / qwen-vl-max / gpt-4o-mini")
        self.llm_key_edit = QLineEdit()
        self.llm_key_edit.setEchoMode(QLineEdit.Password)
        self.llm_key_edit.setPlaceholderText("sk-…")
        for edit in (self.llm_base_edit, self.llm_model_edit, self.llm_key_edit):
            edit.textChanged.connect(self._refresh_llm_state)
        form.addWidget(self._settings_field("接口地址", self.llm_base_edit))
        form.addWidget(self._settings_field("模型", self.llm_model_edit))
        form.addWidget(self._settings_field("API Key", self.llm_key_edit))
        layout.addLayout(form)

        timeout_row = QHBoxLayout()
        timeout_row.setContentsMargins(14, 0, 0, 0)
        timeout_row.setSpacing(8)
        timeout_label = QLabel("超时")
        timeout_label.setFixedWidth(64)
        timeout_label.setStyleSheet("color: #52627A; font-size: 12px;")
        timeout_row.addWidget(timeout_label)
        self.llm_timeout_spin = QSpinBox()
        self.llm_timeout_spin.setRange(5, 300)
        self.llm_timeout_spin.setSuffix(" 秒")
        self.llm_timeout_spin.setFixedWidth(96)
        timeout_row.addWidget(self.llm_timeout_spin)
        timeout_row.addStretch()
        layout.addLayout(timeout_row)

        providers = QLabel(TRANSLATE_PROVIDERS_HINT)
        providers.setWordWrap(True)
        providers.setContentsMargins(14, 0, 0, 0)
        providers.setStyleSheet("color: #697386; font-size: 12px;")
        layout.addWidget(providers)

        self.llm_state = QLabel()
        self.llm_state.setWordWrap(True)
        self.llm_state.setContentsMargins(14, 0, 0, 0)
        self.llm_state.setStyleSheet("color: #697386; font-size: 12px;")
        layout.addWidget(self.llm_state)
        layout.addStretch()

        buttons = QHBoxLayout()
        buttons.setContentsMargins(14, 0, 0, 0)
        buttons.setSpacing(8)
        test = QPushButton("测试连通")
        test.setFixedSize(96, 32)
        test.setCursor(QCursor(Qt.PointingHandCursor))
        test.setStyleSheet(_secondary_btn())
        test.clicked.connect(self._test_llm)
        buttons.addWidget(test)
        buttons.addStretch()
        save = QPushButton("保存")
        save.setFixedSize(96, 32)
        save.setStyleSheet(_primary_btn())
        save.setCursor(QCursor(Qt.PointingHandCursor))
        save.clicked.connect(self._save_llm)
        buttons.addWidget(save)
        page_layout.addLayout(buttons)
        self._load_llm()

    def _current_llm_settings(self):
        return {"base_url": self.llm_base_edit.text().strip(),
                "model": self.llm_model_edit.text().strip(),
                "api_key": self.llm_key_edit.text().strip(),
                "timeout": self.llm_timeout_spin.value()}

    def _load_llm(self):
        settings = llmkit.load_settings()
        self.llm_base_edit.setText(settings.get("base_url") or "")
        self.llm_model_edit.setText(settings.get("model") or "")
        self.llm_key_edit.setText(settings.get("api_key") or "")
        self.llm_timeout_spin.setValue(int(settings.get("timeout") or 40))
        self._refresh_llm_state()

    def _refresh_llm_state(self, *_):
        ready = llmkit.ready(self._current_llm_settings())
        self.llm_state.setText("三项都填全了，文字识别和翻译都能直接用。"
                               if ready else
                               "接口地址、模型、API Key 要全部填写，否则识别 / 翻译会提示去补。")
        self.llm_state.setStyleSheet("color: #188038; font-size: 12px;" if ready
                                     else "color: #B26A00; font-size: 12px;")
        self._sync_ocr_llm_labels()

    def _sync_ocr_llm_labels(self):
        """大模型页改动后，顺手刷新文字识别页里的引用状态。"""
        if hasattr(self, "ocr_llm_state"):
            self._refresh_local_state()
            self._refresh_ocr_source()

    def _goto_llm_page(self, *_):
        self.tabs.setCurrentWidget(self.llm_page)

    def _save_llm(self):
        settings = self._current_llm_settings()
        if not settings["base_url"] or not settings["model"]:
            self.llm_state.setText("接口地址和模型不能为空。")
            self.llm_state.setStyleSheet("color: #C62828; font-size: 12px;")
            return
        try:
            llmkit.save_settings(settings)
        except OSError as exc:
            self.llm_state.setText("保存失败：%s" % exc)
            self.llm_state.setStyleSheet("color: #C62828; font-size: 12px;")
            return
        self._refresh_llm_state()
        if llmkit.ready(settings):
            self.llm_state.setText("已保存，文字识别（大模型）和翻译都立即生效。")
            self.llm_state.setStyleSheet("color: #188038; font-size: 12px;")
        else:
            self.llm_state.setText("已保存，但 API Key 还空着，识别 / 翻译会提示去补。")
            self.llm_state.setStyleSheet("color: #B26A00; font-size: 12px;")

    def _test_llm(self):
        settings = self._current_llm_settings()
        if not llmkit.ready(settings):
            self.llm_state.setText("先填全接口地址、模型和 API Key 再测。")
            self.llm_state.setStyleSheet("color: #B26A00; font-size: 12px;")
            return
        if self._llm_probe is not None:
            return
        self.llm_state.setText("正在请求模型…")
        self.llm_state.setStyleSheet("color: #697386; font-size: 12px;")
        self._llm_probe = _LlmProbeWorker(dict(settings), self)
        self._llm_probe.result_ready.connect(self._llm_probe_done)
        self._llm_probe.start()

    def _llm_probe_done(self, ok, message):
        self.llm_state.setText(message)
        self.llm_state.setStyleSheet("color: #188038; font-size: 12px;" if ok
                                     else "color: #C62828; font-size: 12px;")
        self._llm_probe = None

    def _build_ocr_page(self):
        page = QWidget()
        page.setStyleSheet("background: #FFFFFF; border-radius: 12px;")
        self.tabs.addTab(page, "文字识别")
        page_layout = QVBoxLayout(page)
        page_layout.setContentsMargins(18, 16, 18, 14)
        page_layout.setSpacing(10)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        content = QWidget()
        content.setStyleSheet("background: #FFFFFF;")
        layout = QVBoxLayout(content)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)
        scroll.setWidget(content)
        page_layout.addWidget(scroll, 1)
        layout.addWidget(self._group_title("识别引擎"))
        hint = QLabel("截图识别只使用下面选中的那一个引擎：不自动降级，也不会在识别过程中下载任何东西。\n"
                      "选中的引擎缺少运行库或接口参数时，识别会直接报错并提示回到这里处理。")
        hint.setWordWrap(True)
        hint.setContentsMargins(14, 0, 0, 0)
        hint.setStyleSheet("color: #697386; font-size: 12px;")
        layout.addWidget(hint)

        self.ocr_mode_group = QButtonGroup(self)
        self.ocr_system_radio = QRadioButton("本地：系统 OCR（本机自带，免下载；中文识别需系统已装中文语言包）")
        self.ocr_rapidocr_radio = QRadioButton("本地：RapidOCR 离线引擎（需先下载运行库，约 100 MB）")
        self.ocr_llm_radio = QRadioButton("大模型识别（用「大模型」页里配好的接口，按调用计费）")
        for radio in (self.ocr_system_radio, self.ocr_rapidocr_radio, self.ocr_llm_radio):
            radio.setContentsMargins(14, 0, 0, 0)
            radio.setCursor(QCursor(Qt.PointingHandCursor))
            self.ocr_mode_group.addButton(radio)
            radio.toggled.connect(self._refresh_ocr_source)
        layout.addWidget(self.ocr_system_radio)
        layout.addWidget(self.ocr_rapidocr_radio)

        local_box = QWidget()
        local_row = QHBoxLayout(local_box)
        local_row.setContentsMargins(14, 0, 0, 0)
        local_row.setSpacing(8)
        self.ocr_local_state = QLabel()
        self.ocr_local_state.setWordWrap(True)
        self.ocr_local_state.setStyleSheet("color: #57606A; font-size: 12px;")
        local_row.addWidget(self.ocr_local_state, 1)
        self.ocr_local_download = QPushButton("下载引擎")
        self.ocr_local_download.setFixedSize(88, 26)
        self.ocr_local_download.setCursor(QCursor(Qt.PointingHandCursor))
        self.ocr_local_download.setStyleSheet(_secondary_btn())
        self.ocr_local_download.clicked.connect(self._download_ocr_runtime)
        local_row.addWidget(self.ocr_local_download)
        layout.addWidget(local_box)

        layout.addWidget(self.ocr_llm_radio)
        llm_box = QWidget()
        llm_row = QHBoxLayout(llm_box)
        llm_row.setContentsMargins(14, 0, 4, 2)
        llm_row.setSpacing(8)
        self.ocr_llm_state = QLabel()
        self.ocr_llm_state.setWordWrap(True)
        self.ocr_llm_state.setStyleSheet("color: #57606A; font-size: 12px;")
        llm_row.addWidget(self.ocr_llm_state, 1)
        self.ocr_llm_configure = QPushButton("去配置")
        self.ocr_llm_configure.setFixedSize(76, 26)
        self.ocr_llm_configure.setCursor(QCursor(Qt.PointingHandCursor))
        self.ocr_llm_configure.setStyleSheet(_secondary_btn())
        self.ocr_llm_configure.clicked.connect(self._goto_llm_page)
        llm_row.addWidget(self.ocr_llm_configure)
        layout.addWidget(llm_box)

        layout.addWidget(self._group_title("识别结果"))
        self.ocr_source_label = QLabel("当前使用：系统 OCR")
        self.ocr_source_label.setWordWrap(True)
        self.ocr_source_label.setContentsMargins(14, 0, 0, 0)
        self.ocr_source_label.setStyleSheet("color: #57606A; font-size: 12px;")
        layout.addWidget(self.ocr_source_label)

        self.ocr_feedback = QLabel()
        self.ocr_feedback.setWordWrap(True)
        self.ocr_feedback.setContentsMargins(14, 0, 0, 0)
        self.ocr_feedback.setStyleSheet("color: #697386; font-size: 12px;")
        layout.addWidget(self.ocr_feedback)

        buttons = QHBoxLayout()
        buttons.setContentsMargins(14, 0, 0, 0)
        buttons.addStretch()
        save = QPushButton("保存识别设置")
        save.setFixedSize(112, 32)
        save.setStyleSheet(_primary_btn())
        save.setCursor(QCursor(Qt.PointingHandCursor))
        save.clicked.connect(self._save_ocr)
        buttons.addWidget(save)
        page_layout.addLayout(buttons)
        layout.addStretch()
        self._load_ocr()

    def _selected_ocr_mode(self):
        if self.ocr_rapidocr_radio.isChecked():
            return "rapidocr"
        if self.ocr_llm_radio.isChecked():
            return "llm"
        return "system"

    def _current_ocr_settings(self):
        settings = {"mode": self._selected_ocr_mode()}
        settings.update({key: value for key, value in llmkit.load_settings().items()
                         if key in ("base_url", "api_key", "model")})
        return settings

    def _load_ocr(self):
        settings = load_ocr_settings()
        radios = {"system": self.ocr_system_radio,
                  "rapidocr": self.ocr_rapidocr_radio,
                  "llm": self.ocr_llm_radio}
        radio = radios.get(settings["mode"], self.ocr_system_radio)
        radio.setChecked(True)
        self._refresh_local_state()
        self._refresh_ocr_source()
        self.ocr_feedback.clear()

    def _refresh_local_state(self):
        if rapidocr_available():
            version = rapidocr_version()
            self.ocr_local_state.setText("已下载：RapidOCR %s，可离线识别" % (("v" + version) if version else ""))
            self.ocr_local_state.setStyleSheet("color: #188038; font-size: 12px;")
            self.ocr_local_download.setVisible(False)
        else:
            issue = ocr_runtime_abi_issue()
            if issue:
                self.ocr_local_state.setText(issue)
            else:
                self.ocr_local_state.setText("未下载：选中本地 RapidOCR 时需先点右侧「下载引擎」（约 100 MB）；"
                                             "截图识别过程中不会自动下载。")
            self.ocr_local_state.setStyleSheet("color: #B26A00; font-size: 12px;")
            self.ocr_local_download.setVisible(True)
        shared = llmkit.load_settings()
        if llmkit.ready(shared):
            self.ocr_llm_state.setText("使用「大模型」页的配置：%s · %s（与翻译共用）"
                                       % (shared.get("model") or "-", shared.get("base_url") or "-"))
            self.ocr_llm_state.setStyleSheet("color: #188038; font-size: 12px;")
        else:
            self.ocr_llm_state.setText("「大模型」页还没配全接口地址 / API Key / 模型，选中它会提示去补。")
            self.ocr_llm_state.setStyleSheet("color: #B26A00; font-size: 12px;")

    def _download_ocr_runtime(self):
        self.ocr_local_download.setEnabled(False)
        try:
            ok = ensure_ocr_runtime(self, force=True)
        finally:
            self.ocr_local_download.setEnabled(True)
        self._refresh_local_state()
        if ok:
            self.ocr_rapidocr_radio.setChecked(True)
            self._refresh_ocr_source()
            self.ocr_feedback.setText("离线识别引擎已就绪，已为你选中「本地 RapidOCR」，点「保存识别设置」生效。")
            self.ocr_feedback.setStyleSheet("color: #188038; font-size: 12px;")
        else:
            self._refresh_ocr_source()

    def _refresh_ocr_source(self, *_):
        self._refresh_local_state()
        settings = self._current_ocr_settings()
        mode = settings["mode"]
        text = "当前选择：" + OCR_ENGINE_LABELS.get(mode, mode)
        if mode == "rapidocr":
            if not rapidocr_available():
                text += " · 运行库未下载，识别时会提示先下载"
        elif mode == "llm":
            shared = llmkit.load_settings()
            if not llmkit.ready(shared):
                text += " · 「大模型」页配置未填全，识别时会提示去补"
            else:
                text += " · 模型 %s（与翻译共用）" % (shared.get("model") or "-")
        else:
            text += " · 免下载、无需配置"
        self.ocr_source_label.setText(text)

    def _save_ocr(self):
        settings = self._current_ocr_settings()
        try:
            save_ocr_settings(settings)
        except OSError as exc:
            self.ocr_feedback.setText("保存失败：%s" % exc)
            self.ocr_feedback.setStyleSheet("color: #C62828; font-size: 12px;")
            return
        self._refresh_ocr_source()
        mode = settings["mode"]
        if mode == "rapidocr" and not rapidocr_available():
            self.ocr_feedback.setText("已保存。本地运行库尚未下载，识别时会提示，可点上方「下载引擎」下载。")
            self.ocr_feedback.setStyleSheet("color: #B26A00; font-size: 12px;")
        elif mode == "llm" and not llmkit.ready():
            self.ocr_feedback.setText("已保存。还需在「大模型」页把接口地址 / API Key / 模型配全，否则识别时会提示。")
            self.ocr_feedback.setStyleSheet("color: #B26A00; font-size: 12px;")
        else:
            self.ocr_feedback.setText("已保存，下次识别生效。")
            self.ocr_feedback.setStyleSheet("color: #188038; font-size: 12px;")

    def _build_shortcuts_page(self):
        page = QWidget()
        page.setStyleSheet("background: #FFFFFF; border-radius: 12px;")
        self.tabs.addTab(page, "快捷键")
        layout = QVBoxLayout(page)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(12)
        heading = self._group_title("全局快捷键")
        layout.addWidget(heading)
        hint = QLabel("工具箱运行时，在其他应用中也可使用。点击输入框，直接按下新的组合键。")
        hint.setWordWrap(True)
        hint.setContentsMargins(14, 0, 0, 0)
        hint.setStyleSheet("color: #697386; font-size: 12px;")
        layout.addWidget(hint)
        self.shortcut_edits = {}
        self.shortcut_states = {}
        body = QWidget()
        body_layout = QVBoxLayout(body)
        body_layout.setContentsMargins(0, 0, 8, 8)
        body_layout.setSpacing(12)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.viewport().setObjectName("shortcutViewport")
        scroll.viewport().setStyleSheet("QWidget#shortcutViewport { background: #FFFFFF; }")
        scroll.setWidget(body)
        body.setAutoFillBackground(False)
        layout.addWidget(scroll, 1)
        descriptions = {"clipboard_menu": "在鼠标位置弹出最近的剪贴板内容，点一条即粘到当前应用",
                        "rain": "开启 / 关闭桌面文字雨，自动联动防黑屏",
                        "lock": "开启 / 关闭模拟锁屏，挡住桌面同时保持系统不休眠",
                        "capture": "像素取色与本地 OCR，框选后调整与标注，直接复制、保存或贴图",
                        "capture_copy": "框选完成后直接复制，不弹出预览",
                        "long_capture": "框选区域后自动滚动，逐帧拼接成一张长图",
                        "paste_image": "把剪贴板中的图片固定到桌面",
                        "toggle_pins": "统一隐藏或显示全部桌面贴图",
                        "translate_clip": "选中了文字就翻译选中的（不复制、抓完立刻还原剪贴板），"
                                          "没选中就翻译剪贴板里的内容"}
        for action, name in SHORTCUT_ACTIONS.items():
            card = QFrame()
            card.setObjectName("shortcutCard")
            card.setStyleSheet("QFrame#shortcutCard { background: #F8FAFC; border: 1px solid #E8EDF3; border-radius: 8px; }")
            row = QHBoxLayout(card)
            row.setContentsMargins(14, 12, 14, 12)
            row.setSpacing(10)
            text = QVBoxLayout()
            text.setSpacing(4)
            text.addWidget(self._group_title(name))
            description = QLabel(descriptions.get(action, name))
            description.setWordWrap(True)
            description.setContentsMargins(14, 0, 0, 0)
            description.setStyleSheet("color: #697386; font-size: 11px;")
            text.addWidget(description)
            state = QLabel()
            state.setWordWrap(True)
            state.setContentsMargins(14, 0, 0, 0)
            text.addWidget(state)
            self.shortcut_states[action] = state
            row.addLayout(text, 1)
            edit = QKeySequenceEdit(QKeySequence(self.main.hotkey.bindings[action]))
            edit.setFixedSize(180, 36)
            edit.setStyleSheet("""
                QLineEdit { background: white; border: 1px solid #D6DEE8; border-radius: 6px;
                    padding: 6px 8px; font-size: 13px; }
                QLineEdit:focus { border: 1px solid #1A73E8; }
            """)
            edit.findChild(QLineEdit).setPlaceholderText("未设置")
            edit.setToolTip("F1～F12 可单独使用；字母、数字等需搭配修饰键")
            edit.keySequenceChanged.connect(lambda seq, a=action: self._shortcut_edited(a, seq))
            self.shortcut_edits[action] = edit
            row.addWidget(edit)
            clear = QPushButton("清除")
            clear.setFixedSize(48, 30)
            clear.setCursor(QCursor(Qt.PointingHandCursor))
            clear.setStyleSheet("QPushButton { color: #697386; background: transparent; border: none; font-size: 12px; } QPushButton:hover { color: #1A73E8; }")
            clear.clicked.connect(edit.clear)
            row.addWidget(clear)
            body_layout.addWidget(card)
        explanation = ("macOS：⌘ Command · ⌃ Control · ⌥ Option · ⇧ Shift。"
                       if platform.system() == "Darwin" else "Windows：Meta 表示 Win 键；可搭配 Ctrl、Alt、Shift。")
        note = QLabel(explanation + "\nF1～F12 可单独设置，其他按键需使用组合键。\n清除并保存可停用；编辑本页时暂停全局快捷键，切换到其他窗口后恢复。")
        note.setWordWrap(True)
        note.setStyleSheet("color: #697386; font-size: 11px; line-height: 1.5;")
        body_layout.addWidget(note)
        # 取色器已从启动器移除，其全屏取色按键提示随之取消；截屏取色见下方提示
        capture_hint = QLabel("截屏取色：像素放大镜 · C 复制颜色并退出 · X 切换 HEX / RGB\n截屏：框选后调整 / 标注 · Enter / Ctrl+C 复制截图 · Ctrl+T 贴图（不改剪贴板）· Esc 退出 · 右键重选\n文字识别：框选后点击识别按钮 / Ctrl+O，识别后在旁窗查看 / 编辑 / 选中复制，不自动复制或退出；无文字或失败可调整选区重试\n贴图：拖动移动 · 滚轮缩放 · Ctrl+滚轮调透明度 · 双击 / Esc 隐藏 · 全局显隐快捷键恢复")
        capture_hint.setWordWrap(True)
        capture_hint.setStyleSheet("color: #697386; font-size: 11px;")
        body_layout.addWidget(capture_hint)
        body_layout.addStretch()
        self.shortcut_feedback = QLabel()
        self.shortcut_feedback.setWordWrap(True)
        self.shortcut_feedback.setStyleSheet("color: #697386; font-size: 12px;")
        layout.addWidget(self.shortcut_feedback)
        buttons = QHBoxLayout()
        reset = QPushButton("恢复默认")
        reset.setFixedSize(94, 32)
        reset.setStyleSheet(_secondary_btn())
        reset.setCursor(QCursor(Qt.PointingHandCursor))
        reset.clicked.connect(self._reset_shortcuts)
        buttons.addWidget(reset)
        buttons.addStretch()
        self.save_shortcuts_btn = QPushButton("保存快捷键")
        self.save_shortcuts_btn.setFixedSize(106, 32)
        self.save_shortcuts_btn.setStyleSheet(_primary_btn())
        self.save_shortcuts_btn.setCursor(QCursor(Qt.PointingHandCursor))
        self.save_shortcuts_btn.clicked.connect(self._save_shortcuts)
        buttons.addWidget(self.save_shortcuts_btn)
        layout.addLayout(buttons)
        self._refresh_shortcut_status()

    def _shortcut_edited(self, action, sequence):
        if sequence.count() > 1:
            self.shortcut_edits[action].setKeySequence(QKeySequence(sequence[0]))
            return
        self.shortcut_feedback.setText("修改尚未保存，点击“保存快捷键”后生效。")
        self.shortcut_feedback.setStyleSheet("color: #697386; font-size: 12px;")
        self._refresh_shortcut_status()

    def _refresh_shortcut_status(self):
        for action, state in self.shortcut_states.items():
            value = self.shortcut_edits[action].keySequence().toString(QKeySequence.PortableText)
            error = self.main.hotkey.errors.get(action)
            if value != self.main.hotkey.bindings[action]:
                text, color = "待保存" if value else "待停用", "#B26A00"
            elif error:
                text, color = error, "#C62828"
            else:
                text, color = ("已设置 · 全局" if value else "未设置 · 已停用"), "#188038" if value else "#697386"
            state.setText(text)
            state.setStyleSheet("color: %s; font-size: 11px;" % color)

    def _reset_shortcuts(self):
        for action, value in default_shortcuts().items():
            self.shortcut_edits[action].setKeySequence(QKeySequence(value))
        self.shortcut_feedback.setText("已填入默认组合，保存后生效。")

    def _save_shortcuts(self):
        bindings = {a: edit.keySequence().toString(QKeySequence.PortableText)
                    for a, edit in self.shortcut_edits.items()}
        try:
            self.main.hotkey.apply(bindings)
        except (OSError, ValueError) as exc:
            self.shortcut_feedback.setText("保存失败：%s。原快捷键保持不变。" % exc)
            self.shortcut_feedback.setStyleSheet("color: #C62828; font-size: 12px;")
            return
        self.shortcut_feedback.setText("已保存；切换到其他窗口即可使用，重启后仍然有效。")
        self.shortcut_feedback.setStyleSheet("color: #188038; font-size: 12px;")
        self._refresh_shortcut_status()

    def _sync_hotkeys(self, *_):
        self.main.hotkey.set_suspended(self.isVisible() and self.isActiveWindow() and self.tabs.currentIndex() == 1)

    def changeEvent(self, event):
        super().changeEvent(event)
        if event.type() == QEvent.ActivationChange and hasattr(self, "tabs"):
            self._sync_hotkeys()

    def hideEvent(self, event):
        self.main.hotkey.set_suspended(False)
        super().hideEvent(event)

    def showEvent(self, event):
        super().showEvent(event)
        for action, value in self.main.hotkey.bindings.items():
            edit = self.shortcut_edits[action]
            edit.blockSignals(True)
            edit.setKeySequence(QKeySequence(value))
            edit.blockSignals(False)
        self.shortcut_feedback.clear()
        self._refresh_shortcut_status()
        self._sync_hotkeys()

    def _group_title(self, text):
        lb = QLabel(text)
        lb.setFont(ui_font(13, 14, bold=True))
        lb.setProperty("settingHeading", True)
        lb.setStyleSheet("QLabel { color: #31435F; background: transparent; border-left: 3px solid #315BE8; padding-left: 8px; }")
        return lb

    def _settings_field(self, label, editor):
        field = QWidget()
        field.setStyleSheet("background: transparent;")
        column = QVBoxLayout(field)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(5)
        caption = QLabel(label)
        caption.setStyleSheet("color: #52627A; font-size: 12px; background: transparent;")
        editor.setMinimumHeight(34)
        editor.setStyleSheet("""
            QLineEdit { background: #F7F9FC; color: #263449; border: 1px solid #C8D4E3;
                border-radius: 8px; padding: 6px 10px; selection-background-color: #315BE8; }
            QLineEdit:focus { background: #FFFFFF; border: 1px solid #315BE8; }
            QLineEdit:disabled { background: #F1F4F8; color: #718096; border: 1px solid #C8D4E3; }
        """)
        column.addWidget(caption)
        column.addWidget(editor)
        return field

    def on_autostart_toggled(self, checked):
        try:
            self.autostart_status.setText(set_autostart(checked))
        except Exception as exc:
            self.autostart_check.blockSignals(True)
            self.autostart_check.setChecked(autostart_status())
            self.autostart_check.blockSignals(False)
            self.autostart_status.setText("设置失败：%s" % exc)

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Escape:
            self.close()
        else:
            super().keyPressEvent(event)


class SystemInfoThread(QThread):
    """在后台采一次系统信息：Windows 那次 CIM 查询要一两秒，别卡住首页。"""
    done = pyqtSignal(object)

    def __init__(self, force, parent=None):
        super().__init__(parent)
        self.force = force

    def run(self):
        try:
            self.done.emit(collect_system_info(self.force))
        except Exception:
            self.done.emit([])


class SystemInfoWindow(QDialog):
    """本机详细信息：电脑名称、处理器、内存、存储、显卡、网络、运行环境。

    只读当前这台电脑（跑在什么机器上就查什么机器），不涉及任何远端主机。
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("系统信息")
        self.setWindowModality(Qt.NonModal)
        self.setGeometry(*tool_win_geometry())
        self.setStyleSheet("QDialog { background: #F6F8FC; }")
        self._thread = None
        self._sections = []

        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 18, 22, 16)
        layout.setSpacing(12)

        header = QHBoxLayout()
        header.setSpacing(10)
        titles = QVBoxLayout()
        titles.setSpacing(2)
        self.name_label = QLabel("--")
        self.name_label.setFont(ui_font(15, 20, True))
        self.name_label.setStyleSheet("color: #1F2D3D;")
        titles.addWidget(self.name_label)
        self.summary_label = QLabel("正在读取本机信息…")
        self.summary_label.setFont(ui_font(9, 12))
        self.summary_label.setStyleSheet("color: #7A8798;")
        titles.addWidget(self.summary_label)
        header.addLayout(titles, 1)
        layout.addLayout(header)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.NoFrame)
        self.scroll.setStyleSheet("QScrollArea { background: transparent; }")
        self.cards_host = QWidget()
        self.cards_host.setStyleSheet("background: transparent;")
        self.cards_layout = QVBoxLayout(self.cards_host)
        self.cards_layout.setContentsMargins(0, 2, 6, 2)
        self.cards_layout.setSpacing(10)
        self.cards_layout.addStretch()
        self.scroll.setWidget(self.cards_host)
        layout.addWidget(self.scroll, 1)

        footer = QHBoxLayout()
        footer.setSpacing(8)
        hint = QLabel("数据来自当前运行的这台电脑，「刷新」会重新采集一次。")
        hint.setFont(ui_font(9, 11))
        hint.setStyleSheet("color: #8A96A8;")
        footer.addWidget(hint, 1)
        self.refresh_btn = QPushButton("刷新")
        self.refresh_btn.setStyleSheet(_secondary_btn())
        self.refresh_btn.clicked.connect(lambda: self.load(force=True))
        footer.addWidget(self.refresh_btn)
        self.copy_btn = QPushButton("复制全部")
        self.copy_btn.setStyleSheet(_secondary_btn())
        self.copy_btn.clicked.connect(self.copy_all)
        footer.addWidget(self.copy_btn)
        self.close_btn = QPushButton("关闭")
        self.close_btn.setStyleSheet(_primary_btn())
        self.close_btn.clicked.connect(self.accept)
        footer.addWidget(self.close_btn)
        layout.addLayout(footer)

        self.load()

    def load(self, force=False):
        if self._thread is not None and self._thread.isRunning():
            return
        self.refresh_btn.setEnabled(False)
        self._thread = SystemInfoThread(force, self)
        self._thread.done.connect(self._show_sections)
        self._thread.finished.connect(lambda: self.refresh_btn.setEnabled(True))
        self._thread.start()

    def _clear_cards(self):
        while self.cards_layout.count() > 1:            # 末尾留那个 stretch
            item = self.cards_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.hide()
                widget.setParent(None)
                widget.deleteLater()

    def _show_sections(self, sections):
        self._sections = list(sections or [])
        self._clear_cards()
        for index, section in enumerate(self._sections):
            self.cards_layout.insertWidget(index, self._make_card(*section))
        device = self._sections[0][1] if self._sections else []
        values = dict(device)
        self.name_label.setText(values.get("电脑名称") or "--")
        summary = " · ".join(part for part in (
            values.get("操作系统") or "", values.get("设备型号") or "",
            self._cpu_name(), self._memory_total()) if part)
        self.summary_label.setText(summary or "未取到系统信息")

    def _cpu_name(self):
        for title, rows in self._sections:
            if title == "处理器":
                return dict(rows).get("处理器") or ""
        return ""

    def _memory_total(self):
        for title, rows in self._sections:
            if title == "内存":
                total = dict(rows).get("总容量")
                return "内存 %s" % total if total and total != "--" else ""
        return ""

    def _make_card(self, title, rows):
        card = QFrame()
        card.setObjectName("sysCard")
        card.setStyleSheet("QFrame#sysCard { background: #FFFFFF; border: 1px solid #E4EAF2;"
                           " border-radius: 10px; }")
        box = QVBoxLayout(card)
        box.setContentsMargins(16, 12, 16, 14)
        box.setSpacing(8)
        head = QLabel(title)
        head.setFont(ui_font(10, 13, True))
        head.setStyleSheet("color: #1F2D3D; border: none; background: transparent;")
        box.addWidget(head)
        grid = QGridLayout()
        grid.setHorizontalSpacing(14)
        grid.setVerticalSpacing(6)
        for row, (key, value) in enumerate(rows):
            name = QLabel(str(key))
            name.setFont(ui_font(9, 12))
            name.setStyleSheet("color: #7A8798; border: none; background: transparent;")
            name.setFixedWidth(96)
            text = QLabel(str(value))
            text.setFont(ui_font(9, 12))
            text.setStyleSheet("color: #2B3A4A; border: none; background: transparent;")
            text.setWordWrap(True)
            text.setTextInteractionFlags(Qt.TextSelectableByMouse)
            grid.addWidget(name, row, 0)
            grid.addWidget(text, row, 1)
        grid.setColumnStretch(1, 1)
        box.addLayout(grid)
        return card

    def copy_all(self):
        if not self._sections:
            return
        lines = ["%s  系统工具箱 v%s" % (self.name_label.text(), APP_VERSION)]
        for title, rows in self._sections:
            lines.append("")
            lines.append("【%s】" % title)
            for key, value in rows:
                lines.append("  %s: %s" % (key, value))
        QApplication.clipboard().setText("\n".join(lines))
        self.copy_btn.setText("已复制")
        QTimer.singleShot(1200, lambda: self.copy_btn.setText("复制全部"))

    def closeEvent(self, event):
        if self._thread is not None and self._thread.isRunning():
            self._thread.wait(5000)
        super().closeEvent(event)


# ===== 对象存储（MinIO）浏览器 =====

_S3_LINK_STYLE = """
QPushButton { border: none; background: transparent; color: #1A73E8;
    font-size: 12px; padding: 2px 4px; }
QPushButton:hover { text-decoration: underline; }
"""


def _human_size(value):
    """字节数转人看的大小；对象是 0 字节时也显示 0 B 而不是 --。"""
    try:
        size = float(value)
    except (TypeError, ValueError):
        return "--"
    if size < 1024:
        return "%d B" % int(size)
    for unit in ("KB", "MB", "GB", "TB"):
        size /= 1024.0
        if size < 1024 or unit == "TB":
            return "%.1f %s" % (size, unit)
    return "--"


def _s3_time_text(raw):
    """S3 的时间是 UTC（2026-11-23T10:12:31.000Z），转成本地时区再显示。"""
    text = (raw or "").strip()
    if not text:
        return "--"
    try:
        moment = datetime.datetime.fromisoformat(text.replace("Z", "+00:00"))
        if moment.tzinfo is None:
            moment = moment.replace(tzinfo=datetime.timezone.utc)
        return moment.astimezone().strftime("%Y-%m-%d %H:%M:%S")
    except Exception:
        return text.replace("T", " ").replace("Z", "")[:19]


class _S3Task(QThread):
    """S3 请求放后台跑；一次只允许一个任务，避免同一窗口里抢状态。"""

    done = pyqtSignal(object)
    failed = pyqtSignal(str)
    step = pyqtSignal(object)

    def __init__(self, func, parent=None):
        super().__init__(parent)
        self._func = func

    def run(self):
        try:
            self.done.emit(self._func(self.step.emit))
        except Exception as exc:      # 网络、鉴权、解析都统一回给界面提示
            self.failed.emit(str(exc) or exc.__class__.__name__)


class S3PreviewDialog(QDialog):
    """图片和文本预览；图片按窗口大小等比缩放，文本只读。"""

    def __init__(self, key, image=None, text=None, parent=None):
        super().__init__(parent)
        self.setWindowTitle("预览 · %s" % key.rsplit("/", 1)[-1])
        self.setWindowModality(Qt.NonModal)
        self.resize(880, 640)
        self.setStyleSheet("QDialog { background: #FFFFFF; }")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 12, 14, 12)
        layout.setSpacing(8)

        head = QLabel(key)
        head.setFont(ui_font(9, 12))
        head.setStyleSheet("color: #7A8798;")
        head.setWordWrap(True)
        layout.addWidget(head)

        if image is not None:
            scroll = QScrollArea()
            scroll.setWidgetResizable(True)
            scroll.setFrameShape(QFrame.NoFrame)
            self.pic = QLabel()
            self.pic.setAlignment(Qt.AlignCenter)
            shown = image if image.width() <= 860 else image.scaled(
                860, 620, Qt.KeepAspectRatio, Qt.SmoothTransformation)
            self.pic.setPixmap(shown)
            scroll.setWidget(self.pic)
            layout.addWidget(scroll, 1)
        else:
            self.text_view = QPlainTextEdit()
            self.text_view.setReadOnly(True)
            self.text_view.setPlainText(text or "")
            self.text_view.setStyleSheet(
                "QPlainTextEdit { background: #FAFBFC; border: 1px solid #E4EAF2;"
                " border-radius: 6px; font-family: Menlo, Consolas, monospace; font-size: 12px; }")
            layout.addWidget(self.text_view, 1)

        footer = QHBoxLayout()
        footer.addStretch()
        if text is not None:
            copy_btn = QPushButton("复制内容")
            copy_btn.setFixedHeight(28)
            copy_btn.setStyleSheet(_secondary_btn())
            copy_btn.setCursor(QCursor(Qt.PointingHandCursor))
            copy_btn.clicked.connect(lambda: QApplication.clipboard().setText(text))
            footer.addWidget(copy_btn)
        close_btn = QPushButton("关闭")
        close_btn.setFixedHeight(28)
        close_btn.setStyleSheet(_primary_btn())
        close_btn.setCursor(QCursor(Qt.PointingHandCursor))
        close_btn.clicked.connect(self.accept)
        footer.addWidget(close_btn)
        layout.addLayout(footer)


class S3BrowserWindow(QDialog):
    """MinIO 对象浏览：列桶、进目录、上传、下载、预览、删除、复制直链。

    密钥只从本机 ~/.personal_toolbox/s3_settings.json 读，界面不显示、不写日志、不进仓库。
    """

    settings_requested = pyqtSignal()

    IMAGE_EXT = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp", ".ico", ".tif", ".tiff"}
    TEXT_EXT = {".txt", ".md", ".markdown", ".json", ".xml", ".yaml", ".yml", ".ini",
                ".conf", ".toml", ".log", ".csv", ".py", ".js", ".ts", ".html", ".css",
                ".java", ".go", ".rs", ".sh", ".sql", ".c", ".h", ".cpp", ".gradle"}

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("对象存储（MinIO）")
        self.setWindowModality(Qt.NonModal)
        # 和其他工具窗口同一套尺寸与居中规则，打开时不会突然比别的大一圈
        self.setGeometry(*tool_win_geometry())
        self.setStyleSheet("QDialog { background: #FFFFFF; }")
        self._settings = load_s3_settings()
        self._bucket = self._settings.get("bucket") or ""
        self._prefix = ""
        self._page = None
        self._task = None
        self._preview = None
        self._build_ui()
        QTimer.singleShot(0, self.load_buckets)

    # ---- 界面 -----------------------------------------------------------

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 14, 18, 14)
        layout.setSpacing(10)

        header = QHBoxLayout()
        header.setSpacing(10)
        title = QLabel("对象存储")
        title.setFont(ui_font(14, 18, True))
        title.setStyleSheet("color: #1F2D3D;")
        header.addWidget(title)
        self.endpoint_label = QLabel(self._endpoint_text())
        self.endpoint_label.setFont(ui_font(9, 11))
        self.endpoint_label.setStyleSheet("color: #8A96A8;")
        header.addWidget(self.endpoint_label)
        header.addStretch()
        self.config_btn = QPushButton("存储配置")
        self.config_btn.setFixedHeight(28)
        self.config_btn.setCursor(QCursor(Qt.PointingHandCursor))
        self.config_btn.setStyleSheet(_secondary_btn())
        self.config_btn.clicked.connect(self.settings_requested.emit)
        header.addWidget(self.config_btn)
        self.refresh_btn = QPushButton("刷新")
        self.refresh_btn.setFixedHeight(28)
        self.refresh_btn.setCursor(QCursor(Qt.PointingHandCursor))
        self.refresh_btn.setStyleSheet(_secondary_btn())
        self.refresh_btn.clicked.connect(lambda: self.load_buckets(select=self._bucket))
        header.addWidget(self.refresh_btn)
        layout.addLayout(header)

        bucket_row = QHBoxLayout()
        bucket_row.setSpacing(8)
        bucket_label = QLabel("Bucket")
        bucket_label.setFont(ui_font(9, 12))
        bucket_label.setStyleSheet("color: #53657E;")
        bucket_row.addWidget(bucket_label)
        self.bucket_combo = QComboBox()
        self.bucket_combo.setFixedWidth(220)
        self.bucket_combo.setStyleSheet(_combo_style())
        self.bucket_combo.currentTextChanged.connect(self._on_bucket_changed)
        bucket_row.addWidget(self.bucket_combo)
        self.new_bucket_btn = QPushButton("新建桶")
        self.new_bucket_btn.setFixedSize(76, 26)
        self.new_bucket_btn.setCursor(QCursor(Qt.PointingHandCursor))
        self.new_bucket_btn.setStyleSheet(_secondary_btn())
        self.new_bucket_btn.setToolTip("在当前 MinIO 上新建一个桶")
        self.new_bucket_btn.clicked.connect(self.new_bucket)
        bucket_row.addWidget(self.new_bucket_btn)
        self.path_host = QWidget()
        self.path_layout = QHBoxLayout(self.path_host)
        self.path_layout.setContentsMargins(6, 0, 0, 0)
        self.path_layout.setSpacing(2)
        bucket_row.addWidget(self.path_host, 1)
        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText("在当前目录搜索")
        self.search_edit.setFixedWidth(200)
        self.search_edit.setStyleSheet(_lineedit_style())
        self.search_edit.textChanged.connect(self._apply_filter)
        bucket_row.addWidget(self.search_edit)
        layout.addLayout(bucket_row)

        actions = QHBoxLayout()
        actions.setSpacing(8)
        self.upload_btn = QPushButton("上传文件")
        self.upload_btn.setFixedHeight(30)
        self.upload_btn.setCursor(QCursor(Qt.PointingHandCursor))
        self.upload_btn.setStyleSheet(_primary_btn())
        self.upload_btn.clicked.connect(self.upload_files)
        actions.addWidget(self.upload_btn)
        for text, handler, width in (
                ("新建文件夹", self.new_folder, 96),
                ("下载", self.download_selected, 64),
                ("预览", self.preview_selected, 64),
                ("复制链接", self.copy_link, 88),
                ("删除", self.delete_selected, 64)):
            btn = QPushButton(text)
            btn.setFixedSize(width, 30)
            btn.setCursor(QCursor(Qt.PointingHandCursor))
            btn.setStyleSheet(_secondary_btn())
            btn.clicked.connect(handler)
            actions.addWidget(btn)
        actions.addStretch()
        self.more_btn = QPushButton("加载更多")
        self.more_btn.setFixedHeight(26)
        self.more_btn.setCursor(QCursor(Qt.PointingHandCursor))
        self.more_btn.setStyleSheet(_secondary_btn())
        self.more_btn.setVisible(False)
        self.more_btn.clicked.connect(self._load_more)
        actions.addWidget(self.more_btn)
        layout.addLayout(actions)

        self.table = QTableWidget(0, 3)
        self.table.setHorizontalHeaderLabels(["名称", "大小", "修改时间"])
        self.table.verticalHeader().setVisible(False)
        self.table.setShowGrid(False)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        self.table.setStyleSheet(
            "QTableWidget { background: #FFFFFF; border: 1px solid #E4EAF2; border-radius: 8px;"
            " alternate-background-color: #FAFBFD; gridline-color: #EEF2F7; }"
            "QTableWidget::item { padding: 4px 6px; }"
            "QTableWidget::item:selected { background: #E8F1FE; color: #1A73E8; }"
            "QHeaderView::section { background: #F4F7FB; color: #53657E; border: none;"
            " padding: 6px; font-size: 12px; }")
        header_view = self.table.horizontalHeader()
        header_view.setSectionResizeMode(0, QHeaderView.Stretch)
        header_view.setSectionResizeMode(1, QHeaderView.ResizeToContents)
        header_view.setSectionResizeMode(2, QHeaderView.ResizeToContents)
        self.table.itemDoubleClicked.connect(self._on_double_click)
        layout.addWidget(self.table, 1)

        footer = QHBoxLayout()
        footer.setSpacing(10)
        self.status_label = QLabel("正在读取…")
        self.status_label.setFont(ui_font(9, 11))
        self.status_label.setStyleSheet("color: #8A96A8;")
        footer.addWidget(self.status_label, 1)
        self.progress = QProgressBar()
        self.progress.setFixedWidth(200)
        self.progress.setFixedHeight(8)
        self.progress.setTextVisible(False)
        self.progress.setVisible(False)
        self.progress.setStyleSheet(
            "QProgressBar { background: #EEF2F7; border: none; border-radius: 4px; }"
            "QProgressBar::chunk { background: #1A73E8; border-radius: 4px; }")
        footer.addWidget(self.progress)
        layout.addLayout(footer)

        self._update_path()

    def _endpoint_text(self):
        endpoint = (self._settings.get("endpoint") or "").strip()
        return endpoint or "未配置 MinIO 地址"

    # ---- 线程与状态 ------------------------------------------------------

    def _run(self, func, on_done, busy="正在处理…"):
        if self._task is not None and self._task.isRunning():
            self._set_status("上一个操作还没结束，稍等一下")
            return
        self._set_busy(True, busy)
        task = _S3Task(func, self)
        self._task = task
        task.done.connect(lambda result, cb=on_done: self._finish(cb, result))
        task.failed.connect(self._failed)
        task.step.connect(self._on_step)
        task.finished.connect(lambda: self._set_busy(False))
        task.start()

    def _finish(self, callback, result):
        self.progress.setVisible(False)
        if callback:
            callback(result)

    def _failed(self, message):
        self.progress.setVisible(False)
        self._set_status(message, warn=True)
        QMessageBox.warning(self, "对象存储", message)

    def _on_step(self, payload):
        if not isinstance(payload, dict):
            return
        text = payload.get("text")
        total = payload.get("total") or 0
        done = payload.get("done") or 0
        if text:
            self._set_status(text)
        if total:
            self.progress.setVisible(True)
            self.progress.setRange(0, 1000)
            percent = max(0.0, min(1.0, float(done) / float(total)))
            self.progress.setValue(int(percent * 1000))

    def _set_busy(self, busy, hint=None):
        for widget in (self.upload_btn, self.refresh_btn, self.config_btn, self.new_bucket_btn,
                       self.bucket_combo, self.search_edit, self.more_btn):
            widget.setEnabled(not busy)
        if busy:
            self.progress.setVisible(True)
            self.progress.setRange(0, 0)
            if hint:
                self._set_status(hint)
        else:
            self.progress.setVisible(False)
            self.progress.setRange(0, 100)

    def _set_status(self, text, warn=False):
        self.status_label.setText(text)
        self.status_label.setStyleSheet("color: #D9534F;" if warn else "color: #8A96A8;")

    # ---- 列表 -----------------------------------------------------------

    def load_buckets(self, select=None):
        self._settings = load_s3_settings()
        self.endpoint_label.setText(self._endpoint_text())
        if not self._s3_ready():
            self.bucket_combo.clear()
            self._page = None
            self.table.setRowCount(0)
            self._set_status("还没有配置 MinIO：点右上角「存储配置」填地址和密钥（只存本机）", warn=True)
            return
        settings = dict(self._settings)

        def work(report):
            return s3_list_buckets(settings)

        def done(buckets):
            self.bucket_combo.blockSignals(True)
            self.bucket_combo.clear()
            self.bucket_combo.addItems(buckets)
            target = select or self._settings.get("bucket") or (buckets[0] if buckets else "")
            if target and target in buckets:
                self.bucket_combo.setCurrentText(target)
            self.bucket_combo.blockSignals(False)
            self._bucket = self.bucket_combo.currentText()
            self._prefix = ""
            self._update_path()
            if self._bucket:
                self.reload()
            else:
                self._page = None
                self.table.setRowCount(0)
                self._set_status("这个存储里还没有桶", warn=True)

        self._run(work, done, "正在读取桶列表…")

    def _s3_ready(self):
        settings = self._settings
        return all((settings.get(key) or "").strip()
                   for key in ("endpoint", "access_key", "secret_key"))

    def _on_bucket_changed(self, bucket):
        if self._task is not None and self._task.isRunning():
            return
        self._bucket = bucket
        self._prefix = ""
        self._update_path()
        self.reload()

    def reload(self, token=None, append=False):
        if not self._bucket or not self._s3_ready():
            return
        settings = dict(self._settings)
        settings["bucket"] = self._bucket
        prefix = self._prefix

        def work(report):
            return s3_list_objects(settings, prefix=prefix, delimiter="/", max_keys=500, token=token)

        def done(page):
            if append and self._page:
                folders = list(dict.fromkeys(self._page.get("folders", []) + page["folders"]))
                files = self._page.get("files", []) + page["files"]
                page = dict(page, folders=folders, files=files)
            self._page = page
            self._render(page)

        self._run(work, done, "正在读取 %s…" % ("/" + prefix if prefix else "/"))

    def _load_more(self):
        if not self._page or not self._page.get("token"):
            return
        self.reload(token=self._page["token"], append=True)

    def _render(self, page):
        self.table.setRowCount(0)
        folders = sorted(page.get("folders", []))
        files = sorted(page.get("files", []), key=lambda item: item.get("key", ""))
        for prefix in folders:
            name = prefix[len(self._prefix):].strip("/")
            self._add_row("folder", prefix, name + "/", "", "")
        for item in files:
            key = item.get("key", "")
            if self._prefix and key.rstrip("/") == self._prefix.rstrip("/"):
                continue                      # 文件夹占位对象（0 字节），不当文件显示
            name = key[len(self._prefix):] if self._prefix and key.startswith(self._prefix) else \
                key.rsplit("/", 1)[-1]
            self._add_row("file", key, name, _human_size(item.get("size")),
                          _s3_time_text(item.get("last_modified")))
        self.more_btn.setVisible(bool(page.get("truncated") and page.get("token")))
        count = self.table.rowCount()
        self._set_status("共 %d 项 · %s" % (count, self._location()))
        self._apply_filter(self.search_edit.text())

    def _add_row(self, kind, key, name, size_text, time_text):
        row = self.table.rowCount()
        self.table.insertRow(row)
        name_item = QTableWidgetItem(name)
        name_item.setData(Qt.UserRole, {"kind": kind, "key": key, "name": name})
        if kind == "folder":
            font = name_item.font()
            font.setBold(True)
            name_item.setFont(font)
            name_item.setForeground(QColor("#1A73E8"))
        self.table.setItem(row, 0, name_item)
        self.table.setItem(row, 1, QTableWidgetItem(size_text))
        self.table.setItem(row, 2, QTableWidgetItem(time_text))
        self.table.setRowHeight(row, 28)

    def _location(self):
        return "minio://%s/%s" % (self._bucket or "-", self._prefix or "")

    def _apply_filter(self, text):
        needle = (text or "").strip().lower()
        for row in range(self.table.rowCount()):
            item = self.table.item(row, 0)
            visible = True if not needle else needle in (item.text() or "").lower()
            self.table.setRowHidden(row, not visible)

    def _update_path(self):
        while self.path_layout.count():
            item = self.path_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()
        if not self._bucket:
            return
        root = QPushButton(self._bucket)
        root.setStyleSheet(_S3_LINK_STYLE)
        root.setCursor(QCursor(Qt.PointingHandCursor))
        root.clicked.connect(lambda: self._enter_prefix(""))
        self.path_layout.addWidget(root)
        parts = [part for part in self._prefix.split("/") if part]
        accumulated = ""
        for part in parts:
            accumulated += part + "/"
            separator = QLabel("/")
            separator.setStyleSheet("color: #B7C2D0;")
            self.path_layout.addWidget(separator)
            crumb = QPushButton(part)
            crumb.setStyleSheet(_S3_LINK_STYLE)
            crumb.setCursor(QCursor(Qt.PointingHandCursor))
            crumb.clicked.connect(lambda _checked=False, prefix=accumulated: self._enter_prefix(prefix))
            self.path_layout.addWidget(crumb)
        self.path_layout.addStretch(1)

    def _enter_prefix(self, prefix):
        self._prefix = prefix or ""
        self.search_edit.clear()
        self._update_path()
        self.reload()

    def _on_double_click(self, item):
        row = item.row()
        payload = self.table.item(row, 0).data(Qt.UserRole) or {}
        if payload.get("kind") == "folder":
            self._enter_prefix(payload.get("key") or "")
        else:
            self._preview_key(payload.get("key") or "")

    def _selected(self):
        rows = sorted({index.row() for index in self.table.selectedIndexes()})
        result = []
        for row in rows:
            payload = self.table.item(row, 0) and self.table.item(row, 0).data(Qt.UserRole)
            if payload:
                result.append((payload["kind"], payload["key"], payload["name"]))
        return result

    # ---- 动作 -----------------------------------------------------------

    def upload_files(self):
        if not self._bucket:
            self._set_status("先选一个桶", warn=True)
            return
        paths, _ = QFileDialog.getOpenFileNames(self, "选择要上传的文件")
        if not paths:
            return
        settings = dict(self._settings)
        settings["bucket"] = self._bucket
        prefix = self._prefix
        count = len(paths)

        def work(report):
            uploaded = []
            for index, path in enumerate(paths, 1):
                name = os.path.basename(path)
                key = prefix + name
                report({"text": "上传 %d/%d %s" % (index, count, name),
                        "total": count, "done": index - 1})

                def on_bytes(sent, total, idx=index, label=name):
                    report({"text": "上传 %d/%d %s（%s / %s）" % (
                        idx, count, label, _human_size(sent), _human_size(total)),
                        "total": count,
                        "done": idx - 1 + (sent / total if total else 1)})

                s3_upload_path(settings, path, key=key, report=on_bytes)
                uploaded.append(key)
            return uploaded

        def done(uploaded):
            self._set_status("已上传 %d 个文件" % len(uploaded))
            self.reload()

        self._run(work, done, "准备上传…")

    def download_selected(self):
        rows = self._selected()
        if not rows:
            self._set_status("先选一个文件", warn=True)
            return
        if len(rows) > 1 or rows[0][0] != "file":
            self._set_status("下载只支持单个文件（目录请先进入再选文件）", warn=True)
            return
        key = rows[0][1]
        default_name = os.path.join(os.path.expanduser("~/Downloads"), rows[0][2].rstrip("/"))
        target, _ = QFileDialog.getSaveFileName(self, "保存到", default_name)
        if not target:
            return
        settings = dict(self._settings)
        settings["bucket"] = self._bucket
        name = rows[0][2]

        def work(report):
            return s3_download_file(settings, key, target, report=lambda sent, total: report({
                "text": "下载 %s（%s / %s）" % (name, _human_size(sent), _human_size(total)),
                "total": total, "done": sent}))

        def done(size):
            self._set_status("已保存到 %s（%s）" % (target, _human_size(size)))

        self._run(work, done, "开始下载…")

    def delete_selected(self):
        rows = self._selected()
        if not rows:
            self._set_status("先选中要删除的项", warn=True)
            return
        has_folder = any(kind == "folder" for kind, _key, _name in rows)
        message = "确定删除选中的 %d 项？" % len(rows)
        if has_folder:
            message += "\n目录里的所有对象都会被删除，S3 没有回收站，删了不可恢复。"
        if QMessageBox.question(self, "删除确认", message,
                                QMessageBox.Yes | QMessageBox.No) != QMessageBox.Yes:
            return
        settings = dict(self._settings)
        settings["bucket"] = self._bucket

        def work(report):
            removed = 0
            for kind, key, name in rows:
                if kind == "folder":
                    removed += s3_delete_prefix(settings, key, report=lambda amount, _k: report({
                        "text": "正在删除 %s（已删 %d 个对象）" % (name, amount)}))
                else:
                    s3_delete_object(settings, key)
                    removed += 1
            return removed

        def done(removed):
            self._set_status("已删除 %d 个对象" % removed)
            self.reload()

        self._run(work, done, "正在删除…")

    def copy_link(self):
        rows = self._selected()
        if len(rows) != 1 or rows[0][0] != "file":
            self._set_status("复制链接需要选中单个文件", warn=True)
            return
        settings = dict(self._settings)
        settings["bucket"] = self._bucket
        try:
            url = s3_presigned_url(settings, rows[0][1], expires=3600)
        except Exception as exc:
            self._set_status(str(exc), warn=True)
            return
        QApplication.clipboard().setText(url)
        self._set_status("已复制直链（1 小时内有效），可以在浏览器里直接打开")

    def new_bucket(self):
        if not (self._settings.get("endpoint") or "").strip():
            self._set_status("先点右上角「存储配置」填好地址和密钥", warn=True)
            return
        name, ok = QInputDialog.getText(
            self, "新建桶", "桶名称（小写字母开头，可用字母、数字、- 和 .，3–63 位）：")
        if not ok:
            return
        name = (name or "").strip()
        if not name:
            return
        if not (3 <= len(name) <= 63 and name[0].islower() and name[-1].isalnum()
                and all(ch.islower() or ch.isdigit() or ch in "-." for ch in name)):
            self._set_status("桶名只能用 3–63 位小写字母、数字、- 和 .，且不能以 - 或 . 开头结尾", warn=True)
            return
        settings = dict(self._settings)
        settings["bucket"] = name

        def work(report):
            return s3_make_bucket(settings, name)

        def done(bucket):
            self._set_status("已创建桶 %s" % bucket)
            self.load_buckets(select=bucket)

        self._run(work, done, "正在创建桶 %s…" % name)

    def new_folder(self):
        if not self._bucket:
            self._set_status("先选一个桶", warn=True)
            return
        name, ok = QInputDialog.getText(self, "新建文件夹", "文件夹名称：")
        if not ok:
            return
        name = (name or "").strip().strip("/")
        if not name:
            return
        if "/" in name:
            self._set_status("名称里不要带 /，需要层级就建完再进去建", warn=True)
            return
        settings = dict(self._settings)
        settings["bucket"] = self._bucket
        key = self._prefix + name + "/"

        def work(report):
            s3_put_object(settings, b"", key, content_type="application/x-directory")
            return key

        def done(_key):
            self._set_status("已创建 %s" % name)
            self.reload()

        self._run(work, done, "正在创建文件夹…")

    def preview_selected(self):
        rows = self._selected()
        if len(rows) != 1 or rows[0][0] != "file":
            self._set_status("预览需要选中单个文件", warn=True)
            return
        self._preview_key(rows[0][1])

    def _preview_key(self, key):
        settings = dict(self._settings)
        settings["bucket"] = self._bucket
        ext = os.path.splitext(key)[1].lower()
        if ext in self.IMAGE_EXT:

            def work(report):
                data = s3_get_object_bytes(settings, key, limit=24 * 1024 * 1024, timeout=60)
                pixmap = QPixmap()
                if not pixmap.loadFromData(data):
                    raise RuntimeError("这个文件不是能直接显示的图片")
                return pixmap

            def done(pixmap):
                self._show_preview(S3PreviewDialog(key, image=pixmap, parent=self))

            self._run(work, done, "正在读取图片…")
        elif ext in self.TEXT_EXT:

            def work(report):
                data = s3_get_object_bytes(settings, key, limit=262144, timeout=30)
                return data.decode("utf-8", "replace")

            def done(text):
                self._show_preview(S3PreviewDialog(key, text=text, parent=self))

            self._run(work, done, "正在读取文本…")
        else:
            try:
                url = s3_presigned_url(settings, key, expires=3600)
            except Exception as exc:
                self._set_status(str(exc), warn=True)
                return
            QDesktopServices.openUrl(QUrl(url))
            self._set_status("这个类型没有内嵌预览，已用系统默认程序/浏览器打开")

    def _show_preview(self, dialog):
        self._preview = dialog
        dialog.show()
        dialog.raise_()
        dialog.activateWindow()


def _mac_hold_back(window, prev_pid, delays=(0, 90, 260, 600)):
    """macOS 收尾时把前台交还给上一个应用，并让本应用窗口留在后面。

    window.show() 在 macOS 上会激活本应用，而 Cocoa 的窗口排序要到事件循环下一轮
    才真正生效，所以「先 show 再把上一个应用激活回来」经常被打回来，主窗口还是被顶到
    最前面。这里在几百毫秒内多校正几次：只要前台变回自己，就把上一个应用再激活一次，
    并把自己的窗口重新 orderBack。
    """
    if platform.system() != "Darwin" or not prev_pid:
        return

    def step():
        try:
            if not window.isVisible():
                return
        except RuntimeError:
            return
        if _mac_frontmost_pid() is None:
            # 前台是自己（或探测不到）：把上一个应用请回前台
            _mac_reactivate(prev_pid)
        window_show_without_activating(window, keep_back=True)

    for delay in delays:
        QTimer.singleShot(delay, step)


class _BottomFade(QWidget):
    """内容区底部渐隐：卡片在底栏灰线上方柔和收边，不留一条硬切的白带。"""

    def __init__(self, parent=None, color="#F6F8FC"):
        super().__init__(parent)
        self._color = QColor(color)
        self.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self.setAttribute(Qt.WA_NoSystemBackground, True)
        self.setAttribute(Qt.WA_TranslucentBackground, True)

    def paintEvent(self, event):
        painter = QPainter(self)
        h = max(1, self.height())
        grad = QLinearGradient(0, 0, 0, h)
        c = self._color
        grad.setColorAt(0.0, QColor(c.red(), c.green(), c.blue(), 0))
        grad.setColorAt(0.55, QColor(c.red(), c.green(), c.blue(), 170))
        grad.setColorAt(1.0, QColor(c.red(), c.green(), c.blue(), 255))
        painter.fillRect(self.rect(), QBrush(grad))


class ToolboxWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(f"系统工具箱 v{APP_VERSION}")
        screen = QApplication.primaryScreen().availableGeometry()
        # 默认宽度按「三个按钮刚好一行」算：3 列按钮 + 2 个间距 + 卡片内边距 14*2
        # + 卡片边框 2 + 窗口左右边距 18*2 + 竖向滚动条 8
        w = (3 * LAUNCHER_BTN_W + 2 * LAUNCHER_GRID_SPACING
             + 14 * 2 + 2 + 18 * 2 + 8)
        h = int(screen.height() * 0.68)
        self._default_w, self._default_h = w, h
        self._default_size_applied = False
        # 贴屏幕右侧打开，垂直居中
        self.setGeometry(screen.x() + screen.width() - w,
                         screen.y() + (screen.height() - h) // 2, w, h)
        # 允许缩到很窄（侧边贴着用）；内容按宽度自适应，见 _adapt_narrow_layout
        self.setMinimumSize(100, 180)
        self._launcher_btn_w = LAUNCHER_BTN_W
        self._cpu_text = None
        self._mem_text_full = None
        self._mem_text_short = None
        self._narrow_adapting = False
        self.setStyleSheet("QMainWindow { background: #F5F7FB; }")
        self.ip, self.mac, self.adapter = get_effective_ip()
        self.popup = None
        self.data_format_window = None
        self.json_format_window = None
        self.s3_window = None
        self.codec_window = None
        self.hash_window = None
        self.crypto_window = None
        self.regex_window = None
        self.text_tool_window = None
        self.generator_window = None
        self.number_convert_window = None
        self.divmod_window = None
        self.color_window = None
        self.screenshot_tool = None
        self._long_overlay = None
        self._long_session = None
        self._long_status = None
        self._long_preview = None
        self._long_restore = False
        self._screen_pick_overlay = None
        self._screen_pick_prev_pid = None
        self._screen_pick_silent_exit = False
        self.config_window = None
        self.unit_window = None
        self.cron_window = None
        self.image_window = None
        self.network_window = None
        self.dev_reference_window = None
        self.adb_window = None
        self.mortgage_window = None
        self.chmod_window = None
        self.clip_window = None
        self.datetime_window = None
        self.reminder_window = None
        self.section_order_window = None
        self.settings_window = None
        self.tray_icon = None
        self.init_ui()
        self.init_tray()
        # 剪贴板历史常驻后台记录：窗口不显示也在收，打开工具时直接看
        self.clip_window = ClipboardHistoryWindow()
        # 剪贴板快选面板：全局快捷键在鼠标位置弹出，复用同一个窗口的采集与复制逻辑
        self._palette = None
        self._palette_prev = None
        # 引擎挂在主窗口上：窗口关掉、最小化到托盘后照样按点弹框
        self.reminder_engine = ReminderEngine(load_reminders(), self)
        # 提醒卡片要知道屏幕上有没有锁屏 / 文字雨这类全屏层，别糊在它们上面
        set_fullscreen_overlay_provider(self._overlays_covering_screen)

    def init_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        main_layout = QVBoxLayout(central)
        main_layout.setContentsMargins(18, 14, 18, 10)
        main_layout.setSpacing(10)
        self._main_layout = main_layout

        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("搜索工具、功能或拼音")
        self.search_input.setClearButtonEnabled(True)
        self.search_input.setFixedHeight(42)
        # 允许压到很窄：窄窗时搜索框跟着缩短，文字被裁掉也不顶住窗口
        self.search_input.setMinimumWidth(0)
        self.search_input.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        self.search_input.setStyleSheet("""
            QLineEdit { background: #FFFFFF; color: #263449; font-size: 13px;
                border: 1px solid #DFE6F0; border-radius: 11px; padding: 0 13px; }
            QLineEdit:hover { border-color: #C6D3E5; }
            QLineEdit:focus { border-color: #315BE8; }
        """)
        self.search_input.textChanged.connect(self.filter_tools)
        self.search_input.returnPressed.connect(self.open_single_match)
        self.search_input.setFocusPolicy(Qt.ClickFocus)
        main_layout.addWidget(self.search_input)

        self.history_mode = "recent"
        self.usage_history = []
        self.search_history = []
        # 历史记录不再按条数截断，展示时也不按宽度丢弃：胶囊照文字铺开，放不下换行
        self._history_height = 76
        self._history_refreshing = False
        self.history_widget = QWidget()
        self.history_widget.setObjectName("historyPanel")
        self.history_widget.setAttribute(Qt.WA_StyledBackground, True)
        self.history_widget.setFixedHeight(76)
        self.history_widget.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        self.history_widget.setStyleSheet(
            "QWidget#historyPanel { background: #FFFFFF; border: 1px solid #DFE6F0; border-radius: 12px; }")
        history_layout = QVBoxLayout(self.history_widget)
        # 内边距与工具卡片一致，tab 和胶囊对齐卡片内标题的缩进
        history_layout.setContentsMargins(14, 8, 14, 8)
        history_layout.setSpacing(6)

        history_header = QHBoxLayout()
        history_header.setSpacing(14)
        self.history_tabs = {}
        for mode, label in (("recent", "最近使用"), ("search", "搜索记录")):
            btn = QPushButton(label)
            btn.setFixedHeight(22)
            btn.setCheckable(True)
            btn.setChecked(mode == self.history_mode)
            btn.setCursor(Qt.PointingHandCursor)
            btn.setStyleSheet("""
                QPushButton { color: #8290A5; background: transparent; border: none;
                    border-bottom: 2px solid transparent; padding: 0 0 3px; font-size: 12px; }
                QPushButton:hover { color: #1A73E8; }
                QPushButton:checked { color: #1A73E8; border-bottom-color: #1A73E8; }
            """)
            btn.clicked.connect(lambda _checked, m=mode: self._set_history_mode(m))
            btn.installEventFilter(self)  # Tab / 方向键在两个 tab 间切换
            history_header.addWidget(btn)
            self.history_tabs[mode] = btn
        history_header.addStretch()
        history_layout.addLayout(history_header)

        # 胶囊手动排布：按文字宽度从左往右铺，超出就换行，面板高度跟着行数走
        self.history_flow = QWidget()
        self.history_flow.setFixedHeight(28)
        history_layout.addWidget(self.history_flow)
        self.history_widget.installEventFilter(self)
        self._history_layout_timer = QTimer(self)
        self._history_layout_timer.setSingleShot(True)
        self._history_layout_timer.setInterval(80)
        self._history_layout_timer.timeout.connect(self._refresh_history_display)
        main_layout.addWidget(self.history_widget)

        content_area = QWidget()
        content_layout = QVBoxLayout(content_area)
        content_layout.setContentsMargins(0, 0, 0, 0)
        content_layout.setSpacing(12)

        self.toggle_buttons = {}
        self._caffeinate = None
        self._rain_overlay = None
        self._locker = None
        self._rain_saved_awake = None
        self._awake_on = False  # 防黑屏状态（入口已移到「设置 → 防黑屏」）
        self.all_buttons = {}  # 存储按钮引用用于搜索过滤
        self.sections = []  # 存储 (section_widget, [button_texts]) 用于搜索时隐藏空分类
        self._section_counts = {}
        self._tool_callbacks = {}

        self.create_section("系统与桌面", [
            "网络诊断", "进程管理", "配置", "截图", "长截图", "图片处理",
            "剪贴板", "模拟锁屏", "文字雨", "对象存储"
        ], {
            "网络诊断": self.show_network,
            "剪贴板": self.show_clipboard_history,
            "对象存储": self.show_s3_browser,
            "进程管理": self.show_process_search,
            "配置": self.show_config,
            "截图": self.show_screenshots,
            "长截图": self.show_long_shot,
            "图片处理": self.show_image_tool
        }, {
            "模拟锁屏": self.set_fake_lock,
            "文字雨": self.set_matrix_rain
        })

        self.create_section("编码与安全", ["编解码", "加解密", "哈希计算"], {
            "编解码": self.show_codec,
            "加解密": self.show_crypto,
            "哈希计算": self.show_hash
        })

        self.create_section("文本与数据", ["JSON 格式化", "数据格式", "文本工具", "翻译", "正则测试"], {
            "JSON 格式化": self.show_json_format,
            "数据格式": self.show_data_format,
            "文本工具": self.show_text_tool,
            "翻译": self.show_translate,
            "正则测试": self.show_regex
        })

        self.create_section("时间与日程", ["日期时间", "Cron 表达式", "提醒事项"], {
            "日期时间": self.show_datetime,
            "Cron 表达式": self.show_cron,
            "提醒事项": self.show_reminder
        })

        self.create_section("数值计算", ["数字转换", "单位转换", "商余计算", "房贷计算器"], {
            "数字转换": self.show_number_convert,
            "单位转换": self.show_unit_convert,
            "商余计算": self.show_divmod,
            "房贷计算器": self.show_mortgage
        })

        self.create_section("开发辅助", ["开发速查", "ADB 调试", "chmod 权限", "颜色转换", "生成器"], {
            "开发速查": self.show_dev_reference,
            "ADB 调试": self.show_adb,
            "chmod 权限": self.show_chmod,
            "颜色转换": self.show_color,
            "生成器": self.show_generator
        })

        self.usage_history = self._load_usage_history()
        self.search_history = self._load_search_history()
        self._refresh_history_display()

        self.content_layout = content_layout
        default_order = [s[1].text() for s in self.sections]
        saved = load_section_order()
        # 保存过的顺序优先；新增的大类追加到末尾，删掉的大类自动忽略
        self.section_order = ([t for t in saved if t in default_order] +
                              [t for t in default_order if t not in saved])
        self.apply_section_order()

        # 工具顺序/归属：保存过的优先（含跨大类），没保存过的新工具回落到默认大类
        self.default_tool_order = {s[1].text(): list(s[2]) for s in self.sections}
        saved_tools = load_tool_order()
        all_names = set(n for lst in self.default_tool_order.values() for n in lst)
        assigned = set()
        self.tool_order = {cat: [] for cat in self.section_order}
        for cat in self.section_order:
            for n in saved_tools.get(cat, []):
                if n == "颜色" and "颜色转换" in all_names:
                    n = "颜色转换"  # 旧存档里的名字，改名后接着用
                if n in all_names and n not in assigned:
                    assigned.add(n)
                    self.tool_order[cat].append(n)
        for cat in self.section_order:
            for n in self.default_tool_order[cat]:
                if n not in assigned:
                    assigned.add(n)
                    self.tool_order[cat].append(n)
        self.apply_tool_order()

        self.empty_search_label = QLabel("没有找到匹配的工具\n试试功能名称、拼音，或清除搜索。")
        self.empty_search_label.setAlignment(Qt.AlignCenter)
        self.empty_search_label.setStyleSheet("color: #8290A5; font-size: 13px; padding: 40px 16px;")
        self.empty_search_label.hide()
        content_layout.addWidget(self.empty_search_label)
        content_layout.addStretch()
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.setStyleSheet("""
            QScrollArea { border: none; background: transparent; }
            QScrollBar:vertical { background: transparent; width: 8px; margin: 0; }
            QScrollBar::handle:vertical { background: #CFD9E6; border-radius: 4px; min-height: 32px; }
            QScrollBar::handle:vertical:hover { background: #AEBED3; }
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
            QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical { background: transparent; }
        """)
        scroll.viewport().setObjectName("launcherViewport")
        scroll.viewport().setStyleSheet("QWidget#launcherViewport { background: #F5F7FB; }")
        scroll.setWidget(content_area)
        content_area.setAutoFillBackground(False)
        # 顶部渐隐：仅当内容真正向上滚动时才淡出顶端，静止时标题完全可见
        self._top_fade = QGraphicsOpacityEffect(scroll.viewport())
        self._top_fade.setOpacity(1.0)
        scroll.viewport().setGraphicsEffect(self._top_fade)

        self._history_collapsed = False
        self._history_anim = QPropertyAnimation(self.history_widget, b"maximumHeight", self)
        self._history_anim.setDuration(170)
        self._history_anim.setEasingCurve(QEasingCurve.OutCubic)
        self._history_anim.finished.connect(self._history_anim_done)

        def update_top_fade(value):
            grad = QLinearGradient(0, 0, 0, 28)
            if value <= 0:
                grad.setColorAt(0.0, QColor(255, 255, 255, 255))
                grad.setColorAt(1.0, QColor(255, 255, 255, 255))
            else:
                grad.setColorAt(0.0, QColor(255, 255, 255, 0))
                grad.setColorAt(1.0, QColor(255, 255, 255, 255))
            self._top_fade.setOpacityMask(QBrush(grad))
            # 向上滚动时收起「最近使用 / 搜索记录」，滚回顶部再滑出
            self._set_history_collapsed(value > 4)

        scroll.verticalScrollBar().valueChanged.connect(update_top_fade)
        update_top_fade(0)

        # 底部渐隐：内容还没滚到底时，让卡片在灰线上方淡出，而不是被硬切
        self._scroll_area = scroll
        self._bottom_fade = _BottomFade(scroll)
        self._bottom_fade.raise_()
        scroll.installEventFilter(self)

        def update_bottom_fade(*_):
            bar = scroll.verticalScrollBar()
            self._bottom_fade.setVisible(bar.maximum() > 0 and bar.value() < bar.maximum())
            self._bottom_fade.raise_()

        scroll.verticalScrollBar().valueChanged.connect(update_bottom_fade)
        scroll.verticalScrollBar().rangeChanged.connect(update_bottom_fade)
        update_bottom_fade()

        main_layout.addWidget(scroll, 1)

        bottom_bar = QFrame()
        bottom_bar.setObjectName("launcherFooter")
        bottom_bar.setStyleSheet("QFrame#launcherFooter { border-top: 1px solid #E1E7F0; }")
        bottom_layout = QHBoxLayout(bottom_bar)
        # 负边距把底栏文字往窗口边缘再推 6px（主体布局左右各 18）
        bottom_layout.setContentsMargins(-6, 4, -6, 0)
        bottom_layout.setSpacing(10)

        self.cpu_label = QLabel("CPU: --")
        self.cpu_label.setFont(ui_font(10, 11))
        self.cpu_label.setStyleSheet("color: #8290A5;")
        self.cpu_label.setCursor(QCursor(Qt.PointingHandCursor))
        self.cpu_label.setToolTip("点击查看本机系统详细信息")
        self.cpu_label.mousePressEvent = lambda event: self.show_system_info()
        bottom_layout.addWidget(self.cpu_label)

        self.mem_label = QLabel("内存: --")
        self.mem_label.setFont(ui_font(10, 11))
        self.mem_label.setStyleSheet("color: #8290A5;")
        self.mem_label.setCursor(QCursor(Qt.PointingHandCursor))
        self.mem_label.setToolTip("点击查看本机系统详细信息")
        self.mem_label.mousePressEvent = lambda event: self.show_system_info()
        bottom_layout.addWidget(self.mem_label)
        bottom_layout.addStretch()

        info_label = QLabel(f"IP: {self.ip}")
        self.info_label = info_label
        info_label.setFont(ui_font(10, 11))
        info_label.setStyleSheet("color: #69788F;")
        info_label.setCursor(QCursor(Qt.PointingHandCursor))
        info_label.setToolTip("点击复制 IP\nMAC: %s\n网卡: %s" % (self.mac or "--", self.adapter))
        info_label.mousePressEvent = lambda e: self.copy_to_clipboard(self.ip)
        bottom_layout.addWidget(info_label)

        settings_btn = QPushButton("设置")
        self.settings_btn = settings_btn
        settings_btn.setFont(ui_font(10, 12))
        # 无边框后不再留按钮外框的宽度，按文字宽度 + 小内边距
        self._settings_btn_w = settings_btn.fontMetrics().horizontalAdvance("设置") + 8
        settings_btn.setFixedSize(self._settings_btn_w, 22)
        settings_btn.setCursor(QCursor(Qt.PointingHandCursor))
        settings_btn.setToolTip("快捷键 / 开机自启 / 首页排序 / 缓存目录 / 源码仓库 / 检查更新")
        settings_btn.setStyleSheet("""
            QPushButton { color: #1A73E8; background: transparent; border: none; padding: 0; }
            QPushButton:hover { color: #1666CE; }
            QPushButton:pressed { color: #0F4FA8; }
        """)
        settings_btn.clicked.connect(self.show_settings)
        bottom_layout.addWidget(settings_btn)

        self._update_dialog = None
        self._sysinfo_window = None
        self.check_thread = None
        QApplication.instance().aboutToQuit.connect(self._stop_update_check)
        self.update_btn = QPushButton("检查更新")
        self.update_btn.setFont(ui_font(10, 12))
        self._update_btn_w = self.update_btn.fontMetrics().horizontalAdvance("检查更新") + 8
        self.update_btn.setFixedSize(self._update_btn_w, 22)
        self.update_btn.setCursor(QCursor(Qt.PointingHandCursor))
        self.update_btn.setToolTip("检查是否有新版本")
        self.update_btn.setStyleSheet("""
            QPushButton { color: #1A73E8; background: transparent; border: none; padding: 0; }
            QPushButton:hover { color: #1666CE; }
            QPushButton:pressed { color: #0F4FA8; }
        """)
        self.update_btn.clicked.connect(self.check_for_updates)
        bottom_layout.addWidget(self.update_btn)

        main_layout.addWidget(bottom_bar)

        self.stats_timer = QTimer(self)
        self.stats_timer.timeout.connect(self.refresh_stats)
        self.stats_timer.start(3000)
        self.refresh_stats()

        self.hotkey = GlobalHotkey()
        self.hotkey.triggered.connect(self._on_global_hotkey)
        self.hotkey.start()
        # 记一笔注册结果：快捷键「没反应」时先看这里是被占用还是没注册上
        write_startup_log("全局快捷键：" + "，".join(
            "%s=%s%s" % (SHORTCUT_ACTIONS.get(a, a), v or "未设置",
                         "（失败：%s）" % self.hotkey.errors[a] if a in self.hotkey.errors else "")
            for a, v in self.hotkey.bindings.items()))
        QApplication.instance().aboutToQuit.connect(self.hotkey.stop)

    def _on_global_hotkey(self, action):
        if action == "rain":
            btn = self.toggle_buttons.get("文字雨")
            if btn is not None:
                btn.setChecked(not btn.isChecked())
        elif action == "lock":
            btn = self.toggle_buttons.get("模拟锁屏")
            if btn is not None:
                btn.setChecked(not btn.isChecked())
        elif action == "clipboard_menu":
            _palette_log("收到快捷键")
            self.show_clipboard_palette()
        elif action == "long_capture":
            self.show_long_shot()
        elif action == "translate_clip":
            self.translate_selection_or_clipboard()
        elif action in ("capture", "capture_copy", "paste_image", "toggle_pins"):
            self._add_to_history("截图")
            tool = self._get_screenshot_tool()
            callbacks = {"capture": tool.capture, "capture_copy": tool.capture_copy,
                         "paste_image": tool.paste,
                         "toggle_pins": tool.toggle_pins}
            callbacks[action]()

    def _get_screenshot_tool(self):
        if self.screenshot_tool is None:
            self.screenshot_tool = ScreenshotTool(self)
        return self.screenshot_tool

    def show_screenshots(self):
        self._get_screenshot_tool().capture()

    def show_long_shot(self):
        """长截图：框选区域后自动滚动逐帧抓拍并拼接成一张长图。"""
        missing = long_shot_missing_deps()
        if missing:
            QMessageBox.warning(self, "长截图缺少依赖",
                                "长截图需要以下 Python 依赖：%s。\n请先执行：pip install -r requirements.txt"
                                % "、".join(missing))
            return
        self._add_to_history("长截图")
        if self._long_overlay is not None:
            # 选区层是 WA_DeleteOnClose，可能已经被系统删掉了，不能再碰它的属性
            try:
                self._long_overlay.close()
            except RuntimeError:
                pass
            self._long_overlay = None
            return
        if sys.platform == "darwin" and not mac_input_requested_once[0]:
            # 长截图靠模拟滚轮驱动被截取的窗口，没有「辅助功能」授权系统会把事件丢掉
            mac_input_requested_once[0] = True
            if not mac_input_access()[0]:
                mac_request_post_event_access()
                box = QMessageBox(self)
                box.setWindowTitle("长截图需要「辅助功能」权限")
                box.setIcon(QMessageBox.Information)
                box.setText("长截图用模拟滚轮驱动被截取的窗口，macOS 需要授权才能发送这类事件。")
                box.setInformativeText(
                    "打开「系统设置 → 隐私与安全性 → 辅助功能」，勾选「系统工具箱」后重试；"
                    "列表里没有「系统工具箱」就点 + 从「应用程序」添加。")
                open_btn = box.addButton("打开设置", QMessageBox.ActionRole)
                box.addButton("稍后", QMessageBox.RejectRole)
                box.exec_()
                if box.clickedButton() is open_btn:
                    QDesktopServices.openUrl(QUrl(
                        "x-apple.systempreferences:com.apple.preference.security?Privacy_Accessibility"))
                return
        # 记下此刻前台是谁：截完图如果用户原本在别的应用里干活，
        # 主窗口就只放回原位，不抢焦点、不顶到最前
        self._long_prev_pid = _mac_frontmost_pid()
        self._long_prev_own = self._long_prev_pid is None
        self._long_prev_hwnd = None
        if platform.system() == "Windows":
            user32 = ctypes.windll.user32
            user32.GetForegroundWindow.restype = ctypes.c_void_p
            self._long_prev_hwnd = user32.GetForegroundWindow()
            pid = ctypes.c_ulong()
            user32.GetWindowThreadProcessId.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_ulong)]
            user32.GetWindowThreadProcessId(ctypes.c_void_p(self._long_prev_hwnd),
                                            ctypes.byref(pid))
            self._long_prev_own = pid.value == os.getpid()
        self._long_restore = self.isVisible()
        if self._long_restore:
            self.hide()
        QTimer.singleShot(200, self._open_long_shot_overlay)

    def _open_long_shot_overlay(self):
        try:
            desktop, geometry = capture_desktop()
        except (OSError, ValueError) as exc:
            self._restore_after_long_shot()
            QMessageBox.warning(self, "长截图失败", str(exc))
            return
        overlay = LongShotOverlay(desktop, geometry)
        overlay.selected.connect(self._start_long_shot)
        overlay.cancelled.connect(self._restore_after_long_shot)
        self._long_overlay = overlay
        overlay.destroyed.connect(self._clear_long_overlay_ref)
        overlay.show()
        overlay.raise_()
        overlay.activateWindow()
        overlay.setFocus()
        if _mac_is_cocoa():
            _mac_activate_app()

    def _clear_long_overlay_ref(self, *_args):
        """选区层被 Qt 删掉（WA_DeleteOnClose）后同步清掉引用，避免访问已删除对象。"""
        self._long_overlay = None

    def _start_long_shot(self, rect):
        self._long_overlay = None
        write_startup_log("长截图：开始选区 %dx%d" % (rect.width(), rect.height()))
        status = LongShotStatus()
        session = LongShotSession(rect, self)
        session.mask = status
        session.progress.connect(status.set_progress)
        session.notice.connect(status.set_notice)
        session.mode_changed.connect(status.set_auto)
        session.finished.connect(self._finish_long_shot)
        status.capture_requested.connect(session.capture)
        status.auto_toggled.connect(session.set_auto)
        status.finish_requested.connect(session.finish)
        status.cancel_requested.connect(session.cancel)
        self._long_status = status
        self._long_session = session
        status.show()
        status.raise_()
        status.activateWindow()
        status.setFocus()
        if _mac_is_cocoa():
            _mac_activate_app()
        session.start()

    def _finish_long_shot(self, image, message):
        self._long_overlay = None
        write_startup_log("长截图：%s%s" % (message, "" if image is not None else "（无输出）"))
        if self._long_status is not None:
            self._long_status.close()
            self._long_status = None
        self._long_session = None
        self._restore_after_long_shot()
        if image is None:
            QMessageBox.information(self, "长截图", message or "没有截取到内容")
            return
        preview = LongShotPreview(image, message, self)
        self._long_preview = preview
        preview.show()
        preview.raise_()
        preview.activateWindow()

    def _restore_after_long_shot(self):
        self._long_overlay = None
        if not self._long_restore:
            return
        self._long_restore = False
        keep_back = not getattr(self, "_long_prev_own", True)
        nonactivating = self.testAttribute(Qt.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.show()
        self.setAttribute(Qt.WA_ShowWithoutActivating, nonactivating)
        prev_pid = getattr(self, "_long_prev_pid", None)
        prev_hwnd = getattr(self, "_long_prev_hwnd", None)
        if prev_pid:
            _mac_reactivate(prev_pid)
        if prev_hwnd:
            user32 = ctypes.windll.user32
            user32.SetForegroundWindow.argtypes = [ctypes.c_void_p]
            user32.SetForegroundWindow(prev_hwnd)
        if keep_back:
            window_show_without_activating(self, keep_back=True)
            self._raise_quiet_until = time.monotonic() + 1.2
            _mac_hold_back(self, prev_pid)
        self._long_prev_pid = None
        self._long_prev_hwnd = None
        self._long_prev_own = True

    def refresh_stats(self):
        cpu_pct, mem_pct, used_gb, total_gb = get_system_stats()
        self._cpu_text = f"CPU: {cpu_pct:.0f}%" if cpu_pct is not None else None
        self._mem_text_full = (f"内存: {used_gb:.1f}G / {total_gb:.0f}G ({mem_pct:.0f}%)"
                               if mem_pct is not None else None)
        self._mem_text_short = f"内存 {mem_pct:.0f}%" if mem_pct is not None else None
        self._apply_stats_text()

    def _apply_stats_text(self):
        """宽度不够时把内存那一串压缩成百分比，别被裁掉半截。"""
        if self._cpu_text:
            self.cpu_label.setText(self._cpu_text)
        narrow = self.width() < 440
        text = self._mem_text_short if narrow else self._mem_text_full
        if text:
            self.mem_label.setText(text)

    def show_system_info(self):
        """点击左下角的 CPU / 内存：看这台电脑的硬件与系统详情。"""
        window = self._sysinfo_window
        if window is not None and window.isVisible():
            window.raise_()
            window.activateWindow()
            return
        self._sysinfo_window = SystemInfoWindow(self)
        self._sysinfo_window.show()

    def create_section(self, title, buttons, callbacks=None, toggle_callbacks=None):
        toggle_callbacks = toggle_callbacks or {}
        section = QFrame()
        section.setObjectName("toolSection")
        section.setStyleSheet("QFrame#toolSection { background: #FFFFFF; border: 1px solid #DFE6F0; border-radius: 12px; }")
        policy = section.sizePolicy()
        policy.setHeightForWidth(True)  # 换行后高度跟着行数长
        section.setSizePolicy(policy)
        layout = QVBoxLayout(section)
        layout.setContentsMargins(14, 12, 14, 14)
        layout.setSpacing(9)

        heading = QHBoxLayout()
        heading.setSpacing(8)
        marker = QFrame()
        marker.setFixedSize(3, 16)
        marker.setStyleSheet("QFrame { background: #315BE8; border: none; border-radius: 1px; }")
        heading.addWidget(marker)
        title_label = QLabel(title)
        title_label.setFont(ui_font(12, 13, bold=True))
        title_label.setStyleSheet("color: #31435F; background: transparent;")
        heading.addWidget(title_label)
        heading.addStretch()
        count_label = QLabel("%d 项" % len(buttons))
        count_label.setFont(ui_font(9, 10))
        count_label.setStyleSheet("color: #9AA7B8; background: transparent;")
        heading.addWidget(count_label)
        self._section_counts[title] = count_label
        layout.addLayout(heading)

        btn_layout = FlowLayout(spacing=LAUNCHER_GRID_SPACING)

        section_buttons = []  # 记录这个分类包含哪些按钮
        for btn_text in buttons:
            btn = QPushButton(btn_text)
            btn.setProperty("fullText", btn_text)
            btn.setFixedSize(LAUNCHER_BTN_W, LAUNCHER_BTN_H)
            btn.setCursor(QCursor(Qt.PointingHandCursor))
            tip = TOOL_TIPS.get(btn_text)
            if tip:
                btn.setToolTip(tip)
            btn.setStyleSheet("""
                QPushButton {
                    color: #33435A;
                    background: #F8FAFD;
                    border: 1px solid #E5EBF4;
                    border-radius: 8px;
                    font-family: "PingFang SC", "Microsoft YaHei", sans-serif;
                    font-size: __FS__px;
                    font-weight: normal;
                    padding: 0 8px;
                }
                QPushButton:hover {
                    background: #F0F5FF;
                    border-color: #315BE8;
                    color: #315BE8;
                }
                QPushButton:pressed {
                    background: #E7EEFF;
                }
            """.replace("__FS__", "13" if platform.system() == "Windows" else "12")
            )
            if btn_text in toggle_callbacks:
                btn.setCheckable(True)
                btn.setStyleSheet(btn.styleSheet() + """
                QPushButton:checked {
                    color: #FFFFFF;
                    background: #315BE8;
                    border-color: #315BE8;
                }
                QPushButton:checked:hover {
                    background: #1666CE;
                }
                """)
                btn.toggled.connect(lambda checked, t=btn_text: self._record_usage_and_call(toggle_callbacks[t], checked))
                btn.clicked.connect(self._remember_search)
                self.toggle_buttons[btn_text] = btn
            elif callbacks and btn_text in callbacks:
                self._tool_callbacks[btn_text] = callbacks[btn_text]
                btn.clicked.connect(lambda _, t=btn_text: self._activate_tool(t))
            self.all_buttons[btn_text] = btn  # 存储按钮引用用于搜索
            section_buttons.append(btn_text)  # 记录到分类按钮列表
            btn_layout.addWidget(btn)

        layout.addLayout(btn_layout)

        # 存储分类信息：(section_widget, title_label, [button_texts], btn_layout)
        self.sections.append((section, title_label, section_buttons, btn_layout))
        return section

    def _layout_section_buttons(self, section, layout, names):
        """按名字顺序重新装进流式布局（排序/跨类移动后调用）。"""
        for i in reversed(range(layout.count())):
            layout.takeAt(i)
        for n in names:
            btn = self.all_buttons.get(n)
            if btn is not None:
                layout.addWidget(btn)
        layout.invalidate()

    def set_awake(self, active):
        self._awake_on = bool(active)
        try:
            if platform.system() == "Darwin":
                if active:
                    if self._caffeinate is None or self._caffeinate.poll() is not None:
                        self._caffeinate = subprocess.Popen(
                            ["caffeinate", "-d", "-i", "-u"],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
                        )
                        record_awake_process(self._caffeinate)
                else:
                    if self._caffeinate is not None and self._caffeinate.poll() is None:
                        self._caffeinate.terminate()
                    self._caffeinate = None
                    forget_awake_process()
            elif platform.system() == "Windows":
                import ctypes
                ES_CONTINUOUS = 0x80000000
                ES_SYSTEM_REQUIRED = 0x00000001
                ES_DISPLAY_REQUIRED = 0x00000002
                state = ES_CONTINUOUS
                if active:
                    state |= ES_SYSTEM_REQUIRED | ES_DISPLAY_REQUIRED
                ctypes.windll.kernel32.SetThreadExecutionState(state)
        except Exception as e:
            self._awake_on = False
            from PyQt5.QtWidgets import QMessageBox
            QMessageBox.warning(self, "防黑屏", f"无法启动防休眠: {e}")
        if self.settings_window is not None:
            try:
                self.settings_window.sync_awake(self._awake_on)
            except Exception:
                pass

    def _overlays_covering_screen(self):
        if self._locker is not None and self._locker.is_locked():
            return True
        return self._rain_overlay is not None and self._rain_overlay.isVisible()

    def set_fake_lock(self, active):
        """模拟锁屏开关：铺满屏幕挡住画面，同时按住系统不休眠。"""
        if self._locker is None:
            self._locker = LockScreenController(self)
            self._locker.unlocked.connect(self._after_fake_lock_released)
        if active:
            # 已经弹着的提醒先收回去，别压在锁屏上面
            try:
                self.reminder_engine.dismiss_for_overlay()
            except Exception:
                pass
            self._locker.lock()
        else:
            self._locker.unlock()

    def _after_fake_lock_released(self):
        btn = self.toggle_buttons.get("模拟锁屏")
        if btn is not None and btn.isChecked():
            btn.blockSignals(True)
            btn.setChecked(False)
            btn.blockSignals(False)

    def set_matrix_rain(self, active):
        if active:
            if self._rain_overlay is None:
                self._rain_overlay = MatrixRainOverlay(
                    on_close=lambda: self.toggle_buttons["文字雨"].setChecked(False)
                )
            try:
                self.reminder_engine.dismiss_for_overlay()
            except Exception:
                pass
            self._rain_overlay.start()
            # 文字雨自带防黑屏：记录开启前的状态，便于关闭时还原
            if not self._awake_on:
                self._rain_saved_awake = False
                self.set_awake(True)
            else:
                self._rain_saved_awake = True
        else:
            if self._rain_overlay is not None:
                self._rain_overlay.stop()
            # 仅当防黑屏是文字雨带起来的（用户没主动开），才关回去
            if self._rain_saved_awake is False:
                self.set_awake(False)
            self._rain_saved_awake = None

    def _tray_icon(self):
        """托盘图标：Mac 菜单栏使用透明底单色模板图。"""
        if platform.system() != "Darwin":
            return app_icon()
        path = app_asset_path("tray_template.png")
        if not os.path.exists(path):
            return app_icon()
        pm = QPixmap(path)
        if pm.isNull():
            return app_icon()
        pm = pm.scaled(44, 44, Qt.KeepAspectRatio, Qt.SmoothTransformation)
        pm.setDevicePixelRatio(2.0)
        icon = QIcon(pm)
        icon.setIsMask(True)  # 通知 Qt 作为模板渲染
        return icon

    def init_tray(self):
        """系统托盘：点 X 隐藏到托盘而非退出，双击托盘图标恢复窗口。"""
        if not QSystemTrayIcon.isSystemTrayAvailable():
            return
        self.tray_icon = QSystemTrayIcon(self._tray_icon(), self)
        self.tray_icon.setToolTip("系统工具箱")
        menu = QMenu()
        show_action = QAction("显示主窗口", self)
        show_action.triggered.connect(self.show_from_tray)
        quit_action = QAction("退出", self)
        quit_action.triggered.connect(self.quit_app)
        menu.addAction(show_action)
        menu.addAction(quit_action)
        self.tray_icon.setContextMenu(menu)
        self.tray_icon.activated.connect(self.on_tray_activated)
        self.tray_icon.show()

    def _screen_overlay_active(self):
        """屏幕上是否正铺着工具自己的全屏层（截图 / 长截图 / 锁屏 / 文字雨 / 取色）。"""
        try:
            if self._locker is not None and self._locker.is_locked():
                return True
            if self._rain_overlay is not None and self._rain_overlay.isVisible():
                return True
            if self._long_overlay is not None or self._long_status is not None:
                return True
            if self._screen_pick_overlay is not None:
                return True
            return self.screenshot_tool is not None and self.screenshot_tool.overlay is not None
        except RuntimeError:
            # 某个层已经被 Qt 删掉了，按「没有覆盖层」处理，别把主窗口一起带崩
            return False

    def on_app_activated(self):
        """macOS 点 Dock 图标回来时用：窗口被收进托盘/最小化就恢复，否则抬到最前。

        Qt 不会把「点 Dock 图标」这个动作映射成窗口恢复，只会切应用状态，
        所以窗口隐藏后点 Dock 看上去毫无反应，这里自己补上。
        但全屏工具（截图 / 长截图等）正在工作时不能把主窗口翻出来，
        否则会盖住正要截取的画面。
        """
        if self._screen_overlay_active():
            return
        if self.isMinimized() or not self.isVisible():
            self.show_from_tray()
            return
        if time.monotonic() < getattr(self, "_raise_quiet_until", 0.0):
            # 刚截完图：截图收尾自己已经决定主窗口该不该露脸，这里别抢着抬
            return
        if sys.platform == "darwin":
            # 选完文件、上传收尾时系统会触发一次「应用激活」，此刻前台可能正是
            # 对象存储这类自己的窗口：等事件队列走完再看，别把主窗口硬抢上来。
            QTimer.singleShot(0, self._raise_if_nothing_else_active)

    def _another_own_window_visible(self):
        """本应用自己的窗口（工具窗口、对象存储、对话框等）是否有正开着的。

        提示条 / toast 这类带 WA_ShowWithoutActivating 的浮层不算：它们本来就不该
        抢焦点，也不该阻止主窗口恢复。
        """
        try:
            windows = QApplication.allWidgets()
        except RuntimeError:
            return False
        for widget in windows:
            if widget is self:
                continue
            if not widget.isWindow():
                continue          # 只关心独立的窗口，不看控件
            try:
                if not widget.isVisible() or widget.isMinimized():
                    continue
                if widget.testAttribute(Qt.WA_ShowWithoutActivating):
                    continue
                if (widget.windowFlags() & Qt.WindowType_Mask) == Qt.ToolTip:
                    continue
            except RuntimeError:
                continue        # 窗口已经被 Qt 销毁
            return True
        return False

    def _raise_if_nothing_else_active(self):
        """应用被激活时，只有自己没有别的窗口在前台，才把主窗口抬起来。"""
        if self._screen_overlay_active():
            return
        if time.monotonic() < getattr(self, "_raise_quiet_until", 0.0):
            return
        try:
            active = QApplication.activeWindow()
        except RuntimeError:
            active = None
        if active is not None and active is not self and active.isVisible():
            return
        if self._another_own_window_visible():
            return
        self.raise_()
        self.activateWindow()

    def show_from_tray(self):
        """从托盘图标恢复主窗口：最小化状态也要先解除，再抢到最前。"""
        if self.isMinimized():
            self.showNormal()
        if not self.isVisible():
            self.show()
        self.setWindowState((self.windowState() & ~Qt.WindowMinimized) | Qt.WindowActive)
        self.raise_()
        self.activateWindow()
        _windows_force_foreground(self)

    def on_tray_activated(self, reason):
        # 双击（Mac 上单击）恢复窗口
        if reason in (QSystemTrayIcon.DoubleClick, QSystemTrayIcon.Trigger):
            self.show_from_tray()

    def quit_app(self):
        """真正退出：清理托盘并结束进程。"""
        self._force_quit = True
        if self.tray_icon:
            self.tray_icon.hide()
        self.close()
        QApplication.quit()

    def closeEvent(self, event):
        write_startup_log(f"主窗口 closeEvent 触发 force_quit={getattr(self, '_force_quit', False)} tray={bool(self.tray_icon)}")
        # 无论哪种退出路径，都做资源清理
        try:
            self.set_awake(False)
        except Exception:
            pass
        try:
            if self._locker is not None:
                self._locker.unlock()
        except Exception:
            pass
        try:
            if self._rain_overlay is not None:
                self._rain_overlay.stop()
        except Exception:
            pass
        if self._screen_pick_overlay is not None:
            ov = self._screen_pick_overlay
            self._screen_pick_overlay = None
            ov.closed.disconnect(self._on_screen_pick_closed)
            ov.close()

        # 托盘可用且非强制退出：隐藏到托盘，保持进程存活
        if self.tray_icon and not getattr(self, "_force_quit", False):
            event.ignore()
            self.hide()
            self.tray_icon.showMessage(
                "系统工具箱", "已最小化到托盘，双击图标恢复。",
                QSystemTrayIcon.Information, 2000)
            return

        super().closeEvent(event)

    def show_process_search(self):
        if self.popup and self.popup.isVisible():
            self.popup.activateWindow()
            return
        self.popup = ProcessManagerWindow(self)
        self.popup.show()

    def show_clipboard_history(self):
        if self.clip_window is None:
            self.clip_window = ClipboardHistoryWindow()
        self.clip_window.show()
        self.clip_window.raise_()
        self.clip_window.activateWindow()
        self.clip_window.capture_now()

    def translate_selection_or_clipboard(self):
        """一个快捷键搞定两种情况：有选中文字就翻选中的，没选中就翻剪贴板。

        抓选中文字时只临时借一下剪贴板，读完立刻还原（剪贴板历史也不会记录这次借用）。
        """
        if self.clip_window is not None:
            self.clip_window._suppress_until = time.monotonic() + 3.0
        text, _error = grab_selected_text(timeout=0.7)
        self._add_to_history("翻译")
        if text:
            _translate_popup(text, self)
            return
        clipboard_text = QApplication.clipboard().text()
        open_translate_window(clipboard_text or "", self,
                              auto=bool(clipboard_text and clipboard_text.strip()))

    def show_translate(self):
        """打开翻译窗口，剪贴板里有文字就先填进原文框（不自动翻译，省额度）。"""
        text = QApplication.clipboard().text()
        self._add_to_history("翻译")
        open_translate_window(text or "", self, auto=False)

    def show_clipboard_palette(self):
        """全局快捷键：在鼠标位置弹出剪贴板快选（不激活应用），点一条即粘回刚才的地方。"""
        if self.clip_window is None:
            self.clip_window = ClipboardHistoryWindow()
        self.clip_window.capture_now()
        if platform.system() == "Darwin":
            self._palette_prev = _mac_frontmost_pid()
        else:
            self._palette_prev = foreground_window()
        if self._palette is None:
            self._palette = ClipboardPalette(self.clip_window, self)
            self._palette.picked.connect(self._paste_history_entry)
        self._palette._prev_pid = self._palette_prev
        _palette_log("记录 %d 条，鼠标 %s" % (len(self.clip_window.items), QCursor.pos()))
        self._palette.popup_at(QCursor.pos())
        _palette_log("已弹出 visible=%s activeWin=%s" % (
            self._palette.isVisible(), self._palette.isActiveWindow()))

    def _paste_history_entry(self, entry):
        _palette_log("选中 %s %s" % (entry.get("kind"), (entry.get("preview") or "")[:40]))
        paste_entry_to_app(self.clip_window, entry, self._palette_prev, self._paste_result)

    def _paste_result(self, ok):
        """自动粘贴没成功（多半是缺辅助功能权限）：退化成提示手动按一次。"""
        _palette_log("粘贴结果 ok=%s" % ok)
        if platform.system() == "Darwin" and self._palette is not None:
            QTimer.singleShot(250, self._palette._restore_other_windows)
        if ok or self.tray_icon is None:
            return
        key = "⌘V" if platform.system() == "Darwin" else "Ctrl+V"
        self.tray_icon.showMessage("剪贴板快选", "已复制到剪贴板，按 %s 即可粘贴" % key,
                                    QSystemTrayIcon.Information, 4000)

    def show_s3_browser(self):
        """主界面入口：打开 MinIO 对象浏览窗口；配置只在本地，界面里不显示密钥。"""
        if self.s3_window is None:
            self.s3_window = S3BrowserWindow()
            self.s3_window.settings_requested.connect(lambda: self.show_settings("对象存储"))
        self.s3_window.show()
        self.s3_window.raise_()
        self.s3_window.activateWindow()
        self.s3_window.load_buckets(select=self.s3_window._bucket)

    def show_json_format(self):
        if self.json_format_window is None:
            self.json_format_window = JsonFormatterWindow()
        self.json_format_window.show()
        self.json_format_window.activateWindow()

    def show_data_format(self):
        if self.data_format_window is None:
            self.data_format_window = DataFormatWindow()
        self.data_format_window.show()
        self.data_format_window.activateWindow()

    def show_codec(self):
        if self.codec_window is None:
            self.codec_window = CodecWindow()
        self.codec_window.show()
        self.codec_window.activateWindow()

    def show_hash(self):
        if self.hash_window is None:
            self.hash_window = HashWindow()
        self.hash_window.show()
        self.hash_window.activateWindow()

    def show_crypto(self):
        if self.crypto_window is None:
            self.crypto_window = CryptoWindow()
        self.crypto_window.show()
        self.crypto_window.activateWindow()

    def show_regex(self):
        if self.regex_window is None:
            self.regex_window = RegexWindow()
        self.regex_window.show()
        self.regex_window.activateWindow()

    def show_text_tool(self):
        if self.text_tool_window is None:
            self.text_tool_window = TextToolWindow()
        self.text_tool_window.show()
        self.text_tool_window.activateWindow()

    def show_generator(self):
        if self.generator_window is None:
            self.generator_window = GeneratorWindow()
        self.generator_window.show()
        self.generator_window.activateWindow()

    def show_number_convert(self):
        if self.number_convert_window is None:
            self.number_convert_window = NumberConvertWindow()
        self.number_convert_window.show()
        self.number_convert_window.activateWindow()

    def show_divmod(self):
        if self.divmod_window is None:
            self.divmod_window = DivModWindow()
        self.divmod_window.show()
        self.divmod_window.activateWindow()

    def show_color(self):
        if self.color_window is None:
            self.color_window = ColorWindow()
        self.color_window.show()
        self.color_window.activateWindow()

    def show_screen_pick(self):
        """全屏取色：启动器已去掉入口，方法保留（截屏取色与内部调用仍依赖这套放大镜逻辑）。"""
        if self._screen_pick_overlay is not None:
            self._screen_pick_overlay.close()
        self._screen_pick_prev_pid = _mac_frontmost_pid()
        self.hide()
        ov = ScreenPickOverlay()
        ov.setAttribute(Qt.WA_DeleteOnClose)
        ov.copied.connect(self._on_screen_copied)
        ov.closed.connect(self._on_screen_pick_closed)
        self._screen_pick_overlay = ov
        ov.start()

    def _on_screen_copied(self, color):
        # 复制即退出：静默回填已存在的颜色窗口，不创建/不显示/不激活（复制不弹窗）
        self._screen_pick_silent_exit = True
        if self.color_window is not None:
            hexval = color.name().upper()
            self.color_window.color_edit.setText(hexval)
            self.color_window.set_status(f"取色器 {hexval}，已复制到剪贴板", ok=True)

    def _on_screen_pick_closed(self, *_):
        self._screen_pick_overlay = None
        prev = self._screen_pick_prev_pid
        self._screen_pick_prev_pid = None
        silent = self._screen_pick_silent_exit
        self._screen_pick_silent_exit = False
        if not silent:
            self.show()
        if prev:
            _mac_reactivate(prev)

    def show_config(self):
        if self.config_window is None:
            self.config_window = ConfigWindow()
        self.config_window.show()
        self.config_window.activateWindow()

    def show_dev_reference(self):
        if self.dev_reference_window is None:
            self.dev_reference_window = DeveloperReferenceWindow()
        self.dev_reference_window.show()
        self.dev_reference_window.activateWindow()

    def show_adb(self):
        if self.adb_window is None:
            self.adb_window = AdbWindow()
        self.adb_window.show()
        self.adb_window.activateWindow()

    def show_mortgage(self):
        if self.mortgage_window is None:
            self.mortgage_window = MortgageWindow()
        self.mortgage_window.show()
        self.mortgage_window.activateWindow()

    def show_chmod(self):
        if self.chmod_window is None:
            self.chmod_window = ChmodWindow()
        self.chmod_window.show()
        self.chmod_window.activateWindow()

    def show_datetime(self):
        if self.datetime_window is None:
            self.datetime_window = DateTimeWindow()
        self.datetime_window.show()
        self.datetime_window.activateWindow()

    def show_reminder(self):
        if self.reminder_window is None:
            self.reminder_window = ReminderWindow(self.reminder_engine)
        self.reminder_window.refresh()
        self.reminder_window.show()
        self.reminder_window.activateWindow()

    def show_unit_convert(self):
        if self.unit_window is None:
            self.unit_window = UnitConvertWindow()
        self.unit_window.show()
        self.unit_window.activateWindow()


    def show_cron(self):
        if self.cron_window is None:
            self.cron_window = CronWindow()
        self.cron_window.show()
        self.cron_window.activateWindow()

    def show_image_tool(self):
        if self.image_window is None:
            self.image_window = ImageToolWindow()
        self.image_window.show()
        self.image_window.activateWindow()

    def show_network(self):
        if self.network_window is None:
            self.network_window = NetworkDiagnosticsWindow()
        self.network_window.show()
        self.network_window.activateWindow()

    def filter_tools(self):
        """根据搜索框内容过滤工具按钮，匹配工具名称、内部功能和拼音。"""
        keyword = self.search_input.text().strip().lower()
        if not keyword:
            # 无搜索词时显示所有按钮和分类
            for btn in self.all_buttons.values():
                btn.setVisible(True)
                btn._filter_match = True
            for section, title_label, _, _ in self.sections:
                section.setVisible(True)
                section.updateGeometry()
            self.empty_search_label.hide()
            return
        # 模糊匹配：工具名称、提示内容或拼音包含关键词
        for btn_text, btn in self.all_buttons.items():
            tip = TOOL_TIPS.get(btn_text, "").lower()
            # 检查拼音映射
            pinyin_match = any(py.startswith(keyword) or keyword == py 
                             for py, tools in PINYIN_MAP.items() 
                             if btn_text in tools)
            alias_match = any(keyword in old.lower() for old, new in TOOL_RENAMES.items() if new == btn_text)
            match = keyword in btn_text.lower() or keyword in tip or pinyin_match or alias_match
            btn.setVisible(match)
            btn._filter_match = match
        
        # 隐藏没有匹配按钮的分类
        for section, title_label, btn_texts, btn_layout in self.sections:
            has_visible = any(self.all_buttons[text]._filter_match 
                            for text in btn_texts if text in self.all_buttons)
            section.setVisible(has_visible)
            section.updateGeometry()  # 过滤后重新换行，别留下空位
        count = sum(btn._filter_match for btn in self.all_buttons.values())
        self.empty_search_label.setVisible(count == 0)

    def open_single_match(self):
        """搜索框按回车时，如果只有一个匹配项，直接打开该工具。"""
        keyword = self.search_input.text().strip().lower()
        if not keyword:
            return
        matches = []
        for btn_text, btn in self.all_buttons.items():
            if not getattr(btn, '_filter_match', False):
                continue
            matches.append(btn_text)
        if matches:
            self._remember_search()
        if len(matches) == 1:
            self.all_buttons[matches[0]].click()
            self.search_input.clear()

    def _activate_tool(self, name, from_search=True):
        if from_search:
            self._remember_search()
        self.search_input.clear()
        self._record_usage_and_call(self._tool_callbacks[name])

    def _record_usage_and_call(self, callback, *args):
        tool_name = next((name for name, cb in self._tool_callbacks.items() if cb == callback), None)
        if tool_name:
            self._add_to_history(tool_name)
        callback(*args)

    def _load_usage_history(self):
        """从文件加载使用历史。"""
        try:
            with open(TOOL_USAGE_HISTORY_PATH, "r", encoding="utf-8") as f:
                data = json.load(f)
                if isinstance(data, dict):
                    data = list(data)
                if isinstance(data, list):
                    names = []
                    for name in data:
                        if not isinstance(name, str):
                            continue
                        name = TOOL_RENAMES.get(name, name)
                        if name in self._tool_callbacks and name not in names:
                            names.append(name)
                    return names
        except (OSError, ValueError):
            pass
        return []

    def _load_search_history(self):
        try:
            with open(SEARCH_HISTORY_PATH, "r", encoding="utf-8") as f:
                data = json.load(f)
        except (OSError, ValueError):
            return []
        if not isinstance(data, list):
            return []
        terms, seen = [], set()
        for value in data:
            if not isinstance(value, str):
                continue
            term = value.strip()
            if 0 < len(term) <= 80 and term.casefold() not in seen:
                terms.append(term)
                seen.add(term.casefold())
        return terms[:8]

    def _history_items(self, mode):
        if mode == "recent":
            # 已下线的工具（如取色器）不再出现在最近使用里
            names = getattr(self, "all_buttons", {}) or {}
            return [v for v in self.usage_history if v in names]
        return self.search_history

    def _save_launcher_history(self, mode):
        path = TOOL_USAGE_HISTORY_PATH if mode == "recent" else SEARCH_HISTORY_PATH
        try:
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w", encoding="utf-8") as f:
                json.dump(self._history_items(mode), f, ensure_ascii=False, indent=2)
        except OSError:
            pass

    def _remember_search(self):
        term = self.search_input.text().strip()
        if not term or len(term) > 80:
            return
        if not any(getattr(btn, "_filter_match", False) for btn in self.all_buttons.values()):
            return
        if self.search_history and self.search_history[0] == term:
            return
        self.search_history = ([term] + [s for s in self.search_history if s.casefold() != term.casefold()])[:8]
        self._save_launcher_history("search")
        if self.history_mode == "search":
            self._refresh_history_display()

    def _add_to_history(self, tool_name):
        if tool_name not in self._tool_callbacks:
            return
        self.usage_history = [tool_name] + [name for name in self.usage_history if name != tool_name]
        self._save_launcher_history("recent")
        if self.history_mode == "recent":
            self._refresh_history_display()

    def _set_history_collapsed(self, collapsed, animate=True):
        """工具列表滚动时收起或滑出「最近使用 / 搜索记录」面板。"""
        if collapsed == self._history_collapsed:
            return
        self._history_collapsed = collapsed
        target = 0 if collapsed else self._history_height
        self._history_anim.stop()
        # 动画期间必须允许高度自由变化，结束后再固定成 76 让布局给足空间
        self.history_widget.setMinimumHeight(0)
        if not animate:
            self.history_widget.setMaximumHeight(target)
            self.history_widget.setVisible(not collapsed)
            return
        if not collapsed:
            self.history_widget.setVisible(True)
        self._history_anim.setStartValue(max(0, self.history_widget.height()))
        self._history_anim.setEndValue(target)
        self._history_anim.start()

    def _history_anim_done(self):
        if self._history_collapsed:
            self.history_widget.setMinimumHeight(0)
            self.history_widget.setMaximumHeight(0)
            self.history_widget.setVisible(False)
        else:
            self.history_widget.setFixedHeight(self._history_height)

    def _set_history_mode(self, mode):
        self.history_mode = mode
        for name, btn in self.history_tabs.items():
            btn.setChecked(name == mode)
        self._refresh_history_display()

    def _use_history_entry(self, mode, value):
        if mode == "recent":
            self._activate_tool(value, from_search=False)
        else:
            self.search_input.setText(value)
            self.search_input.setFocus()
            self.search_input.selectAll()

    def showEvent(self, event):
        super().showEvent(event)
        # 系统偶尔会按布局提示把窗口撑大，首次显示后再压回默认宽度（刚好三列）
        if not self._default_size_applied:
            self._default_size_applied = True
            self.resize(self._default_w, self._default_h)

    def minimumSizeHint(self):
        # 窗口管理器（尤其 macOS）拿最小尺寸提示来限制拖拽下限；布局本身要 562 宽，
        # 这里只报显式的最小尺寸，内容按 _adapt_narrow_layout 自适应
        return QSize(100, 180)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        # 宽度变了就把胶囊重新铺一遍：宽了多放几个，窄了少放几个
        if getattr(self, "_history_layout_timer", None) is not None:
            self._history_layout_timer.start()
        self._adapt_narrow_layout()

    def _adapt_narrow_layout(self):
        """窗口很窄时逐级收掉次要元素，保证能一路缩到 100px 宽。"""
        if getattr(self, "_narrow_adapting", False):
            return
        if not hasattr(self, "all_buttons"):
            return
        self._narrow_adapting = True
        try:
            width = self.width()
            # 极窄时把外边距和卡片内边距一起收掉，把宽度尽量让给按钮
            tight = width < 200
            margins = (6, 8, 6, 6) if tight else (18, 14, 18, 10)
            if self._main_layout.contentsMargins().left() != margins[0]:
                self._main_layout.setContentsMargins(*margins)
            card_margins = (8, 10, 8, 12) if tight else (14, 12, 14, 14)
            for section, _title, _names, _layout in self.sections:
                lay = section.layout()
                if lay is not None and lay.contentsMargins().left() != card_margins[0]:
                    lay.setContentsMargins(*card_margins)

            # 窗口左右边距 18*2 + 卡片内边距 14*2 + 卡片边框，剩下的是按钮可用宽度
            available = width - margins[0] - margins[2] - card_margins[0] - card_margins[2] - 2
            target = max(40, min(LAUNCHER_BTN_W, available))
            if target != self._launcher_btn_w:
                self._launcher_btn_w = target
                for btn in self.all_buttons.values():
                    btn.setFixedSize(target, LAUNCHER_BTN_H)
            # 按钮窄到放不下全名时改成省略号，别让文字硬裁一半
            elide = target < LAUNCHER_BTN_W
            for btn in self.all_buttons.values():
                full = btn.property("fullText") or btn.text()
                text = btn.fontMetrics().elidedText(full, Qt.ElideRight, target - 14) if elide else full
                if btn.text() != text:
                    btn.setText(text)

            # 底部栏放不下就按重要性依次收：IP / 检查更新 -> CPU、内存
            for label in (self.cpu_label, self.mem_label):
                label.setVisible(width >= 300)
            self._apply_stats_text()
            self.info_label.setVisible(width >= 430)
            # CPU + 内存 + 设置 + 检查更新 一起放得下（约 285px），到 300 就保留它
            self.update_btn.setVisible(width >= 300)
            self.settings_btn.setFixedWidth(
                min(getattr(self, "_settings_btn_w", 56), max(30, width - margins[0] - margins[2])))

            # 历史面板的表头（两个 tab + 全部）比 220 还宽，再窄就把它收起来
            self.history_widget.setVisible(width >= 220)
            for count_label in self._section_counts.values():
                count_label.setVisible(width >= 220)
        finally:
            self._narrow_adapting = False

    def _refresh_history_display(self):
        if self._history_refreshing:
            return
        self._history_refreshing = True
        try:
            for child in self.history_flow.findChildren(QWidget):
                child.hide()
                child.deleteLater()
            mode = self.history_mode
            items = self._history_items(mode)
            margins = self.history_widget.layout().contentsMargins()
            available = max(0, self.history_widget.contentsRect().width()
                            - margins.left() - margins.right())
            chip_h, gap, row_gap = 28, 6, 6
            x = y = 0
            rows = 1
            if not items:
                text = "打开工具后会出现在这里" if mode == "recent" else "确认搜索后保留记录，不记录输入过程"
                hint = QLabel(self.history_flow)
                hint.setText(text)
                hint.setFixedHeight(chip_h)
                hint.setFont(ui_font(10, 12))
                hint.setStyleSheet("color: #9AA7B8;")
                hint.move(0, 0)
                hint.show()
            else:
                for value in items:
                    btn = QPushButton(self.history_flow)
                    btn.setFont(ui_font(10, 12))
                    # 按文字自然宽度定尺寸，不截断也不设上限；一行放不下就换行，全部铺出来
                    natural = btn.fontMetrics().horizontalAdvance(value) + 26
                    width = natural if available <= 0 else min(natural, available)
                    width = max(40, width)
                    if x > 0 and x + width > available:
                        # 默认只铺一行，剩下的交给右上角「全部」下拉
                        btn.hide()
                        btn.deleteLater()
                        break
                    btn.setText(value.replace("&", "&&"))
                    btn.setFixedSize(width, chip_h)
                    btn.move(x, y)
                    btn.setProperty("historyValue", value)
                    btn.setToolTip(value + "\n" + ("点击打开工具" if mode == "recent" else "点击重新搜索") + " · 右键移除")
                    btn.setCursor(Qt.PointingHandCursor)
                    btn.setStyleSheet("""
                        QPushButton { background: #EDF3FC; border: 1px solid #DDE7F6;
                            border-radius: 14px; padding: 0 10px; color: #526A8C; }
                        QPushButton:hover { background: #F0F5FF; border-color: #1A73E8; color: #1A73E8; }
                    """)
                    btn.clicked.connect(lambda _checked, m=mode, v=value: self._use_history_entry(m, v))
                    btn.setContextMenuPolicy(Qt.CustomContextMenu)
                    btn.customContextMenuRequested.connect(
                        lambda pos, b=btn, m=mode, v=value: self._show_history_context(m, v, b.mapToGlobal(pos)))
                    btn.show()
                    x += width + gap
            flow_h = rows * chip_h + (rows - 1) * row_gap
            self.history_flow.setFixedHeight(flow_h)
            header_h = max(22, self.history_tabs["recent"].height())
            total = margins.top() + header_h + 6 + flow_h + margins.bottom()
            self._history_height = total
            if not getattr(self, "_history_collapsed", False):
                self.history_widget.setFixedHeight(total)
        finally:
            self._history_refreshing = False

    def _show_history_context(self, mode, value, position):
        menu = QMenu(self)
        menu.setStyleSheet("""
            QMenu { background: #FFFFFF; color: #33435A; border: 1px solid #DAE2ED;
                padding: 4px; font-size: 12px; }
            QMenu::item { padding: 7px 28px 7px 14px; }
            QMenu::item:selected { background: #EDF3FC; color: #1A73E8; }
        """)
        menu.addAction("从记录中移除").triggered.connect(lambda _checked: self._remove_history_entry(mode, value))
        menu.exec_(position)
        menu.deleteLater()

    def _remove_history_entry(self, mode, value):
        items = self._history_items(mode)
        if value in items:
            items.remove(value)
            self._save_launcher_history(mode)
            self._refresh_history_display()

    def _clear_history(self, mode):
        self._history_items(mode).clear()
        self._save_launcher_history(mode)
        self._refresh_history_display()

    def eventFilter(self, obj, event):
        if obj is getattr(self, "_scroll_area", None) and event.type() == QEvent.Resize:
            fade = getattr(self, "_bottom_fade", None)
            if fade is not None:
                fade.setGeometry(0, max(0, obj.height() - 26), obj.width(), 26)
                fade.raise_()
        elif obj is self.history_widget and event.type() == QEvent.Resize:
            self._refresh_history_display()
        elif event.type() == QEvent.KeyPress and obj in self.history_tabs.values():
            if self._switch_history_tab(obj, event):
                return True
        return super().eventFilter(obj, event)

    def _switch_history_tab(self, button, event):
        """Tab / Shift+Tab（以及左右方向键）在最近使用与搜索记录之间来回循环切换。
        循环会把焦点一直留在按钮上，所以用 Esc 交回搜索框，避免键盘出不去。"""
        modes = ("recent", "search")
        current = next((m for m, b in self.history_tabs.items() if b is button), None)
        if current is None:
            return False
        key = event.key()
        if key == Qt.Key_Escape:
            self.search_input.setFocus(Qt.OtherFocusReason)
            return True
        if key in (Qt.Key_Tab, Qt.Key_Backtab):
            step = -1 if (key == Qt.Key_Backtab or event.modifiers() & Qt.ShiftModifier) else 1
        elif key in (Qt.Key_Left, Qt.Key_Right):
            step = -1 if key == Qt.Key_Left else 1
        else:
            return False
        mode = modes[(modes.index(current) + step) % len(modes)]
        self._set_history_mode(mode)
        self.history_tabs[mode].setFocus(Qt.TabFocusReason)
        return True

    def apply_section_order(self):
        """按 self.section_order 重排首页分组，并持久化。"""
        by_title = {s[1].text(): s[0] for s in self.sections}
        for i in reversed(range(self.content_layout.count())):
            if self.content_layout.itemAt(i).widget() is not None:
                self.content_layout.takeAt(i)
        for pos, title in enumerate(self.section_order):
            self.content_layout.insertWidget(pos, by_title[title])
        save_section_order(self.section_order)

    def apply_tool_order(self):
        """按 self.tool_order 重排/跨类移动首页按钮，并持久化。"""
        # 先全部摘下来，再按新归属装回去，避免按钮同时挂在两个网格上
        for section, title_label, texts, grid in self.sections:
            for n in list(texts):
                b = self.all_buttons.get(n)
                if b is not None:
                    grid.removeWidget(b)
        for section, title_label, texts, grid in self.sections:
            names = self.tool_order.get(title_label.text(), list(texts))
            texts[:] = names
            self._layout_section_buttons(section, grid, names)
        save_tool_order(self.tool_order)

    def reset_section_order(self):
        self.section_order = [s[1].text() for s in self.sections]
        self.tool_order = {cat: list(names) for cat, names in self.default_tool_order.items()}
        self.apply_section_order()
        self.apply_tool_order()

    def show_section_order(self):
        if self.section_order_window is None:
            self.section_order_window = SectionOrderWindow(self)
        self.section_order_window.show()
        self.section_order_window.raise_()
        self.section_order_window.activateWindow()

    def show_settings(self, tab=None):
        if self.settings_window is None:
            self.settings_window = SettingsWindow(self)
        if tab:
            for index in range(self.settings_window.tabs.count()):
                if self.settings_window.tabs.tabText(index) == tab:
                    self.settings_window.tabs.setCurrentIndex(index)
                    break
        self.settings_window.show()
        self.settings_window.raise_()
        self.settings_window.activateWindow()

    def _open_cache_dir(self):
        """打开缓存目录。"""
        import subprocess
        cache_dir = os.path.join(os.path.expanduser("~"), ".personal_toolbox")
        os.makedirs(cache_dir, exist_ok=True)
        
        if sys.platform == "win32":
            os.startfile(cache_dir)
        elif sys.platform == "darwin":
            subprocess.call(["open", cache_dir])
        else:
            subprocess.call(["xdg-open", cache_dir])

    def copy_to_clipboard(self, text):
        clipboard = QApplication.clipboard()
        clipboard.setText(text)
        QMessageBox.information(self, "已复制", f"已复制到剪贴板:\n{text}", QMessageBox.Ok)

    def check_for_updates(self):
        if self._update_dialog is not None and self._update_dialog.isVisible():
            self._update_dialog.raise_()
            self._update_dialog.activateWindow()
            return
        if self.check_thread is not None and self.check_thread.isRunning():
            return
        self._update_parent = QApplication.activeWindow() or self
        self.update_btn.setEnabled(False)
        self.update_btn.setText("检查中...")
        self.check_thread = CheckUpdateThread(self)
        self.check_thread.result.connect(self._on_check_update_result)
        self.check_thread.finished.connect(self._update_check_finished)
        self.check_thread.start()

    def _update_check_finished(self):
        thread = self.sender()
        if self.check_thread is thread:
            self.check_thread = None
        thread.deleteLater()

    def _stop_update_check(self):
        if self.check_thread is not None:
            self.check_thread.wait()

    def _on_check_update_result(self, success, data, error):
        self.update_btn.setEnabled(True)
        self.update_btn.setText("检查更新")
        parent = self._update_parent if self._update_parent.isVisible() else self
        if not success:
            box = QMessageBox(QMessageBox.Warning, "检查更新", error, QMessageBox.Ok, parent)
            box.setTextFormat(Qt.PlainText)
            box.exec_()
            return
        if not self._is_newer_version(APP_VERSION, data['version']):
            url = update_package_url(data)
            if not url:
                QMessageBox.information(parent, "检查更新", f"当前已是最新版本 v{APP_VERSION}", QMessageBox.Ok)
                return
            self._latest_dialog = CurrentVersionDialog(data['version'], url, parent)
            self._latest_dialog.show()
            return
        self._download_update(data, parent)

    def _is_newer_version(self, current, remote):
        return update_version_parts(remote) > update_version_parts(current)

    def _download_update(self, data, parent):
        try:
            self._update_dialog = AppUpdateDialog(data, parent)
        except (OSError, ValueError) as exc:
            QMessageBox.warning(parent, "下载更新", str(exc), QMessageBox.Ok)
            return
        self._update_dialog.install_ready.connect(QApplication.instance().quit)
        self._update_dialog.show()


def move_mac_app(bundle, target):
    """把 .app 复制到「应用程序」目录，刷新启动服务，打开新位置并退出当前实例。"""
    staging = target + '.new'
    backup = target + '.old'
    for path in (staging, backup):
        if os.path.lexists(path):
            shutil.rmtree(path, ignore_errors=True)
    shutil.copytree(bundle, staging, symlinks=True)
    if os.path.lexists(target):
        os.replace(target, backup)
    os.replace(staging, target)
    lsregister = ('/System/Library/Frameworks/CoreServices.framework/Frameworks/'
                  'LaunchServices.framework/Support/lsregister')
    for command in ([lsregister, '-f', target], ['/usr/bin/open', '-n', target]):
        try:
            subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                             stderr=subprocess.DEVNULL, start_new_session=True)
        except OSError:
            pass
    shutil.rmtree(backup, ignore_errors=True)
    # 下载目录里的旧副本要等本进程退出后再删，否则会删到正在运行的包
    old = os.path.realpath(bundle)
    try:
        inside_downloads = os.path.commonpath((old, mac_downloads_dir())) == mac_downloads_dir()
    except ValueError:
        inside_downloads = False
    if inside_downloads and old != os.path.realpath(target):
        subprocess.Popen(['/bin/sh', '-c', 'sleep 3; rm -rf %s' % shlex.quote(old)],
                         stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                         stderr=subprocess.DEVNULL, start_new_session=True)
    QApplication.instance().quit()


def offer_mac_app_move(parent):
    """在「下载」或 Gatekeeper 虚拟路径下运行时，提示把应用移到「应用程序」文件夹。"""
    if platform.system() != 'Darwin' or not getattr(sys, 'frozen', False):
        return
    bundle = mac_app_bundle()
    if not bundle:
        return
    translocated = mac_app_translocated(bundle)
    current = bundle if translocated else os.path.realpath(bundle)
    if not translocated:
        try:
            if os.path.commonpath((current, mac_downloads_dir())) != mac_downloads_dir():
                return  # 已放在用户选定的位置，不再打扰
        except ValueError:
            return
    applications = mac_applications_dir()
    if not applications:
        return
    target = os.path.join(applications, 'Toolbox.app')
    if os.path.realpath(target) == current:
        return
    box = QMessageBox(parent)
    box.setWindowTitle('移动工具箱')
    box.setIcon(QMessageBox.Question)
    box.setText('工具箱正在「下载」文件夹中运行，是否移动到「应用程序」文件夹？')
    box.setInformativeText('移动后会出现在启动台和应用列表中，并自动打开新位置的应用，'
                           '以后更新也直接装到那里。')
    move_btn = box.addButton('移动到应用程序', QMessageBox.AcceptRole)
    box.addButton('稍后再说', QMessageBox.RejectRole)
    box.exec_()
    if box.clickedButton() is not move_btn:
        return
    try:
        move_mac_app(bundle, target)
    except (OSError, shutil.Error) as exc:
        QMessageBox.warning(parent, '移动失败',
                            '无法移动应用：%s\n可以手动把 Toolbox.app 拖到「应用程序」文件夹。' % exc)


class UpdateDownloadWorker(QThread):
    progress = pyqtSignal(int, int)
    retrying = pyqtSignal(int, str)
    unpacking = pyqtSignal()
    ready = pyqtSignal(str, str)
    failed = pyqtSignal(str)

    MAX_ATTEMPTS = 4          # R2 在国内偶发限速/断流，给几次断点续传的机会
    CHUNK = 128 * 1024

    def __init__(self, url, system, parent):
        super().__init__(parent)
        self.url = url
        self.system = system
        self.cancelled = threading.Event()
        self.directory = None

    def cancel(self):
        self.cancelled.set()

    def run(self):
        directory, delivered = None, False
        try:
            validate_update_url(self.url)
            directory = tempfile.mkdtemp(prefix='toolbox_update_')
            self.directory = directory
            archive_path = os.path.join(directory, 'update.zip')
            download_update_archive(self.url, archive_path, self.cancelled,
                                    self.progress, self.retrying)
            if self.cancelled.is_set():
                raise InterruptedError("已取消更新。")
            self.unpacking.emit()
            payload = extract_update_package(archive_path, directory, self.system, self.cancelled)
            os.remove(archive_path)
            if self.cancelled.is_set():
                raise InterruptedError("已取消更新。")
            delivered = True
            self.ready.emit(directory, payload)
        except InterruptedError:
            pass
        except Exception as exc:
            if not self.cancelled.is_set():
                self.failed.emit("下载或解压失败：" + str(exc)[:400])
        finally:
            if directory is not None and not delivered:
                shutil.rmtree(directory, ignore_errors=True)


def download_update_archive(url, archive_path, cancelled, progress, retrying):
    """把更新包下到本地，带断点续传重试。

    单个连接在国内访问 r2.dev 时会被限速甚至直接断流（实测同一地址有时 3 MB/s、
    有时 70 KB/s 卡死），所以断了就带着 Range 从断点续传，最多重试 MAX_ATTEMPTS 次。
    """
    limit = 1024 ** 3
    received, total, attempt = 0, 0, 0
    while attempt < UpdateDownloadWorker.MAX_ATTEMPTS:
        attempt += 1
        try:
            request = urllib.request.Request(url, headers={
                'User-Agent': 'Mozilla/5.0', 'Accept': 'application/zip, application/octet-stream'})
            if received:
                request.add_header('Range', 'bytes=%d-' % received)
            opener = urllib.request.build_opener(
                UpdateRedirectHandler(), urllib.request.HTTPSHandler(context=https_context()))
            with opener.open(request, timeout=30) as response:
                validate_update_url(response.geturl())
                if received and response.getcode() != 206:
                    received = 0  # 服务器不认断点，只能整包重来
                length = int(response.headers.get('Content-Length', '0') or 0)
                total = received + length if length else 0
                if total < 0 or total > limit:
                    raise ValueError("更新包大小超出 1 GB 限制。")
                progress.emit(received, total)
                with open(archive_path, 'ab' if received else 'wb') as output:
                    last_progress = time.monotonic()
                    while True:
                        if cancelled.is_set():
                            raise InterruptedError("已取消更新。")
                        chunk = response.read(UpdateDownloadWorker.CHUNK)
                        if not chunk:
                            break
                        received += len(chunk)
                        if received > limit:
                            raise ValueError("更新包大小超出 1 GB 限制。")
                        output.write(chunk)
                        if time.monotonic() - last_progress >= 0.1:
                            progress.emit(received, total)
                            last_progress = time.monotonic()
                if not total or received < total:
                    raise urllib.error.URLError('下载连接提前中断')
            progress.emit(received, total)
            return received
        except (InterruptedError, ValueError):
            raise
        except Exception as exc:            # 网络类异常：留着已下的部分，下一轮续传
            if attempt >= UpdateDownloadWorker.MAX_ATTEMPTS:
                raise urllib.error.URLError(
                    '%s（已自动重试 %d 次，可用弹窗里的「手动下载」链接直接下）' % (exc, attempt))
            retrying.emit(attempt, str(exc)[:120])
            time.sleep(min(2 ** attempt, 8))
    raise urllib.error.URLError('下载失败，可用弹窗里的「手动下载」链接直接下')


def start_update_installer(directory, payload, target, shortcut, system):
    token = uuid.uuid4().hex
    parent = os.path.dirname(target)
    incoming = os.path.join(parent, '.toolbox-update-' + token + ('.exe' if system == 'Windows' else '.app'))
    backup = os.path.join(parent, '.toolbox-backup-' + token + ('.exe' if system == 'Windows' else '.app'))
    ready = os.path.join(directory, 'installer.ready')
    error = os.path.join(directory, 'installer.error')
    old_command = autostart_programs()
    env = os.environ.copy()
    env['PYINSTALLER_RESET_ENVIRONMENT'] = '1'
    if system == 'Windows':
        # 安装脚本只用 .NET API：个别 Windows 机器上 PowerShell 的模块加载异常，
        # Get-FileHash / Start-Process / Remove-Item 这些 cmdlet 会直接「无法识别」。
        env['PERSONAL_TOOLBOX_SOURCE'] = payload
        env['PERSONAL_TOOLBOX_TARGET'] = target
        env['PERSONAL_TOOLBOX_INCOMING'] = incoming
        env['PERSONAL_TOOLBOX_BACKUP'] = backup
        env['PERSONAL_TOOLBOX_SHORTCUT'] = shortcut or ''
        env['PERSONAL_TOOLBOX_READY'] = ready
        env['PERSONAL_TOOLBOX_ERROR'] = error
        env['PERSONAL_TOOLBOX_DIRECTORY'] = directory
        env['PERSONAL_TOOLBOX_SHA256'] = file_sha256(payload)
        env['PERSONAL_TOOLBOX_OLD_PROGRAM'] = old_command[0]
        env['PERSONAL_TOOLBOX_OLD_ARGUMENTS'] = subprocess.list2cmdline(old_command[1:])
        env['PERSONAL_TOOLBOX_PROCESS_ID'] = str(os.getpid())
        script = r'''
$ErrorActionPreference = 'Stop'
$source = $env:PERSONAL_TOOLBOX_SOURCE
$target = $env:PERSONAL_TOOLBOX_TARGET
$incoming = $env:PERSONAL_TOOLBOX_INCOMING
$backup = $env:PERSONAL_TOOLBOX_BACKUP
$shortcut = $env:PERSONAL_TOOLBOX_SHORTCUT
$readyFile = $env:PERSONAL_TOOLBOX_READY
$errorFile = $env:PERSONAL_TOOLBOX_ERROR
$workDirectory = $env:PERSONAL_TOOLBOX_DIRECTORY
$expectedHash = $env:PERSONAL_TOOLBOX_SHA256
$oldProgram = $env:PERSONAL_TOOLBOX_OLD_PROGRAM
$oldArguments = $env:PERSONAL_TOOLBOX_OLD_ARGUMENTS
$oldProcessId = [int]$env:PERSONAL_TOOLBOX_PROCESS_ID

$prepared = $false
$replaced = $false
$successful = $false
$previousProcess = $null
$startedProcess = $null

# 只用 .NET API，不调用任何 cmdlet：个别机器上 PowerShell 模块加载异常，
# Get-FileHash / Start-Process / Remove-Item 之类会直接报「无法识别」。
function Get-FileSha256([string]$path) {
    $sha = [Security.Cryptography.SHA256]::Create()
    try {
        $stream = [IO.File]::OpenRead($path)
        try {
            return [BitConverter]::ToString($sha.ComputeHash($stream)).Replace('-', '')
        } finally {
            $stream.Dispose()
        }
    } finally {
        $sha.Dispose()
    }
}

function Start-Program([string]$path, [string]$arguments) {
    $info = [Diagnostics.ProcessStartInfo]::new()
    $info.FileName = $path
    if ($arguments) { $info.Arguments = $arguments }
    $info.UseShellExecute = $true
    return [Diagnostics.Process]::Start($info)
}

function Show-Message([string]$text, [string]$caption) {
    try {
        [void][Reflection.Assembly]::LoadWithPartialName('System.Windows.Forms')
        [void][Windows.Forms.MessageBox]::Show($text, $caption)
    } catch {
    }
}

try {
    if ([IO.Directory]::Exists($target)) { throw '安装位置被同名文件夹占用。' }
    [void][IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($target))
    [IO.File]::Copy($source, $incoming, $false)
    if ((Get-FileSha256 $incoming) -ne $expectedHash) {
        throw '安装文件复制校验失败。'
    }
    try { $previousProcess = [Diagnostics.Process]::GetProcessById($oldProcessId) } catch {}
    [IO.File]::WriteAllText($readyFile, 'ready')
    $prepared = $true
    if ($null -ne $previousProcess -and -not $previousProcess.WaitForExit(60000)) {
        throw '旧版本未能退出，更新已停止。'
    }
    $deadline = [DateTime]::UtcNow.AddSeconds(30)
    while ($true) {
        try {
            if ([IO.File]::Exists($target)) {
                [IO.File]::Replace($incoming, $target, $backup)
            } else {
                [IO.File]::Move($incoming, $target)
            }
            $replaced = $true
            break
        } catch [IO.IOException] {
            $code = $_.Exception.GetBaseException().HResult -band 65535
            if ($code -notin @(32, 33) -or [DateTime]::UtcNow -ge $deadline) { throw }
            [Threading.Thread]::Sleep(200)
        }
    }
    $startedProcess = Start-Program $target ''
    $deadline = [DateTime]::UtcNow.AddSeconds(30)
    $processName = [IO.Path]::GetFileNameWithoutExtension($target)
    while ($true) {
        $windowSeen = $false
        $startupFailed = $false
        foreach ($candidate in [Diagnostics.Process]::GetProcessesByName($processName)) {
            try {
                if ($candidate.MainWindowHandle -ne 0 -and $candidate.MainWindowTitle -like '系统工具箱*') {
                    if ($candidate.MainWindowTitle -like '*启动失败*') {
                        $startupFailed = $true
                    } else {
                        $windowSeen = $true
                    }
                }
            } catch {
            }
        }
        if ($startupFailed) { throw '新版本报告启动失败。' }
        if ($windowSeen) { break }
        if ($null -ne $startedProcess -and $startedProcess.HasExited) { throw '新版本未能启动。' }
        if ([DateTime]::UtcNow -ge $deadline) { throw '新版本未能显示主窗口。' }
        [Threading.Thread]::Sleep(200)
    }
    $shortcutWarning = ''
    if ($shortcut) {
        try {
            $shellType = [Type]::GetTypeFromProgID('WScript.Shell')
            if ($null -eq $shellType) { throw 'WScript.Shell 不可用。' }
            $shell = [Activator]::CreateInstance($shellType)
            $link = $shell.CreateShortcut($shortcut)
            $link.TargetPath = $target
            $link.Arguments = ''
            $link.WindowStyle = 1
            $link.WorkingDirectory = [IO.Path]::GetDirectoryName($target)
            $link.IconLocation = $target + ',0'
            $link.Description = '系统工具箱'
            $link.Save()
        } catch {
            $shortcutWarning = '新版已安装，但桌面快捷方式创建失败。应用位置：' + $target
        }
    }
    $successful = $true
    try { if ([IO.File]::Exists($backup)) { [IO.File]::Delete($backup) } } catch {}
    if ($shortcutWarning) {
        Show-Message $shortcutWarning '工具箱更新'
    }
} catch {
    $message = $_.Exception.Message
    if ($replaced) {
        try {
            if ($null -ne $startedProcess -and -not $startedProcess.HasExited) {
                $killer = [IO.Path]::Combine($env:SystemRoot, 'System32', 'taskkill.exe')
                $killInfo = [Diagnostics.ProcessStartInfo]::new()
                $killInfo.FileName = $killer
                $killInfo.Arguments = '/PID ' + $startedProcess.Id + ' /T /F'
                $killInfo.UseShellExecute = $false
                $killInfo.CreateNoWindow = $true
                $null = [Diagnostics.Process]::Start($killInfo).WaitForExit(5000)
            }
            $deadline = [DateTime]::UtcNow.AddSeconds(30)
            while ($true) {
                try {
                    if ([IO.File]::Exists($backup)) {
                        [IO.File]::Replace($backup, $target, [NullString]::Value)
                    } elseif ([IO.File]::Exists($target)) {
                        [IO.File]::Delete($target)
                    }
                    break
                } catch [IO.IOException] {
                    $code = $_.Exception.GetBaseException().HResult -band 65535
                    if ($code -notin @(32, 33) -or [DateTime]::UtcNow -ge $deadline) { throw }
                    [Threading.Thread]::Sleep(200)
                }
            }
        } catch {
            $message += "`n恢复旧版本失败：" + $_.Exception.Message + "`n请保留备份：" + $backup
        }
    }
    [IO.File]::WriteAllText($errorFile, $message, [Text.UTF8Encoding]::new($false))
    if ($prepared) {
        Show-Message ('更新失败：' + $message) '工具箱更新失败'
        if ($null -ne $previousProcess -and $previousProcess.HasExited) {
            try {
                $null = Start-Program $oldProgram $oldArguments
            } catch {
            }
        }
    }
} finally {
    if ([IO.File]::Exists($incoming)) {
        try { [IO.File]::Delete($incoming) } catch {}
    }
    if ($successful) {
        try { [IO.Directory]::Delete($workDirectory, $true) } catch {}
    }
}
'''
        encoded = base64.b64encode(script.encode('utf-16-le')).decode('ascii')
        command = [os.path.join(os.environ['SystemRoot'], 'System32', 'WindowsPowerShell',
                               'v1.0', 'powershell.exe'), '-NoProfile', '-NonInteractive', '-EncodedCommand', encoded]
        # Windows PowerShell 在 DETACHED_PROCESS 下可能直接退出而不执行命令。
        kwargs = {'creationflags': subprocess.CREATE_NO_WINDOW | subprocess.CREATE_NEW_PROCESS_GROUP}
    else:
        values = {'source': payload, 'target': target, 'incoming': incoming, 'backup': backup,
                  'ready': ready, 'error': error, 'directory': directory}
        assignments = '\n'.join(key + '=' + shlex.quote(value) for key, value in values.items())
        script = assignments + '\nold_pid=' + str(os.getpid()) + '\n' + r'''
prepared=0
replaced=0
had_old=0
fail() {
    message="$1"
    if [ "$replaced" = 1 ]; then
        if [ "$had_old" = 1 ]; then
            /bin/rm -rf "$target"
            /bin/mv "$backup" "$target" || message="$message 旧版备份仍在：$backup"
        else
            /bin/rm -rf "$target"
        fi
    fi
    /bin/rm -rf "$incoming"
    printf '%s' "$message" > "$error"
    if [ "$prepared" = 1 ]; then
        /usr/bin/osascript -e 'on run argv
            display alert "工具箱更新失败" message (item 1 of argv)
        end run' "$message"
''' + '        if ! /bin/kill -0 "$old_pid" 2>/dev/null; then\n            ' + ' '.join(shlex.quote(arg) for arg in old_command) + r'''
        fi
    fi
    exit 1
}
/bin/mkdir -p "$(/usr/bin/dirname "$target")" || fail '无法创建安装目录。'
/usr/bin/ditto "$source" "$incoming" || fail '无法复制新版应用，请检查安装目录权限。'
printf '%s' ready > "$ready" || fail '无法通知应用准备完成。'
prepared=1
count=0
while /bin/kill -0 "$old_pid" 2>/dev/null; do
    count=$((count + 1))
    [ "$count" -le 300 ] || fail '旧版本未能退出，更新已停止。'
    /bin/sleep 0.2
done
if [ -e "$target" ]; then
    /bin/mv "$target" "$backup" || fail '无法备份旧版本。'
    had_old=1
fi
replaced=1
/bin/mv "$incoming" "$target" || fail '无法安装新版本。'
/usr/bin/open -n "$target" || fail '新版本未能启动。'
/bin/rm -rf "$backup" "$directory"
'''
        script_path = os.path.join(directory, 'install.sh')
        with open(script_path, 'w', encoding='utf-8', newline='\n') as file:
            file.write(script)
        command, kwargs = ['/bin/sh', script_path], {'start_new_session': True}
    if system == 'Windows' and getattr(sys, 'frozen', False):
        ctypes.windll.kernel32.SetDllDirectoryW(None)
    try:
        process = subprocess.Popen(command, env=env, stdin=subprocess.DEVNULL,
                                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, **kwargs)
    finally:
        if system == 'Windows' and getattr(sys, 'frozen', False):
            ctypes.windll.kernel32.SetDllDirectoryW(sys._MEIPASS)
    return process, ready, error


def _download_link_row(html, url):
    """弹窗里「点开就下载」的一行：蓝色外链 + 复制按钮。返回 (布局, 链接标签, 复制按钮)。"""
    row = QHBoxLayout()
    row.setSpacing(8)
    link = QLabel(html)
    link.setTextFormat(Qt.RichText)
    link.setOpenExternalLinks(True)
    link.setTextInteractionFlags(Qt.TextBrowserInteraction)
    link.setWordWrap(True)
    link.setToolTip(url)
    link.setStyleSheet('font-size: 12px; color: #667085;')
    row.addWidget(link, 1)
    copy_btn = QPushButton('复制链接')
    copy_btn.setStyleSheet(_secondary_btn())
    copy_btn.setToolTip('把下载地址复制到剪贴板，方便在浏览器里打开')

    def _copy():
        QApplication.clipboard().setText(url)
        copy_btn.setText('已复制')
        QTimer.singleShot(1200, lambda: copy_btn.setText('复制链接'))

    copy_btn.clicked.connect(_copy)
    row.addWidget(copy_btn)
    return row, link, copy_btn


def _update_package_name():
    return 'Windows 安装包' if platform.system() == 'Windows' else 'macOS 安装包'


def update_package_url(data):
    """取当前平台对应的安装包地址；没有或不合规就返回空串。"""
    url = data.get('win_url' if platform.system() == 'Windows' else 'mac_url', '')
    try:
        validate_update_url(url)
    except ValueError:
        return ''
    return url


class CurrentVersionDialog(QDialog):
    """已是最新版本时的提示窗：顺手给出这一版的下载地址，换机、包损坏、留备份都用得上。"""

    def __init__(self, version, url, parent):
        super().__init__(parent)
        self.url = url
        self.setWindowTitle('检查更新')
        self.setWindowModality(Qt.ApplicationModal)
        self.resize(520, 200)
        self.setStyleSheet('QDialog { background: #F6F8FC; } QLabel { color: #344054; }')
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 22, 24, 22)
        layout.setSpacing(12)
        title = QLabel('已是最新版本 v' + version)
        title.setFont(ui_font(18, 22, True))
        title.setTextFormat(Qt.PlainText)
        layout.addWidget(title)
        subtitle = QLabel('当前版本 v%s · 已安装的就是最新发布包' % APP_VERSION)
        subtitle.setStyleSheet('color: #667085; font-size: 12px;')
        layout.addWidget(subtitle)
        html = '需要重新安装或换台机器？<a href="%s">下载 v%s %s</a>' % (url, version, _update_package_name())
        row, self.download_link, self.copy_link_btn = _download_link_row(html, url)
        layout.addLayout(row)
        tip = QLabel('下载得到的是与当前版本完全一致的安装包，可解压后直接替换旧版。')
        tip.setWordWrap(True)
        tip.setStyleSheet('color: #667085; font-size: 12px;')
        layout.addWidget(tip)
        layout.addStretch()
        buttons = QHBoxLayout()
        buttons.addStretch()
        self.close_btn = QPushButton('关闭')
        self.close_btn.setStyleSheet(_primary_btn())
        self.close_btn.clicked.connect(self.accept)
        buttons.addWidget(self.close_btn)
        layout.addLayout(buttons)


class AppUpdateDialog(QDialog):
    install_ready = pyqtSignal()

    def __init__(self, data, parent):
        super().__init__(parent)
        self.system = platform.system()
        self.target = update_install_target(self.system)
        self.url = data.get('win_url' if self.system == 'Windows' else 'mac_url', '')
        validate_update_url(self.url)
        self._phase = 'idle'
        self._worker = None
        self._directory = None
        self._helper = None
        self.setWindowTitle('应用内更新')
        self.setWindowModality(Qt.ApplicationModal)
        self.resize(590, 475)
        self.setStyleSheet('QDialog { background: #F6F8FC; } QLabel { color: #344054; }')
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 22, 24, 22)
        layout.setSpacing(12)
        title = QLabel('发现新版本 v' + data['version'])
        title.setFont(ui_font(18, 22, True))
        title.setTextFormat(Qt.PlainText)
        layout.addWidget(title)
        layout.addWidget(QLabel('当前版本 v' + APP_VERSION + ' · 在应用内下载、解压并安装'))
        changelog = QPlainTextEdit()
        changelog.setReadOnly(True)
        changelog.setPlainText(data.get('changelog') or '此版本未提供更新说明。')
        changelog.setMaximumHeight(140)
        changelog.setStyleSheet('QPlainTextEdit { background: white; border: 1px solid #E1E7EF; border-radius: 8px; padding: 10px; }')
        layout.addWidget(changelog)
        # 应用内下载偶尔会被网络/系统策略拦掉，这里给一条能直接粘到浏览器的下载地址
        html = '应用内下载失败？<a href="%s">手动下载 v%s %s</a>' % (
            self.url, data['version'], _update_package_name())
        link_row, self.download_link, self.copy_link_btn = _download_link_row(html, self.url)
        layout.addLayout(link_row)
        layout.addWidget(QLabel('安装位置（下次更新覆盖同一位置）'))
        location_row = QHBoxLayout()
        self.location = QLineEdit(self.target)
        self.location.setReadOnly(True)
        self.location.setToolTip(self.target)
        location_row.addWidget(self.location, 1)
        self.choose_btn = QPushButton('更改位置')
        self.choose_btn.setStyleSheet(_secondary_btn())
        self.choose_btn.clicked.connect(self._choose_location)
        location_row.addWidget(self.choose_btn)
        layout.addLayout(location_row)
        self.shortcut = QCheckBox('创建 / 更新桌面快捷方式')
        self.shortcut.setChecked(True)
        self.shortcut.setVisible(self.system == 'Windows')
        layout.addWidget(self.shortcut)
        note = ('下载完成后自动解压，退出旧版并启动新版；安装失败时保留或恢复旧版本。'
                if getattr(sys, 'frozen', False) else
                '当前为源码运行：发布包可能不含本地未发布功能，Python 和源码不会被覆盖；完成后退出源码运行并启动安装版。')
        if self.system == 'Darwin':
            note += '\n安装的是完整 Toolbox.app，无需手动解压；已有同名工具箱会被替换。'
        hint = QLabel(note)
        hint.setWordWrap(True)
        hint.setStyleSheet('color: #667085; font-size: 12px;')
        layout.addWidget(hint)
        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        self.progress_bar.hide()
        self.progress_bar.setStyleSheet('QProgressBar { border: 1px solid #E1E7EF; border-radius: 5px; background: white; text-align: center; height: 18px; } QProgressBar::chunk { background: #6688D9; border-radius: 4px; }')
        layout.addWidget(self.progress_bar)
        self.status = QLabel('下载过程中可取消，现有应用与个人设置不会受到影响。')
        self.status.setTextFormat(Qt.PlainText)
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        layout.addStretch()
        buttons = QHBoxLayout()
        buttons.addStretch()
        self.cancel_btn = QPushButton('暂不更新')
        self.cancel_btn.setStyleSheet(_secondary_btn())
        self.cancel_btn.clicked.connect(self.reject)
        buttons.addWidget(self.cancel_btn)
        self.start_btn = QPushButton('下载并更新')
        self.start_btn.setStyleSheet(_primary_btn())
        self.start_btn.clicked.connect(self._start)
        buttons.addWidget(self.start_btn)
        layout.addLayout(buttons)
        self._installer_timer = QTimer(self)
        self._installer_timer.setInterval(80)
        self._installer_timer.timeout.connect(self._poll_installer)
        QApplication.instance().aboutToQuit.connect(self.stop)

    def _choose_location(self):
        directory = QFileDialog.getExistingDirectory(self, '选择应用安装目录', os.path.dirname(self.target))
        if directory:
            self.target = os.path.join(directory, 'Toolbox.exe' if self.system == 'Windows' else 'Toolbox.app')
            self.location.setText(self.target)
            self.location.setToolTip(self.target)
            if self.system == 'Darwin':
                save_update_target(self.target)  # 记住位置，下次更新直接装回这里

    def _start(self):
        if self._worker is not None or self._phase != 'idle':
            return
        if self.system == 'Darwin':
            save_update_target(self.target)
        try:
            if self.system == 'Windows':
                if os.path.isdir(self.target):
                    raise ValueError('安装位置被同名文件夹占用，请更改位置。')
                if (not getattr(sys, 'frozen', False) and os.path.normcase(os.path.realpath(self.target))
                        == os.path.normcase(os.path.realpath(sys.executable))):
                    raise ValueError('不能覆盖正在使用的 Python 解释器，请更改位置。')
            elif os.path.lexists(self.target):
                with open(os.path.join(self.target, 'Contents', 'Info.plist'), 'rb') as file:
                    info = plistlib.load(file)
                if not isinstance(info, dict) or info.get('CFBundleIdentifier') != 'com.jimmy.personal_tool':
                    raise ValueError('安装位置已有同名的其他应用，请更改位置。')
        except (OSError, ValueError, plistlib.InvalidFileException) as exc:
            self.status.setText('无法安装：' + str(exc))
            return
        self._phase = 'downloading'
        self.start_btn.setText('下载中…')
        self.start_btn.setEnabled(False)
        self.choose_btn.setEnabled(False)
        self.shortcut.setEnabled(False)
        self.cancel_btn.setText('取消下载')
        self.status.setText('正在连接下载服务器…')
        self.progress_bar.show()
        self.progress_bar.setRange(0, 0)
        self._worker = UpdateDownloadWorker(self.url, self.system, self)
        self._worker.progress.connect(self._download_progress)
        self._worker.retrying.connect(self._download_retrying)
        self._worker.unpacking.connect(self._unpacking)
        self._worker.ready.connect(self._download_ready)
        self._worker.failed.connect(self._failed)
        self._worker.finished.connect(self._worker_finished)
        self._worker.start()

    def _download_progress(self, received, total):
        if self._phase != 'downloading':
            return
        self.progress_bar.setRange(0, 100 if total else 0)
        if total:
            self.progress_bar.setValue(received * 100 // total)
        self.status.setText('正在下载：%.1f MB%s' % (received / 1024 ** 2,
                            ' / %.1f MB' % (total / 1024 ** 2) if total else ''))

    def _download_retrying(self, attempt, error):
        if self._phase != 'downloading':
            return
        self.status.setText('网络中断（%s），正在续传重试第 %d 次…' % (error, attempt))

    def _unpacking(self):
        if self._phase == 'downloading':
            self.progress_bar.setRange(0, 0)
            self.status.setText('正在校验并解压更新包…')

    def _download_ready(self, directory, payload):
        if self._phase == 'cancelling':
            shutil.rmtree(directory, ignore_errors=True)
            return
        self._directory = directory
        self._phase = 'installing'
        self.start_btn.setText('安装中…')
        self.cancel_btn.setEnabled(False)
        self.status.setText('已解压，正在准备替换…完成后自动重启。')
        shortcut = ''
        if self.system == 'Windows' and self.shortcut.isChecked():
            shortcut = os.path.join(QStandardPaths.writableLocation(QStandardPaths.DesktopLocation), '系统工具箱.lnk')
        try:
            self._helper, self._ready_file, self._error_file = start_update_installer(
                directory, payload, self.target, shortcut, self.system)
            self._installer_timer.start()
        except OSError as exc:
            self._failed('无法启动更新程序：' + str(exc))
            self._discard_download()

    def _poll_installer(self):
        if os.path.isfile(self._error_file):
            if self._helper.poll() is None:
                return
            with open(self._error_file, 'r', encoding='utf-8') as file:
                message = file.read(1000)
            self._installer_timer.stop()
            self._failed('安装失败，旧版本未被修改：' + message)
            self._discard_download()
        elif os.path.isfile(self._ready_file):
            self._installer_timer.stop()
            self.status.setText('准备完成，正在退出旧版并启动新版…')
            self.install_ready.emit()
        elif self._helper.poll() is not None:
            self._installer_timer.stop()
            self._failed('更新程序未能启动，旧版本未被修改。请检查系统权限后重试。')
            self._discard_download()

    def _discard_download(self):
        if self._directory is not None:
            shutil.rmtree(self._directory, ignore_errors=True)
            self._directory = None

    def _failed(self, message):
        self._phase = 'idle'
        self.status.setText(message)
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        self.cancel_btn.setEnabled(True)
        self.cancel_btn.setText('关闭')
        self.start_btn.setText('重试更新')
        self.start_btn.setEnabled(self._worker is None)
        self.choose_btn.setEnabled(True)
        self.shortcut.setEnabled(True)

    def _worker_finished(self):
        worker, self._worker = self._worker, None
        worker.deleteLater()
        if self._phase == 'cancelling':
            self._phase = 'idle'
            super().reject()
        elif self._phase == 'idle':
            self.start_btn.setEnabled(True)

    def reject(self):
        if self._phase == 'installing':
            return
        if self._worker is not None:
            self._phase = 'cancelling'
            self._worker.cancel()
            self.cancel_btn.setEnabled(False)
            self.status.setText('正在取消并清理临时文件…')
            return
        super().reject()

    def closeEvent(self, event):
        if self._phase == 'installing' or self._worker is not None:
            event.ignore()
            self.reject()
            return
        super().closeEvent(event)

    def stop(self):
        self._installer_timer.stop()
        if self._worker is not None:
            self._worker.cancel()
            self._worker.wait()
        if self._phase != 'installing':
            self._discard_download()
            if self._worker is not None and self._worker.directory is not None:
                shutil.rmtree(self._worker.directory, ignore_errors=True)


class CheckUpdateThread(QThread):
    """后台检查更新线程"""
    result = pyqtSignal(bool, dict, str)
    
    def run(self):
        try:
            # Gitee 接口挂掉时自动换 GitHub 接口 / 原文地址，单源不稳（会被 RST）
            data = fetch_version_data()
            update_version_parts(data.get('version'))
            if not isinstance(data.get('changelog', ''), str):
                raise ValueError('更新说明格式无效。')
            self.result.emit(True, data, "")
        except UpdateFetchError as e:
            print(f"[Update] all sources failed: {e}")
            self.result.emit(False, {}, str(e))
        except urllib.error.URLError as e:
            print(f"[Update] URLError: {e}")
            self.result.emit(False, {}, f"无法连接到更新服务器：\n{e}")
        except Exception as e:
            import traceback
            print(f"[Update] Error: {type(e).__name__}: {e}")
            traceback.print_exc()
            self.result.emit(False, {}, f"检查更新时出错：\n{e}")


def _awake_pid_file():
    return os.path.join(os.path.expanduser("~"), ".personal_toolbox", "awake.pid")


def record_awake_process(proc):
    """记下防休眠进程的 pid：应用被强杀时它可能变成孤儿，下次启动好清理。"""
    if platform.system() != "Darwin" or proc is None:
        return
    try:
        with open(_awake_pid_file(), "w", encoding="utf-8") as handle:
            handle.write(str(proc.pid))
    except OSError:
        pass


def forget_awake_process():
    try:
        os.remove(_awake_pid_file())
    except OSError:
        pass


def cleanup_stale_awake():
    """清掉上一次遗留的 caffeinate（应用被 kill -9 后它会继续按住不休眠）。"""
    if platform.system() != "Darwin":
        return False
    try:
        with open(_awake_pid_file(), encoding="utf-8") as handle:
            pid = int((handle.read() or "0").strip() or 0)
    except (OSError, ValueError):
        return False
    forget_awake_process()
    if pid <= 0:
        return False
    try:
        out = subprocess.run(["ps", "-p", str(pid), "-o", "comm="],
                             capture_output=True, text=True, timeout=2).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return False
    if "caffeinate" not in out:
        return False          # pid 已被别的进程复用，别误杀
    try:
        os.kill(pid, 9)
        return True
    except OSError:
        return False


def startup_log_path():
    """启动日志：统一保存到用户缓存目录。"""
    folder = os.path.join(os.path.expanduser("~"), ".personal_toolbox")
    path = os.path.join(folder, "startup.log")
    try:
        os.makedirs(folder, exist_ok=True)
        with open(path, "a", encoding="utf-8"):
            pass
        return path
    except OSError:
        return None


def write_startup_log(text, reset=False):
    path = startup_log_path()
    if not path:
        return
    try:
        with open(path, "w" if reset else "a", encoding="utf-8") as f:
            f.write(text.rstrip() + "\n")
    except OSError:
        pass


def fatal_dialog(text):
    """启动失败时弹出看得见的提示；Qt 建不起来就用 Win32 弹窗兜底。"""
    try:
        # QMessageBox 之前必须有 QApplication，否则 Qt 直接 abort()：那是 C++ 层的崩溃，
        # Python 的 except 抓不到，只会留下一份崩溃报告。引用必须握住，临时对象一析构就又没了。
        _app_keepalive = QApplication.instance() or QApplication(sys.argv[:1])
        QMessageBox.critical(None, "系统工具箱启动失败", text)
        return
    except Exception:
        pass
    try:
        import ctypes
        ctypes.windll.user32.MessageBoxW(0, text, "系统工具箱启动失败", 0x10)
    except Exception:
        print(text, file=sys.stderr)


if __name__ == "__main__":
    write_startup_log(
        "[%s] 启动 pid=%d frozen=%s exe=%s cwd=%s"
        % (datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"), os.getpid(),
           getattr(sys, "frozen", False), sys.executable, os.getcwd()),
        reset=True)
    # Qt 初始化失败时是在 C++ 层直接 abort，Python 的 try 捕不到；
    # faulthandler 能把这类原生崩溃的栈写进同一个日志。
    crash_file = None
    log_path = startup_log_path()
    if log_path:
        try:
            crash_file = open(log_path, "a", encoding="utf-8")
            faulthandler.enable(file=crash_file, all_threads=True)
        except OSError:
            crash_file = None
    # PyQt 在「槽函数里抛出没被捕获的异常」时是直接 abort，进程只留一份崩溃报告，
    # 看不到 Python 的报错原文。挂一个只负责落盘的钩子，把 traceback 写进 startup.log。
    def _log_uncaught(exc_type, exc, tb):
        try:
            write_startup_log("未捕获异常：\n"
                              + "".join(traceback.format_exception(exc_type, exc, tb)))
        except Exception:
            pass
        sys.__excepthook__(exc_type, exc, tb)

    sys.excepthook = _log_uncaught
    if hasattr(threading, "excepthook"):
        def _log_uncaught_thread(args):
            _log_uncaught(args.exc_type, args.exc_value, args.exc_traceback)
        threading.excepthook = _log_uncaught_thread

    # 防止多开：用 QLockFile 锁定用户目录下的锁文件，进程退出自动释放。
    lock_dir = os.path.join(os.path.expanduser("~"), ".personal_toolbox")

    # PyQt5 5.5 起，槽函数 / 重写的虚函数里漏出去的异常会直接 qFatal 结束进程，
    # 用户看到的就是「窗口闪一下就没了」。装一个钩子先把栈写进 startup.log，
    # 即便进程随后被 abort，也能知道死在哪一行。
    def _log_uncaught(exc_type, exc_value, exc_tb):
        try:
            write_startup_log("未捕获异常（进程可能即将退出）：\n"
                              + "".join(traceback.format_exception(exc_type, exc_value, exc_tb)[-6:]))
        except Exception:
            pass
        sys.__excepthook__(exc_type, exc_value, exc_tb)

    sys.excepthook = _log_uncaught
    threading.excepthook = lambda args: _log_uncaught(
        args.exc_type, args.exc_value, args.exc_traceback)

    os.makedirs(lock_dir, exist_ok=True)
    lock_file = QLockFile(os.path.join(lock_dir, "app.lock"))
    if not lock_file.tryLock(0):
        write_startup_log("检测到已有实例运行，退出")
        fatal_dialog("应用已在运行中，请勿重复打开。")
        sys.exit(1)
    try:
        app = QApplication(sys.argv)
        app.setWindowIcon(app_icon())
        # ===== 临时 OCR 测试模式（验证冻结环境下 onnxruntime 能否正常加载推理）=====
        if "--test-ocr" in sys.argv:
            import threading as _th
            _p = os.path.join(os.path.expanduser("~"), ".personal_toolbox", "ocr_test_result.txt")
            # 逐步落盘：万一某个扩展模块直接把进程带走，也能看到死在哪一步
            def _log(_line):
                with open(_p, "a", encoding="utf-8") as _f:
                    _f.write(_line + "\n")
            try:
                open(_p, "w", encoding="utf-8").close()
            except OSError:
                pass
            def _run_ocr():
                try:
                    _log(f"runtime_site={ocr_runtime_site()}")
                    _log("step: import numpy")
                    import numpy as _np
                    _log("numpy ok %s" % _np.__version__)
                    _log("step: import cv2")
                    import cv2 as _cv2
                    _log("cv2 ok %s" % _cv2.__version__)
                    _log("step: import rapidocr")
                    from rapidocr import RapidOCR as _RapidOCR
                    _log("import rapidocr ok")
                    _log("step: create engine")
                    _eng = _RapidOCR(params={"Global.log_level": "warning"})
                    _log("engine created ok")
                    # 造一张带噪声的白纸当输入（用 Pillow，不引入 numpy）
                    from PIL import Image as _Image
                    _img = _Image.effect_noise((300, 100), 40).convert("RGB")
                    _log("step: infer")
                    _r = _eng(_img)
                    _log(f"infer ok, txts={len(_r.txts or [])}")
                except Exception as _e:
                    import traceback as _tb
                    _log(f"FAIL: {_e}\n{_tb.format_exc()[-2000:]}")
            # 模拟正式启动时的 warm_rapidocr：在 daemon 线程里加载引擎
            _t = _th.Thread(target=_run_ocr, daemon=True)
            _t.start()
            _t.join(timeout=30)
            _log(f"thread_alive_after_join={_t.is_alive()}")
            sys.exit(0)
        # 下拉框整框可点（挂在 app 上，覆盖之后新建的所有 QComboBox）
        combo_click_filter = _ComboClickFilter(app)
        app.installEventFilter(combo_click_filter)
        # 物理 Ctrl+A 在 mac 上默认不全选，补一层映射（Cmd+A 照旧可用）
        select_all_filter = _SelectAllFilter(app)
        app.installEventFilter(select_all_filter)
        # 每个工具窗口标题栏右侧自动挂「钉住」按钮（原生标题栏塞不进控件，浮一个贴上去）
        pin_badge_installer = None
        if platform.system() == "Windows":
            pin_badge_installer = _PinBadgeInstaller(app)
            app.installEventFilter(pin_badge_installer)
        # 有托盘时隐藏主窗口不应退出程序（由托盘"退出"显式结束）
        app.setQuitOnLastWindowClosed(not QSystemTrayIcon.isSystemTrayAvailable())
        if cleanup_stale_awake():
            write_startup_log("已清理上次遗留的防休眠进程（caffeinate）")
        try:
            repair_autostart_target()
        except Exception:
            pass
        atexit.register(cleanup_stale_awake)   # 锁屏状态被关掉时也把 caffeinate 收走
        window = ToolboxWindow()
        if pin_badge_installer is not None:
            pin_badge_installer.skip(window)   # 主窗口自己不需要钉住
        window.show()
        write_startup_log("界面已显示")
        if sys.platform == "darwin":
            # 只报「合成键鼠」：屏幕录制的 preflight 在能正常截图的机器上也会报未授权，
            # 写进日志只会误导；真缺权限时首次截图自己会弹系统授权框。
            try:
                post_ok = mac_input_access()[0]
                write_startup_log("权限：合成键鼠=%s" % ("已授权" if post_ok else "未授权"))
                if not post_ok:
                    # 没权限时剪贴板快选「自动粘贴」发不出去，主动申请一次，
                    # 让应用出现在 系统设置 › 隐私与安全性 › 辅助功能 列表里
                    mac_request_post_event_access()
            except Exception:
                pass
        if sys.platform == "darwin":
            # 点 Dock 图标只会把应用激活，Qt 不会把隐藏的窗口还回来
            app.applicationStateChanged.connect(
                lambda state: window.on_app_activated() if state == Qt.ApplicationActive else None)
        # macOS 若在「下载」里运行，提示迁到「应用程序」，让启动台能索引到
        if platform.system() == 'Darwin':
            QTimer.singleShot(600, lambda: offer_mac_app_move(window))
        # 只有用户选了本地 RapidOCR 且运行库就绪时才预热，启动阶段不做用户没选的事
        ocr_settings = load_ocr_settings()
        write_startup_log("文字识别引擎：%s"
                          % OCR_ENGINE_LABELS.get(ocr_settings["mode"], ocr_settings["mode"]))
        if ocr_settings["mode"] == "rapidocr":
            site = ocr_runtime_site()
            if site:
                write_startup_log("本地 OCR：%s" % site)
            elif rapidocr_available():
                write_startup_log("本地 OCR：使用当前环境已装的 RapidOCR")
            else:
                write_startup_log("本地 OCR：未下载运行时")
            if rapidocr_available():
                threading.Thread(target=warm_rapidocr, daemon=True).start()
        exit_code = app.exec_()
        write_startup_log(f"事件循环结束 exit_code={exit_code}")
    except Exception:
        detail = traceback.format_exc()
        write_startup_log("启动失败：\n" + detail)
        fatal_dialog("启动失败，详细信息已写入同目录的 startup.log：\n\n" + detail[-2000:])
        raise
    sys.exit(exit_code)
