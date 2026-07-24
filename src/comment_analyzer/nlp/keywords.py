"""Janome を使ったキーワード抽出モジュール。"""

from __future__ import annotations

import re

from janome.tokenizer import Tokenizer as JanomeInternalTokenizer

from comment_analyzer.domain.interfaces import KeywordExtractor

# キーワード抽出対象の品詞大分類
_TARGET_POS = frozenset(["名詞", "形容詞", "動詞"])

# 品詞細分類(pos_parts[1] 以降)に含まれていたら除外するカテゴリ
_EXCLUDED_POS_SUBCATEGORIES = frozenset(["非自立", "代名詞", "数", "接尾"])

# ストップワード(内容語として不適切な高頻度語・機能語的な名詞)
STOP_WORDS = frozenset(
    [
        "する",
        "なる",
        "ある",
        "いる",
        "こと",
        "もの",
        "これ",
        "それ",
        "あれ",
        "よう",
        "そう",
        "ん",
        "の",
        "ため",
        "とき",
        "ところ",
        "わけ",
        "はず",
        "くらい",
        "ほど",
        "だけ",
        "まで",
        "など",
        "ほか",
        "うち",
        "なか",
        "あと",
        "まえ",
        "うえ",
        "した",
        "よこ",
        "むこう",
        "どれ",
        "どこ",
        "だれ",
        "なに",
        "いつ",
        "どう",
        "なぜ",
        "どの",
        "その",
        "この",
        "あの",
        "一",
        "二",
        "三",
        "何",
        "ここ",
        "そこ",
        "あそこ",
        "もっと",
        "ちょっと",
        "たくさん",
        "いろいろ",
        "さまざま",
        "ちゃんと",
        "しっかり",
        "やっぱり",
        "やはり",
        "さすが",
        "ほんと",
        "ほんとう",
        "たぶん",
        "きっと",
        "もしかし",
        "みんな",
        "みな",
        "ぜんぶ",
        "すべて",
        "じぶん",
        "かれ",
        "かのじょ",
        "われ",
        "わたし",
        "ぼく",
        "おれ",
        "あなた",
        "きみ",
    ]
)

# 数字・記号のみで構成される文字列を弾く正規表現
_RE_DIGITS_OR_SYMBOLS = re.compile(r"^[\d\W_]+$")

# 1文字のひらがな
_RE_SINGLE_HIRAGANA = re.compile(r"^[ぁ-ん]$")


class JanomeKeywordExtractor(KeywordExtractor):
    """形態素解析を用いた日本語キーワード抽出クラス。

    名詞・形容詞・動詞を基本形で抽出し、ストップワードや機能語を除外する。
    インスタンス生成時にトークナイザーを1回だけ初期化して使い回す。

    品詞細分類フィルタのために janome の生トークン(full part_of_speech)を直接参照する。
    """

    def __init__(self) -> None:
        """内部トークナイザーを初期化する。"""
        # 品詞細分類情報が必要なため、janome.Tokenizer を直接使用する
        self._tokenizer = JanomeInternalTokenizer()

    def extract(self, text: str) -> list[str]:
        """テキストから内容語(名詞・形容詞・動詞の基本形)を抽出する。

        以下のトークンは除外する:
        - 品詞大分類が名詞・形容詞・動詞以外
        - 品詞細分類に「非自立」「代名詞」「数」「接尾」を含むもの
        - STOP_WORDS に含まれるもの
        - 1文字のひらがな
        - 数字・記号のみで構成される文字列

        Parameters
        ----------
        text:
            解析対象のテキスト。

        Returns
        -------
        list[str]
            抽出したキーワードのリスト(基本形)。重複は除去しない。
        """
        if not text:
            return []

        keywords: list[str] = []

        for t in self._tokenizer.tokenize(text):
            # janome の part_of_speech は "品詞,細分類1,細分類2,細分類3" の形式
            pos_parts = t.part_of_speech.split(",")
            pos_main = pos_parts[0]  # 品詞大分類

            # 品詞大分類フィルタ
            if pos_main not in _TARGET_POS:
                continue

            # 品詞細分類に除外すべきカテゴリが含まれる場合はスキップ
            if any(sub in _EXCLUDED_POS_SUBCATEGORIES for sub in pos_parts[1:]):
                continue

            # base_form が "*" の場合は surface を使う
            word = t.base_form if t.base_form != "*" else t.surface

            # ストップワード除外
            if word in STOP_WORDS:
                continue

            # 1文字ひらがな除外
            if _RE_SINGLE_HIRAGANA.match(word):
                continue

            # 数字・記号のみ除外
            if _RE_DIGITS_OR_SYMBOLS.match(word):
                continue

            keywords.append(word)

        return keywords
