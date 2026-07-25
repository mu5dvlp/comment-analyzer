"""設定ダイアログ。

AppSettings を GUI 上で編集し、OK 時に保存する。
APIキーはパスワードフィールドで入力・表示し、平文保存の注意書きを表示する。
"""

from __future__ import annotations

from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QLabel,
    QLineEdit,
    QSizePolicy,
    QVBoxLayout,
)

from comment_analyzer.config.settings import (
    SOURCE_DEMO,
    SOURCE_TWITCASTING,
    SOURCE_YOUTUBE,
    AppSettings,
)

_SOURCE_LABELS: dict[str, str] = {
    SOURCE_DEMO: "デモ(お試し)",
    SOURCE_YOUTUBE: "YouTube",
    SOURCE_TWITCASTING: "ツイキャス",
}


class SettingsDialog(QDialog):
    """ユーザー設定を編集するダイアログ。

    コンストラクタで AppSettings を受け取り、OK 時に内容を更新して save() する。
    """

    def __init__(self, settings: AppSettings, parent=None) -> None:
        super().__init__(parent)
        self._settings = settings
        self.setWindowTitle("設定")
        self.setMinimumWidth(560)
        self._build_ui()

    def _build_ui(self) -> None:
        """UIを構築する。"""
        layout = QVBoxLayout(self)

        # 注意書き
        warning = QLabel(
            "⚠️  APIキーはこのPC内に平文保存されます。\n第三者が参照できないよう管理してください。"
        )
        warning.setWordWrap(True)
        warning.setStyleSheet(
            "color: #b71c1c; background: #fff9c4; padding: 6px; border-radius: 4px;"
        )
        layout.addWidget(warning)

        # フォームレイアウト
        form = QFormLayout()
        form.setContentsMargins(0, 8, 0, 8)
        form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.ExpandingFieldsGrow)

        # デフォルト取得元
        self._source_combo = QComboBox()
        for key, label in _SOURCE_LABELS.items():
            self._source_combo.addItem(label, userData=key)
        # 現在の設定値を選択
        current_index = 0
        for i in range(self._source_combo.count()):
            if self._source_combo.itemData(i) == self._settings.source_type:
                current_index = i
                break
        self._source_combo.setCurrentIndex(current_index)
        form.addRow("デフォルト取得元:", self._source_combo)

        # YouTube API キー
        self._api_key_edit = QLineEdit(self._settings.youtube_api_key)
        self._api_key_edit.setEchoMode(QLineEdit.EchoMode.Password)
        self._api_key_edit.setPlaceholderText("YouTube Data API v3 キーを入力")
        self._api_key_edit.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        form.addRow("YouTube APIキー:", self._api_key_edit)

        # ツイキャス ClientID
        self._twitcasting_client_id_edit = QLineEdit(self._settings.twitcasting_client_id)
        self._twitcasting_client_id_edit.setPlaceholderText("ツイキャスAPIの ClientID を入力")
        self._twitcasting_client_id_edit.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed
        )
        form.addRow("ツイキャス ClientID:", self._twitcasting_client_id_edit)

        # ツイキャス ClientSecret
        self._twitcasting_client_secret_edit = QLineEdit(self._settings.twitcasting_client_secret)
        self._twitcasting_client_secret_edit.setEchoMode(QLineEdit.EchoMode.Password)
        self._twitcasting_client_secret_edit.setPlaceholderText(
            "ツイキャスAPIの ClientSecret を入力"
        )
        self._twitcasting_client_secret_edit.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed
        )
        form.addRow("ツイキャス ClientSecret:", self._twitcasting_client_secret_edit)

        # デフォルト配信 URL
        self._url_edit = QLineEdit(self._settings.stream_url)
        self._url_edit.setPlaceholderText("https://www.youtube.com/watch?v=...")
        self._url_edit.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        form.addRow("デフォルト配信URL:", self._url_edit)

        layout.addLayout(form)

        # OK / キャンセルボタン
        button_box = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        button_box.accepted.connect(self._on_accept)
        button_box.rejected.connect(self.reject)
        layout.addWidget(button_box)

    def _on_accept(self) -> None:
        """OK ボタン押下時に設定を保存してダイアログを閉じる。"""
        self._settings.source_type = self._source_combo.currentData()
        self._settings.youtube_api_key = self._api_key_edit.text().strip()
        self._settings.twitcasting_client_id = self._twitcasting_client_id_edit.text().strip()
        self._settings.twitcasting_client_secret = (
            self._twitcasting_client_secret_edit.text().strip()
        )
        self._settings.stream_url = self._url_edit.text().strip()
        self._settings.save()
        self.accept()
