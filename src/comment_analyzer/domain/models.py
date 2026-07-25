"""アプリ全体で共有するデータモデル。

すべて不変(frozen)なデータクラスとして定義し、
ワーカースレッドからGUIスレッドへ安全に受け渡せるようにする。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum


class Sentiment(Enum):
    """コメントの感情極性。"""

    POSITIVE = "positive"
    NEGATIVE = "negative"
    NEUTRAL = "neutral"


@dataclass(frozen=True)
class Comment:
    """配信プラットフォームから取得した1件のコメント。"""

    id: str
    author_id: str
    author_name: str
    text: str
    published_at: datetime


@dataclass(frozen=True)
class SentimentScore:
    """感情分析の結果。

    score は正がポジティブ・負がネガティブ。絶対値が大きいほど強い。
    matched_words は判定根拠となった辞書ヒット語(デバッグ・表示用)。
    否定を検出した語は「ヒット語+否定語」形式で記録される(例: 悪い+ない)。
    matched_scores は matched_words と対応する寄与スコア(否定処理適用後)。
    matched_words と同じ順序・同じ長さで、各根拠語が total へ加算した値を保持する。
    """

    sentiment: Sentiment
    score: float
    matched_words: tuple[str, ...] = ()
    matched_scores: tuple[float, ...] = ()


@dataclass(frozen=True)
class AnalyzedComment:
    """感情分析済みのコメント。"""

    comment: Comment
    score: SentimentScore


@dataclass(frozen=True)
class Token:
    """形態素解析で得られる1トークン。"""

    surface: str
    base_form: str
    part_of_speech: str  # 品詞の大分類(例: 名詞, 動詞, 形容詞)


@dataclass(frozen=True)
class TimelineBucket:
    """時系列1バケット分のコメント数(感情別)。"""

    start: datetime
    positive: int = 0
    neutral: int = 0
    negative: int = 0

    @property
    def total(self) -> int:
        return self.positive + self.neutral + self.negative


@dataclass(frozen=True)
class Snapshot:
    """集計結果のスナップショット。GUI描画はこのオブジェクトだけを参照する。

    - sentiment_index: ユーザーごとの発言分布(ポジ/中立/ネガ)を合計1に正規化し、
      全ユーザーで平均した (ポジ, 中立, ネガ) の指標。1ユーザー=1票の扱いになるため
      コメント数の多いユーザーに支配されない。ユーザーがいない間は全て0.0
    - word_counts: (単語, 出現回数) を出現回数の多い順に並べたもの
    - timeline: 感情別コメント数のバケットを時刻順に並べたもの。
      バケット幅は集計側の最小粒度(既定10秒)で、表示上の再集計はGUI側で行う
    - recent: 新しい順の直近コメント(フィード表示用)
    """

    total_comments: int = 0
    positive: int = 0
    negative: int = 0
    neutral: int = 0
    user_count: int = 0
    sentiment_index: tuple[float, float, float] = (0.0, 0.0, 0.0)
    word_counts: tuple[tuple[str, int], ...] = field(default=())
    timeline: tuple[TimelineBucket, ...] = field(default=())
    recent: tuple[AnalyzedComment, ...] = field(default=())
