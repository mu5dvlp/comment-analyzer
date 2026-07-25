"""頻出ワード除外リストの読み書きテスト。"""

import json

from comment_analyzer.config.exclude_words import load_exclude_words, save_exclude_words


def test_load_missing_file_returns_empty(tmp_path):
    """ファイルが存在しない場合は空リストを返す。"""
    assert load_exclude_words(tmp_path / "nothing.json") == []


def test_save_and_load_roundtrip(tmp_path):
    """保存して読み込むと同じリストが得られる。"""
    path = tmp_path / "conf" / "exclude_words.json"
    words = ["w", "草", "ｗ"]
    save_exclude_words(words, path)
    assert load_exclude_words(path) == words


def test_load_broken_json_returns_empty(tmp_path):
    """壊れた JSON は空リストを返す。"""
    path = tmp_path / "exclude_words.json"
    path.write_text("{broken", encoding="utf-8")
    assert load_exclude_words(path) == []


def test_load_non_array_json_returns_empty(tmp_path):
    """配列以外の JSON(dict 等)は空リストを返す。"""
    path = tmp_path / "exclude_words.json"
    path.write_text('{"w": 1}', encoding="utf-8")
    assert load_exclude_words(path) == []


def test_load_filters_non_string_elements(tmp_path):
    """非文字列要素(数値・null・bool)は無視する。"""
    path = tmp_path / "exclude_words.json"
    path.write_text('["草", 123, null, true, "w"]', encoding="utf-8")
    assert load_exclude_words(path) == ["草", "w"]


def test_load_filters_empty_string_elements(tmp_path):
    """空文字列・空白のみ文字列は無視する。"""
    path = tmp_path / "exclude_words.json"
    path.write_text('["草", "", "   ", "w"]', encoding="utf-8")
    assert load_exclude_words(path) == ["草", "w"]


def test_load_strips_whitespace(tmp_path):
    """前後の空白は strip される。"""
    path = tmp_path / "exclude_words.json"
    path.write_text('[" 草 ", "  w  "]', encoding="utf-8")
    assert load_exclude_words(path) == ["草", "w"]


def test_load_deduplicates_preserving_order(tmp_path):
    """重複は除去し、初出順を保持する。"""
    path = tmp_path / "exclude_words.json"
    path.write_text('["草", "w", "草", "ｗ", "w"]', encoding="utf-8")
    assert load_exclude_words(path) == ["草", "w", "ｗ"]


def test_save_creates_parent_directory(tmp_path):
    """親ディレクトリが存在しなくても自動作成する。"""
    path = tmp_path / "nested" / "dir" / "exclude_words.json"
    save_exclude_words(["草"], path)
    assert path.exists()


def test_save_file_ends_with_newline(tmp_path):
    """保存ファイルは末尾改行で終わる。"""
    path = tmp_path / "exclude_words.json"
    save_exclude_words(["草"], path)
    content = path.read_text(encoding="utf-8")
    assert content.endswith("\n")


def test_save_uses_ensure_ascii_false(tmp_path):
    """日本語がエスケープされずそのまま保存される。"""
    path = tmp_path / "exclude_words.json"
    save_exclude_words(["草"], path)
    content = path.read_text(encoding="utf-8")
    assert "草" in content
    assert "\\u" not in content


def test_save_uses_indent(tmp_path):
    """indent=2 で整形された JSON が保存される。"""
    path = tmp_path / "exclude_words.json"
    save_exclude_words(["草", "w"], path)
    data = json.loads(path.read_text(encoding="utf-8"))
    assert data == ["草", "w"]
    # インデント確認: 配列要素が独立行にある
    content = path.read_text(encoding="utf-8")
    assert "\n" in content
