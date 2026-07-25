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


class TestMatchedScores:
    """matched_scores フィールドのテストケース。"""

    def test_matched_scores_same_length_as_matched_words(
        self, analyzer: DictionarySentimentAnalyzer
    ) -> None:
        """ヒットありのテキストで matched_scores と matched_words の長さが一致する。"""
        result = analyzer.analyze("最高で楽しい")
        assert len(result.matched_scores) == len(result.matched_words)
        assert len(result.matched_scores) >= 1

    def test_matched_scores_empty_when_no_hit(self, analyzer: DictionarySentimentAnalyzer) -> None:
        """辞書にヒットしないテキストでは matched_scores も matched_words も空になる。"""
        result = analyzer.analyze("今日は天気が晴れです")
        assert result.matched_words == ()
        assert result.matched_scores == ()

    def test_matched_scores_value_for_plain_hit(
        self, analyzer: DictionarySentimentAnalyzer
    ) -> None:
        """否定なしヒットの matched_scores は辞書スコアそのものと一致する。"""
        # フィクスチャ辞書で 最高: 1.0
        result = analyzer.analyze("最高")
        assert "最高" in result.matched_words
        idx = list(result.matched_words).index("最高")
        assert result.matched_scores[idx] == pytest.approx(1.0)

    def test_matched_scores_value_for_negation(self, analyzer: DictionarySentimentAnalyzer) -> None:
        """否定処理後の matched_scores は反転して半減した値(+0.4)と一致する。

        フィクスチャ辞書で 嫌い: -0.8。否定処理後は -(-0.8)*0.5 = +0.4。
        """
        result = analyzer.analyze("嫌いじゃない")
        assert "嫌い+ない" in result.matched_words
        idx = list(result.matched_words).index("嫌い+ない")
        assert result.matched_scores[idx] == pytest.approx(0.4)

    def test_matched_scores_sum_equals_total_score(
        self, analyzer: DictionarySentimentAnalyzer
    ) -> None:
        """matched_scores の総和が score と一致する。"""
        result = analyzer.analyze("最高で楽しい")
        assert sum(result.matched_scores) == pytest.approx(result.score)

    def test_matched_scores_symbol_entry(self, analyzer: DictionarySentimentAnalyzer) -> None:
        """記号・絵文字系エントリの matched_scores は辞書スコアそのものと一致する。

        フィクスチャ辞書で 👍: 0.7。部分文字列照合で1回だけ加算される。
        """
        result = analyzer.analyze("いいね👍")
        assert "👍" in result.matched_words
        idx = list(result.matched_words).index("👍")
        assert result.matched_scores[idx] == pytest.approx(0.7)


class TestDictAwareTokenizer:
    """辞書語のカスタム語化(build_dict_aware_tokenizer)のテストケース。内蔵辞書を使う。"""

    def test_janome_tokenizer_user_words(self) -> None:
        """user_words に渡した語が1トークンとして分割される。"""
        from comment_analyzer.nlp.tokenizer import JanomeTokenizer

        tok = JanomeTokenizer(user_words=["うざい"])
        surfaces = [t.surface for t in tok.tokenize("うざいなー")]
        assert "うざい" in surfaces

    def test_slang_hits_via_custom_word(self) -> None:
        """IPADIC が知らないスラング(うざい)が1トークンになり判定にヒットする。"""
        a = DictionarySentimentAnalyzer()
        result = a.analyze("うざいなー")
        assert result.sentiment == Sentiment.NEGATIVE
        assert "うざい" in result.matched_words

    def test_truncated_form_with_same_score(self) -> None:
        """基本形と同スコアの截断形(うるさ)は文脈中でもヒットする。"""
        a = DictionarySentimentAnalyzer()
        assert a.analyze("まじうるさ").sentiment == Sentiment.NEGATIVE

    def test_conjugated_entry_not_custom_registered(self) -> None:
        """活用形エントリ(帰れ)はカスタム語化されず「帰れる」を誤爆しない。"""
        a = DictionarySentimentAnalyzer()
        assert a.analyze("明日帰れるかな").sentiment == Sentiment.NEUTRAL
        assert a.analyze("帰れ").sentiment == Sentiment.NEGATIVE

    def test_zero_score_entry_is_split_hint_only(self) -> None:
        """スコア0のエントリ(きもち)は誤分割を防ぐが判定・根拠語に影響しない。"""
        a = DictionarySentimentAnalyzer()
        # 「きもちいい」は「きも」に食われずポジ判定
        assert a.analyze("きもちいい").sentiment == Sentiment.POSITIVE
        # 「きもち」自体は中立で根拠語にも載らない
        result = a.analyze("いいきもち")
        assert "きもち" not in result.matched_words
