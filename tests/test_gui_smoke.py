"""GUI スモークテスト。

オフスクリーンレンダリングで各ウィジェットの構築と基本動作を検証する。
nlp/sources モジュールは並列実装中のため、フェイク実装を使う。
"""

from __future__ import annotations

# PySide6 より先にオフスクリーンプラットフォームを設定する(必須)
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import time  # noqa: E402
from datetime import datetime, timezone  # noqa: E402

import pytest  # noqa: E402
from PySide6.QtCore import QCoreApplication  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from comment_analyzer.config.settings import AppSettings  # noqa: E402
from comment_analyzer.core.aggregator import CommentAggregator  # noqa: E402
from comment_analyzer.core.pipeline import AnalysisSession  # noqa: E402
from comment_analyzer.domain.interfaces import (  # noqa: E402
    CommentSource,
    KeywordExtractor,
    SentimentAnalyzer,
)
from comment_analyzer.domain.models import (  # noqa: E402
    Comment,
    Sentiment,
    SentimentScore,
    Snapshot,
    UserSentimentStats,
)

# ─── テスト用フィクスチャ ───────────────────────────────────────────────────


@pytest.fixture(scope="module")
def qapp():
    """モジュール単位で QApplication を1回だけ生成する。"""
    existing = QCoreApplication.instance()
    if existing is not None:
        yield existing
        return
    app = QApplication([])
    yield app
    # テスト終了後も app は生かしておく(quit は不要)


# ─── フェイク実装 ──────────────────────────────────────────────────────────


class FakeSource(CommentSource):
    """テスト用の偽コメントソース。数件返してから空を返す。"""

    def __init__(self) -> None:
        self._called = 0

    def connect(self) -> None:
        pass

    def fetch(self) -> list[Comment]:
        if self._called < 2:
            self._called += 1
            now = datetime.now(tz=timezone.utc)
            return [
                Comment(
                    id=f"c{self._called}",
                    author_id=f"u{self._called}",
                    author_name=f"ユーザー{self._called}",
                    text="テストコメント",
                    published_at=now,
                ),
            ]
        return []

    @property
    def poll_interval(self) -> float:
        return 0.05  # テスト高速化のため短くする


class FakeAnalyzer(SentimentAnalyzer):
    """テスト用の偽感情分析器。常にポジティブを返す。"""

    def analyze(self, text: str) -> SentimentScore:
        return SentimentScore(sentiment=Sentiment.POSITIVE, score=1.0)


class FakeExtractor(KeywordExtractor):
    """テスト用の偽キーワード抽出器。"""

    def extract(self, text: str) -> list[str]:
        return ["テスト"]


def _make_fake_session() -> AnalysisSession:
    """テスト用の AnalysisSession を作成する。"""
    return AnalysisSession(
        source=FakeSource(),
        analyzer=FakeAnalyzer(),
        extractor=FakeExtractor(),
        aggregator=CommentAggregator(),
    )


def _fake_build_session(settings: AppSettings) -> AnalysisSession:
    return _make_fake_session()


# ─── テスト: モジュール import ─────────────────────────────────────────────


def test_import_worker():
    """AnalysisWorker がインポートできることを確認する。"""
    from comment_analyzer.gui.worker import AnalysisWorker  # noqa: F401


def test_import_charts():
    """charts モジュールがインポートできることを確認する。"""
    from comment_analyzer.gui.charts import TimelineChart, UserRatioChart  # noqa: F401


def test_import_wordcloud_view():
    """WordCloudView がインポートできることを確認する。"""
    from comment_analyzer.gui.wordcloud_view import WordCloudView  # noqa: F401


def test_import_settings_dialog():
    """SettingsDialog がインポートできることを確認する。"""
    from comment_analyzer.gui.settings_dialog import SettingsDialog  # noqa: F401


def test_import_main_window():
    """MainWindow がインポートできることを確認する。"""
    from comment_analyzer.gui.main_window import MainWindow  # noqa: F401


# ─── テスト: ウィジェット構築 ─────────────────────────────────────────────


def test_main_window_title(qapp):
    """MainWindow のタイトルが 'Comment Analyzer' であることを確認する。"""
    from comment_analyzer.gui.main_window import MainWindow

    settings = AppSettings()
    window = MainWindow(settings=settings, build_session=_fake_build_session)
    assert window.windowTitle() == "Comment Analyzer"
    window.close()


def test_main_window_initial_size(qapp):
    """MainWindow の初期サイズが 1200x700 であることを確認する。"""
    from comment_analyzer.gui.main_window import MainWindow

    settings = AppSettings()
    window = MainWindow(settings=settings, build_session=_fake_build_session)
    assert window.width() == 1200
    assert window.height() == 700
    window.close()


