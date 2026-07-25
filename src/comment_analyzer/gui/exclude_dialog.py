"""頻出ワード除外リストエディタダイアログ。

頻出ワードタブに表示したくない単語を GUI から編集し、
JSON ファイルに保存する。
"""

from __future__ import annotations

import json
from pathlib import Path

from PySide6.QtWidgets import (
    QAbstractItemView,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QMessageBox,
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

        # 削除・インポート・エクスポートボタン行
        btn_row = QHBoxLayout()
        self._del_btn = QPushButton("－ 選択を削除")
        self._del_btn.clicked.connect(self._delete_selected)
        btn_row.addWidget(self._del_btn)

        btn_row.addStretch()

        self._import_btn = QPushButton("📥 インポート...")
        self._import_btn.clicked.connect(self._on_import)
        btn_row.addWidget(self._import_btn)

        self._export_btn = QPushButton("📤 エクスポート...")
        self._export_btn.clicked.connect(self._on_export)
        btn_row.addWidget(self._export_btn)

        layout.addLayout(btn_row)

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

    def _collect_words(self) -> list[str]:
        """リストの現在の内容を文字列リストとして収集する。"""
        return [self._list.item(i).text() for i in range(self._list.count())]

    def _on_accept(self) -> None:
        """OK ボタン押下時に除外リストを保存してダイアログを閉じる。"""
        save_exclude_words(self._collect_words(), self._path)
        self.accept()

    def _export_to(self, path: Path) -> None:
        """現在のエディタ内容を指定パスに書き出す。

        Parameters
        ----------
        path:
            書き出し先のファイルパス。
        """
        save_exclude_words(self._collect_words(), path)

    def _on_export(self) -> None:
        """エクスポートボタン押下時の処理。ファイル選択ダイアログを表示して書き出す。"""
        path_str, _ = QFileDialog.getSaveFileName(
            self,
            "エクスポート先を選択",
            str(Path.home() / "exclude_words.json"),
            "JSONファイル (*.json)",
        )
        if not path_str:
            return
        self._export_to(Path(path_str))
        count = len(self._collect_words())
        QMessageBox.information(self, "エクスポート完了", f"{count} 語をエクスポートしました。")

    def _apply_import(self, words: list[str], mode: str) -> None:
        """インポートした単語リストをエディタに適用する。

        Parameters
        ----------
        words:
            インポートする単語リスト。
        mode:
            ``"overwrite"`` の場合は現在の内容を置き換える(ソート表示)。
            ``"merge"`` の場合は現在の内容に未登録の単語だけ末尾追加する。
        """
        if mode == "overwrite":
            self._list.clear()
            for word in sorted(words):
                self._list.addItem(word)
        else:
            existing = set(self._collect_words())
            for word in words:
                if word not in existing:
                    self._list.addItem(word)
                    existing.add(word)

    def _on_import(self) -> None:
        """インポートボタン押下時の処理。ファイル選択・検証・モード選択を行いエディタに反映する。"""
        path_str, _ = QFileDialog.getOpenFileName(
            self,
            "インポートするファイルを選択",
            str(Path.home()),
            "JSONファイル (*.json)",
        )
        if not path_str:
            return

        path = Path(path_str)
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            QMessageBox.warning(
                self,
                "読み込みエラー",
                "ファイルを読み込めませんでした(JSONとして解釈できません)。",
            )
            return

        if not isinstance(raw, list):
            QMessageBox.warning(
                self,
                "形式エラー",
                "形式が不正です(単語のJSON配列ではありません)。",
            )
            return

        words = load_exclude_words(path)
        if not words:
            QMessageBox.warning(self, "エントリなし", "有効なエントリがありませんでした。")
            return

        # モード選択ダイアログ
        msg = QMessageBox(self)
        msg.setWindowTitle("インポート方法の選択")
        msg.setText("インポート方法を選んでください。")
        msg.setInformativeText(
            "上書き: 現在の内容を読み込んだ内容で置き換えます。\n"
            "追加: 現在の内容に読み込んだ内容を足します(重複する単語はスキップ)。\n\n"
            "取り込んだ内容は OK を押すと保存されます。"
        )
        overwrite_btn = msg.addButton("上書き", QMessageBox.ButtonRole.AcceptRole)
        merge_btn = msg.addButton("追加", QMessageBox.ButtonRole.AcceptRole)
        msg.addButton(QMessageBox.StandardButton.Cancel)
        msg.exec()

        clicked = msg.clickedButton()
        if clicked is overwrite_btn:
            self._apply_import(words, "overwrite")
        elif clicked is merge_btn:
            self._apply_import(words, "merge")
        # Cancel の場合は何もしない
