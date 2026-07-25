"""頻出ワード除外リストエディタダイアログ。

頻出ワードタブに表示したくない単語を GUI から編集し、
JSON ファイルに保存する。
"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtWidgets import (
    QAbstractItemView,
    QDialog,
    QDialogButtonBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QPushButton,
    QVBoxLayout,
)

from comment_analyzer.config.exclude_words import (
    default_exclude_words_path,
    load_exclude_words,
    save_exclude_words,
)


class ExcludeWordsDialog(QDialog):
    """頻出ワード除外リストを編集するダイアログ。

    リストで単語を一覧表示し、追加・削除と OK/キャンセルを提供する。
    OK 時はリストの内容をファイルに保存する。

    Parameters
    ----------
    path:
        除外リストファイルのパス。None の場合は default_exclude_words_path() を使用する。
        テストから任意の tmp_path を注入するために使う。
    parent:
        親ウィジェット。
    """

    def __init__(self, path: Path | None = None, parent=None) -> None:
        super().__init__(parent)
        self._path = path if path is not None else default_exclude_words_path()
        self.setWindowTitle("除外リストの編集")
        self.resize(400, 400)
        self._build_ui()
        self._load_words()

    def _build_ui(self) -> None:
        """UI を構築する。"""
        layout = QVBoxLayout(self)
        layout.setSpacing(8)

        # 説明ラベル
        desc = QLabel(
            "頻出ワードに表示しない単語を登録します。"
            "集計は継続するため、除外を解除すると表示に戻ります。"
        )
        desc.setWordWrap(True)
        layout.addWidget(desc)

        # 入力欄 + 追加ボタン
        input_row = QHBoxLayout()
        self._input_edit = QLineEdit()
        self._input_edit.setPlaceholderText("除外する単語を入力")
        self._input_edit.returnPressed.connect(self._add_word)
        input_row.addWidget(self._input_edit, 1)

        self._add_btn = QPushButton("＋ 追加")
        self._add_btn.clicked.connect(self._add_word)
        input_row.addWidget(self._add_btn)
        layout.addLayout(input_row)

        # 単語リスト
        self._list = QListWidget()
        self._list.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        layout.addWidget(self._list, 1)

        # 削除ボタン
        self._del_btn = QPushButton("－ 選択を削除")
        self._del_btn.clicked.connect(self._delete_selected)
        layout.addWidget(self._del_btn)

        # OK / キャンセル
        button_box = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        button_box.accepted.connect(self._on_accept)
        button_box.rejected.connect(self.reject)
        layout.addWidget(button_box)

    def _load_words(self) -> None:
        """除外リストファイルからロードして一覧に表示する(ソート済み)。"""
        words = load_exclude_words(self._path)
        for word in sorted(words):
            self._list.addItem(word)

    def _add_word(self) -> None:
        """入力欄の単語をリストに追加する。空・重複は無視し、追加後は入力欄をクリアする。"""
        word = self._input_edit.text().strip()
        if not word:
            return
        # 重複チェック
        existing = [self._list.item(i).text() for i in range(self._list.count())]
        if word in existing:
            self._input_edit.clear()
            return
        self._list.addItem(word)
        self._input_edit.clear()

    def _delete_selected(self) -> None:
        """選択中の単語を削除する。複数選択に対応。"""
        selected_rows = sorted(
            {idx.row() for idx in self._list.selectedIndexes()},
            reverse=True,
        )
        for row in selected_rows:
            self._list.takeItem(row)

    def _on_accept(self) -> None:
        """OK ボタン押下時に除外リストを保存してダイアログを閉じる。"""
        words = [self._list.item(i).text() for i in range(self._list.count())]
        save_exclude_words(words, self._path)
        self.accept()
