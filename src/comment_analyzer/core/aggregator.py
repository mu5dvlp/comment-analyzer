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
    UserSentimentStats,
)


class CommentAggregator:
    """分析済みコメントを受け取り、ユーザー別統計・単語頻度・時系列を集計する。"""

    def __init__(self, bucket_seconds: int = 10, recent_limit: int = 200) -> None:
        # bucket_seconds は時系列の「最小粒度」。GUI側の表示間隔(10秒/1分/10分)は
        # この粒度のバケットを再集計して作るため、10の約数以外にしないこと。
        self._bucket_seconds = bucket_seconds
        self._sentiment_counts: Counter[Sentiment] = Counter()
        # author_id -> (表示名, Counter[Sentiment])
        self._users: dict[str, tuple[str, Counter[Sentiment]]] = {}
        self._word_counts: Counter[str] = Counter()
        self._timeline: Counter[int] = Counter()  # バケット開始epoch秒 -> コメント数
        self._recent: deque[AnalyzedComment] = deque(maxlen=recent_limit)
        self._total = 0

    def add(self, analyzed: AnalyzedComment, keywords: Sequence[str] = ()) -> None:
        """1件のコメントを集計へ反映する。keywords はワードクラウド用の内容語。"""
        comment = analyzed.comment
        sentiment = analyzed.score.sentiment

        self._total += 1
        self._sentiment_counts[sentiment] += 1

        name, counts = self._users.setdefault(comment.author_id, (comment.author_name, Counter()))
        counts[sentiment] += 1

        self._word_counts.update(keywords)

        bucket = int(comment.published_at.timestamp()) // self._bucket_seconds
        self._timeline[bucket * self._bucket_seconds] += 1

        self._recent.appendleft(analyzed)

    def snapshot(self, top_users: int = 15, top_words: int = 100) -> Snapshot:
        """現在の集計結果を不変スナップショットとして返す。"""
        users = [
            UserSentimentStats(
                author_name=name,
                positive=counts[Sentiment.POSITIVE],
                negative=counts[Sentiment.NEGATIVE],
                neutral=counts[Sentiment.NEUTRAL],
            )
            for name, counts in self._users.values()
        ]
        users.sort(key=lambda u: u.total, reverse=True)

        # ユーザーごとに (ポジ, 中立, ネガ) を合計1に正規化して平均 → 1ユーザー=1票の指標
        index = (0.0, 0.0, 0.0)
        if users:
            pos = sum(u.positive / u.total for u in users if u.total)
            neu = sum(u.neutral / u.total for u in users if u.total)
            neg = sum(u.negative / u.total for u in users if u.total)
            index = (pos / len(users), neu / len(users), neg / len(users))

        timeline = tuple(
            (datetime.fromtimestamp(epoch, tz=timezone.utc).astimezone(), count)
            for epoch, count in sorted(self._timeline.items())
        )

        return Snapshot(
            total_comments=self._total,
            positive=self._sentiment_counts[Sentiment.POSITIVE],
            negative=self._sentiment_counts[Sentiment.NEGATIVE],
            neutral=self._sentiment_counts[Sentiment.NEUTRAL],
            user_count=len(users),
            sentiment_index=index,
            top_users=tuple(users[:top_users]),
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
