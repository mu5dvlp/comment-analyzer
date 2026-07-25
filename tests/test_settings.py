"""AppSettings の永続化のテスト。"""

from comment_analyzer.config.settings import SOURCE_TWITCASTING, SOURCE_YOUTUBE, AppSettings


def test_load_missing_file_returns_defaults(tmp_path):
    settings = AppSettings.load(tmp_path / "nothing.json")
    assert settings == AppSettings()


def test_save_and_load_roundtrip(tmp_path):
    path = tmp_path / "conf" / "settings.json"
    original = AppSettings(
        source_type=SOURCE_YOUTUBE,
        youtube_api_key="test-key",
        stream_url="https://www.youtube.com/watch?v=abc123",
        twitcasting_client_id="my-client-id",
        twitcasting_client_secret="my-client-secret",
    )
    original.save(path)
    assert AppSettings.load(path) == original


def test_twitcasting_roundtrip(tmp_path):
    """ツイキャス設定の往復保存を検証する。"""
    path = tmp_path / "conf" / "settings.json"
    original = AppSettings(
        source_type=SOURCE_TWITCASTING,
        twitcasting_client_id="tc-client-id",
        twitcasting_client_secret="tc-client-secret",
        stream_url="https://twitcasting.tv/example",
    )
    original.save(path)
    loaded = AppSettings.load(path)
    assert loaded == original
    assert loaded.twitcasting_client_id == "tc-client-id"
    assert loaded.twitcasting_client_secret == "tc-client-secret"
    assert loaded.source_type == SOURCE_TWITCASTING


def test_twitcasting_fields_default_empty():
    """ツイキャス認証情報フィールドのデフォルト値が空文字であることを確認する。"""
    settings = AppSettings()
    assert settings.twitcasting_client_id == ""
    assert settings.twitcasting_client_secret == ""


def test_load_broken_json_returns_defaults(tmp_path):
    path = tmp_path / "settings.json"
    path.write_text("{broken", encoding="utf-8")
    assert AppSettings.load(path) == AppSettings()


def test_load_ignores_unknown_keys(tmp_path):
    path = tmp_path / "settings.json"
    path.write_text('{"youtube_api_key": "k", "unknown_key": 1}', encoding="utf-8")
    assert AppSettings.load(path).youtube_api_key == "k"
