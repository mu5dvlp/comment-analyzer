"""AppSettings の永続化のテスト。"""

from comment_analyzer.config.settings import SOURCE_YOUTUBE, AppSettings


def test_load_missing_file_returns_defaults(tmp_path):
    settings = AppSettings.load(tmp_path / "nothing.json")
    assert settings == AppSettings()


def test_save_and_load_roundtrip(tmp_path):
    path = tmp_path / "conf" / "settings.json"
    original = AppSettings(
        source_type=SOURCE_YOUTUBE,
        youtube_api_key="test-key",
        stream_url="https://www.youtube.com/watch?v=abc123",
    )
    original.save(path)
    assert AppSettings.load(path) == original


def test_load_broken_json_returns_defaults(tmp_path):
    path = tmp_path / "settings.json"
    path.write_text("{broken", encoding="utf-8")
    assert AppSettings.load(path) == AppSettings()


def test_load_ignores_unknown_keys(tmp_path):
    path = tmp_path / "settings.json"
    path.write_text('{"youtube_api_key": "k", "unknown_key": 1}', encoding="utf-8")
    assert AppSettings.load(path).youtube_api_key == "k"