def test_main_window_stop_button_disabled(qapp):
    """起動直後、停止ボタンが無効であることを確認する。"""
    from comment_analyzer.gui.main_window import MainWindow

    settings = AppSettings()
    window = MainWindow(settings=settings, build_session=_fake_build_session)
    assert not window._stop_button.isEnabled()
    assert window._start_button.isEnabled()
    window.close()


def test_user_ratio_chart_builds(qapp):
    """UserRatioChart が構築できることを確認する。"""
    from comment_analyzer.gui.charts import UserRatioChart

    chart = UserRatioChart()
    assert chart is not None


def test_timeline_chart_builds(qapp):
    """TimelineChart が構築できることを確認する。"""
    from comment_analyzer.gui.charts import TimelineChart

    chart = TimelineChart()
    assert chart is not None


def test_wordcloud_view_builds(qapp):
    """WordCloudView が構築できることを確認する。"""
    from comment_analyzer.gui.wordcloud_view import WordCloudView

    view = WordCloudView()
    assert view is not None


def test_settings_dialog_builds(qapp):
    """SettingsDialog が構築できることを確認する。"""
    from comment_analyzer.gui.settings_dialog import SettingsDialog

    settings = AppSettings()
    dialog = SettingsDialog(settings=settings)
    assert dialog is not None


# ─── テスト: 空スナップショットでの更新 ──────────────────────────────────


def test_user_ratio_chart_empty_snapshot(qapp):
    """空の Snapshot を渡しても UserRatioChart がクラッシュしないことを確認する。"""
    from comment_analyzer.gui.charts import UserRatioChart

    chart = UserRatioChart()
    snapshot = Snapshot()
    chart.update_snapshot(snapshot)  # クラッシュしないこと


def test_timeline_chart_empty_snapshot(qapp):
    """空の Snapshot を渡しても TimelineChart がクラッシュしないことを確認する。"""
    from comment_analyzer.gui.charts import TimelineChart

    chart = TimelineChart()
    snapshot = Snapshot()
    chart.update_snapshot(snapshot)  # クラッシュしないこと


def test_wordcloud_view_empty_words(qapp):
    """空の word_counts を渡しても WordCloudView がクラッシュしないことを確認する。"""
    from comment_analyzer.gui.wordcloud_view import WordCloudView

    view = WordCloudView()
    view.update_words(())  # クラッシュしないこと


def test_user_ratio_chart_with_data(qapp):
    """データがある Snapshot を渡して UserRatioChart が描画できることを確認する。"""
    from comment_analyzer.gui.charts import UserRatioChart

    chart = UserRatioChart()
    snapshot = Snapshot(
        total_comments=3,
        positive=2,
        negative=1,
        neutral=0,
        top_users=(
            UserSentimentStats(author_name="ユーザーA", positive=2, negative=0, neutral=0),
            UserSentimentStats(author_name="ユーザーB", positive=0, negative=1, neutral=0),
        ),
    )
    chart.update_snapshot(snapshot)  # クラッシュしないこと


def test_timeline_chart_with_data(qapp):
    """データがある Snapshot を渡して TimelineChart が描画できることを確認する。"""
    from comment_analyzer.gui.charts import TimelineChart

    chart = TimelineChart()
    now = datetime.now(tz=timezone.utc)
    snapshot = Snapshot(
        total_comments=5,
        timeline=((now, 3), (now, 2)),
    )
    chart.update_snapshot(snapshot)  # クラッシュしないこと


# ─── テスト: AnalysisWorker のシグナル ──────────────────────────────────


def test_worker_emits_snapshot(qapp):
    """AnalysisWorker が snapshot_ready シグナルを emit することを確認する。"""
    from comment_analyzer.gui.worker import AnalysisWorker

    received: list[Snapshot] = []

    session = _make_fake_session()
    worker = AnalysisWorker(session)
    worker.snapshot_ready.connect(lambda s: received.append(s))

    worker.start()

    # 最大3秒待機して少なくとも1回のシグナルを受け取る
    deadline = time.time() + 3.0
    while time.time() < deadline and len(received) == 0:
        qapp.processEvents()
        time.sleep(0.05)

    worker.stop()
    worker.wait(3000)

    assert len(received) >= 1, "snapshot_ready シグナルが emit されなかった"


def test_worker_snapshot_is_snapshot_type(qapp):
    """snapshot_ready で受け取るオブジェクトが Snapshot 型であることを確認する。"""
    received: list[Snapshot] = []

    from comment_analyzer.gui.worker import AnalysisWorker

    session = _make_fake_session()
    worker = AnalysisWorker(session)
    worker.snapshot_ready.connect(lambda s: received.append(s))

    worker.start()

    # 最大3秒待機
    deadline = time.time() + 3.0
    while time.time() < deadline and len(received) == 0:
        qapp.processEvents()
        time.sleep(0.05)

    worker.stop()
    worker.wait(3000)

    assert len(received) >= 1
    assert isinstance(received[0], Snapshot)
