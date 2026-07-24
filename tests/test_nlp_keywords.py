"""JanomeKeywordExtractor のテスト。

ネットワーク不使用。
"""

from __future__ import annotations

import pytest

from comment_analyzer.nlp.keywords import STOP_WORDS, JanomeKeywordExtractor


@pytest.fixture()
def extractor() -> JanomeKeywordExtractor:
    """テスト用キーワード抽出器を返す。"""
    return JanomeKeywordExtractor()


class TestNounExtraction:
    """名詞抽出のテストケース。"""

    def test_extracts_nouns(self, extractor: JanomeKeywordExtractor) -> None:
        """文から名詞が抽出される。"""
        keywords = extractor.extract("東京は日本の首都です")
        assert "東京" in keywords
        assert "日本" in keywords

    def test_extracts_multiple_nouns(self, extractor: JanomeKeywordExtractor) -> None:
        """複数の名詞がすべて抽出される。"""
        keywords = extractor.extract("配信でゲームをプレイする")
        assert "配信" in keywords
        assert "ゲーム" in keywords

    def test_noun_base_form(self, extractor: JanomeKeywordExtractor) -> None:
        """抽出された名詞は基本形で返される。"""
        keywords = extractor.extract("楽しいゲームをする")
        # 形容詞「楽しい」の基本形が含まれるはず
        assert "楽しい" in keywords


class TestStopWordExclusion:
    """ストップワード除外のテストケース。"""

    def test_stopword_koto_excluded(self, extractor: JanomeKeywordExtractor) -> None:
        """「こと」はストップワードとして除外される。"""
        keywords = extractor.extract("楽しいことがある")
        assert "こと" not in keywords

    def test_stopword_mono_excluded(self, extractor: JanomeKeywordExtractor) -> None:
        """「もの」はストップワードとして除外される。"""
        keywords = extractor.extract("大切なものを守る")
        assert "もの" not in keywords

    def test_stopword_suru_excluded(self, extractor: JanomeKeywordExtractor) -> None:
        """「する」はストップワードとして除外される。"""
        keywords = extractor.extract("ゲームをする")
        assert "する" not in keywords

    def test_stopword_aru_excluded(self, extractor: JanomeKeywordExtractor) -> None:
        """「ある」はストップワードとして除外される。"""
        keywords = extractor.extract("そこに問題がある")
        assert "ある" not in keywords

    def test_pronoun_excluded(self, extractor: JanomeKeywordExtractor) -> None:
        """代名詞(品詞細分類が代名詞)は除外される。"""
        keywords = extractor.extract("私はゲームが好きだ")
        assert "私" not in keywords

    def test_stop_words_set_not_empty(self) -> None:
        """STOP_WORDS セットが空でないことを確認する。"""
        assert len(STOP_WORDS) > 0
        assert "こと" in STOP_WORDS
        assert "もの" in STOP_WORDS


class TestEmptyInput:
    """空文字・エッジケースのテストケース。"""

    def test_empty_string(self, extractor: JanomeKeywordExtractor) -> None:
        """空文字では空リストが返る。"""
        keywords = extractor.extract("")
        assert keywords == []

    def test_whitespace_only(self, extractor: JanomeKeywordExtractor) -> None:
        """スペースのみの文字列では空リストが返る(または空に近いリスト)。"""
        keywords = extractor.extract("   ")
        # スペースは数字・記号・非日本語なのでキーワードにならない
        assert keywords == []

    def test_symbols_only(self, extractor: JanomeKeywordExtractor) -> None:
        """記号のみの文字列ではキーワードが抽出されない。"""
        keywords = extractor.extract("!!!???")
        assert keywords == []


class TestPartOfSpeechFilter:
    """品詞フィルタのテストケース。"""

    def test_adjective_extracted(self, extractor: JanomeKeywordExtractor) -> None:
        """形容詞は基本形で抽出される。"""
        keywords = extractor.extract("美しい景色を見た")
        assert "美しい" in keywords

    def test_verb_extracted(self, extractor: JanomeKeywordExtractor) -> None:
        """動詞は基本形で抽出される。"""
        keywords = extractor.extract("山に登る")
        assert "登る" in keywords

    def test_particle_not_extracted(self, extractor: JanomeKeywordExtractor) -> None:
        """助詞は抽出されない。"""
        keywords = extractor.extract("東京に行く")
        assert "に" not in keywords
        assert "を" not in keywords

    def test_auxiliary_verb_not_extracted(self, extractor: JanomeKeywordExtractor) -> None:
        """助動詞は抽出されない。"""
        keywords = extractor.extract("楽しかった")
        # 「た」「だ」などの助動詞は含まれない
        assert "た" not in keywords
        assert "だ" not in keywords

    def test_single_hiragana_excluded(self, extractor: JanomeKeywordExtractor) -> None:
        """1文字のひらがな単独トークンは除外される。"""
        keywords = extractor.extract("ゲームのコメント")
        # 「の」は助詞または1文字なので含まれない
        assert "の" not in keywords

    def test_numbers_excluded(self, extractor: JanomeKeywordExtractor) -> None:
        """数字のみのトークンは除外される。"""
        keywords = extractor.extract("100人のファン")
        assert "100" not in keywords


class TestLiveStreamSlang:
    """配信コメントで使われるスラングのテストケース。"""

    def test_game_noun(self, extractor: JanomeKeywordExtractor) -> None:
        """「ゲーム」は名詞として抽出される。"""
        keywords = extractor.extract("このゲームは神ゲーだ")
        assert "ゲーム" in keywords

    def test_streaming_noun(self, extractor: JanomeKeywordExtractor) -> None:
        """「配信」は名詞として抽出される。"""
        keywords = extractor.extract("今日の配信も最高でした")
        assert "配信" in keywords
