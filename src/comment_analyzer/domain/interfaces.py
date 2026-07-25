"""差し替え可能な処理のインターフェース定義。

コメント取得(プラットフォーム)と言語解析(感情分析・キーワード抽出)は
このインターフェース経由で依存性注入し、実装を疎結合に保つ。
"""

from __future__ import annotations

from abc import ABC, abstractmethod

from comment_analyzer.domain.models import Comment, SentimentScore, Token


class CommentSourceError(Exception):
    """コメント取得の失敗。message はそのままGUIに表示されるため日本語で書く。"""


class CommentSource(ABC):
    """コメント取得元(YouTube等)の抽象。ポーリング型を前提とする。

    使い方: connect() → fetch() をpoll_interval秒間隔で繰り返し → close()
    """

    @abstractmethod
    def connect(self) -> None:
        """接続を確立する。設定不備・配信が見つからない等は CommentSourceError を送出。"""

    @abstractmethod
    def fetch(self) -> list[Comment]:
        """前回のfetch以降に投稿された新しいコメントを返す。

        失敗時は CommentSourceError を送出。継続不能なエラー(配信終了など)も同様。
        """

    @property
    @abstractmethod
    def poll_interval(self) -> float:
        """次のfetchまでに待つべき秒数。fetch結果に応じて動的に変わってよい。"""

    def close(self) -> None:  # noqa: B027 - 実装必須にしない意図的な空デフォルト
        """接続を解放する。デフォルトは何もしない。"""


class SentimentAnalyzer(ABC):
    """感情分析の抽象。テキスト1件を受け取り極性スコアを返す。"""

    @abstractmethod
    def analyze(self, text: str) -> SentimentScore:
        """テキストの感情極性を判定する。"""


class KeywordExtractor(ABC):
    """ワードクラウド等で使う内容語の抽出の抽象。"""

    @abstractmethod
    def extract(self, text: str) -> list[str]:
        """テキストから内容語(名詞・形容詞・動詞の基本形など)を抽出する。

        ストップワードや記号は除外した状態で返す。
        """


class Tokenizer(ABC):
    """形態素解析の抽象。テキストをトークン列に分解する。"""

    @abstractmethod
    def tokenize(self, text: str) -> list[Token]:
        """テキストを形態素解析し、Token のリストを返す。"""
