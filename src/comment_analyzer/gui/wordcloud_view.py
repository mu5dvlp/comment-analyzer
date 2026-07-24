"""ワードクラウド表示ウィジェット。

WordCloudView は QLabel を継承し、word_counts を受け取ってワードクラウド画像を
リサイズして表示する。wordcloud の生成は重いため、語彙が変化しない場合はスキップする。
"""

from __future__ import annotations

import io

from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import QLabel

from comment_analyzer.utils.fonts import find_japanese_font

_WORDCLOUD_WIDTH = 800
_WORDCLOUD_HEIGHT = 500


class WordCloudView(QLabel):
    """ワードクラウドを表示する QLabel ベースのウィジェット。

    update_words(word_counts) を呼ぶと画像を再生成・表示する。
    語彙が前回と同一の場合は再生成をスキップする。
    """

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setMinimumSize(300, 200)
        self._last_word_counts: tuple[tuple[str, int], ...] = ()
        self._font_path = find_japanese_font()
        self.setText("コメント待機中...")

    def update_words(self, word_counts: tuple[tuple[str, int], ...]) -> None:
        """ワードカウントを受け取り、ワードクラウドを更新する。

        word_counts が空なら「コメント待機中...」テキストを表示する。
        前回と同じ語彙なら再生成をスキップする。
        """
        if not word_counts:
            self.setPixmap(QPixmap())
            self.setText("コメント待機中...")
            self._last_word_counts = ()
            return

        # 語彙が変化していなければスキップ
        if word_counts == self._last_word_counts:
            return
        self._last_word_counts = word_counts

        if self._font_path is None:
            self.setText("日本語フォントが見つかりません")
            return

        self._render_wordcloud(word_counts)

    def _render_wordcloud(self, word_counts: tuple[tuple[str, int], ...]) -> None:
        """ワードクラウドを生成して QPixmap に変換し、ラベルに設定する。"""
        try:
            from wordcloud import WordCloud  # type: ignore[import-untyped]
        except ImportError:
            self.setText("wordcloud パッケージが見つかりません")
            return

        freq = dict(word_counts)
        wc = WordCloud(
            font_path=self._font_path,
            width=_WORDCLOUD_WIDTH,
            height=_WORDCLOUD_HEIGHT,
            background_color="white",
        ).generate_from_frequencies(freq)

        img = wc.to_image()
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        buf.seek(0)

        pixmap = QPixmap()
        pixmap.loadFromData(buf.read())

        # アスペクト比を維持してウィジェットサイズに合わせてスケール
        scaled = pixmap.scaled(
            self.size(),
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
        self.setText("")
        self.setPixmap(scaled)

    def resizeEvent(self, event) -> None:  # type: ignore[override]
        """リサイズ時に現在のピクスマップを再スケールする。"""
        super().resizeEvent(event)
        if not self._last_word_counts:
            return
        # ピクスマップがある場合のみ再スケール
        current = self.pixmap()
        if current and not current.isNull():
            scaled = current.scaled(
                self.size(),
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
            self.setPixmap(scaled)
