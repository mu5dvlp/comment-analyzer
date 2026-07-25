"""頻出ワード除外リストの読み書き。

表示したくない単語(「w」「草」等)をユーザーが登録し、設定ディレクトリの
JSON ファイルに保存する。フィルタは表示レベルで行うため、集計は継続される。
除外を解除すれば蓄積済みカウントで即座に表示に戻る。
形式は ["単語1", "単語2", ...] の文字列配列。
"""

from __future__ import annotations

import json
from pathlib import Path

import platformdirs

from comment_analyzer.config.settings import APP_NAME


def default_exclude_words_path() -> Path:
    """除外リストファイルの既定パスを返す。"""
    return Path(platformdirs.user_config_dir(APP_NAME)) / "exclude_words.json"


def load_exclude_words(path: Path | None = None) -> list[str]:
    """除外リストを読み込む。存在しない・壊れている・配列以外の場合は空リストを返す。

    要素は str かつ非空のみ採用し、strip() した上で順序保持で重複除去を行う。
    """
    path = path or default_exclude_words_path()
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return []
    if not isinstance(data, list):
        return []

    seen: set[str] = set()
    result: list[str] = []
    for item in data:
        if not isinstance(item, str):
            continue
        word = item.strip()
        if not word:
            continue
        if word in seen:
            continue
        seen.add(word)
        result.append(word)
    return result


def save_exclude_words(words: list[str], path: Path | None = None) -> None:
    """除外リストをJSONで保存する。親ディレクトリがなければ作成する。"""
    path = path or default_exclude_words_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(words, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
