"""選択コメントの感情判定内訳と形態素解析結果を表示するウィジェット。"""

from __future__ import annotations

from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QLabel,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from comment_analyzer.domain.interfaces import Tokenizer
from comment_analyzer.domain.models import AnalyzedComment, Sentiment

# 感情極性の表示名
_SENTIMENT_LABELS: dict[Sentiment, str] = {
    Sentiment.POSITIVE: "ポジティブ",
    Sentiment.NEGATIVE: "ネガティブ",
    Sentiment.NEUTRAL: "中立",
}

# 極性辞書ヒット行のハイライト色
_HIT_BG_COLOR = QColor("#fff9c4")


class AnalysisDetailView(QWidget):
    """選択コメントの感情判定内訳と形態素解析結果を表示するウィジェット。

    Parameters
    ----------
    tokenizer:
        形態素解析器。None の場合はトークン表を構築しない。
    parent:
        親ウィジェット。
    """

    def __init__(self, tokenizer: Tokenizer | None = None, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._tokenizer = tokenizer
        self._build_ui()

    def _build_ui(self) -> None:
        """ウィジェットのレイアウトを構築する。"""
        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(8)

        # コメント表示ラベル(未選択時はグレーのガイドメッセージ)
        self._comment_label = QLabel("左のフィードでコメントを選択してください")
        self._comment_label.setWordWrap(True)
        self._comment_label.setStyleSheet("color: #757575;")
        layout.addWidget(self._comment_label)

        # 判定結果ラベル
        self._result_label = QLabel("")
        self._result_label.setWordWrap(True)
        layout.addWidget(self._result_label)

        # 形態素解析結果テーブル
        self._token_table = QTableWidget(0, 3)
        self._token_table.setHorizontalHeaderLabels(["表層形", "基本形", "品詞"])
        self._token_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self._token_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self._token_table.verticalHeader().setVisible(False)
        self._token_table.horizontalHeader().setStretchLastSection(True)
        layout.addWidget(self._token_table, 1)

    def show_analyzed(self, ac: AnalyzedComment | None) -> None:
        """選択コメントの解析詳細を表示する。

        Parameters
        ----------
        ac:
            表示対象の解析済みコメント。None のとき未選択状態に戻す。
        """
        if ac is None:
            self._comment_label.setText("左のフィードでコメントを選択してください")
            self._comment_label.setStyleSheet("color: #757575;")
            self._result_label.setText("")
            self._token_table.setRowCount(0)
            return

        # コメントラベル更新
        self._comment_label.setText(f"{ac.comment.author_name}: {ac.comment.text}")
        self._comment_label.setStyleSheet("")

        # 判定結果ラベル更新
        sentiment_label = _SENTIMENT_LABELS.get(ac.score.sentiment, str(ac.score.sentiment))
        score_str = f"{ac.score.score:+.2f}"
        if ac.score.matched_words:
            words_str = ", ".join(ac.score.matched_words)
            result_text = f"判定: {sentiment_label}(スコア {score_str}) | 根拠語: {words_str}"
        else:
            result_text = (
                f"判定: {sentiment_label}(スコア {score_str}) | 根拠語: なし(辞書にヒットせず中立)"
            )
        self._result_label.setText(result_text)

        # トークン表の構築
        self._token_table.setRowCount(0)
        if self._tokenizer is None:
            return

        tokens = self._tokenizer.tokenize(ac.comment.text)
        # 否定検出時の根拠語は「ヒット語+否定語」形式(例: 悪い+ない)のため、
        # 分解して両方のトークンをハイライト対象にする
        matched: set[str] = set()
        for word in ac.score.matched_words:
            matched.update(word.split("+"))
        self._token_table.setRowCount(len(tokens))
        for row, token in enumerate(tokens):
            surface_item = QTableWidgetItem(token.surface)
            base_item = QTableWidgetItem(token.base_form)
            pos_item = QTableWidgetItem(token.part_of_speech)

            # 極性辞書ヒット語の行をハイライト
            if token.base_form in matched or token.surface in matched:
                for item in (surface_item, base_item, pos_item):
                    item.setBackground(_HIT_BG_COLOR)
                    item.setToolTip("極性辞書にヒット")

            self._token_table.setItem(row, 0, surface_item)
            self._token_table.setItem(row, 1, base_item)
            self._token_table.setItem(row, 2, pos_item)
