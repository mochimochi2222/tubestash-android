TubeStash Android (Kivy) 最小APKプロトタイプ
============================================

PC版 (PySide6 + Windows向け処理) をそのままAPK化することはできないため、
スマホで画面起動・入力・SQLite保存を試せる最小構成のKivyアプリと、
GitHub Actions でAPKを自動ビルドするためのファイル一式を用意しています。

■ 使い方（GitHub Actions で最短APK化）
1. GitHub に新しいリポジトリを作成し、このフォルダ構成をアップロードします。
   - TubeStash_Android_Kivy/main.py
   - TubeStash_Android_Kivy/buildozer.spec
   - .github/workflows/build_apk.yml
2. GitHub の「Actions」タブからワークフローを実行します。
3. 完了後、Artifacts（tubestash-android-apk）から .apk をダウンロードします。
4. Androidスマホへ .apk を送り、インストールして起動します。

※ 本格的な動画・音声の取得や変換（yt-dlp / FFmpeg）を組み込む場合は、
   端末仕様や各サービスの利用規約・著作権法を遵守したうえで段階的に拡張してください。
