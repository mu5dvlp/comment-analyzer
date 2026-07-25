"""辞書ベースの日本語感情分析モジュール。"""

from __future__ import annotations

import json
import re
from collections.abc import Mapping
from pathlib import Path

from comment_analyzer.domain.interfaces import SentimentAnalyzer
from comment_analyzer.domain.models import Sentiment, SentimentScore
from comment_analyzer.nlp.tokenizer import JanomeTokenizer

# デフォルトの辞書パス
_DEFAULT_DICT_PATH = Path(__file__).parent / "sentiment_dict.json"

# 否定語として扱う語のセット(surface または base_form で照合)
_NEGATION_WORDS = frozenset(["ない", "ぬ", "ません", "ん"])

# 日本語文字の範囲(ひらがな・カタカナ・漢字・全角文字)
_RE_JAPANESE = re.compile(r"[぀-ヿ㐀-䶿一-鿿豈-﫿＀-￯]")

# 絵文字・特殊記号の範囲(変異セレクタ等を含む)
_RE_EMOJI = re.compile(
    r"[\U0001F000-\U0001FFFF -⯿☀-➿⬀-⯿"
    r"︀-️⃐-⃿]"
)


# janomeが1トークンとして分割しにくい記号・スラング系エントリの判定に使う部分一致対象
# キャラクターベースの絵文字や記号が含まれる場合は部分文字列照合を行う
def _is_symbol_entry(word: str) -> bool:
    """辞書エントリがjanomeで分割しにくい記号・絵文字・スラングかどうかを判定する。

    形態素解析で正しくトークン化されにくい語(絵文字、数字記号系、ASCII記号・スラング等)を
    部分文字列照合の対象として識別する。
    日本語文字(ひらがな・カタカナ・漢字)を含む語はjanomeで通常解析可能なため除外する。
    """
    if not word:
        return False
    # 日本語文字を含む場合は通常のjanomeトークン照合で処理できる
    if _RE_JAPANESE.search(word):
        return False
    # 絵文字を含む場合は部分文字列照合が必要
    if _RE_EMOJI.search(word):
        return True
    # 数字のみ(888 等)、またはASCIIのみで構成される場合も部分文字列照合
    return True


def load_builtin_scores() -> dict[str, float]:
    """内蔵の極性辞書を読み込んで返す。"""
    with _DEFAULT_DICT_PATH.open(encoding="utf-8") as f:
        return json.load(f)


def build_dict_aware_tokenizer(scores: Mapping[str, float]) -> JanomeTokenizer:
    """辞書の語が1トークンに分割されるよう調整したトークナイザを作る。

    IPADIC が知らないスラング(「うざい」等)は素の janome では細切れに分割され、
    辞書照合が成立しない。素のトークナイザで1トークンにならない辞書語を
    Janome のユーザー定義辞書として組み込み、確実に照合できるようにする。
    記号・絵文字系(部分文字列照合の対象)は除外する。
    """
    probe = JanomeTokenizer()
    unknown_words: list[str] = []
    for word in scores:
        if _is_symbol_entry(word):
            continue
        # simpledic はCSVのため、区切り文字を含む語は組み込めない(スキップ)
        if "," in word or "\n" in word:
            continue
        tokens = probe.tokenize(word)
        if len(tokens) == 1:
            token = tokens[0]
            if token.base_form == word:
                continue  # 素の janome が基本形として認識できる語
            # 表層は1語だが基本形が別語になる語(「うるさ」→基本形「うるさい」等の
            # 語幹截断形)。文脈によって分割が崩れるためカスタム語化したいが、
            # 低コストのカスタム語は元の語(「うるさい」)の分割も奪ってしまう。
            # 基本形が同スコアで辞書にある場合のみ(判定値が変わらず安全)組み込む。
            # 「帰れ」(基本形「帰る」は辞書外)のような活用形は組み込まない
            # (「帰れる」を 帰れ+る に割って誤判定するため)
            if scores.get(token.base_form) == scores[word]:
                unknown_words.append(word)
            continue
        # 複数トークンに割れる語(「うざい」「神回」等)は IPADIC 未知語。カスタム語化する
        unknown_words.append(word)

    if not unknown_words:
        return probe
    return JanomeTokenizer(user_words=unknown_words)


