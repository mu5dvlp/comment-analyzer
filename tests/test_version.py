"""__version__ とパッケージメタデータの同期テスト。"""

from importlib.metadata import version

from comment_analyzer import __version__


def test_version_matches_package_metadata():
    """__init__.py の __version__ が pyproject.toml のバージョンと一致することを確認する。

    リリース時に pyproject.toml だけ上げて __version__ を上げ忘れると失敗する。
    """
    assert __version__ == version("comment-analyzer")
