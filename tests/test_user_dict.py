"""ユーザー辞書(追加極性辞書)の読み書きと、内蔵辞書への重ね合わせのテスト。"""

from comment_analyzer.config.user_dict import load_user_dict, save_user_dict
from comment_analyzer.domain.models import Sentiment
from comment_analyzer.nlp.analyzer import DictionarySentimentAnalyzer


def test_load_missing_file_returns_empty(tmp_path):
    assert load_user_dict(tmp_path / "nothing.json") == {}


def test_save_and_load_roundtrip(tmp_path):
    path = tmp_path / "conf" / "user_dict.json"
    entries = {"てぇてぇ": 0.9, "クソゲー": -0.8}
    save_user_dict(entries, path)
    assert load_user_dict(path) == entries


def test_load_broken_json_returns_empty(tmp_path):
    path = tmp_path / "user_dict.json"
    path.write_text("{broken", encoding="utf-8")
    assert load_user_dict(path) == {}


def test_load_filters_invalid_entries_and_clamps(tmp_path):
    path = tmp_path / "user_dict.json"
    path.write_text('{"良い語": 2.5, "悪い語": -9, "無効": "文字列", "": 0.5}', encoding="utf-8")
    loaded = load_user_dict(path)
    # スコアは -1.0〜1.0 に丸め、数値でない・空文字のエントリは無視
    assert loaded == {"良い語": 1.0, "悪い語": -1.0}


def test_analyzer_extra_scores_adds_new_word():
    """ユーザー辞書の新語(内蔵辞書にないスラング)が判定に反映されること。"""
    analyzer = DictionarySentimentAnalyzer(extra_scores={"gg": 0.8})
    result = analyzer.analyze("ggでした")
    assert result.sentiment == Sentiment.POSITIVE
    assert "gg" in result.matched_words


def test_analyzer_extra_scores_overrides_builtin():
    """同じ単語はユーザー辞書が優先され、内蔵辞書の判定を上書きできること。"""
    base = DictionarySentimentAnalyzer()
    assert base.analyze("草").sentiment == Sentiment.POSITIVE  # 内蔵辞書ではポジティブ

    overridden = DictionarySentimentAnalyzer(extra_scores={"草": -0.9})
    assert overridden.analyze("草").sentiment == Sentiment.NEGATIVE


def test_analyzer_without_extra_scores_unchanged():
    """extra_scores 未指定なら従来どおり内蔵辞書のみで動作すること。"""
    analyzer = DictionarySentimentAnalyzer()
    assert analyzer.analyze("最高").sentiment == Sentiment.POSITIVE
