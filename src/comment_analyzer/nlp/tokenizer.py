"""Janome を使った日本語形態素解析モジュール。"""

from __future__ import annotations

import os
import tempfile
from collections.abc import Sequence

from janome.tokenizer import Tokenizer as JanomeInternalTokenizer

from comment_analyzer.domain.interfaces import Tokenizer
from comment_analyzer.domain.models import Token


class JanomeTokenizer(Tokenizer):
    """janome.tokenizer.Tokenizer をラップし、Tokenドメインモデルのリストを返すクラス。

    インスタンス生成時に内部トークナイザーを1回だけ初期化し、使い回す。

    Parameters
    ----------
    user_words:
        IPADIC が知らない語(スラング等)を1トークンとして扱わせるための追加語彙。
        Janome の簡易ユーザー定義辞書(カスタム名詞)として組み込む。
        品詞は「名詞」扱いになる点に注意。
    """

    def __init__(self, user_words: Sequence[str] | None = None) -> None:
        """内部トークナイザーを初期化する。"""
        if user_words:
            # 簡易ユーザー辞書(simpledic)形式: 表層形,品詞,読み
            # 読みは照合に使わないため表層形をそのまま入れる
            lines = "".join(f"{w},カスタム名詞,{w}\n" for w in user_words)
            with tempfile.NamedTemporaryFile(
                "w", suffix=".csv", delete=False, encoding="utf-8"
            ) as f:
                f.write(lines)
                udic_path = f.name
            try:
                # Janome はユーザー辞書を初期化時に読み込むため、生成後はファイル不要
                self._tokenizer = JanomeInternalTokenizer(
                    udic=udic_path, udic_type="simpledic", udic_enc="utf8"
                )
            finally:
                os.unlink(udic_path)
        else:
            self._tokenizer = JanomeInternalTokenizer()

    def tokenize(self, text: str) -> list[Token]:
        """テキストを形態素解析し、Tokenのリストを返す。

        Parameters
        ----------
        text:
            解析対象のテキスト。

        Returns
        -------
        list[Token]
            形態素解析結果のトークンリスト。
            base_form が "*" の場合は surface を base_form として使用する。
            part_of_speech は品詞の大分類のみ(例: "名詞")。
        """
        tokens: list[Token] = []
        for t in self._tokenizer.tokenize(text):
            # part_of_speech は "名詞,固有名詞,地名,一般" のような形式で返る
            # 大分類のみ(最初の要素)を使う
            pos_full = t.part_of_speech  # 例: "名詞,固有名詞,地名,一般"
            part_of_speech = pos_full.split(",")[0]

            base = t.base_form
            # base_form が "*" の場合は surface を使う
            if base == "*":
                base = t.surface

            tokens.append(
                Token(
                    surface=t.surface,
                    base_form=base,
                    part_of_speech=part_of_speech,
                )
            )
        return tokens
