"""コメントの集計。GUIが必要とする統計をすべてここで保持する。

スレッド安全ではないため、ワーカースレッド内でのみ更新し、
GUIへは snapshot() が返す不変オブジェクトを渡すこと。
"""

from __future__ import annotations

from collections import Counter, deque
from collections.abc import Sequence
from datetime import datetime, timezone

from comment_analyzer.domain.models import (
    AnalyzedComment,
    Sentiment,
    Snapshot,
    TimelineBucket,
)


class CommentAggregator:
    """分析済みコメントを受け取り、ユーザー別統計・単語頻度・時系列を集計する。"""

    def __init__(self, bucket_seconds: int = 10, recent_limit: int = 200) -> None:
        # bucket_seconds は時系列の「最小粒度」。GUI側の表示間隔(10秒/1分/10分)は
        # この粒度のバケットを再集計して作るため、10の約数以外にしないこと。
        self._bucket_seconds = bucket_seconds
        self._sentiment_counts: Counter[Sentiment] = Counter()
        # author_id -> 感情別コメント数(sentiment_index の算出に使用)
        self._users: dict[str, Counter[Sentiment]] = {}
        self._word_counts: Counter[str] = Counter()
        # バケット開始epoch秒 -> 感情別コメント数
        self._timeline: dict[int, Counter[Sentiment]] = {}
        self._recent: deque[AnalyzedComment] = deque(maxlen=recent_limit)
        self._total = 0

    def add(self, analyzed: AnalyzedComment, keywords: Sequence[str] = ()) -> None:
        """1件のコメントを集計へ反映する。keywords はワードクラウド用の内容語。"""
        comment = analyzed.comment
        sentiment = analyzed.score.sentiment

        self._total += 1
        self._sentiment_counts[sentiment] += 1

        self._users.setdefault(comment.author_id, Counter())[sentiment] += 1

        self._word_counts.update(keywords)

        bucket = int(comment.published_at.timestamp()) // self._bucket_seconds
        self._timeline.setdefault(bucket * self._bucket_seconds, Counter())[sentiment] += 1

        self._recent.appendleft(analyzed)

    def snapshot(self, top_words: int = 100) -> Snapshot:
        """現在の集計結果を不変スナップショットとして返す。"""
        # ユーザーごとに (ポジ, 中立, ネガ) を合計1に正規化して平均 → 1ユーザー=1票の指標
        index = (0.0, 0.0, 0.0)
        if self._users:
            pos = neu = neg = 0.0
            for counts in self._users.values():
                total = sum(counts.values())
                if not total:
                    continue
                pos += counts[Sentiment.POSITIVE] / total
                neu += counts[Sentiment.NEUTRAL] / total
                neg += counts[Sentiment.NEGATIVE] / total
            n = len(self._users)
            index = (pos / n, neu / n, neg / n)

        timeline = tuple(
            TimelineBucket(
                start=datetime.fromtimestamp(epoch, tz=timezone.utc).astimezone(),
                positive=counts[Sentiment.POSITIVE],
                neutral=counts[Sentiment.NEUTRAL],
                negative=counts[Sentiment.NEGATIVE],
            )
            for epoch, counts in sorted(self._timeline.items())
        )

        return Snapshot(
            total_comments=self._total,
            positive=self._sentiment_counts[Sentiment.POSITIVE],
            negative=self._sentiment_counts[Sentiment.NEGATIVE],
            neutral=self._sentiment_counts[Sentiment.NEUTRAL],
            user_count=len(self._users),
            sentiment_index=index,
            word_counts=tuple(self._word_counts.most_common(top_words)),
            timeline=timeline,
            recent=tuple(self._recent),
        )

    def reset(self) -> None:
        """集計をすべて初期化する(分析の再開時に使用)。"""
        self._sentiment_counts.clear()
        self._users.clear()
        self._word_counts.clear()
        self._timeline.clear()
        self._recent.clear()
        self._total = 0
