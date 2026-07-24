"""pytest 共通設定。

conftest.py は各テストモジュールより先に読み込まれるため、
PySide6 のインポート前に確実にオフスクリーン描画を設定できる。
(GUIテストをディスプレイのないCI環境でも動かすため)
"""

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
