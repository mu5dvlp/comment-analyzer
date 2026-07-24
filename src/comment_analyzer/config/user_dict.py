"""ユーザー辞書(追加の極性辞書)の読み書き。

内蔵の極性辞書(nlp/sentiment_dict.json)は変更せず、ユーザーが追加した
スラング・造語などを設定ディレクトリのJSONに保存し、内蔵辞書の上に重ねて使う。
同じ単語はユーザー辞書が優先されるため、内蔵辞書の判定の上書きにも使える。
形式は内蔵辞書と同じ {"単語": スコア(-1.0〜1.0)} のフラットJSON。
"""

from __future__ import annotations

import json
from pathlib import Path

import platformdirs

from comment_analyzer.config.settings import APP_NAME


def default_user_dict_path() -> Path:
    """ユーザー辞書ファイルの既定パスを返す。"""
    return Path(platformdirs.user_config_dir(APP_NAME)) / "user_dict.json"


def load_user_dict(path: Path | None = None) -> dict[str, float]:
    """ユーザー辞書を読み込む。存在しない・壊れている場合は空辞書を返す。

    値が数値でないエントリは無視し、スコアは -1.0〜1.0 に丸める。
    """
    path = path or default_user_dict_path()
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    if not isinstance(data, dict):
        return {}
    return {
        word: max(-1.0, min(1.0, float(score)))
        for word, score in data.items()
        if isinstance(word, str) and word and isinstance(score, (int, float))
    }


def save_user_dict(entries: dict[str, float], path: Path | None = None) -> None:
    """ユーザー辞書をJSONで保存する。親ディレクトリがなければ作成する。"""
    path = path or default_user_dict_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(entries, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
