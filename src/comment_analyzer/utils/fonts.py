"""日本語フォントの探索。

ワードクラウド描画(wordcloud)とグラフ描画(matplotlib)は日本語グリフを含む
フォントファイルを明示指定しないと文字化けするため、OSごとに既知のパスを探す。
"""

from __future__ import annotations

import sys
from functools import lru_cache
from pathlib import Path

_MAC_CANDIDATES = [
    "/System/Library/Fonts/ヒラギノ角ゴシック W3.ttc",
    "/System/Library/Fonts/Hiragino Sans GB.ttc",
    "/System/Library/Fonts/Supplemental/Osaka.ttf",
    "/Library/Fonts/Osaka.ttf",
]

_WINDOWS_CANDIDATES = [
    "C:/Windows/Fonts/meiryo.ttc",
    "C:/Windows/Fonts/YuGothM.ttc",
    "C:/Windows/Fonts/YuGothR.ttc",
    "C:/Windows/Fonts/msgothic.ttc",
]

_LINUX_CANDIDATES = [
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/opentype/noto/NotoSansCJKjp-Regular.otf",
    "/usr/share/fonts/opentype/ipafont-gothic/ipag.ttf",
    "/usr/share/fonts/truetype/fonts-japanese-gothic.ttf",
]

# ファイル名探索のフォールバックで一致させたいフォント名の断片
_NAME_FRAGMENTS = ["hiragino", "yugoth", "meiryo", "notosanscjk", "ipag", "msgothic"]


@lru_cache(maxsize=1)
def find_japanese_font() -> str | None:
    """日本語表示に使えるフォントファイルのパスを返す。見つからなければ None。"""
    if sys.platform == "darwin":
        candidates, search_dirs = _MAC_CANDIDATES, ["/System/Library/Fonts", "/Library/Fonts"]
    elif sys.platform == "win32":
        candidates, search_dirs = _WINDOWS_CANDIDATES, ["C:/Windows/Fonts"]
    else:
        candidates, search_dirs = _LINUX_CANDIDATES, ["/usr/share/fonts"]

    for path in candidates:
        if Path(path).exists():
            return path

    for directory in search_dirs:
        base = Path(directory)
        if not base.is_dir():
            continue
        for font in base.rglob("*"):
            if font.suffix.lower() in (".ttf", ".ttc", ".otf") and any(
                fragment in font.name.lower() for fragment in _NAME_FRAGMENTS
            ):
                return str(font)
    return None


def configure_matplotlib_japanese_font() -> None:
    """matplotlib のデフォルトフォントを日本語対応フォントに設定する。

    フォントが見つからない場合は何もしない(グラフの日本語が豆腐になるだけで動作は継続)。
    """
    font_path = find_japanese_font()
    if font_path is None:
        return
    import matplotlib.font_manager as fm
    from matplotlib import rcParams

    try:
        fm.fontManager.addfont(font_path)
        family = fm.FontProperties(fname=font_path).get_name()
        rcParams["font.family"] = family
    except Exception:  # noqa: BLE001 - フォント設定失敗は致命的でない
        return
