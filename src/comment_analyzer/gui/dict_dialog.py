"""ユーザー辞書エディタダイアログ。

内蔵辞書に追加・上書きする単語とスコアを GUI から編集し、
JSON ファイルに保存する。
"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
)

from comment_analyzer.config.user_dict import default_user_dict_path, load_user_dict, save_user_dict


class UserDictDialog(QDialog):
    """ユーザー辞書を編集するダイアログ。

    テーブルで単語とスコアを一覧表示し、行の追加・削除と OK/キャンセルを提供する。
    OK 時は空単語をスキップし、重複単語は後の行を優先してまとめ、ファイルに保存する。

    Parameters
    ----------
    path:
        辞書ファイルのパス。None の場合は default_user_dict_path() を使用する。
        テストから任意の tmp_path を注入するために使う。
    parent:
        親ウィジェット。
    """

    def __init__(self, path: Path | None = None, parent=None) -> None:
        super().__init__(parent)
        self._path = path if path is not None else default_user_dict_path()
        self.setWindowTitle("ユーザー辞書の編集")
        self.resize(500, 400)
        self._build_ui()
        self._load_entries()

    def _build_ui(self) -> None:
        """UI を構築する。"""
        layout = QVBoxLayout(self)
        layout.setSpacing(8)

        # 説明ラベル
        desc = QLabel(
            "内蔵辞書に単語を追加・上書きできます(同じ単語は追加分が優先)。"
            "スコアは -1.0(ネガティブ)〜1.0(ポジティブ)。"
            "変更は次回『▶ 開始』から反映されます。"
        )
        desc.setWordWrap(True)
        layout.addWidget(desc)

        # テーブル: 2列「単語」「スコア」
        self._table = QTableWidget(0, 2)
        self._table.setHorizontalHeaderLabels(["単語", "スコア"])
        self._table.horizontalHeader().setStretchLastSection(True)
        self._table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self._table.verticalHeader().setDefaultSectionSize(28)
        layout.addWidget(self._table, 1)

        # 行追加・削除ボタン
        btn_row = QHBoxLayout()
        add_btn = QPushButton("＋ 行を追加")
        add_btn.clicked.connect(self._add_row)
        btn_row.addWidget(add_btn)

        del_btn = QPushButton("－ 選択行を削除")
        del_btn.clicked.connect(self._delete_selected_rows)
        btn_row.addWidget(del_btn)

        btn_row.addStretch()
        layout.addLayout(btn_row)

        # OK / キャンセル
        button_box = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        button_box.accepted.connect(self._on_accept)
        button_box.rejected.connect(self.reject)
        layout.addWidget(button_box)

    def _load_entries(self) -> None:
        """辞書ファイルからエントリをロードしてテーブルに表示する。"""
        entries = load_user_dict(self._path)
        for word in sorted(entries):
            self._append_row(word, entries[word])

    def _append_row(self, word: str = "", score: float = 0.0) -> None:
        """テーブルに1行追加する。"""
        row = self._table.rowCount()
        self._table.insertRow(row)

        # 単語列
        word_item = QTableWidgetItem(word)
        self._table.setItem(row, 0, word_item)

        # スコア列: QDoubleSpinBox をセルウィジェットとして使用
        spin = QDoubleSpinBox()
        spin.setRange(-1.0, 1.0)
        spin.setSingleStep(0.1)
        spin.setDecimals(1)
        spin.setValue(score)
        self._table.setCellWidget(row, 1, spin)

    def _add_row(self) -> None:
        """テーブルに空行を1行追加する。"""
        self._append_row()

    def _delete_selected_rows(self) -> None:
        """選択中の行を削除する。複数行選択に対応。"""
        selected = sorted(
            {idx.row() for idx in self._table.selectedIndexes()},
            reverse=True,
        )
        for row in selected:
            self._table.removeRow(row)

    def _on_accept(self) -> None:
        """OK ボタン押下時に辞書を保存してダイアログを閉じる。

        空の単語はスキップし、重複単語は後の行を優先する。
        """
        entries: dict[str, float] = {}
        for row in range(self._table.rowCount()):
            item = self._table.item(row, 0)
            word = item.text().strip() if item else ""
            if not word:
                continue
            spin = self._table.cellWidget(row, 1)
            score = spin.value() if spin is not None else 0.0
            entries[word] = score

        save_user_dict(entries, self._path)
        self.accept()
