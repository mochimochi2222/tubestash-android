"""TubeStash Android (Kivy) 最小実行プロトタイプ"""

from pathlib import Path
import os
import sqlite3
from datetime import datetime

from kivy.app import App
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.label import Label
from kivy.uix.textinput import TextInput
from kivy.uix.button import Button
from kivy.uix.spinner import Spinner
from kivy.utils import platform


def _default_data_dir(app: App) -> Path:
    if platform == "android":
        try:
            from android.storage import app_storage_path  # type: ignore
            return Path(app_storage_path())
        except Exception:
            pass
    base = app.user_data_dir if app and app.user_data_dir else str(Path.cwd())
    return Path(base)


class TubeStashAndroidApp(App):
    def build(self):
        self.title = "TubeStash Mobile"
        self.data_dir = _default_data_dir(self)
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.db_path = self.data_dir / "tubestash_mobile.db"
        self._init_db()

        root = BoxLayout(orientation="vertical", padding=16, spacing=12)

        root.add_widget(Label(text="TubeStash (Android Kivy Prototype)", size_hint_y=None, height=44))

        self.url_input = TextInput(
            hint_text="URL またはメモを入力...",
            multiline=False,
            size_hint_y=None,
            height=48,
        )
        root.add_widget(self.url_input)

        self.mode_spinner = Spinner(
            text="video (mp4)",
            values=("video (mp4)", "audio (mp3)"),
            size_hint_y=None,
            height=48,
        )
        root.add_widget(self.mode_spinner)

        btn_row = BoxLayout(orientation="horizontal", spacing=10, size_hint_y=None, height=50)
        save_btn = Button(text="履歴に追加")
        save_btn.bind(on_press=self._on_add_record)
        refresh_btn = Button(text="履歴更新")
        refresh_btn.bind(on_press=self._refresh_history)
        btn_row.add_widget(save_btn)
        btn_row.add_widget(refresh_btn)
        root.add_widget(btn_row)

        self.status_label = Label(
            text=f"保存先: {self.db_path}",
            size_hint_y=None,
            height=54,
        )
        root.add_widget(self.status_label)

        self.history_label = Label(
            text="履歴を読み込み中...",
            valign="top",
            halign="left",
        )
        self.history_label.bind(size=self._update_text_size)
        root.add_widget(self.history_label)

        self._refresh_history()
        return root

    def _update_text_size(self, instance, value):
        instance.text_size = (value[0], None)

    def _init_db(self) -> None:
        conn = sqlite3.connect(str(self.db_path))
        try:
            cur = conn.cursor()
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS mobile_items (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    created_at TEXT NOT NULL,
                    source_url TEXT NOT NULL,
                    mode TEXT NOT NULL
                )
                """
            )
            conn.commit()
        finally:
            conn.close()

    def _on_add_record(self, _instance) -> None:
        src = (self.url_input.text or "").strip()
        if not src:
            self.status_label.text = "URLまたはテキストを入力してください。"
            return

        mode = self.mode_spinner.text
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        conn = sqlite3.connect(str(self.db_path))
        try:
            cur = conn.cursor()
            cur.execute(
                "INSERT INTO mobile_items (created_at, source_url, mode) VALUES (?, ?, ?)",
                (now, src, mode),
            )
            conn.commit()
        finally:
            conn.close()

        self.url_input.text = ""
        self.status_label.text = f"保存しました ({mode}): {src}"
        self._refresh_history()

    def _refresh_history(self, _instance=None) -> None:
        conn = sqlite3.connect(str(self.db_path))
        try:
            cur = conn.cursor()
            cur.execute("SELECT id, created_at, source_url, mode FROM mobile_items ORDER BY id DESC LIMIT 15")
            rows = cur.fetchall()
        finally:
            conn.close()

        if not rows:
            self.history_label.text = "履歴はまだありません。"
            return

        lines = [f"#{r[0]} [{r[3]}] {r[2]} ({r[1]})" for r in rows]
        self.history_label.text = "
".join(lines)


if __name__ == "__main__":
    TubeStashAndroidApp().run()
