"""取得 → 分析 → 集計 を1回のポーリングとして束ねるパイプライン。

GUIのワーカースレッドは AnalysisSession.poll() を poll_interval 秒間隔で
呼び出すだけでよく、個々の実装(YouTube/デモ、辞書/MLモデル)を知らない。
"""

from __future__ import annotations

from comment_analyzer.core.aggregator import CommentAggregator
from comment_analyzer.domain.interfaces import CommentSource, KeywordExtractor, SentimentAnalyzer
from comment_analyzer.domain.models import AnalyzedComment


class AnalysisSession:
    """1回の分析セッション。依存はすべてコンストラクタ注入する。"""

    def __init__(
        self,
        source: CommentSource,
        analyzer: SentimentAnalyzer,
        extractor: KeywordExtractor,
        aggregator: CommentAggregator,
    ) -> None:
        self._source = source
        self._analyzer = analyzer
        self._extractor = extractor
        self.aggregator = aggregator

    def start(self) -> None:
        """取得元へ接続する。失敗時は CommentSourceError が送出される。"""
        self._source.connect()

    def poll(self) -> list[AnalyzedComment]:
        """新着コメントを取得・分析し、集計へ反映して返す。"""
        analyzed_list = []
        for comment in self._source.fetch():
            score = self._analyzer.analyze(comment.text)
            analyzed = AnalyzedComment(comment=comment, score=score)
            keywords = self._extractor.extract(comment.text)
            self.aggregator.add(analyzed, keywords)
            analyzed_list.append(analyzed)
        return analyzed_list

    def replace_analyzer(self, analyzer: SentimentAnalyzer) -> None:
        """感情分析器を差し替える(辞書変更の即時反映用)。

        ワーカースレッドが poll() 中でも安全なように、構築済みの分析器を
        属性代入で丸ごと差し替える(CPython の属性代入はアトミック)。
        以降の poll() から新しい分析器が使われる。集計済みの過去データは
        再計算しない。
        """
        self._analyzer = analyzer

    @property
    def poll_interval(self) -> float:
        return self._source.poll_interval

    def stop(self) -> None:
        self._source.close()
