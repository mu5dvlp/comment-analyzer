"""ユーザー設定の読み書き。

.env は使わず、GUIから入力された設定をOS標準のユーザー設定ディレクトリに
JSONで保存する(例: macOS は ~/Library/Application Support/comment-analyzer)。
APIキーは平文で保存されるため、その旨をREADMEに明記すること。
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, fields
from pathlib import Path

import platformdirs

APP_NAME = "comment-analyzer"

SOURCE_DEMO = "demo"
SOURCE_YOUTUBE = "youtube"
SOURCE_TWITCASTING = "twitcasting"


def default_settings_path() -> Path:
    """OSごとの標準設定ディレクトリ内の設定ファイルパスを返す。"""
    return Path(platformdirs.user_config_dir(APP_NAME)) / "settings.json"


@dataclass
class AppSettings:
    """GUIで編集できるユーザー設定。"""

    source_type: str = SOURCE_DEMO  # "demo" | "youtube" | "twitcasting"
    youtube_api_key: str = ""
    stream_url: str = ""
    twitcasting_client_id: str = ""
    twitcasting_client_secret: str = ""

    @classmethod
    def load(cls, path: Path | None = None) -> AppSettings:
        """設定ファイルを読み込む。存在しない・壊れている場合はデフォルトを返す。"""
        path = path or default_settings_path()
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return cls()
        known = {f.name for f in fields(cls)}
        return cls(**{k: v for k, v in data.items() if k in known})

    def save(self, path: Path | None = None) -> None:
        """設定をJSONで保存する。親ディレクトリがなければ作成する。"""
        path = path or default_settings_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(asdict(self), ensure_ascii=False, indent=2), encoding="utf-8")
