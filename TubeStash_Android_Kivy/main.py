"""TubeStash — Android Kivy UI"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
import re
import sqlite3
import threading
import time
from typing import Any

from kivy.app import App
from kivy.clock import Clock
from kivy.core.clipboard import Clipboard
from kivy.core.text import LabelBase
from kivy.graphics import Color, Line, Rectangle
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.label import Label
from kivy.uix.popup import Popup
from kivy.uix.progressbar import ProgressBar
from kivy.uix.scrollview import ScrollView
from kivy.uix.spinner import Spinner
from kivy.uix.textinput import TextInput
from kivy.uix.widget import Widget
from kivy.utils import get_color_from_hex, platform


# カラーパレット（添付デザインのブルー＆ライトカード基調）
NAVY_SIDEBAR = get_color_from_hex("#1B3678")
NAVY_SIDEBAR_ACTIVE = get_color_from_hex("#2B52A8")
NAVY_SIDEBAR_HOVER = get_color_from_hex("#23438C")
BG_CANVAS = get_color_from_hex("#DCE6F7")
CARD_BG = get_color_from_hex("#F8FAFF")
CARD_BORDER = get_color_from_hex("#C5D3EB")
INPUT_BG = get_color_from_hex("#FFFFFF")
BTN_SOFT = get_color_from_hex("#EBF1FC")
ACCENT_BLUE = get_color_from_hex("#2563EB")
ACCENT_BLUE_DARK = get_color_from_hex("#1D4ED8")
TAG_BG = get_color_from_hex("#E2ECFF")
THUMB_BG = get_color_from_hex("#A7C4F2")
TEXT_DARK = get_color_from_hex("#0F172A")
TEXT_SUB = get_color_from_hex("#475569")
TEXT_WHITE = get_color_from_hex("#FFFFFF")
TEXT_SIDEBAR_MUTED = get_color_from_hex("#CBD5E1")


def resolve_jp_font() -> str | None:
    """同梱または端末上の日本語フォントを登録して返す。"""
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


def read_clipboard_text() -> str:
    """Android ClipboardManager と Kivy Clipboard からテキストを取得する。"""
    if platform == "android":
        try:
            from android.runnable import run_on_ui_thread  # type: ignore
            from jnius import autoclass  # type: ignore

            PythonActivity = autoclass("org.kivy.android.PythonActivity")
            Context = autoclass("android.content.Context")
            result: dict[str, str] = {"text": ""}
            done = threading.Event()

            @run_on_ui_thread
            def _fetch():
                try:
                    activity = PythonActivity.mActivity
                    cm = activity.getSystemService(Context.CLIPBOARD_SERVICE)
                    if cm is not None and cm.hasPrimaryClip():
                        clip = cm.getPrimaryClip()
                        if clip is not None and clip.getItemCount() > 0:
                            item = clip.getItemAt(0)
                            cs = item.coerceToText(activity)
                            if cs is not None:
                                result["text"] = str(cs.toString())
                finally:
                    done.set()

            _fetch()
            done.wait(timeout=1.5)
            if result["text"].strip():
                return result["text"].strip()
        except Exception:
            pass

    try:
        txt = Clipboard.paste()
        if txt and str(txt).strip():
            return str(txt).strip()
    except Exception:
        pass

    return ""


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


class PanelBox(BoxLayout):
    """背景色と枠線を持つパネル。"""

    def __init__(self, fill_color=CARD_BG, line_color=CARD_BORDER, line_w=1.0, **kwargs):
        super().__init__(**kwargs)
        with self.canvas.before:
            self._c_fill = Color(*fill_color)
            self._rect = Rectangle(pos=self.pos, size=self.size)
            self._c_line = Color(*line_color)
            self._line = Line(rectangle=(self.x, self.y, self.width, self.height), width=line_w)
        self.bind(pos=self._sync, size=self._sync)

    def _sync(self, *_args):
        self._rect.pos = self.pos
        self._rect.size = self.size
        self._line.rectangle = (self.x, self.y, self.width, self.height)


class ActionBtn(Button):
    """はみ出し・重なりを防ぐボタン。"""

    def __init__(
        self,
        text: str,
        font_name: str | None = None,
        fill_color=BTN_SOFT,
        text_color=TEXT_DARK,
        line_color=CARD_BORDER,
        halign="center",
        **kwargs,
    ):
        super().__init__(
            text=text,
            font_name=font_name,
            background_normal="",
            background_down="",
            background_color=(0, 0, 0, 0),
            color=text_color,
            halign=halign,
            valign="middle",
            shorten=True,
            shorten_from="right",
            **kwargs,
        )
        self._fill = fill_color
        self._halign = halign
        with self.canvas.before:
            self._c_fill = Color(*self._fill)
            self._rect = Rectangle(pos=self.pos, size=self.size)
            self._c_line = Color(*line_color)
            self._line = Line(rectangle=(self.x, self.y, self.width, self.height), width=1.0)
        self.bind(pos=self._sync, size=self._sync, state=self._on_state)

    def _sync(self, *_args):
        self._rect.pos = self.pos
        self._rect.size = self.size
        self._line.rectangle = (self.x, self.y, self.width, self.height)
        pad_x = 10 if self._halign == "left" else 4
        self.text_size = (max(self.width - pad_x * 2, 8), max(self.height - 4, 8))

    def _on_state(self, _inst, state):
        if state == "down":
            self._c_fill.rgba = ACCENT_BLUE_DARK if self._fill == ACCENT_BLUE else NAVY_SIDEBAR_HOVER
        else:
            self._c_fill.rgba = self._fill


class FieldInput(TextInput):
    """入力フィールド。"""

    def __init__(self, font_name: str | None = None, **kwargs):
        super().__init__(
            font_name=font_name,
            allow_copy=True,
            background_normal="",
            background_active="",
            background_color=INPUT_BG,
            foreground_color=TEXT_DARK,
            hint_text_color=TEXT_SUB,
            cursor_color=ACCENT_BLUE,
            padding=[10, 8, 10, 8],
            **kwargs,
        )


class SelectBox(Spinner):
    """ドロップダウン選択。"""

    def __init__(self, font_name: str | None = None, **kwargs):
        super().__init__(
            font_name=font_name,
            background_normal="",
            background_down="",
            background_color=INPUT_BG,
            color=TEXT_DARK,
            shorten=True,
            shorten_from="right",
            **kwargs,
        )


class DatabaseManager:
    """履歴・設定のSQLite管理。"""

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
                CREATE TABLE IF NOT EXISTS history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    title TEXT NOT NULL,
                    ext TEXT NOT NULL,
                    size_label TEXT NOT NULL,
                    url TEXT NOT NULL,
                    mode TEXT NOT NULL,
                    quality TEXT NOT NULL,
                    created_at TEXT NOT NULL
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
            cur.execute("SELECT COUNT(*) FROM history")
            if cur.fetchone()[0] == 0:
                seed = [
                    ("YOASOBI - 群青", "MP3", "3.6 MB", "https://example.com/gunjo", "音声のみ", "320 kbps"),
                    ("星街すいせい - Stellar Stellar", "MP4", "48.7 MB", "https://example.com/stellar", "動画", "1080p"),
                    ("Aimer - 残響散歌", "MP3", "4.2 MB", "https://example.com/zankyo", "音声のみ", "320 kbps"),
                ]
                now = datetime.now().strftime("%Y-%m-%d %H:%M")
                for t, ext, sz, u, m, q in seed:
                    cur.execute(
                        "INSERT INTO history (title, ext, size_label, url, mode, quality, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
                        (t, ext, sz, u, m, q, now),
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

    def add_history(self, title: str, ext: str, size_label: str, url: str, mode: str, quality: str) -> None:
        now = datetime.now().strftime("%Y-%m-%d %H:%M")
        conn = self._connect()
        try:
            cur = conn.cursor()
            cur.execute(
                "INSERT INTO history (title, ext, size_label, url, mode, quality, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (title, ext.upper(), size_label, url, mode, quality, now),
            )
            conn.commit()
        finally:
            conn.close()

    def recent_history(self, limit: int = 3) -> list[dict[str, Any]]:
        conn = self._connect()
        try:
            cur = conn.cursor()
            cur.execute(
                "SELECT id, title, ext, size_label, url, mode, quality, created_at FROM history ORDER BY id DESC LIMIT ?",
                (limit,),
            )
            cols = ["id", "title", "ext", "size_label", "url", "mode", "quality", "created_at"]
            return [dict(zip(cols, r)) for r in cur.fetchall()]
        finally:
            conn.close()

    def clear_history(self) -> None:
        conn = self._connect()
        try:
            cur = conn.cursor()
            cur.execute("DELETE FROM history")
            conn.commit()
        finally:
            conn.close()


class TubeStashApp(App):
    NAV_ITEMS = [
        ("home", "ホーム"),
        ("history", "履歴"),
        ("settings", "設定"),
        ("about", "について"),
    ]

    def build(self):
        self.title = "TubeStash"
        self.font_name = resolve_jp_font()

        self.data_dir = default_data_dir(self)
        self.data_dir.mkdir(parents=True, exist_ok=True)
        dl_default = str(self.data_dir / "downloads")
        Path(dl_default).mkdir(parents=True, exist_ok=True)

        self.db = DatabaseManager(self.data_dir / "tubestash.db")
        self.save_dir = self.db.get_setting("save_dir", dl_default)

        # 現在のメディア・ダウンロード状態
        self._url = "https://www.youtube.com/watch?v=dQw4w9WgXcQ"
        self._media_title = "Rick Astley - Never Gonna Give You Up"
        self._media_author = "Rick Astley"
        self._media_views = "約 3.1億 回視聴"
        self._media_tags = ["音楽", "公式", "4K"]
        self._mode = "動画"
        self._res = "1080p"
        self._bitrate = "320 kbps"
        self._fmt = "MP4"
        self._filename = "Never Gonna Give You Up"

        self._progress = 78
        self._size_text = "(約 12.3 MB / 15.8 MB)"
        self._dl_state_text = "ダウンロード中..."
        self._paused = False
        self._running = False
        self._stop_worker = False

        root = BoxLayout(orientation="horizontal", size_hint=(1, 1))
        with root.canvas.before:
            Color(*BG_CANVAS)
            self._root_bg = Rectangle(pos=root.pos, size=root.size)
        root.bind(
            pos=lambda _i, v: setattr(self._root_bg, "pos", v),
            size=lambda _i, v: setattr(self._root_bg, "size", v),
        )

        self.sidebar = self._build_sidebar()
        root.add_widget(self.sidebar)

        self.main_area = BoxLayout(orientation="vertical", size_hint_x=1, padding=10, spacing=10)
        root.add_widget(self.main_area)

        self.nav_buttons: dict[str, ActionBtn] = {}
        self.switch_page("home")
        return root

    def _lbl(
        self,
        text: str,
        color=TEXT_DARK,
        bold: bool = False,
        size_hint_x=1,
        size_hint_y=None,
        height=24,
        halign="left",
        shorten: bool = True,
        **kw,
    ):
        lbl = Label(
            text=text,
            color=color,
            bold=bold,
            font_name=self.font_name,
            size_hint_x=size_hint_x,
            size_hint_y=size_hint_y,
            height=height,
            halign=halign,
            valign="middle",
            shorten=shorten,
            shorten_from="right",
            **kw,
        )
        lbl.bind(
            size=lambda inst, val: setattr(
                inst,
                "text_size",
                (max(val[0] - 4, 8), max(val[1] - 2, 8)),
            )
        )
        return lbl

    def _build_sidebar(self) -> BoxLayout:
        sb = PanelBox(
            orientation="vertical",
            fill_color=NAVY_SIDEBAR,
            line_color=NAVY_SIDEBAR,
            size_hint_x=None,
            width=152,
            padding=[10, 14, 10, 10],
            spacing=8,
        )

        # ブランドヘッダー
        brand_row = BoxLayout(orientation="horizontal", spacing=8, size_hint_y=None, height=38)
        badge = PanelBox(fill_color=ACCENT_BLUE, line_color=ACCENT_BLUE, size_hint=(None, None), size=(34, 34))
        badge.add_widget(self._lbl("▶", color=TEXT_WHITE, bold=True, size_hint_x=1, size_hint_y=1, halign="center"))
        brand_row.add_widget(badge)
        brand_row.add_widget(self._lbl("TubeStash", color=TEXT_WHITE, bold=True, height=34))
        sb.add_widget(brand_row)

        self.nav_box = BoxLayout(orientation="vertical", spacing=6, size_hint_y=None)
        self.nav_box.bind(minimum_height=self.nav_box.setter("height"))
        sb.add_widget(self.nav_box)

        sb.add_widget(Widget(size_hint_y=1))

        # 左下マスコット風バッジ
        mascot = PanelBox(
            orientation="vertical",
            fill_color=NAVY_SIDEBAR_ACTIVE,
            line_color=NAVY_SIDEBAR_HOVER,
            size_hint_y=None,
            height=68,
            padding=6,
        )
        mascot.add_widget(self._lbl("(=^・ω・^=)", color=TEXT_WHITE, bold=True, size_hint_y=1, halign="center"))
        mascot.add_widget(self._lbl("Stash Ready", color=TEXT_SIDEBAR_MUTED, height=18, halign="center"))
        sb.add_widget(mascot)

        return sb

    def _refresh_nav_buttons(self, active: str) -> None:
        self.nav_box.clear_widgets()
        self.nav_buttons.clear()
        for key, label in self.NAV_ITEMS:
            is_act = key == active
            btn = ActionBtn(
                text=f"  {label}",
                font_name=self.font_name,
                fill_color=NAVY_SIDEBAR_ACTIVE if is_act else NAVY_SIDEBAR,
                text_color=TEXT_WHITE if is_act else TEXT_SIDEBAR_MUTED,
                line_color=NAVY_SIDEBAR_ACTIVE if is_act else NAVY_SIDEBAR,
                halign="left",
                size_hint_y=None,
                height=38,
            )
            btn.bind(on_press=lambda _b, k=key: self.switch_page(k))
            self.nav_buttons[key] = btn
            self.nav_box.add_widget(btn)

    def switch_page(self, page: str) -> None:
        self._refresh_nav_buttons(page)
        self.main_area.clear_widgets()
        if page == "home":
            self.main_area.add_widget(self._build_home_view())
        elif page == "history":
            self.main_area.add_widget(self._build_history_view())
        elif page == "settings":
            self.main_area.add_widget(self._build_settings_view())
        else:
            self.main_area.add_widget(self._build_about_view())

    def _build_home_view(self) -> BoxLayout:
        layout = BoxLayout(orientation="horizontal", spacing=10, size_hint=(1, 1))

        # 左〜中央メインカラム（約68%）
        center_col = BoxLayout(orientation="vertical", spacing=10, size_hint_x=0.68)

        # 1. URL入力カード
        url_card = PanelBox(orientation="vertical", padding=10, spacing=6, size_hint_y=None, height=84)
        top_lbl_row = BoxLayout(orientation="horizontal", size_hint_y=None, height=20)
        top_lbl_row.add_widget(self._lbl("URLを入力してください", color=TEXT_DARK, bold=True, height=20))
        self.paste_status_lbl = self._lbl("", color=ACCENT_BLUE, height=20, halign="right")
        top_lbl_row.add_widget(self.paste_status_lbl)
        url_card.add_widget(top_lbl_row)

        url_row = BoxLayout(orientation="horizontal", spacing=6, size_hint_y=None, height=36)
        self.url_input = FieldInput(
            font_name=self.font_name,
            text=self._url,
            hint_text="https://...",
            multiline=False,
            size_hint_x=1,
        )
        paste_btn = ActionBtn(text="貼り付け", font_name=self.font_name, size_hint_x=None, width=68)
        paste_btn.bind(on_press=self._on_paste)

        load_btn = ActionBtn(
            text="↓ 読み込む",
            font_name=self.font_name,
            fill_color=BTN_SOFT,
            text_color=TEXT_DARK,
            size_hint_x=None,
            width=92,
        )
        load_btn.bind(on_press=self._on_load_url)

        url_row.add_widget(self.url_input)
        url_row.add_widget(paste_btn)
        url_row.add_widget(load_btn)
        url_card.add_widget(url_row)
        center_col.add_widget(url_card)

        # 2. メディア情報カード（サムネ＋タイトル・投稿者・再生数・タグ）
        media_card = PanelBox(orientation="horizontal", padding=10, spacing=12, size_hint_y=None, height=122)
        thumb = PanelBox(fill_color=THUMB_BG, line_color=CARD_BORDER, size_hint=(None, 1), width=164)
        thumb.add_widget(self._lbl("▶", color=TEXT_WHITE, bold=True, size_hint_x=1, size_hint_y=1, halign="center"))
        media_card.add_widget(thumb)

        meta_col = BoxLayout(orientation="vertical", spacing=4, size_hint_x=1)
        self.title_lbl = self._lbl(self._media_title, color=TEXT_DARK, bold=True, height=26)
        sub_row = BoxLayout(orientation="horizontal", spacing=12, size_hint_y=None, height=22)
        self.author_lbl = self._lbl(f"👤 {self._media_author}", color=TEXT_SUB, size_hint_x=None, width=130, height=22)
        self.views_lbl = self._lbl(f"◎ {self._media_views}", color=TEXT_SUB, size_hint_x=1, height=22)
        sub_row.add_widget(self.author_lbl)
        sub_row.add_widget(self.views_lbl)

        tag_row = BoxLayout(orientation="horizontal", spacing=6, size_hint_y=None, height=24)
        for tg in self._media_tags:
            tb = PanelBox(fill_color=TAG_BG, line_color=CARD_BORDER, size_hint=(None, None), size=(48, 22))
            tb.add_widget(self._lbl(tg, color=ACCENT_BLUE, bold=True, size_hint_x=1, size_hint_y=1, halign="center"))
            tag_row.add_widget(tb)
        tag_row.add_widget(Widget(size_hint_x=1))

        meta_col.add_widget(self.title_lbl)
        meta_col.add_widget(sub_row)
        meta_col.add_widget(tag_row)
        media_card.add_widget(meta_col)
        center_col.add_widget(media_card)

        # 3. モード＆画質・音質カード（画面残りを広げる）
        opt_card = PanelBox(orientation="horizontal", padding=10, spacing=10, size_hint_y=1)

        mode_box = BoxLayout(orientation="vertical", spacing=8, size_hint_x=0.44)
        mode_box.add_widget(self._lbl("↓ ダウンロードモード", color=TEXT_DARK, bold=True, height=22))
        mode_btns = BoxLayout(orientation="horizontal", spacing=8, size_hint_y=None, height=40)
        self.btn_video = ActionBtn(
            text="▷ 動画",
            font_name=self.font_name,
            fill_color=ACCENT_BLUE if self._mode == "動画" else BTN_SOFT,
            text_color=TEXT_WHITE if self._mode == "動画" else TEXT_DARK,
        )
        self.btn_audio = ActionBtn(
            text="♪ 音声のみ",
            font_name=self.font_name,
            fill_color=ACCENT_BLUE if self._mode == "音声のみ" else BTN_SOFT,
            text_color=TEXT_WHITE if self._mode == "音声のみ" else TEXT_DARK,
        )
        self.btn_video.bind(on_press=lambda _b: self._set_mode("動画"))
        self.btn_audio.bind(on_press=lambda _b: self._set_mode("音声のみ"))
        mode_btns.add_widget(self.btn_video)
        mode_btns.add_widget(self.btn_audio)
        mode_box.add_widget(mode_btns)
        mode_box.add_widget(Widget(size_hint_y=1))
        opt_card.add_widget(mode_box)

        qual_box = BoxLayout(orientation="vertical", spacing=6, size_hint_x=0.56)
        qual_box.add_widget(self._lbl("▣ 画質・音質の設定", color=TEXT_DARK, bold=True, height=22))
        qual_box.add_widget(self._lbl("解像度", color=TEXT_SUB, height=18))

        res_row = BoxLayout(orientation="horizontal", spacing=8, size_hint_y=None, height=34)
        self.res_spinner = SelectBox(
            font_name=self.font_name,
            text=self._res,
            values=("1080p", "720p", "480p", "360p"),
        )
        self.res_spinner.bind(text=lambda _s, v: setattr(self, "_res", v))

        self.bitrate_spinner = SelectBox(
            font_name=self.font_name,
            text=self._bitrate,
            values=("320 kbps", "192 kbps", "128 kbps"),
        )
        self.bitrate_spinner.bind(text=lambda _s, v: setattr(self, "_bitrate", v))
        res_row.add_widget(self.res_spinner)
        res_row.add_widget(self.bitrate_spinner)
        qual_box.add_widget(res_row)

        qual_box.add_widget(self._lbl("フォーマット", color=TEXT_SUB, height=18))
        self.fmt_spinner = SelectBox(
            font_name=self.font_name,
            text=self._fmt,
            values=("MP4", "MKV", "WEBM", "MP3"),
            size_hint_y=None,
            height=34,
        )
        self.fmt_spinner.bind(text=self._on_fmt_change)
        qual_box.add_widget(self.fmt_spinner)
        qual_box.add_widget(Widget(size_hint_y=1))
        opt_card.add_widget(qual_box)

        center_col.add_widget(opt_card)

        # 4. ファイル名カード
        file_card = PanelBox(orientation="vertical", padding=10, spacing=6, size_hint_y=None, height=80)
        file_card.add_widget(self._lbl("✎ ファイル名", color=TEXT_DARK, bold=True, height=20))
        f_row = BoxLayout(orientation="horizontal", spacing=6, size_hint_y=None, height=36)
        self.file_input = FieldInput(font_name=self.font_name, text=self._filename, multiline=False, size_hint_x=1)
        self.ext_lbl = self._lbl(f".{self._fmt.lower()}", color=TEXT_SUB, size_hint_x=None, width=44, height=34, halign="center")
        fmt_btn = ActionBtn(text="↻ 自動整形", font_name=self.font_name, size_hint_x=None, width=96)
        fmt_btn.bind(on_press=self._on_auto_format_name)

        f_row.add_widget(self.file_input)
        f_row.add_widget(self.ext_lbl)
        f_row.add_widget(fmt_btn)
        file_card.add_widget(f_row)
        center_col.add_widget(file_card)

        layout.add_widget(center_col)

        # 右カラム（約32%）：ダウンロード進捗 ＋ 最近の履歴
        right_col = BoxLayout(orientation="vertical", spacing=10, size_hint_x=0.32)

        prog_card = PanelBox(orientation="vertical", padding=10, spacing=8, size_hint_y=None, height=176)
        prog_card.add_widget(self._lbl("✎ ダウンロード進捗", color=TEXT_DARK, bold=True, height=22))

        pct_row = BoxLayout(orientation="horizontal", size_hint_y=None, height=28)
        self.pct_lbl = self._lbl(f"{self._progress}%", color=ACCENT_BLUE, bold=True, size_hint_x=None, width=64, height=28)
        self.size_lbl = self._lbl(self._size_text, color=TEXT_SUB, size_hint_x=1, height=28, halign="right")
        pct_row.add_widget(self.pct_lbl)
        pct_row.add_widget(self.size_lbl)
        prog_card.add_widget(pct_row)

        self.prog_bar = ProgressBar(max=100, value=self._progress, size_hint_y=None, height=12)
        prog_card.add_widget(self.prog_bar)

        self.state_lbl = self._lbl(f"↻ {self._dl_state_text}", color=TEXT_SUB, height=20)
        prog_card.add_widget(self.state_lbl)

        ctl_row = BoxLayout(orientation="horizontal", spacing=8, size_hint_y=None, height=38)
        self.pause_btn = ActionBtn(text="❚❚ 一時停止", font_name=self.font_name)
        self.pause_btn.bind(on_press=self._on_pause)
        cancel_btn = ActionBtn(text="✕ キャンセル", font_name=self.font_name)
        cancel_btn.bind(on_press=self._on_cancel)
        ctl_row.add_widget(self.pause_btn)
        ctl_row.add_widget(cancel_btn)
        prog_card.add_widget(ctl_row)

        right_col.add_widget(prog_card)

        # 最近の履歴カード（残りの高さすべて）
        hist_card = PanelBox(orientation="vertical", padding=10, spacing=8, size_hint_y=1)
        h_head = BoxLayout(orientation="horizontal", size_hint_y=None, height=24)
        h_head.add_widget(self._lbl("◷ 最近の履歴", color=TEXT_DARK, bold=True, height=22))
        more_btn = ActionBtn(
            text="すべて見る >",
            font_name=self.font_name,
            fill_color=CARD_BG,
            line_color=CARD_BG,
            text_color=TEXT_SUB,
            size_hint_x=None,
            width=88,
            height=22,
        )
        more_btn.bind(on_press=lambda _b: self.switch_page("history"))
        h_head.add_widget(more_btn)
        hist_card.add_widget(h_head)

        self.recent_list_box = BoxLayout(orientation="vertical", spacing=6, size_hint_y=1)
        hist_card.add_widget(self.recent_list_box)
        self._reload_recent_history()

        right_col.add_widget(hist_card)
        layout.add_widget(right_col)

        return layout

    def _reload_recent_history(self) -> None:
        if not hasattr(self, "recent_list_box"):
            return
        self.recent_list_box.clear_widgets()
        rows = self.db.recent_history(limit=3)
        for r in rows:
            item = PanelBox(orientation="horizontal", padding=6, spacing=8, size_hint_y=None, height=52)
            art = PanelBox(fill_color=THUMB_BG, line_color=CARD_BORDER, size_hint=(None, None), size=(40, 40))
            art.add_widget(self._lbl(r["ext"][:3], color=TEXT_WHITE, bold=True, size_hint_x=1, size_hint_y=1, halign="center"))
            item.add_widget(art)

            txt_col = BoxLayout(orientation="vertical", spacing=2, size_hint_x=1)
            txt_col.add_widget(self._lbl(r["title"], color=TEXT_DARK, bold=True, height=20))
            txt_col.add_widget(self._lbl(f"{r['ext']} • {r['size_label']}", color=TEXT_SUB, height=18))
            item.add_widget(txt_col)

            re_btn = ActionBtn(text="↓", font_name=self.font_name, size_hint=(None, None), size=(28, 28))
            re_btn.bind(on_press=lambda _b, rec=r: self._quick_re_download(rec))
            item.add_widget(re_btn)
            self.recent_list_box.add_widget(item)
        self.recent_list_box.add_widget(Widget(size_hint_y=1))

    def _quick_re_download(self, rec: dict[str, Any]) -> None:
        self._url = rec["url"]
        self._media_title = rec["title"]
        self._filename = rec["title"]
        self._fmt = rec["ext"]
        self.url_input.text = self._url
        self.title_lbl.text = self._media_title
        self.file_input.text = self._filename
        self.ext_lbl.text = f".{self._fmt.lower()}"
        self._start_download_worker()

    def _set_mode(self, mode: str) -> None:
        self._mode = mode
        if mode == "音声のみ":
            self._fmt = "MP3"
        else:
            self._fmt = "MP4"
        self.switch_page("home")

    def _on_fmt_change(self, _sp, val: str) -> None:
        self._fmt = val
        if hasattr(self, "ext_lbl"):
            self.ext_lbl.text = f".{val.lower()}"

    def _on_paste(self, _btn) -> None:
        txt = read_clipboard_text()
        if txt:
            self._url = txt
            self.url_input.text = txt
            self.url_input.focus = True
            self.paste_status_lbl.text = "貼り付け完了"
        else:
            self.url_input.focus = True
            self.paste_status_lbl.text = "長押しでも貼り付け可"

    def _on_load_url(self, _btn) -> None:
        raw = (self.url_input.text or "").strip()
        if not raw:
            self.paste_status_lbl.text = "URLを入力してください"
            return
        self._url = raw
        slug = Path(raw.split("?")[0].rstrip("/")).name or "media_item"
        if len(slug) > 34:
            slug = slug[:34]
        self._media_title = slug
        self._media_author = raw.split("/")[2] if "://" in raw else "Media"
        self._media_views = "取得準備完了"
        self._filename = Path(slug).stem or slug
        self.title_lbl.text = self._media_title
        self.author_lbl.text = f"👤 {self._media_author}"
        self.views_lbl.text = f"◎ {self._media_views}"
        self.file_input.text = self._filename
        self.paste_status_lbl.text = "読み込み完了"
        self._start_download_worker()

    def _on_auto_format_name(self, _btn) -> None:
        raw = (self.file_input.text or self._media_title).strip()
        cleaned = re.sub(r'[\\/:*?"<>|]+', " ", raw)
        cleaned = re.sub(r"\s+", " ", cleaned).strip() or "media_file"
        self._filename = cleaned
        self.file_input.text = cleaned
        self.paste_status_lbl.text = "ファイル名整形済"

    def _on_pause(self, _btn) -> None:
        if not self._running:
            self._start_download_worker()
            return
        self._paused = not self._paused
        if self._paused:
            self._dl_state_text = "一時停止中"
            self.pause_btn.text = "▶ 再開"
            self.state_lbl.text = f"❚❚ {self._dl_state_text}"
        else:
            self._dl_state_text = "ダウンロード中..."
            self.pause_btn.text = "❚❚ 一時停止"
            self.state_lbl.text = f"↻ {self._dl_state_text}"

    def _on_cancel(self, _btn) -> None:
        self._stop_worker = True
        self._running = False
        self._paused = False
        self._progress = 0
        self._size_text = "(約 0.0 MB / 15.8 MB)"
        self._dl_state_text = "キャンセルされました"
        self.pct_lbl.text = "0%"
        self.size_lbl.text = self._size_text
        self.prog_bar.value = 0
        self.state_lbl.text = f"✕ {self._dl_state_text}"
        self.pause_btn.text = "❚❚ 一時停止"

    def _start_download_worker(self) -> None:
        if self._running:
            return
        self._running = True
        self._stop_worker = False
        self._paused = False
        self._progress = 0
        self.pause_btn.text = "❚❚ 一時停止"

        def _run():
            total_mb = 15.8 if self._mode == "動画" else 4.2
            for p in range(0, 101, 5):
                while self._paused and not self._stop_worker:
                    time.sleep(0.1)
                if self._stop_worker:
                    break
                cur_mb = round(total_mb * p / 100.0, 1)
                self._progress = p
                self._size_text = f"(約 {cur_mb} MB / {total_mb} MB)"
                self._dl_state_text = "ダウンロード中..." if p < 100 else "完了"
                Clock.schedule_once(lambda _dt, pr=p, sz=self._size_text, st=self._dl_state_text: self._sync_progress_ui(pr, sz, st), 0)
                time.sleep(0.12)

            if not self._stop_worker:
                fname = (self.file_input.text or self._filename or self._media_title).strip()
                self.db.add_history(fname, self._fmt, f"{total_mb} MB", self._url, self._mode, self._res if self._mode == "動画" else self._bitrate)
                Clock.schedule_once(lambda _dt: self._reload_recent_history(), 0)
            self._running = False

        threading.Thread(target=_run, daemon=True).start()

    def _sync_progress_ui(self, pct: int, size_txt: str, state_txt: str) -> None:
        if not hasattr(self, "pct_lbl"):
            return
        self.pct_lbl.text = f"{pct}%"
        self.size_lbl.text = size_txt
        self.prog_bar.value = pct
        self.state_lbl.text = f"↻ {state_txt}"

    def _build_history_view(self) -> BoxLayout:
        box = PanelBox(orientation="vertical", padding=12, spacing=8, size_hint=(1, 1))
        top = BoxLayout(orientation="horizontal", size_hint_y=None, height=36)
        top.add_widget(self._lbl("ダウンロード履歴", color=TEXT_DARK, bold=True, height=34))
        clr = ActionBtn(text="履歴をクリア", font_name=self.font_name, size_hint_x=None, width=110)
        clr.bind(on_press=lambda _b: (self.db.clear_history(), self.switch_page("history")))
        top.add_widget(clr)
        box.add_widget(top)

        sv = ScrollView(size_hint_y=1)
        col = BoxLayout(orientation="vertical", spacing=6, size_hint_y=None)
        col.bind(minimum_height=col.setter("height"))
        for r in self.db.recent_history(limit=50):
            row = PanelBox(orientation="horizontal", padding=8, spacing=8, size_hint_y=None, height=48)
            row.add_widget(self._lbl(f"[{r['ext']}] {r['title']} ({r['size_label']})", color=TEXT_DARK, bold=True, height=30))
            row.add_widget(self._lbl(r["created_at"], color=TEXT_SUB, size_hint_x=None, width=120, height=30, halign="right"))
            col.add_widget(row)
        sv.add_widget(col)
        box.add_widget(sv)
        return box

    def _build_settings_view(self) -> BoxLayout:
        box = PanelBox(orientation="vertical", padding=14, spacing=10, size_hint=(1, 1))
        box.add_widget(self._lbl("設定", color=TEXT_DARK, bold=True, height=28))
        row = BoxLayout(orientation="horizontal", spacing=8, size_hint_y=None, height=38)
        row.add_widget(self._lbl("保存先フォルダ", color=TEXT_SUB, size_hint_x=None, width=110, height=36))
        s_in = FieldInput(font_name=self.font_name, text=self.save_dir, multiline=False)
        row.add_widget(s_in)
        box.add_widget(row)
        box.add_widget(Widget(size_hint_y=1))

        save_b = ActionBtn(
            text="保存",
            font_name=self.font_name,
            fill_color=ACCENT_BLUE,
            text_color=TEXT_WHITE,
            size_hint=(None, None),
            size=(100, 36),
        )

        def _do_save(_b):
            self.save_dir = s_in.text.strip() or self.save_dir
            self.db.set_setting("save_dir", self.save_dir)
            pop = Popup(
                title="保存完了",
                title_font=self.font_name or "Roboto",
                content=self._lbl("保存先を更新しました。", color=TEXT_WHITE, halign="center"),
                size_hint=(0.5, 0.3),
            )
            pop.open()

        save_b.bind(on_press=_do_save)
        box.add_widget(save_b)
        return box

    def _build_about_view(self) -> BoxLayout:
        box = PanelBox(orientation="vertical", padding=14, spacing=8, size_hint=(1, 1))
        box.add_widget(self._lbl("TubeStash について", color=TEXT_DARK, bold=True, height=28))
        box.add_widget(self._lbl("メディア管理・取得ツール（Android Kivy）", color=TEXT_SUB, height=24))
        box.add_widget(self._lbl(f"データ保存先: {self.data_dir}", color=TEXT_SUB, height=24))
        box.add_widget(Widget(size_hint_y=1))
        return box


if __name__ == "__main__":
    TubeStashApp().run()