class DictionarySentimentAnalyzer(SentimentAnalyzer):
    """極性辞書を使った辞書ベースの感情分析クラス。

    janome で形態素解析し、各トークンの base_form → surface の順で辞書照合する。
    否定語が直後2トークン以内にある場合はスコアを反転して半減させる
    (「嫌いじゃない」は弱い肯定として扱う)。
    絵文字・記号系エントリはテキストへの部分文字列一致でも照合する。
    """

    def __init__(
        self,
        dict_path: Path | None = None,
        extra_scores: Mapping[str, float] | None = None,
    ) -> None:
        """初期化。

        Parameters
        ----------
        dict_path:
            極性辞書のJSONファイルパス。None の場合はデフォルト辞書を使用。
        extra_scores:
            内蔵辞書に重ねる追加の極性スコア(ユーザー辞書)。
            同じ単語は追加分が優先されるため、内蔵辞書の判定の上書きにも使える。
        """
        path = dict_path if dict_path is not None else _DEFAULT_DICT_PATH
        with path.open(encoding="utf-8") as f:
            self._dict: dict[str, float] = json.load(f)
        if extra_scores:
            self._dict.update(extra_scores)

        # 辞書語(スラング含む)が1トークンに分割されるよう調整したトークナイザを使う
        self._tokenizer = build_dict_aware_tokenizer(self._dict)

        # 部分文字列照合対象のエントリを事前に分離しておく
        self._symbol_entries: dict[str, float] = {
            word: score for word, score in self._dict.items() if _is_symbol_entry(word)
        }

    @property
    def tokenizer(self) -> JanomeTokenizer:
        """この分析器と同じ語彙調整済みのトークナイザ(形態素解析タブ用)。"""
        return self._tokenizer

    def analyze(self, text: str) -> SentimentScore:
        """テキストの感情極性を判定する。

        Parameters
        ----------
        text:
            解析対象のテキスト。

        Returns
        -------
        SentimentScore
            感情判定結果。score が正なら POSITIVE、負なら NEGATIVE、0 なら NEUTRAL。
        """
        tokens = self._tokenizer.tokenize(text)
        total_score = 0.0
        matched_words: list[str] = []
        matched_scores: list[float] = []

        # トークンごとの照合済みフラグ(surface を追跡して二重カウント防止)
        # symbol_entries の照合で既にカウントした語を記録する
        symbol_matched: set[str] = set()

        # 1. トークン列を走査して辞書照合 + 否定処理
        for i, token in enumerate(tokens):
            # base_form → surface の順で照合
            key = token.base_form if token.base_form in self._dict else None
            if key is None and token.surface in self._dict:
                key = token.surface
            # symbol_entries に含まれるトークンは後の部分文字列照合で処理するためスキップ
            if key is not None and key in self._symbol_entries:
                key = None
            # スコア0のエントリは判定に影響しない「分割ヒント」(例: 「きも」による
            # 「きもち」の誤分割を防ぐ保護エントリ)。根拠語にも載せない
            if key is not None and self._dict[key] == 0:
                key = None

            if key is not None:
                score = self._dict[key]

                # 否定処理: 直後2トークン以内に否定語があればスコア反転
                negation_surface: str | None = None
                for j in range(i + 1, min(i + 3, len(tokens))):
                    t = tokens[j]
                    # surface または base_form が否定語に一致するか確認
                    # 「ん」は助動詞の場合のみ否定語とする
                    if t.surface in _NEGATION_WORDS or t.base_form in _NEGATION_WORDS:
                        # 「ん」は助動詞のみ否定語として扱う
                        if t.surface == "ん" or t.base_form == "ん":
                            if t.part_of_speech == "助動詞":
                                negation_surface = t.surface
                                break
                        else:
                            negation_surface = t.surface
                            break

                if negation_surface is not None:
                    # 反転して半減する。「嫌いじゃない」は「大好き」ほど強い肯定では
                    # ないため、全力の反転はやり過ぎ(例: 嫌い -0.8 → +0.4)
                    score = -score * 0.5

                total_score += score
                # 否定検出時は根拠語を「ヒット語+否定語」形式で記録する(例: 悪い+ない)
                if negation_surface is not None:
                    matched_words.append(f"{key}+{negation_surface}")
                else:
                    matched_words.append(key)
                # 実際に total_score へ加算した値を対応するスコアとして記録する
                matched_scores.append(score)
                # このトークンのsurfaceを追跡(部分文字列照合との二重カウント防止)
                symbol_matched.add(token.surface)

        # 2. 記号・絵文字・スラング系エントリの部分文字列照合(スコア0の分割ヒントは除く)
        for word, score in self._symbol_entries.items():
            # トークン照合で既にマッチしたsurfaceと重複していないか確認しつつ部分一致判定
            if score != 0 and word in text and word not in symbol_matched:
                total_score += score
                matched_words.append(word)
                # 部分文字列照合では出現回数を掛けず score をそのまま加算するため同値を記録する
                matched_scores.append(score)

        # 3. 感情ラベル判定
        if total_score > 0:
            sentiment = Sentiment.POSITIVE
        elif total_score < 0:
            sentiment = Sentiment.NEGATIVE
        else:
            sentiment = Sentiment.NEUTRAL

        return SentimentScore(
            sentiment=sentiment,
            score=total_score,
            matched_words=tuple(matched_words),
            matched_scores=tuple(matched_scores),
        )
