"""About ダイアログ。

バージョン・ライセンス・依存ライブラリの情報を表示する。
"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QHBoxLayout,
    QLabel,
    QVBoxLayout,
)

from comment_analyzer import __version__


class AboutDialog(QDialog):
    """バージョン・ライセンス等の情報を表示するダイアログ。

    Parameters
    ----------
    parent:
        親ウィジェット。
    """

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Comment Analyzer について")
        self._build_ui()

    def _build_ui(self) -> None:
        """UI を構築する。"""
        layout = QVBoxLayout(self)
        layout.setSpacing(12)

        # ─── アイコン + アプリ名/バージョン(横並び) ─────────────────────────
        header_row = QHBoxLayout()
        header_row.setSpacing(12)

        # アイコン: ファイルが無ければスキップ(クラッシュしない)
        icon_path = Path(__file__).resolve().parent.parent / "assets" / "icon.png"
        if icon_path.exists():
            pixmap = QPixmap(str(icon_path))
            if not pixmap.isNull():
                scaled = pixmap.scaled(
                    64,
                    64,
                    Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation,
                )
                icon_label = QLabel()
                icon_label.setPixmap(scaled)
                header_row.addWidget(icon_label)

        # アプリ名とバージョン(縦積み)
        name_version_layout = QVBoxLayout()
        name_version_layout.setSpacing(2)

        name_label = QLabel("Comment Analyzer")
        name_font = name_label.font()
        name_font.setBold(True)
        name_font.setPointSize(name_font.pointSize() + 4)
        name_label.setFont(name_font)
        name_version_layout.addWidget(name_label)

        self._version_label = QLabel(f"バージョン {__version__}")
        name_version_layout.addWidget(self._version_label)

        header_row.addLayout(name_version_layout)
        header_row.addStretch()
        layout.addLayout(header_row)

        # ─── 説明 ─────────────────────────────────────────────────────────
        desc_label = QLabel(
            "ライブ配信のコメントをリアルタイムに取得し、"
            "ポジティブ/ネガティブを自動判定して可視化するツールです。"
        )
        desc_label.setWordWrap(True)
        layout.addWidget(desc_label)

        # ─── ライセンス情報 ───────────────────────────────────────────────
        license_label = QLabel(
            "ライセンス: MIT License\n"
            "主な依存ライブラリ: PySide6 (LGPL-3.0) / Janome (Apache-2.0) / "
            "matplotlib (PSFベース・BSD系) / requests (Apache-2.0) / platformdirs (MIT)\n"
            "感情判定の極性辞書は本プロジェクトのオリジナルです。"
            "アプリアイコンはAI(ChatGPT)で生成した画像です。"
        )
        license_label.setWordWrap(True)
        layout.addWidget(license_label)

        # ─── GitHub リンク ───────────────────────────────────────────────
        github_label = QLabel(
            '<a href="https://github.com/mu5dvlp/comment-analyzer">GitHub リポジトリ</a>'
        )
        github_label.setOpenExternalLinks(True)
        github_label.setTextFormat(Qt.TextFormat.RichText)
        layout.addWidget(github_label)

        # ─── 閉じるボタン ────────────────────────────────────────────────
        button_box = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        button_box.rejected.connect(self.reject)
        layout.addWidget(button_box)
