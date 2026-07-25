"""ユーザー辞書エディタダイアログ。

内蔵辞書に追加・上書きする単語とスコアを GUI から編集し、
JSON ファイルに保存する。
"""

from __future__ import annotations

import json
from pathlib import Path

from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
)

from comment_analyzer.config.user_dict import default_user_dict_path, load_user_dict, save_user_dict


class NoWheelDoubleSpinBox(QDoubleSpinBox):
    """マウスホイールでの値変更を無効にした QDoubleSpinBox。

    テーブルのスクロール中にカーソル下のスコアが意図せず変わる誤操作を防ぐ。
    ホイールイベントは無視して親(テーブル)のスクロールに渡す。
    値の変更はキーボード入力・矢印キー・上下ボタンで行う。
    """

    def wheelEvent(self, event) -> None:  # type: ignore[override]
        event.ignore()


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
        # 行選択時の青塗り+白文字は単語セルが編集可能なことを分かりにくくするため、
        # 薄いグレー+黒文字に抑える(「選択行を削除」の対象は判別できる程度に残す)
        self._table.setStyleSheet(
            "QTableWidget::item:selected { background: #e0e0e0; color: black; }"
        )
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
        spin = NoWheelDoubleSpinBox()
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

    def _collect_entries(self) -> dict[str, float]:
        """テーブルの現在の内容を辞書として収集する。

        空単語はスキップし、重複単語は後の行を優先する。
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
        return entries

    def _on_accept(self) -> None:
        """OK ボタン押下時に辞書を保存してダイアログを閉じる。

        空の単語はスキップし、重複単語は後の行を優先する。
        """
        save_user_dict(self._collect_entries(), self._path)
        self.accept()

    def _export_to(self, path: Path) -> None:
        """現在のエディタ内容を指定パスに書き出す。

        Parameters
        ----------
        path:
            書き出し先のファイルパス。
        """
        save_user_dict(self._collect_entries(), path)

    def _on_export(self) -> None:
        """エクスポートボタン押下時の処理。ファイル選択ダイアログを表示して書き出す。"""
        path, _ = QFileDialog.getSaveFileName(
            self,
            "エクスポート先を選択",
            str(Path.home() / "user_dict.json"),
            "JSONファイル (*.json)",
        )
        if not path:
            return
        self._export_to(Path(path))
        count = len(self._collect_entries())
        QMessageBox.information(self, "エクスポート完了", f"{count} 語をエクスポートしました。")

    def _apply_import(self, entries: dict[str, float], mode: str) -> None:
        """インポートしたエントリをエディタに適用する。

        Parameters
        ----------
        entries:
            インポートするエントリ。
        mode:
            ``"overwrite"`` の場合は現在の内容を置き換える。
            ``"merge"`` の場合は現在の内容にマージし、同じ単語はインポート側を優先する。
        """
        if mode == "overwrite":
            merged = dict(entries)
        else:
            merged = self._collect_entries()
            merged.update(entries)

        self._table.setRowCount(0)
        for word in sorted(merged):
            self._append_row(word, merged[word])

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

        if not isinstance(raw, dict):
            QMessageBox.warning(
                self,
                "形式エラー",
                "形式が不正です(単語とスコアのJSONオブジェクトではありません)。",
            )
            return

        entries = load_user_dict(path)
        if not entries:
            QMessageBox.warning(self, "エントリなし", "有効なエントリがありませんでした。")
            return

        # モード選択ダイアログ
        msg = QMessageBox(self)
        msg.setWindowTitle("インポート方法の選択")
        msg.setText("インポート方法を選んでください。")
        msg.setInformativeText(
            "上書き: 現在の内容を読み込んだ内容で置き換えます。\n"
            "追加: 現在の内容に読み込んだ内容を足します(同じ単語は読み込んだ側を優先)。\n\n"
            "取り込んだ内容は OK を押すと保存されます。"
        )
        overwrite_btn = msg.addButton("上書き", QMessageBox.ButtonRole.AcceptRole)
        merge_btn = msg.addButton("追加", QMessageBox.ButtonRole.AcceptRole)
        msg.addButton(QMessageBox.StandardButton.Cancel)
        msg.exec()

        clicked = msg.clickedButton()
        if clicked is overwrite_btn:
            self._apply_import(entries, "overwrite")
        elif clicked is merge_btn:
            self._apply_import(entries, "merge")
        # Cancel の場合は何もしない
