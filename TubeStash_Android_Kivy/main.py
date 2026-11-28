"""TubeStash v2.0 — メディア管理・取得ツール (Android Kivy 完全版UI)"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
import os
import sqlite3
import threading
import time
from typing import Any

from kivy.app import App
from kivy.clock import Clock
from kivy.core.text import LabelBase
from kivy.core.window import Window
from kivy.graphics import Color, Line, Rectangle
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.gridlayout import GridLayout
from kivy.uix.label import Label
from kivy.uix.popup import Popup
from kivy.uix.progressbar import ProgressBar
from kivy.uix.scrollview import ScrollView
from kivy.uix.spinner import Spinner
from kivy.uix.textinput import TextInput
from kivy.uix.widget import Widget
from kivy.utils import get_color_from_hex, platform


# カラーパレット（デスクトップ v2.0 ダークUI準拠）
BG_MAIN = get_color_from_hex("#0B111E")
BG_SIDEBAR = get_color_from_hex("#070C16")
BG_CARD = get_color_from_hex("#11192B")
BG_INPUT = get_color_from_hex("#0E1525")
BG_HOVER = get_color_from_hex("#18233B")
BORDER_SUBTLE = get_color_from_hex("#1E293B")
ACCENT_BLUE = get_color_from_hex("#1DA1F2")
ACCENT_BLUE_DARK = get_color_from_hex("#1478B8")
TEXT_PRIMARY = get_color_from_hex("#F1F5F9")
TEXT_MUTED = get_color_from_hex("#94A3B8")
SUCCESS_GREEN = get_color_from_hex("#22C55E")
WARN_AMBER = get_color_from_hex("#F59E0B")
DANGER_RED = get_color_from_hex("#EF4444")


def resolve_jp_font() -> str | None:
    """同梱フォントまたは端末上の日本語フォントを探索して返す。"""
    base_dir = Path(__file__).resolve().parent
    candidates = [
        base_dir / "fonts" / "NotoSansJP-Regular.ttf",
        base_dir / "fonts" / "NotoSansJP.ttf",
        base_dir / "fonts" / "font.ttf",
        base_dir / "NotoSansJP-Regular.ttf",
        Path("/system/fonts/NotoSansCJK-Regular.ttc"),
        Path("/system/fonts/NotoSansJP-Regular.otf"),
        Path("/system/fonts/DroidSansFallback.ttf"),
        Path("C:/Windows/Fonts/YuGothR.ttc"),
        Path("C:/Windows/Fonts/meiryo.ttc"),
        Path("C:/Windows/Fonts/msgothic.ttc"),
    ]
    for p in candidates:
        if p.exists():
            try:
                LabelBase.register(name="JPFont", fn_regular=str(p))
                return "JPFont"
            except Exception:
                continue
    return None


def default_data_dir(app: App | None = None) -> Path:
    if platform == "android":
        try:
            from android.storage import app_storage_path  # type: ignore
            return Path(app_storage_path())
        except Exception:
            pass
    if app and getattr(app, "user_data_dir", None):
        return Path(app.user_data_dir)
    return Path.cwd() / "tubestash_data"


class CardBox(BoxLayout):
    """角丸風ボーダー＆ダーク背景カード。"""

    def __init__(self, bg_color=BG_CARD, border_color=BORDER_SUBTLE, **kwargs):
        super().__init__(**kwargs)
        self._bg_color = bg_color
        self._border_color = border_color
        with self.canvas.before:
            self._c_bg = Color(*self._bg_color)
            self._rect = Rectangle(pos=self.pos, size=self.size)
            self._c_bd = Color(*self._border_color)
            self._line = Line(rectangle=(self.x, self.y, self.width, self.height), width=1.1)
        self.bind(pos=self._sync_canvas, size=self._sync_canvas)

    def _sync_canvas(self, *_args):
        self._rect.pos = self.pos
        self._rect.size = self.size
        self._line.rectangle = (self.x, self.y, self.width, self.height)


class DashedPreviewBox(BoxLayout):
    """メディア情報・プレビュー枠。"""

    def __init__(self, font_name: str | None = None, **kwargs):
        super().__init__(orientation="vertical", **kwargs)
        self.info_label = Label(
            text="プレビュー対象: 未選択",
            color=TEXT_PRIMARY,
            font_name=font_name,
            halign="center",
            valign="middle",
        )
        self.info_label.bind(size=lambda inst, val: setattr(inst, "text_size", val))
        self.add_widget(self.info_label)

        with self.canvas.before:
            Color(*BG_INPUT)
            self._bg = Rectangle(pos=self.pos, size=self.size)
            Color(*BORDER_SUBTLE)
            self._bd = Line(rectangle=(self.x, self.y, self.width, self.height), width=1.0, dash_length=6, dash_space=4)
        self.bind(pos=self._sync, size=self._sync)

    def _sync(self, *_args):
        self._bg.pos = self.pos
        self._bg.size = self.size
        self._bd.rectangle = (self.x, self.y, self.width, self.height)

    def set_preview(self, title: str):
        self.info_label.text = f"プレビュー対象: {title}"


class StyledButton(Button):
    """テーマに合わせたボタン。"""

    def __init__(
        self,
        text: str,
        font_name: str | None = None,
        bg_color=BG_INPUT,
        text_color=TEXT_PRIMARY,
        border_color=BORDER_SUBTLE,
        **kwargs,
    ):
        super().__init__(
            text=text,
            font_name=font_name,
            background_normal="",
            background_down="",
            background_color=(0, 0, 0, 0),
            color=text_color,
            **kwargs,
        )
        self._bg = bg_color
        self._bd = border_color
        with self.canvas.before:
            self._c_bg = Color(*self._bg)
            self._rect = Rectangle(pos=self.pos, size=self.size)
            self._c_bd = Color(*self._bd)
            self._line = Line(rectangle=(self.x, self.y, self.width, self.height), width=1.0)
        self.bind(pos=self._sync, size=self._sync, state=self._on_state)

    def _sync(self, *_args):
        self._rect.pos = self.pos
        self._rect.size = self.size
        self._line.rectangle = (self.x, self.y, self.width, self.height)

    def _on_state(self, _inst, state):
        if state == "down":
            self._c_bg.rgba = ACCENT_BLUE_DARK if self._bg == ACCENT_BLUE else BG_HOVER
        else:
            self._c_bg.rgba = self._bg


class StyledInput(TextInput):
    """ダーク入力フィールド。"""

    def __init__(self, font_name: str | None = None, **kwargs):
        super().__init__(
            font_name=font_name,
            background_normal="",
            background_active="",
            background_color=BG_INPUT,
            foreground_color=TEXT_PRIMARY,
            hint_text_color=TEXT_MUTED,
            cursor_color=ACCENT_BLUE,
            padding=[10, 10, 10, 10],
            **kwargs,
        )


class StyledSpinner(Spinner):
    """ダークドロップダウン。"""

    def __init__(self, font_name: str | None = None, **kwargs):
        super().__init__(
            font_name=font_name,
            background_normal="",
            background_down="",
            background_color=BG_INPUT,
            color=TEXT_PRIMARY,
            **kwargs,
        )


class DatabaseManager:
    """履歴・キュー・プリセット・設定のSQLite管理。"""

    def __init__(self, db_path: Path):
        self.db_path = db_path
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect(str(self.db_path))

    def _init_schema(self) -> None:
        conn = self._connect()
        try:
            cur = conn.cursor()
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS queue_items (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    title TEXT NOT NULL,
                    source_url TEXT NOT NULL,
                    mode TEXT NOT NULL,
                    fmt TEXT NOT NULL,
                    quality TEXT NOT NULL,
                    save_dir TEXT NOT NULL,
                    status TEXT NOT NULL,
                    progress REAL NOT NULL DEFAULT 0.0,
                    created_at TEXT NOT NULL
                )
                """
            )
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS history_items (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    title TEXT NOT NULL,
                    source_url TEXT NOT NULL,
                    mode TEXT NOT NULL,
                    fmt TEXT NOT NULL,
                    quality TEXT NOT NULL,
                    save_dir TEXT NOT NULL,
                    status TEXT NOT NULL,
                    completed_at TEXT NOT NULL
                )
                """
            )
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS presets (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL UNIQUE,
                    mode TEXT NOT NULL,
                    fmt TEXT NOT NULL,
                    quality TEXT NOT NULL
                )
                """
            )
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS settings (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL
                )
                """
            )
            default_presets = [
                ("高画質MP4 (1080p)", "動画モード (Video)", "mp4", "1080p"),
                ("標準MP4 (720p)", "動画モード (Video)", "mp4", "720p"),
                ("高音質MP3 (320kbps)", "音声モード (Audio)", "mp3", "320kbps"),
            ]
            for name, mode, fmt, qual in default_presets:
                cur.execute(
                    "INSERT OR IGNORE INTO presets (name, mode, fmt, quality) VALUES (?, ?, ?, ?)",
                    (name, mode, fmt, qual),
                )
            conn.commit()
        finally:
            conn.close()

    def get_setting(self, key: str, fallback: str) -> str:
        conn = self._connect()
        try:
            cur = conn.cursor()
            cur.execute("SELECT value FROM settings WHERE key = ?", (key,))
            row = cur.fetchone()
            return row[0] if row else fallback
        finally:
            conn.close()

    def set_setting(self, key: str, value: str) -> None:
        conn = self._connect()
        try:
            cur = conn.cursor()
            cur.execute(
                "INSERT INTO settings (key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                (key, value),
            )
            conn.commit()
        finally:
            conn.close()

    def add_queue_item(self, title: str, url: str, mode: str, fmt: str, quality: str, save_dir: str) -> int:
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        conn = self._connect()
        try:
            cur = conn.cursor()
            cur.execute(
                """
                INSERT INTO queue_items (title, source_url, mode, fmt, quality, save_dir, status, progress, created_at)
                VALUES (?, ?, ?, ?, ?, ?, '待機中', 0.0, ?)
                """,
                (title, url, mode, fmt, quality, save_dir, now),
            )
            conn.commit()
            return int(cur.lastrowid)
        finally:
            conn.close()

    def list_queue(self) -> list[dict[str, Any]]:
        conn = self._connect()
        try:
            cur = conn.cursor()
            cur.execute(
                "SELECT id, title, source_url, mode, fmt, quality, save_dir, status, progress, created_at FROM queue_items ORDER BY id DESC"
            )
            cols = ["id", "title", "source_url", "mode", "fmt", "quality", "save_dir", "status", "progress", "created_at"]
            return [dict(zip(cols, r)) for r in cur.fetchall()]
        finally:
            conn.close()

    def update_queue_status(self, item_id: int, status: str, progress: float | None = None) -> None:
        conn = self._connect()
        try:
            cur = conn.cursor()
            if progress is None:
                cur.execute("UPDATE queue_items SET status = ? WHERE id = ?", (status, item_id))
            else:
                cur.execute("UPDATE queue_items SET status = ?, progress = ? WHERE id = ?", (status, progress, item_id))
            conn.commit()
        finally:
            conn.close()

    def move_queue_to_history(self, item_id: int, final_status: str = "完了") -> None:
        conn = self._connect()
        try:
            cur = conn.cursor()
            cur.execute(
                "SELECT title, source_url, mode, fmt, quality, save_dir FROM queue_items WHERE id = ?",
                (item_id,),
            )
            row = cur.fetchone()
            if row:
                now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                cur.execute(
                    """
                    INSERT INTO history_items (title, source_url, mode, fmt, quality, save_dir, status, completed_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (*row, final_status, now),
                )
                cur.execute("DELETE FROM queue_items WHERE id = ?", (item_id,))
            conn.commit()
        finally:
            conn.close()

    def clear_queue(self) -> None:
        conn = self._connect()
        try:
            cur = conn.cursor()
            cur.execute("DELETE FROM queue_items")
            conn.commit()
        finally:
            conn.close()

    def list_history(self, limit: int = 50) -> list[dict[str, Any]]:
        conn = self._connect()
        try:
            cur = conn.cursor()
            cur.execute(
                "SELECT id, title, source_url, mode, fmt, quality, save_dir, status, completed_at FROM history_items ORDER BY id DESC LIMIT ?",
                (limit,),
            )
            cols = ["id", "title", "source_url", "mode", "fmt", "quality", "save_dir", "status", "completed_at"]
            return [dict(zip(cols, r)) for r in cur.fetchall()]
        finally:
            conn.close()

    def clear_history(self) -> None:
        conn = self._connect()
        try:
            cur = conn.cursor()
            cur.execute("DELETE FROM history_items")
            conn.commit()
        finally:
            conn.close()

    def list_presets(self) -> list[dict[str, Any]]:
        conn = self._connect()
        try:
            cur = conn.cursor()
            cur.execute("SELECT id, name, mode, fmt, quality FROM presets ORDER BY id ASC")
            cols = ["id", "name", "mode", "fmt", "quality"]
            return [dict(zip(cols, r)) for r in cur.fetchall()]
        finally:
            conn.close()

    def add_preset(self, name: str, mode: str, fmt: str, quality: str) -> None:
        conn = self._connect()
        try:
            cur = conn.cursor()
            cur.execute(
                """
                INSERT INTO presets (name, mode, fmt, quality) VALUES (?, ?, ?, ?)
                ON CONFLICT(name) DO UPDATE SET mode = excluded.mode, fmt = excluded.fmt, quality = excluded.quality
                """,
                (name, mode, fmt, quality),
            )
            conn.commit()
        finally:
            conn.close()


