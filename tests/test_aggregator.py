"""CommentAggregator の集計ロジックのテスト。"""

from datetime import datetime, timezone

from comment_analyzer.core.aggregator import CommentAggregator
from comment_analyzer.domain.models import AnalyzedComment, Comment, Sentiment, SentimentScore


def make_analyzed(
    author_id: str = "u1",
    author_name: str = "ユーザー1",
    sentiment: Sentiment = Sentiment.POSITIVE,
    at: datetime | None = None,
    text: str = "テスト",
) -> AnalyzedComment:
    comment = Comment(
        id=f"c-{author_id}-{sentiment.value}-{id(object())}",
        author_id=author_id,
        author_name=author_name,
        text=text,
        published_at=at or datetime(2026, 7, 25, 12, 0, 0, tzinfo=timezone.utc),
    )
    return AnalyzedComment(comment=comment, score=SentimentScore(sentiment=sentiment, score=1.0))


def test_empty_snapshot():
    snapshot = CommentAggregator().snapshot()
    assert snapshot.total_comments == 0
    assert snapshot.word_counts == ()
    assert snapshot.timeline == ()


def test_sentiment_and_user_counts():
    agg = CommentAggregator()
    agg.add(make_analyzed("u1", "A", Sentiment.POSITIVE))
    agg.add(make_analyzed("u1", "A", Sentiment.NEGATIVE))
    agg.add(make_analyzed("u2", "B", Sentiment.NEUTRAL))

    snapshot = agg.snapshot()
    assert snapshot.total_comments == 3
    assert (snapshot.positive, snapshot.negative, snapshot.neutral) == (1, 1, 1)
    assert snapshot.user_count == 2


def test_sentiment_index_normalizes_per_user():
    agg = CommentAggregator()
    # ユーザーA: ポジ3件 → 分布 (1, 0, 0)
    for _ in range(3):
        agg.add(make_analyzed("u1", "A", Sentiment.POSITIVE))
    # ユーザーB: ネガ1件 → 分布 (0, 0, 1)
    agg.add(make_analyzed("u2", "B", Sentiment.NEGATIVE))

    snapshot = agg.snapshot()
    assert snapshot.user_count == 2
    # 1ユーザー=1票: コメント数の差(3件 vs 1件)に関わらず平均は (0.5, 0, 0.5)
    assert snapshot.sentiment_index == (0.5, 0.0, 0.5)


def test_sentiment_index_empty():
    snapshot = CommentAggregator().snapshot()
    assert snapshot.user_count == 0
    assert snapshot.sentiment_index == (0.0, 0.0, 0.0)


def test_sentiment_index_mixed_user():
    agg = CommentAggregator()
    agg.add(make_analyzed("u1", "A", Sentiment.POSITIVE))
    agg.add(make_analyzed("u1", "A", Sentiment.NEUTRAL))

    index = agg.snapshot().sentiment_index
    assert index == (0.5, 0.5, 0.0)
    assert sum(index) == 1.0


def test_word_counts_sorted_by_frequency():
    agg = CommentAggregator()
    agg.add(make_analyzed(), keywords=["猫", "犬"])
    agg.add(make_analyzed(), keywords=["猫"])

    snapshot = agg.snapshot()
    assert snapshot.word_counts[0] == ("猫", 2)
    assert snapshot.word_counts[1] == ("犬", 1)


def test_timeline_buckets():
    agg = CommentAggregator(bucket_seconds=10)
    base = datetime(2026, 7, 25, 12, 0, 0, tzinfo=timezone.utc)
    agg.add(make_analyzed(at=base, sentiment=Sentiment.POSITIVE))
    agg.add(make_analyzed(at=base.replace(second=5), sentiment=Sentiment.NEGATIVE))
    agg.add(make_analyzed(at=base.replace(second=15), sentiment=Sentiment.NEUTRAL))

    snapshot = agg.snapshot()
    assert [b.total for b in snapshot.timeline] == [2, 1]
    # 感情別のカウントがバケットに保持される
    first, second = snapshot.timeline
    assert (first.positive, first.neutral, first.negative) == (1, 0, 1)
    assert (second.positive, second.neutral, second.negative) == (0, 1, 0)


def test_recent_limit_and_order():
    agg = CommentAggregator(recent_limit=2)
    agg.add(make_analyzed(text="1件目"))
    agg.add(make_analyzed(text="2件目"))
    agg.add(make_analyzed(text="3件目"))

    snapshot = agg.snapshot()
    # 新しい順・上限2件
    assert [a.comment.text for a in snapshot.recent] == ["3件目", "2件目"]


def test_reset():
    agg = CommentAggregator()
    agg.add(make_analyzed(), keywords=["猫"])
    agg.reset()
    assert agg.snapshot().total_comments == 0
