"""DictionarySentimentAnalyzer のテスト。

ネットワーク不使用。テスト用の小さな辞書をインメモリで提供する。
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from comment_analyzer.domain.models import Sentiment
from comment_analyzer.nlp.analyzer import DictionarySentimentAnalyzer


@pytest.fixture()
def tmp_dict(tmp_path: Path) -> Path:
    """テスト用の小さな極性辞書を一時ファイルとして返す。"""
    data = {
        "好き": 0.8,
        "嫌い": -0.8,
        "最高": 1.0,
        "最悪": -1.0,
        "楽しい": 0.8,
        "悲しい": -0.7,
        "素晴らしい": 0.9,
        "ひどい": -0.8,
        "草": 0.6,
        "神": 0.9,
        "👍": 0.7,
        "😭": -0.6,
        "888": 0.7,
        "www": 0.6,
    }
    dict_file = tmp_path / "test_dict.json"
    dict_file.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    return dict_file


@pytest.fixture()
def analyzer(tmp_dict: Path) -> DictionarySentimentAnalyzer:
    """テスト用辞書を使ったアナライザーを返す。"""
    return DictionarySentimentAnalyzer(dict_path=tmp_dict)


class TestPositiveSentiment:
    """ポジティブ判定のテストケース。"""

    def test_simple_positive(self, analyzer: DictionarySentimentAnalyzer) -> None:
        """明確なポジティブ語を含む文はPOSITIVEと判定される。"""
        result = analyzer.analyze("今日は最高の日だ")
        assert result.sentiment == Sentiment.POSITIVE
        assert result.score > 0

    def test_positive_matched_words(self, analyzer: DictionarySentimentAnalyzer) -> None:
        """ヒットした語が matched_words に含まれる。"""
        result = analyzer.analyze("このゲームは素晴らしい")
        assert result.sentiment == Sentiment.POSITIVE
        # base_form "素晴らしい" がマッチしているはず
        assert any("素晴らし" in w for w in result.matched_words)

    def test_multiple_positive_words(self, analyzer: DictionarySentimentAnalyzer) -> None:
        """複数のポジティブ語を含む文はスコアが加算される。"""
        result = analyzer.analyze("最高で楽しい時間だった")
        assert result.sentiment == Sentiment.POSITIVE
        assert result.score >= 1.5  # 最高(1.0) + 楽しい(0.8)


class TestNegativeSentiment:
    """ネガティブ判定のテストケース。"""

    def test_simple_negative(self, analyzer: DictionarySentimentAnalyzer) -> None:
        """明確なネガティブ語を含む文はNEGATIVEと判定される。"""
        result = analyzer.analyze("今日は最悪だった")
        assert result.sentiment == Sentiment.NEGATIVE
        assert result.score < 0

    def test_negative_matched_words(self, analyzer: DictionarySentimentAnalyzer) -> None:
        """ネガティブ語が matched_words に含まれる。"""
        result = analyzer.analyze("あのプレイはひどかった")
        assert result.sentiment == Sentiment.NEGATIVE
        assert "ひどい" in result.matched_words

    def test_multiple_negative_words(self, analyzer: DictionarySentimentAnalyzer) -> None:
        """複数のネガティブ語はスコアが加算される。"""
        result = analyzer.analyze("最悪で悲しい出来事だ")
        assert result.sentiment == Sentiment.NEGATIVE
        assert result.score <= -1.5  # 最悪(-1.0) + 悲しい(-0.7)


class TestNeutralSentiment:
    """中立判定のテストケース。"""

    def test_no_sentiment_words(self, analyzer: DictionarySentimentAnalyzer) -> None:
        """感情語を含まない文はNEUTRALと判定される。"""
        result = analyzer.analyze("今日は天気が晴れです")
        assert result.sentiment == Sentiment.NEUTRAL
        assert result.score == 0.0

    def test_empty_text(self, analyzer: DictionarySentimentAnalyzer) -> None:
        """空文字はNEUTRALと判定される。"""
        result = analyzer.analyze("")
        assert result.sentiment == Sentiment.NEUTRAL
        assert result.score == 0.0

    def test_balanced_sentiment(self, analyzer: DictionarySentimentAnalyzer) -> None:
        """同程度のポジ・ネガが混在する文でもスコアが計算される。"""
        # スコアが0でない場合は合算値次第
        result = analyzer.analyze("最高だが最悪でもある")
        # 最高(+1.0) + 最悪(-1.0) = 0 → NEUTRAL
        assert result.sentiment == Sentiment.NEUTRAL


class TestNegation:
    """否定処理のテストケース。"""

    def test_negation_reverses_positive(self, analyzer: DictionarySentimentAnalyzer) -> None:
        """「好きじゃない」はネガティブになる(「ない」がスコアを反転)。"""
        result = analyzer.analyze("好きじゃない")
        assert result.sentiment == Sentiment.NEGATIVE
        assert result.score < 0

    def test_negation_reverses_negative(self, analyzer: DictionarySentimentAnalyzer) -> None:
        """「嫌いじゃない」はポジティブになる(「ない」がスコアを反転)。"""
        result = analyzer.analyze("嫌いじゃない")
        assert result.sentiment == Sentiment.POSITIVE
        assert result.score > 0

    def test_simple_nai_negation(self, analyzer: DictionarySentimentAnalyzer) -> None:
        """「楽しくない」はネガティブになる。"""
        result = analyzer.analyze("楽しくない")
        assert result.sentiment == Sentiment.NEGATIVE
        assert result.score < 0

    def test_negation_dampens_score(self, analyzer: DictionarySentimentAnalyzer) -> None:
        """否定時は反転して半減する(「嫌いじゃない」は「大好き」ほど強くない)。"""
        plain = analyzer.analyze("嫌い")
        negated = analyzer.analyze("嫌いじゃない")
        assert negated.score == pytest.approx(-plain.score * 0.5)

    def test_negation_matched_words_combined(self, analyzer: DictionarySentimentAnalyzer) -> None:
        """否定検出時の根拠語は「ヒット語+否定語」形式になる。"""
        result = analyzer.analyze("嫌いじゃない")
        assert result.sentiment == Sentiment.POSITIVE
        assert "嫌い+ない" in result.matched_words


class TestEmojiAndSymbol:
    """絵文字・記号系の照合テストケース。"""

    def test_thumbs_up_emoji(self, analyzer: DictionarySentimentAnalyzer) -> None:
        """👍絵文字を含む文はPOSITIVEと判定される。"""
        result = analyzer.analyze("いいね👍")
        assert result.sentiment == Sentiment.POSITIVE
        assert "👍" in result.matched_words

    def test_crying_emoji(self, analyzer: DictionarySentimentAnalyzer) -> None:
        """😭絵文字を含む文はNEGATIVEと判定される。"""
        result = analyzer.analyze("つらい😭")
        assert result.sentiment == Sentiment.NEGATIVE
        assert "😭" in result.matched_words

    def test_888_symbol(self, analyzer: DictionarySentimentAnalyzer) -> None:
        """888(拍手スラング)を含む文はPOSITIVEと判定される。"""
        result = analyzer.analyze("888888")
        assert result.sentiment == Sentiment.POSITIVE

    def test_www_laughter(self, analyzer: DictionarySentimentAnalyzer) -> None:
        """www(笑い)を含む文はPOSITIVEと判定される。"""
        result = analyzer.analyze("それwww面白い")
        assert result.sentiment == Sentiment.POSITIVE


class TestCompoundSentence:
    """複合文・複雑ケースのテストケース。"""

    def test_mixed_positive_and_emoji(self, analyzer: DictionarySentimentAnalyzer) -> None:
        """ポジティブ語と絵文字が混在する文はスコアが加算される。"""
        result = analyzer.analyze("最高のゲームだ👍")
        assert result.sentiment == Sentiment.POSITIVE
        assert result.score >= 1.5  # 最高(1.0) + 👍(0.7)

    def test_slang_kusa(self, analyzer: DictionarySentimentAnalyzer) -> None:
        """「草」スラングはPOSITIVEと判定される。"""
        result = analyzer.analyze("それは草")
        assert result.sentiment == Sentiment.POSITIVE

    def test_default_dict_loaded(self) -> None:
        """デフォルト辞書でのインスタンス生成が成功する。"""
        a = DictionarySentimentAnalyzer()
        result = a.analyze("最高")
        assert result.sentiment == Sentiment.POSITIVE

    def test_default_dict_negative(self) -> None:
        """デフォルト辞書でネガティブ判定が機能する。"""
        a = DictionarySentimentAnalyzer()
        result = a.analyze("最悪")
        assert result.sentiment == Sentiment.NEGATIVE