class TubeStashApp(App):
    NAV_ITEMS = [
        ("home", "ホーム"),
        ("history", "ダウンロード履歴"),
        ("queue", "キュー管理"),
        ("presets", "プリセット"),
        ("settings", "設定"),
        ("about", "アプリ情報"),
    ]

    def build(self):
        self.title = "TubeStash v2.0 — メディア管理・取得ツール"
        self.font_name = resolve_jp_font()

        self.data_dir = default_data_dir(self)
        self.data_dir.mkdir(parents=True, exist_ok=True)
        default_dl_dir = str(self.data_dir / "downloads")
        Path(default_dl_dir).mkdir(parents=True, exist_ok=True)

        self.db = DatabaseManager(self.data_dir / "tubestash_v2.db")
        self.save_dir = self.db.get_setting("save_dir", default_dl_dir)
        self.concurrent_limit = int(self.db.get_setting("concurrent_limit", "1"))
        self.auto_clear_done = self.db.get_setting("auto_clear_done", "1") == "1"

        # ダウンロード制御フラグ
        self._dl_thread: threading.Thread | None = None
        self._pause_event = threading.Event()
        self._pause_event.set()  # set = 実行可, clear = 一時停止
        self._cancel_flag = False
        self._active_item_id: int | None = None

        # メタデータ状態
        self._meta_title = "未読み込み"
        self._meta_author = "-"
        self._meta_duration = "-"
        self._meta_res = "-"

        # ルートレイアウト（左サイドバー + 右メイン領域）
        root = BoxLayout(orientation="horizontal")
        with root.canvas.before:
            Color(*BG_MAIN)
            self._root_bg = Rectangle(pos=root.pos, size=root.size)
        root.bind(pos=lambda i, v: setattr(self._root_bg, "pos", v), size=lambda i, v: setattr(self._root_bg, "size", v))

        self.sidebar = self._build_sidebar()
        root.add_widget(self.sidebar)

        right_pane = BoxLayout(orientation="vertical")
        self.content_container = BoxLayout(orientation="vertical", padding=[16, 14, 16, 8], spacing=10)
        right_pane.add_widget(self.content_container)

        self.bottom_bar = self._build_bottom_bar()
        right_pane.add_widget(self.bottom_bar)

        root.add_widget(right_pane)

        self.nav_buttons: dict[str, Button] = {}
        self._rebuild_sidebar_buttons()
        self.switch_page("home")
        return root

    def _lbl(self, text: str, color=TEXT_PRIMARY, bold: bool = False, size_hint_y=None, height=28, halign="left", **kw):
        lbl = Label(
            text=text,
            color=color,
            bold=bold,
            font_name=self.font_name,
            size_hint_y=size_hint_y,
            height=height,
            halign=halign,
            valign="middle",
            **kw,
        )
        lbl.bind(size=lambda inst, val: setattr(inst, "text_size", (val[0], None)))
        return lbl

    def _build_sidebar(self) -> BoxLayout:
        sidebar = BoxLayout(orientation="vertical", size_hint_x=None, width=190, padding=[10, 16, 10, 16], spacing=6)
        with sidebar.canvas.before:
            Color(*BG_SIDEBAR)
            self._sb_bg = Rectangle(pos=sidebar.pos, size=sidebar.size)
            Color(*BORDER_SUBTLE)
            self._sb_line = Line(points=[sidebar.right, sidebar.y, sidebar.right, sidebar.top], width=1)
        sidebar.bind(
            pos=lambda i, v: (setattr(self._sb_bg, "pos", v), setattr(self._sb_line, "points", [i.right, i.y, i.right, i.top])),
            size=lambda i, v: (setattr(self._sb_bg, "size", v), setattr(self._sb_line, "points", [i.right, i.y, i.right, i.top])),
        )

        sidebar.add_widget(self._lbl("TubeStash", color=TEXT_PRIMARY, bold=True, height=30))
        sidebar.add_widget(self._lbl("Version 2.0 / Mobile Kivy", color=TEXT_MUTED, height=22))
        sidebar.add_widget(Widget(size_hint_y=None, height=10))

        self.nav_list_box = BoxLayout(orientation="vertical", spacing=6, size_hint_y=None)
        self.nav_list_box.bind(minimum_height=self.nav_list_box.setter("height"))
        sidebar.add_widget(self.nav_list_box)
        sidebar.add_widget(Widget())
        return sidebar

    def _rebuild_sidebar_buttons(self, active_key: str = "home") -> None:
        self.nav_list_box.clear_widgets()
        self.nav_buttons.clear()
        for key, label in self.NAV_ITEMS:
            is_active = key == active_key
            btn = StyledButton(
                text=f"  {label}",
                font_name=self.font_name,
                bg_color=ACCENT_BLUE if is_active else BG_SIDEBAR,
                text_color=TEXT_PRIMARY if is_active else TEXT_MUTED,
                border_color=ACCENT_BLUE if is_active else BG_SIDEBAR,
                size_hint_y=None,
                height=42,
                halign="left",
            )
            btn.bind(size=lambda inst, val: setattr(inst, "text_size", (val[0] - 12, None)))
            btn.bind(on_press=lambda _inst, k=key: self.switch_page(k))
            self.nav_buttons[key] = btn
            self.nav_list_box.add_widget(btn)

    def _build_bottom_bar(self) -> BoxLayout:
        bar = BoxLayout(orientation="vertical", size_hint_y=None, height=74, padding=[16, 4, 16, 10], spacing=6)
        with bar.canvas.before:
            Color(*BG_MAIN)
            self._bb_bg = Rectangle(pos=bar.pos, size=bar.size)
            Color(*BORDER_SUBTLE)
            self._bb_line = Line(points=[bar.x, bar.top, bar.right, bar.top], width=1)
        bar.bind(
            pos=lambda i, v: (setattr(self._bb_bg, "pos", v), setattr(self._bb_line, "points", [v[0], v[1] + bar.height, v[0] + bar.width, v[1] + bar.height])),
            size=lambda i, v: (setattr(self._bb_bg, "size", v), setattr(self._bb_line, "points", [bar.x, bar.top, bar.right, bar.top])),
        )

        top_row = BoxLayout(orientation="horizontal", spacing=10, size_hint_y=None, height=40)
        self.bottom_status_lbl = self._lbl("待機中", color=TEXT_MUTED, height=36)
        top_row.add_widget(self.bottom_status_lbl)

        self.start_btn = StyledButton(
            text="ダウンロード開始",
            font_name=self.font_name,
            bg_color=ACCENT_BLUE,
            border_color=ACCENT_BLUE,
            size_hint=(None, None),
            size=(150, 38),
        )
        self.start_btn.bind(on_press=self._on_start_download)

        self.pause_btn = StyledButton(
            text="一時停止",
            font_name=self.font_name,
            bg_color=BG_INPUT,
            size_hint=(None, None),
            size=(105, 38),
        )
        self.pause_btn.bind(on_press=self._on_pause_download)

        self.cancel_btn = StyledButton(
            text="キャンセル",
            font_name=self.font_name,
            bg_color=BG_INPUT,
            size_hint=(None, None),
            size=(105, 38),
        )
        self.cancel_btn.bind(on_press=self._on_cancel_download)

        top_row.add_widget(self.start_btn)
        top_row.add_widget(self.pause_btn)
        top_row.add_widget(self.cancel_btn)
        bar.add_widget(top_row)

        self.progress_bar = ProgressBar(max=100, value=0, size_hint_y=None, height=12)
        bar.add_widget(self.progress_bar)
        return bar

    def switch_page(self, page_key: str) -> None:
        self._rebuild_sidebar_buttons(page_key)
        self.content_container.clear_widgets()

        builders = {
            "home": self._page_home,
            "history": self._page_history,
            "queue": self._page_queue,
            "presets": self._page_presets,
            "settings": self._page_settings,
            "about": self._page_about,
        }
        builder = builders.get(page_key, self._page_home)
        self.content_container.add_widget(builder())

    def _show_popup(self, title: str, message: str) -> None:
        body = BoxLayout(orientation="vertical", padding=14, spacing=10)
        body.add_widget(self._lbl(message, color=TEXT_PRIMARY, height=70))
        ok_btn = StyledButton(text="閉じる", font_name=self.font_name, bg_color=ACCENT_BLUE, border_color=ACCENT_BLUE, size_hint_y=None, height=40)
        pop = Popup(title=title, title_font=self.font_name or "Roboto", content=body, size_hint=(0.75, 0.42), background_color=BG_CARD)
        ok_btn.bind(on_press=pop.dismiss)
        body.add_widget(ok_btn)
        pop.open()

    # ---------------- ホーム画面 ----------------
    def _page_home(self) -> Widget:
        scroll = ScrollView(do_scroll_x=False)
        wrap = BoxLayout(orientation="vertical", spacing=12, size_hint_y=None, padding=[0, 0, 0, 12])
        wrap.bind(minimum_height=wrap.setter("height"))

        # 上部カード：URL / ローカルメディア読み込み
        top_card = CardBox(orientation="vertical", padding=14, spacing=8, size_hint_y=None, height=122)
        top_card.add_widget(self._lbl("URL / ローカルメディア読み込み", color=TEXT_PRIMARY, bold=True, height=26))

        url_row = BoxLayout(orientation="horizontal", spacing=8, size_hint_y=None, height=42)
        self.url_input = StyledInput(
            font_name=self.font_name,
            hint_text="動画・音声URL またはローカルファイルパスを入力...",
            multiline=False,
        )
        paste_btn = StyledButton(text="貼り付け", font_name=self.font_name, size_hint_x=None, width=84)
        paste_btn.bind(on_press=self._on_paste_url)

        pick_btn = StyledButton(text="ファイル選択", font_name=self.font_name, size_hint_x=None, width=96)
        pick_btn.bind(on_press=self._on_pick_file)

        load_btn = StyledButton(
            text="情報を読み込む",
            font_name=self.font_name,
            bg_color=ACCENT_BLUE,
            border_color=ACCENT_BLUE,
            size_hint_x=None,
            width=126,
        )
        load_btn.bind(on_press=self._on_load_metadata)

        url_row.add_widget(self.url_input)
        url_row.add_widget(paste_btn)
        url_row.add_widget(pick_btn)
        url_row.add_widget(load_btn)
        top_card.add_widget(url_row)

        self.home_status_lbl = self._lbl("URLまたはローカルメディアを指定して「情報を読み込む」を押してください。", color=TEXT_MUTED, height=24)
        top_card.add_widget(self.home_status_lbl)
        wrap.add_widget(top_card)

        # 下部2カラム：左プレビュー / 右出力・保存設定
        cols = BoxLayout(orientation="horizontal", spacing=12, size_hint_y=None, height=340)

        left_card = CardBox(orientation="vertical", padding=14, spacing=8, size_hint_x=0.46)
        left_card.add_widget(self._lbl("メディア情報・プレビュー", color=TEXT_PRIMARY, bold=True, height=26))
        self.preview_box = DashedPreviewBox(font_name=self.font_name, size_hint_y=None, height=130)
        self.preview_box.set_preview(self._meta_title)
        left_card.add_widget(self.preview_box)

        self.meta_title_lbl = self._lbl(f"タイトル: {self._meta_title}", color=TEXT_MUTED, height=24)
        self.meta_author_lbl = self._lbl(f"投稿者 / 取得元: {self._meta_author}", color=TEXT_MUTED, height=24)
        self.meta_dur_lbl = self._lbl(f"再生時間: {self._meta_duration}", color=TEXT_MUTED, height=24)
        self.meta_res_lbl = self._lbl(f"解像度・情報: {self._meta_res}", color=TEXT_MUTED, height=24)
        left_card.add_widget(self.meta_title_lbl)
        left_card.add_widget(self.meta_author_lbl)
        left_card.add_widget(self.meta_dur_lbl)
        left_card.add_widget(self.meta_res_lbl)
        cols.add_widget(left_card)

        right_card = CardBox(orientation="vertical", padding=14, spacing=8, size_hint_x=0.54)
        right_card.add_widget(self._lbl("出力・保存設定", color=TEXT_PRIMARY, bold=True, height=26))

        def add_form_row(label_text: str, widget: Widget, row_h: int = 36):
            row = BoxLayout(orientation="horizontal", spacing=8, size_hint_y=None, height=row_h)
            lbl = self._lbl(label_text, color=TEXT_MUTED, size_hint_x=None, width=110, height=row_h)
            row.add_widget(lbl)
            row.add_widget(widget)
            right_card.add_widget(row)

        self.mode_spinner = StyledSpinner(
            font_name=self.font_name,
            text="動画モード (Video)",
            values=("動画モード (Video)", "音声モード (Audio)"),
        )
        self.mode_spinner.bind(text=self._on_mode_changed)
        add_form_row("取得モード", self.mode_spinner)

        self.fmt_spinner = StyledSpinner(
            font_name=self.font_name,
            text="mp4",
            values=("mp4", "mkv", "webm"),
        )
        add_form_row("フォーマット", self.fmt_spinner)

        self.quality_spinner = StyledSpinner(
            font_name=self.font_name,
            text="1080p",
            values=("1080p", "720p", "480p", "360p"),
        )
        add_form_row("品質 / ビットレート", self.quality_spinner)

        self.filename_input = StyledInput(font_name=self.font_name, text="", hint_text="自動または任意の名前", multiline=False)
        add_form_row("ファイル名", self.filename_input)

        dir_row = BoxLayout(orientation="horizontal", spacing=6)
        self.savedir_input = StyledInput(font_name=self.font_name, text=self.save_dir, multiline=False)
        browse_btn = StyledButton(text="参照", font_name=self.font_name, size_hint_x=None, width=64)
        browse_btn.bind(on_press=self._on_browse_savedir)
        dir_row.add_widget(self.savedir_input)
        dir_row.add_widget(browse_btn)
        add_form_row("保存先フォルダ", dir_row)

        add_q_btn = StyledButton(text="キューに追加", font_name=self.font_name, bg_color=BG_INPUT, size_hint_y=None, height=40)
        add_q_btn.bind(on_press=self._on_add_to_queue)
        right_card.add_widget(add_q_btn)

        cols.add_widget(right_card)
        wrap.add_widget(cols)

        scroll.add_widget(wrap)
        return scroll

    def _on_mode_changed(self, _spinner, mode_text: str) -> None:
        if "音声" in mode_text:
            self.fmt_spinner.values = ("mp3", "m4a", "wav", "ogg")
            self.fmt_spinner.text = "mp3"
            self.quality_spinner.values = ("320kbps", "192kbps", "128kbps")
            self.quality_spinner.text = "320kbps"
        else:
            self.fmt_spinner.values = ("mp4", "mkv", "webm")
            self.fmt_spinner.text = "mp4"
            self.quality_spinner.values = ("1080p", "720p", "480p", "360p")
            self.quality_spinner.text = "1080p"

    def _on_paste_url(self, _btn) -> None:
        from kivy.core.clipboard import Clipboard
        clip = (Clipboard.paste() or "").strip()
        if clip:
            self.url_input.text = clip
            self.home_status_lbl.text = "クリップボードから貼り付けました。"
        else:
            self.home_status_lbl.text = "クリップボードが空です。"

    def _on_pick_file(self, _btn) -> None:
        # Android/Kivy 環境で安全に選択できるサンプル/保存先パスを補助入力
        sample_dir = str(Path(self.savedir_input.text.strip() or self.save_dir))
        self.url_input.text = f"{sample_dir}/sample_media.mp4"
        self.home_status_lbl.text = "ローカルメディアパス候補を入力しました。"

    def _on_browse_savedir(self, _btn) -> None:
        self._show_popup("保存先フォルダ", f"現在の保存先:\n{self.savedir_input.text}\n\n必要に応じて直接パスを編集できます。")

    def _on_load_metadata(self, _btn) -> None:
        raw = (self.url_input.text or "").strip()
        if not raw:
            self.home_status_lbl.text = "URLまたはローカルファイルパスを入力してください。"
            return

        cleaned_name = Path(raw.split("?")[0].rstrip("/")).name or "media_item"
        if len(cleaned_name) > 36:
            cleaned_name = cleaned_name[:36]

        self._meta_title = cleaned_name
        self._meta_author = "local" if os.path.exists(raw) else (raw.split("/")[2] if "://" in raw else "stream")
        self._meta_duration = "ストリーミング / 変換対象"
        self._meta_res = "1080p / 720p / 480p"

        self.preview_box.set_preview(self._meta_title)
        self.meta_title_lbl.text = f"タイトル: {self._meta_title}"
        self.meta_author_lbl.text = f"投稿者 / 取得元: {self._meta_author}"
        self.meta_dur_lbl.text = f"再生時間: {self._meta_duration}"
        self.meta_res_lbl.text = f"解像度・情報: {self._meta_res}"
        if not self.filename_input.text.strip():
            self.filename_input.text = Path(cleaned_name).stem or cleaned_name
        self.home_status_lbl.text = "メタデータの読み込みが完了しました。"

    def _on_add_to_queue(self, _btn) -> None:
        url = (self.url_input.text or "").strip()
        if not url:
            self.home_status_lbl.text = "先にURLまたはパスを入力してください。"
            return

        title = (self.filename_input.text or "").strip() or (self._meta_title if self._meta_title != "未読み込み" else "media_item")
        mode = self.mode_spinner.text
        fmt = self.fmt_spinner.text
        quality = self.quality_spinner.text
        save_dir = (self.savedir_input.text or "").strip() or self.save_dir
        self.save_dir = save_dir
        self.db.set_setting("save_dir", save_dir)

        item_id = self.db.add_queue_item(title, url, mode, fmt, quality, save_dir)
        self.home_status_lbl.text = f"キューに追加しました (#{item_id}): {title}.{fmt}"
        self.bottom_status_lbl.text = f"キュー待機中: {title}.{fmt}"

    # ---------------- ダウンロード制御 ----------------
    def _on_start_download(self, _btn) -> None:
        if self._dl_thread and self._dl_thread.is_alive():
            self._pause_event.set()
            self._cancel_flag = False
            self.bottom_status_lbl.text = "ダウンロード再開中..."
            return

        queue = self.db.list_queue()
        if not queue:
            # ホームに入力があれば即キューに入れて開始
            url = getattr(self, "url_input", None).text.strip() if hasattr(self, "url_input") else ""
            if url:
                title = self.filename_input.text.strip() or "media_item"
                self.db.add_queue_item(title, url, self.mode_spinner.text, self.fmt_spinner.text, self.quality_spinner.text, self.save_dir)
                queue = self.db.list_queue()
            else:
                self.bottom_status_lbl.text = "キューが空です。ホームから追加してください。"
                return

        self._cancel_flag = False
        self._pause_event.set()
        self._dl_thread = threading.Thread(target=self._download_worker, daemon=True)
        self._dl_thread.start()

    def _on_pause_download(self, _btn) -> None:
        if self._dl_thread and self._dl_thread.is_alive():
            if self._pause_event.is_set():
                self._pause_event.clear()
                Clock.schedule_once(lambda _dt: setattr(self.bottom_status_lbl, "text", "一時停止中"), 0)
            else:
                self._pause_event.set()
                Clock.schedule_once(lambda _dt: setattr(self.bottom_status_lbl, "text", "ダウンロード再開中..."), 0)

    def _on_cancel_download(self, _btn) -> None:
        self._cancel_flag = True
        self._pause_event.set()
        Clock.schedule_once(
            lambda _dt: (
                setattr(self.bottom_status_lbl, "text", "キャンセルされました"),
                setattr(self.progress_bar, "value", 0),
            ),
            0,
        )

    def _download_worker(self) -> None:
        items = list(reversed(self.db.list_queue()))
        for item in items:
            if self._cancel_flag:
                break
            item_id = item["id"]
            title = f"{item['title']}.{item['fmt']}"
            self._active_item_id = item_id
            self.db.update_queue_status(item_id, "処理中", 0.0)

            for pct in range(0, 101, 10):
                self._pause_event.wait()
                if self._cancel_flag:
                    self.db.update_queue_status(item_id, "キャンセル", float(pct))
                    break
                self.db.update_queue_status(item_id, "処理中", float(pct))
                Clock.schedule_once(
                    lambda _dt, p=pct, t=title: (
                        setattr(self.progress_bar, "value", p),
                        setattr(self.bottom_status_lbl, "text", f"処理中 ({p}%): {t}"),
                    ),
                    0,
                )
                time.sleep(0.15)

            if not self._cancel_flag:
                out_dir = Path(item["save_dir"])
                out_dir.mkdir(parents=True, exist_ok=True)
                marker = out_dir / f"{item['title']}.{item['fmt']}.stashed.txt"
                try:
                    marker.write_text(
                        f"Title: {item['title']}\nURL: {item['source_url']}\nMode: {item['mode']}\nFormat: {item['fmt']}\nQuality: {item['quality']}\n",
                        encoding="utf-8",
                    )
                except Exception:
                    pass
                self.db.move_queue_to_history(item_id, "完了")

        self._active_item_id = None
        Clock.schedule_once(
            lambda _dt: (
                setattr(self.bottom_status_lbl, "text", "待機中（完了）" if not self._cancel_flag else "キャンセル済み"),
                setattr(self.progress_bar, "value", 0),
            ),
            0,
        )

    # ---------------- サブ画面群 ----------------
    def _page_history(self) -> Widget:
        box = BoxLayout(orientation="vertical", spacing=10)
        head = BoxLayout(orientation="horizontal", size_hint_y=None, height=40)
        head.add_widget(self._lbl("ダウンロード履歴", color=TEXT_PRIMARY, bold=True, height=36))
        clr_btn = StyledButton(text="履歴をクリア", font_name=self.font_name, size_hint_x=None, width=120)
        clr_btn.bind(on_press=lambda _b: (self.db.clear_history(), self.switch_page("history")))
        head.add_widget(clr_btn)
        box.add_widget(head)

        scroll = ScrollView()
        list_box = BoxLayout(orientation="vertical", spacing=8, size_hint_y=None)
        list_box.bind(minimum_height=list_box.setter("height"))
        rows = self.db.list_history()
        if not rows:
            card = CardBox(orientation="vertical", padding=14, size_hint_y=None, height=64)
            card.add_widget(self._lbl("ダウンロード履歴はまだありません。", color=TEXT_MUTED, height=32))
            list_box.add_widget(card)
        else:
            for r in rows:
                card = CardBox(orientation="vertical", padding=12, spacing=4, size_hint_y=None, height=76)
                card.add_widget(self._lbl(f"[{r['status']}] {r['title']}.{r['fmt']}  ({r['quality']})", color=TEXT_PRIMARY, bold=True, height=24))
                card.add_widget(self._lbl(f"URL: {r['source_url']}  |  {r['completed_at']}", color=TEXT_MUTED, height=22))
                list_box.add_widget(card)
        scroll.add_widget(list_box)
        box.add_widget(scroll)
        return box

    def _page_queue(self) -> Widget:
        box = BoxLayout(orientation="vertical", spacing=10)
        head = BoxLayout(orientation="horizontal", size_hint_y=None, height=40)
        head.add_widget(self._lbl("キュー管理", color=TEXT_PRIMARY, bold=True, height=36))
        clr_btn = StyledButton(text="キューをクリア", font_name=self.font_name, size_hint_x=None, width=130)
        clr_btn.bind(on_press=lambda _b: (self.db.clear_queue(), self.switch_page("queue")))
        head.add_widget(clr_btn)
        box.add_widget(head)

        scroll = ScrollView()
        list_box = BoxLayout(orientation="vertical", spacing=8, size_hint_y=None)
        list_box.bind(minimum_height=list_box.setter("height"))
        items = self.db.list_queue()
        if not items:
            card = CardBox(orientation="vertical", padding=14, size_hint_y=None, height=64)
            card.add_widget(self._lbl("現在のキューにアイテムはありません。", color=TEXT_MUTED, height=32))
            list_box.add_widget(card)
        else:
            for it in items:
                card = CardBox(orientation="vertical", padding=12, spacing=4, size_hint_y=None, height=78)
                card.add_widget(self._lbl(f"#{it['id']} [{it['status']}] {it['title']}.{it['fmt']} — {int(it['progress'])}%", color=TEXT_PRIMARY, bold=True, height=24))
                card.add_widget(self._lbl(f"{it['mode']} / {it['quality']}  |  {it['source_url']}", color=TEXT_MUTED, height=22))
                list_box.add_widget(card)
        scroll.add_widget(list_box)
        box.add_widget(scroll)
        return box

    def _page_presets(self) -> Widget:
        box = BoxLayout(orientation="vertical", spacing=10)
        box.add_widget(self._lbl("プリセット管理", color=TEXT_PRIMARY, bold=True, height=32))

        add_card = CardBox(orientation="horizontal", padding=10, spacing=8, size_hint_y=None, height=62)
        preset_name = StyledInput(font_name=self.font_name, hint_text="プリセット名を入力...", multiline=False)
        preset_mode = StyledSpinner(font_name=self.font_name, text="動画モード (Video)", values=("動画モード (Video)", "音声モード (Audio)"), size_hint_x=0.55)
        save_p_btn = StyledButton(text="追加/更新", font_name=self.font_name, bg_color=ACCENT_BLUE, border_color=ACCENT_BLUE, size_hint_x=None, width=100)
        save_p_btn.bind(
            on_press=lambda _b: (
                self.db.add_preset(preset_name.text.strip(), preset_mode.text, "mp3" if "音声" in preset_mode.text else "mp4", "320kbps" if "音声" in preset_mode.text else "1080p"),
                self.switch_page("presets"),
            ) if preset_name.text.strip() else None
        )
        add_card.add_widget(preset_name)
        add_card.add_widget(preset_mode)
        add_card.add_widget(save_p_btn)
        box.add_widget(add_card)

        scroll = ScrollView()
        grid = GridLayout(cols=1, spacing=8, size_hint_y=None)
        grid.bind(minimum_height=grid.setter("height"))
        for p in self.db.list_presets():
            card = CardBox(orientation="horizontal", padding=12, spacing=10, size_hint_y=None, height=64)
            card.add_widget(self._lbl(f"{p['name']}  —  {p['mode']} / {p['fmt']} / {p['quality']}", color=TEXT_PRIMARY, height=36))
            apply_btn = StyledButton(text="ホームに適用", font_name=self.font_name, size_hint=(None, None), size=(110, 36))
            apply_btn.bind(on_press=lambda _b, pr=p: self._apply_preset_and_go_home(pr))
            card.add_widget(apply_btn)
            grid.add_widget(card)
        scroll.add_widget(grid)
        box.add_widget(scroll)
        return box

    def _apply_preset_and_go_home(self, pr: dict[str, Any]) -> None:
        self.switch_page("home")
        self.mode_spinner.text = pr["mode"]
        self._on_mode_changed(self.mode_spinner, pr["mode"])
        if pr["fmt"] in self.fmt_spinner.values:
            self.fmt_spinner.text = pr["fmt"]
        if pr["quality"] in self.quality_spinner.values:
            self.quality_spinner.text = pr["quality"]
        self.home_status_lbl.text = f"プリセット「{pr['name']}」を適用しました。"

    def _page_settings(self) -> Widget:
        card = CardBox(orientation="vertical", padding=16, spacing=12, size_hint_y=None, height=280)
        card.add_widget(self._lbl("設定", color=TEXT_PRIMARY, bold=True, height=30))

        row1 = BoxLayout(orientation="horizontal", spacing=8, size_hint_y=None, height=42)
        row1.add_widget(self._lbl("既定の保存先", color=TEXT_MUTED, size_hint_x=None, width=120, height=40))
        dir_in = StyledInput(font_name=self.font_name, text=self.save_dir, multiline=False)
        row1.add_widget(dir_in)
        card.add_widget(row1)

        row2 = BoxLayout(orientation="horizontal", spacing=8, size_hint_y=None, height=42)
        row2.add_widget(self._lbl("同時処理数", color=TEXT_MUTED, size_hint_x=None, width=120, height=40))
        conc_sp = StyledSpinner(font_name=self.font_name, text=str(self.concurrent_limit), values=("1", "2", "3"), size_hint_x=None, width=100)
        row2.add_widget(conc_sp)
        card.add_widget(row2)

        card.add_widget(self._lbl(f"DBファイル: {self.db.db_path}", color=TEXT_MUTED, height=26))

        save_btn = StyledButton(text="設定を保存", font_name=self.font_name, bg_color=ACCENT_BLUE, border_color=ACCENT_BLUE, size_hint=(None, None), size=(130, 40))

        def _save(_b):
            self.save_dir = dir_in.text.strip() or self.save_dir
            self.concurrent_limit = int(conc_sp.text)
            self.db.set_setting("save_dir", self.save_dir)
            self.db.set_setting("concurrent_limit", str(self.concurrent_limit))
            self._show_popup("保存完了", "設定を保存しました。")

        save_btn.bind(on_press=_save)
        card.add_widget(save_btn)
        return card

    def _page_about(self) -> Widget:
        card = CardBox(orientation="vertical", padding=16, spacing=10, size_hint_y=None, height=220)
        card.add_widget(self._lbl("アプリ情報", color=TEXT_PRIMARY, bold=True, height=30))
        card.add_widget(self._lbl("TubeStash v2.0 — メディア管理・取得ツール (Kivy Android)", color=TEXT_PRIMARY, height=26))
        card.add_widget(self._lbl("ホーム / ダウンロード履歴 / キュー管理 / プリセット / 設定 対応", color=TEXT_MUTED, height=26))
        card.add_widget(self._lbl(f"データ保存ディレクトリ: {self.data_dir}", color=TEXT_MUTED, height=42))
        return card


if __name__ == "__main__":
    TubeStashApp().run()
