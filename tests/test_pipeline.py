"""AnalysisSession のテスト(フェイク実装で依存性注入を検証)。"""

from datetime import datetime, timezone

from comment_analyzer.core.aggregator import CommentAggregator
from comment_analyzer.core.pipeline import AnalysisSession
from comment_analyzer.domain.interfaces import CommentSource, KeywordExtractor, SentimentAnalyzer
from comment_analyzer.domain.models import Comment, Sentiment, SentimentScore


class FakeSource(CommentSource):
    def __init__(self, batches: list[list[Comment]]) -> None:
        self._batches = batches
        self.connected = False
        self.closed = False

    def connect(self) -> None:
        self.connected = True

    def fetch(self) -> list[Comment]:
        return self._batches.pop(0) if self._batches else []

    @property
    def poll_interval(self) -> float:
        return 1.5

    def close(self) -> None:
        self.closed = True


class FakeAnalyzer(SentimentAnalyzer):
    def analyze(self, text: str) -> SentimentScore:
        sentiment = Sentiment.POSITIVE if "好き" in text else Sentiment.NEUTRAL
        return SentimentScore(sentiment=sentiment, score=1.0)


class FakeExtractor(KeywordExtractor):
    def extract(self, text: str) -> list[str]:
        return [text[:2]]


def make_comment(text: str) -> Comment:
    return Comment(
        id=f"c-{text}",
        author_id="u1",
        author_name="A",
        text=text,
        published_at=datetime(2026, 7, 25, tzinfo=timezone.utc),
    )


def test_session_lifecycle_and_poll():
    source = FakeSource([[make_comment("好きです"), make_comment("こんにちは")]])
    session = AnalysisSession(source, FakeAnalyzer(), FakeExtractor(), CommentAggregator())

    session.start()
    assert source.connected

    results = session.poll()
    assert [a.score.sentiment for a in results] == [Sentiment.POSITIVE, Sentiment.NEUTRAL]

    snapshot = session.aggregator.snapshot()
    assert snapshot.total_comments == 2
    assert dict(snapshot.word_counts) == {"好き": 1, "こん": 1}

    assert session.poll() == []  # 新着なし
    assert session.poll_interval == 1.5

    session.stop()
    assert source.closed


class AlwaysNegativeAnalyzer(SentimentAnalyzer):
    """常に NEGATIVE を返すフェイク分析器。"""

    def analyze(self, text: str) -> SentimentScore:
        return SentimentScore(sentiment=Sentiment.NEGATIVE, score=-1.0)


def test_replace_analyzer_takes_effect_on_next_poll():
    """replace_analyzer 後の poll() で新しい分析器が使われることを確認する。

    差し替え前は FakeAnalyzer(「好き」を含む場合のみ POSITIVE)を使い、
    差し替え後は AlwaysNegativeAnalyzer(常に NEGATIVE)に切り替えて、
    以降の poll() から新しい分析器が適用されることを検証する。
    """
    # 差し替え前のコメント: 「好きです」→ POSITIVE
    source = FakeSource(
        [
            [make_comment("好きです")],
            [make_comment("最高です")],
        ]
    )
    session = AnalysisSession(source, FakeAnalyzer(), FakeExtractor(), CommentAggregator())
    session.start()

    results_before = session.poll()
    assert results_before[0].score.sentiment == Sentiment.POSITIVE, "差し替え前は POSITIVE のはず"

    # 分析器を差し替える
    session.replace_analyzer(AlwaysNegativeAnalyzer())

    # 差し替え後のコメント: 「最高です」は FakeAnalyzer なら NEUTRAL だが、
    # AlwaysNegativeAnalyzer に替えたので NEGATIVE になるはず
    results_after = session.poll()
    assert results_after[0].score.sentiment == Sentiment.NEGATIVE, "差し替え後は NEGATIVE のはず"
