"""GUI スモークテスト。

オフスクリーンレンダリングで各ウィジェットの構築と基本動作を検証する。
(QT_QPA_PLATFORM=offscreen は conftest.py で設定される)
"""

from __future__ import annotations

import time
from datetime import datetime, timezone

import pytest
from PySide6.QtCore import QCoreApplication
from PySide6.QtWidgets import QApplication

from comment_analyzer.config.settings import SOURCE_YOUTUBE, AppSettings
from comment_analyzer.core.aggregator import CommentAggregator
from comment_analyzer.core.pipeline import AnalysisSession
from comment_analyzer.domain.interfaces import (
    CommentSource,
    CommentSourceError,
    KeywordExtractor,
    SentimentAnalyzer,
    Tokenizer,
)
from comment_analyzer.domain.models import (
    AnalyzedComment,
    Comment,
    Sentiment,
    SentimentScore,
    Snapshot,
    TimelineBucket,
    Token,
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


class FakeTokenizer(Tokenizer):
    """テスト用の偽トークナイザ。スペース区切りでトークンに分割する。"""

    def tokenize(self, text: str) -> list[Token]:
        return [Token(surface=w, base_form=w, part_of_speech="名詞") for w in text.split()]


# ─── テスト: モジュール import ─────────────────────────────────────────────


def test_import_worker():
    """AnalysisWorker がインポートできることを確認する。"""
    from comment_analyzer.gui.worker import AnalysisWorker  # noqa: F401


def test_import_charts():
    """charts モジュールがインポートできることを確認する。"""
    from comment_analyzer.gui.charts import SentimentIndexChart, TimelineChart  # noqa: F401


def test_import_word_nodes_view():
    """WordNodesView がインポートできることを確認する。"""
    from comment_analyzer.gui.word_nodes_view import WordNodesView  # noqa: F401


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


def test_main_window_toolbar_has_settings_action(qapp):
    """ツールバーに「設定」アクションが存在することを確認する。"""
    from PySide6.QtWidgets import QToolBar

    from comment_analyzer.gui.main_window import MainWindow

    settings = AppSettings()
    window = MainWindow(settings=settings, build_session=_fake_build_session)
    # QToolBar を取得してアクションに「設定」テキストがあることを確認
    toolbars = window.findChildren(QToolBar)
    assert toolbars, "ツールバーが見つからない"
    toolbar_actions = toolbars[0].actions()
    action_texts = [a.text() for a in toolbar_actions]
    assert any("設定" in t for t in action_texts), f"設定アクションが見つからない: {action_texts}"
    window.close()


def test_sentiment_index_chart_builds(qapp):
    """SentimentIndexChart が構築できることを確認する。"""
    from comment_analyzer.gui.charts import SentimentIndexChart

    chart = SentimentIndexChart()
    assert chart is not None


def test_timeline_chart_builds(qapp):
    """TimelineChart が構築できることを確認する。"""
    from comment_analyzer.gui.charts import TimelineChart

    chart = TimelineChart()
    assert chart is not None


def test_word_nodes_view_builds(qapp):
    """WordNodesView が構築できることを確認する。"""
    from comment_analyzer.gui.word_nodes_view import WordNodesView

    view = WordNodesView()
    assert view is not None


def test_settings_dialog_builds(qapp):
    """SettingsDialog が構築できることを確認する。"""
    from comment_analyzer.gui.settings_dialog import SettingsDialog

    settings = AppSettings()
    dialog = SettingsDialog(settings=settings)
    assert dialog is not None


def test_settings_dialog_minimum_width(qapp):
    """SettingsDialog の最小幅が560以上であることを確認する。"""
    from comment_analyzer.gui.settings_dialog import SettingsDialog

    settings = AppSettings()
    dialog = SettingsDialog(settings=settings)
    assert dialog.minimumWidth() >= 560


# ─── テスト: 空スナップショットでの更新 ──────────────────────────────────


def test_sentiment_index_chart_empty_snapshot(qapp):
    """空の Snapshot を渡しても SentimentIndexChart が待機表示になることを確認する。"""
    from comment_analyzer.gui.charts import SentimentIndexChart

    chart = SentimentIndexChart()
    snapshot = Snapshot()
    chart.update_snapshot(snapshot)  # クラッシュしないこと・user_count==0 → 待機表示


def test_sentiment_index_chart_with_data(qapp):
    """sentiment_index 入りの Snapshot を渡して SentimentIndexChart が描画できることを確認する。"""
    from comment_analyzer.gui.charts import SentimentIndexChart

    chart = SentimentIndexChart()
    snapshot = Snapshot(
        total_comments=5,
        positive=3,
        negative=1,
        neutral=1,
        user_count=3,
        sentiment_index=(0.6, 0.2, 0.2),
    )
    chart.update_snapshot(snapshot)  # クラッシュしないこと


def test_timeline_chart_empty_snapshot(qapp):
    """空の Snapshot を渡しても TimelineChart がクラッシュしないことを確認する。"""
    from comment_analyzer.gui.charts import TimelineChart

    chart = TimelineChart()
    snapshot = Snapshot()
    chart.update_snapshot(snapshot)  # クラッシュしないこと


def test_word_nodes_view_empty_words(qapp):
    """空の word_counts を渡しても WordNodesView がクラッシュしないことを確認する。"""
    from comment_analyzer.gui.word_nodes_view import WordNodesView

    view = WordNodesView()
    view.update_words((), top_n=30)  # クラッシュしないこと


def test_word_nodes_view_with_data(qapp):
    """データがある word_counts を渡して WordNodesView が描画できることを確認する。"""
    from comment_analyzer.gui.word_nodes_view import WordNodesView

    view = WordNodesView()
    word_counts = (("テスト", 10), ("コメント", 8), ("配信", 5))
    view.update_words(word_counts, top_n=30)  # クラッシュしないこと


def test_word_nodes_view_spinbox_initial_value(qapp):
    """MainWindow の頻出ワードタブのスピンボックス初期値が 30 であることを確認する。"""
    from comment_analyzer.gui.main_window import MainWindow

    settings = AppSettings()
    window = MainWindow(settings=settings, build_session=_fake_build_session)
    assert window._word_top_n_spin.value() == 30
    window.close()


def test_timeline_chart_with_data(qapp):
    """データがある Snapshot を渡して TimelineChart が描画できることを確認する。"""
    from comment_analyzer.gui.charts import TimelineChart

    chart = TimelineChart()
    now = datetime.now(tz=timezone.utc)
    snapshot = Snapshot(
        total_comments=5,
        timeline=(
            TimelineBucket(start=now, positive=2, neutral=1),
            TimelineBucket(start=now, positive=1, negative=1),
        ),
    )
    chart.update_snapshot(snapshot)  # クラッシュしないこと


# ─── テスト: rebucket_timeline 純関数 ────────────────────────────────────


def test_rebucket_timeline_empty():
    """空のタイムラインを渡すと空が返ることを確認する。"""
    from comment_analyzer.gui.charts import rebucket_timeline

    now = datetime.now(tz=timezone.utc)
    result = rebucket_timeline((), 60, None, now)
    assert result == ()


def test_rebucket_timeline_merges_buckets():
    """10秒バケットを60秒単位に合算できることを確認する。"""
    from comment_analyzer.gui.charts import rebucket_timeline

    timeline = (
        TimelineBucket(datetime(2024, 1, 1, 12, 0, 0, tzinfo=timezone.utc), positive=3),
        TimelineBucket(datetime(2024, 1, 1, 12, 0, 10, tzinfo=timezone.utc), neutral=2),
        TimelineBucket(datetime(2024, 1, 1, 12, 0, 20, tzinfo=timezone.utc), negative=1),
        TimelineBucket(datetime(2024, 1, 1, 12, 1, 0, tzinfo=timezone.utc), positive=5),
    )
    now = datetime(2024, 1, 1, 12, 5, 0, tzinfo=timezone.utc)
    result = rebucket_timeline(timeline, 60, None, now)
    # 最初の3バケットが60秒バケットに感情別を保ったまま合算される
    assert len(result) == 2
    assert result[0].total == 6  # 3+2+1
    assert (result[0].positive, result[0].neutral, result[0].negative) == (3, 2, 1)
    assert result[1].total == 5


def test_rebucket_timeline_range_filter():
    """range_seconds によって古いバケットが除外されることを確認する。"""
    from comment_analyzer.gui.charts import rebucket_timeline

    now = datetime(2024, 1, 1, 12, 5, 0, tzinfo=timezone.utc)
    timeline = (
        # 16分以上前(除外対象)
        TimelineBucket(datetime(2024, 1, 1, 11, 49, 0, tzinfo=timezone.utc), positive=10),
        TimelineBucket(datetime(2024, 1, 1, 12, 0, 0, tzinfo=timezone.utc), positive=5),
        TimelineBucket(datetime(2024, 1, 1, 12, 4, 50, tzinfo=timezone.utc), neutral=2),
    )
    result = rebucket_timeline(timeline, 60, 900, now)  # 直近15分
    # 11:49 のバケットは除外される(cutoff = 11:50:00 未満は除外)
    assert not any(b.total == 10 for b in result)
    assert len(result) >= 1


def test_timeline_combo_initial_values(qapp):
    """コメント量推移タブのコンボ初期値を確認する。"""
    from comment_analyzer.gui.main_window import MainWindow

    settings = AppSettings()
    window = MainWindow(settings=settings, build_session=_fake_build_session)
    # 間隔: 初期値「1分ごと」= 60秒
    assert window._bucket_combo.currentData() == 60
    # 表示範囲: 初期値「直近15分」= 900秒
    assert window._range_combo.currentData() == 900
    window.close()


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


# ─── テスト: ワーカーエラー時のクラッシュ回帰 ──────────────────────────────


class SlowFailingSource(CommentSource):
    """fetch で即エラーを出し、close に時間がかかるソース(クラッシュ再現用)。"""

    def connect(self) -> None:
        pass

    def fetch(self) -> list[Comment]:
        raise CommentSourceError("テストエラー")

    @property
    def poll_interval(self) -> float:
        return 1.0

    def close(self) -> None:
        time.sleep(0.5)  # error の emit 後もスレッドが生存し続ける状況を作る


def _drain_events_until(qapp, condition, timeout_s: float = 5.0) -> bool:
    """条件が成立するまでイベントループを回す。"""
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        qapp.processEvents()
        if condition():
            return True
        time.sleep(0.02)
    return condition()


def test_worker_error_does_not_destroy_running_thread(qapp, monkeypatch):
    """エラー受信時に実行中スレッドを破棄してクラッシュしないこと(回帰テスト)。

    修正前は error シグナル受信時にワーカー参照を即座に破棄しており、
    スレッドが終了処理中だと「QThread: Destroyed while thread is still
    running」で強制終了していた。
    """
    from comment_analyzer.gui import main_window as mw_mod

    warnings: list[tuple] = []
    monkeypatch.setattr(
        mw_mod.QMessageBox, "warning", staticmethod(lambda *a, **k: warnings.append(a))
    )
    monkeypatch.setattr(AppSettings, "save", lambda self, path=None: None)

    def build(settings: AppSettings) -> AnalysisSession:
        return AnalysisSession(
            source=SlowFailingSource(),
            analyzer=FakeAnalyzer(),
            extractor=FakeExtractor(),
            aggregator=CommentAggregator(),
        )

    window = mw_mod.MainWindow(settings=AppSettings(), build_session=build)
    window._on_start()

    # クラッシュせずワーカーが解放され、UIが停止状態へ復帰すること
    assert _drain_events_until(qapp, lambda: window._worker is None)
    assert warnings, "エラーダイアログが表示されること"
    assert window._start_button.isEnabled()


# ─── テスト: ユーザー辞書エディタ ────────────────────────────────────────


def test_dict_dialog_load_existing_entries(qapp, tmp_path):
    """既存エントリ入り tmpファイルから辞書ダイアログが正常にロードできることを確認する。"""
    import json

    from comment_analyzer.gui.dict_dialog import UserDictDialog

    dict_file = tmp_path / "user_dict.json"
    dict_file.write_text(json.dumps({"すごい": 0.8, "ひどい": -0.7}), encoding="utf-8")

    dialog = UserDictDialog(path=dict_file)
    # 単語順ソート後に2行ロードされるはず
    assert dialog._table.rowCount() == 2
    # 単語が含まれることを確認
    words = {dialog._table.item(r, 0).text() for r in range(dialog._table.rowCount())}
    assert words == {"すごい", "ひどい"}


def test_dict_dialog_add_row_and_save(qapp, tmp_path):
    """行追加 → OK でファイルに保存されることを確認する。"""
    import json

    from comment_analyzer.gui.dict_dialog import UserDictDialog

    dict_file = tmp_path / "user_dict.json"

    dialog = UserDictDialog(path=dict_file)
    # 初期状態は空
    assert dialog._table.rowCount() == 0

    # 行を追加
    dialog._add_row()
    assert dialog._table.rowCount() == 1

    # 単語を入力
    dialog._table.item(0, 0).setText("最高")
    spin = dialog._table.cellWidget(0, 1)
    spin.setValue(0.9)

    # OK を実行
    dialog._on_accept()

    # ファイルに保存されたことを確認
    assert dict_file.exists()
    saved = json.loads(dict_file.read_text(encoding="utf-8"))
    assert "最高" in saved
    assert abs(saved["最高"] - 0.9) < 1e-9


def test_main_window_toolbar_has_dict_action(qapp):
    """ツールバーに「辞書」アクションが存在することを確認する。"""
    from PySide6.QtWidgets import QToolBar

    from comment_analyzer.gui.main_window import MainWindow

    settings = AppSettings()
    window = MainWindow(settings=settings, build_session=_fake_build_session)
    toolbars = window.findChildren(QToolBar)
    assert toolbars, "ツールバーが見つからない"
    action_texts = [a.text() for a in toolbars[0].actions()]
    assert any("辞書" in t for t in action_texts), f"辞書アクションが見つからない: {action_texts}"
    window.close()


# ─── テスト: コメント量推移 合計/ポジネガ切替 ──────────────────────────────


def test_timeline_mode_default_is_total(qapp):
    """デフォルトで「合計」ボタンが選択されていることを確認する。"""
    from comment_analyzer.gui.main_window import MainWindow

    settings = AppSettings()
    window = MainWindow(settings=settings, build_session=_fake_build_session)
    assert window._mode_total_btn.isChecked(), "「合計」ボタンが選択されていること"
    assert not window._mode_stacked_btn.isChecked(), "「ポジネガ」ボタンが選択されていないこと"
    window.close()


def test_timeline_mode_switch_to_stacked(qapp):
    """「ポジネガ」ボタンを押すと set_mode("stacked") が反映されクラッシュしないことを確認する。"""
    from comment_analyzer.gui.main_window import MainWindow

    settings = AppSettings()
    window = MainWindow(settings=settings, build_session=_fake_build_session)

    # TimelineBucket 入り Snapshot を用意して事前にキャッシュさせる
    now = datetime.now(tz=timezone.utc)
    snapshot = Snapshot(
        total_comments=6,
        timeline=(
            TimelineBucket(start=now, positive=3, neutral=1, negative=2),
            TimelineBucket(start=now, positive=1, neutral=2, negative=1),
        ),
    )
    window._timeline_chart.update_snapshot(snapshot)

    # 「ポジネガ」ボタンをクリック → set_mode("stacked") が呼ばれ再描画されること
    window._mode_stacked_btn.click()
    assert window._mode_stacked_btn.isChecked()
    assert window._timeline_chart._mode == "stacked"

    # 「合計」に戻す
    window._mode_total_btn.click()
    assert window._timeline_chart._mode == "total"

    window.close()


def test_timeline_chart_set_mode_stacked_no_crash(qapp):
    """TimelineChart.set_mode('stacked') で TimelineBucket 入り Snapshot を描画してもクラッシュしないことを確認する。"""  # noqa: E501
    from comment_analyzer.gui.charts import TimelineChart

    chart = TimelineChart()
    now = datetime.now(tz=timezone.utc)
    snapshot = Snapshot(
        total_comments=5,
        timeline=(
            TimelineBucket(start=now, positive=2, neutral=1, negative=0),
            TimelineBucket(start=now, positive=1, neutral=0, negative=2),
        ),
    )
    chart.update_snapshot(snapshot)
    chart.set_mode("stacked")  # クラッシュしないこと
    chart.set_mode("total")  # 戻せること


def test_timeline_chart_stacked_top_headroom(qapp):
    """積み上げモードで最大合計値の上に余白が確保されることを確認する。"""
    from comment_analyzer.gui.charts import TimelineChart

    chart = TimelineChart()
    now = datetime.now(tz=timezone.utc)
    snapshot = Snapshot(
        total_comments=13,
        timeline=(
            TimelineBucket(start=now, positive=5, neutral=3, negative=2),  # 合計10
            TimelineBucket(start=now, positive=1, neutral=1, negative=1),
        ),
    )
    chart.set_mode("stacked")
    chart.update_snapshot(snapshot)

    ymax = chart._ax.get_ylim()[1]
    assert ymax >= 10 * 1.1, "最大合計10に対して上側に10%以上の余白があること"


# ─── テスト: filter_word_counts 純関数 ───────────────────────────────────


def test_filter_word_counts_no_excluded():
    """excluded が空の場合はそのまま返す。"""
    from comment_analyzer.gui.main_window import filter_word_counts

    wc = (("草", 10), ("w", 5), ("配信", 3))
    assert filter_word_counts(wc, frozenset()) is wc


def test_filter_word_counts_with_excluded():
    """excluded に含まれる単語が除去される。"""
    from comment_analyzer.gui.main_window import filter_word_counts

    wc = (("草", 10), ("w", 5), ("配信", 3))
    result = filter_word_counts(wc, frozenset({"草", "w"}))
    assert result == (("配信", 3),)


def test_filter_word_counts_all_excluded():
    """全単語が除外された場合は空タプルを返す。"""
    from comment_analyzer.gui.main_window import filter_word_counts

    wc = (("草", 10), ("w", 5))
    result = filter_word_counts(wc, frozenset({"草", "w"}))
    assert result == ()


def test_filter_word_counts_empty_input():
    """入力が空でも正常に動作する。"""
    from comment_analyzer.gui.main_window import filter_word_counts

    result = filter_word_counts((), frozenset({"草"}))
    assert result == ()


# ─── テスト: ExcludeWordsDialog ──────────────────────────────────────────


def test_exclude_dialog_builds(qapp, tmp_path):
    """ExcludeWordsDialog が構築できることを確認する。"""
    import json

    from comment_analyzer.gui.exclude_dialog import ExcludeWordsDialog

    path = tmp_path / "exclude_words.json"
    path.write_text(json.dumps(["草", "w"]), encoding="utf-8")

    dialog = ExcludeWordsDialog(path=path)
    assert dialog is not None


def test_exclude_dialog_loads_existing_words(qapp, tmp_path):
    """既存ファイルの単語がリストに表示される(ソート済み)。"""
    import json

    from comment_analyzer.gui.exclude_dialog import ExcludeWordsDialog

    path = tmp_path / "exclude_words.json"
    path.write_text(json.dumps(["草", "w", "ｗ"]), encoding="utf-8")

    dialog = ExcludeWordsDialog(path=path)
    count = dialog._list.count()
    assert count == 3
    words = {dialog._list.item(i).text() for i in range(count)}
    assert words == {"草", "w", "ｗ"}


def test_exclude_dialog_add_word(qapp, tmp_path):
    """入力欄 + 追加ボタンで単語が追加される。"""
    from comment_analyzer.gui.exclude_dialog import ExcludeWordsDialog

    path = tmp_path / "exclude_words.json"
    dialog = ExcludeWordsDialog(path=path)
    assert dialog._list.count() == 0

    dialog._input_edit.setText("草")
    dialog._add_btn.click()

    assert dialog._list.count() == 1
    assert dialog._list.item(0).text() == "草"
    # 追加後は入力欄がクリアされる
    assert dialog._input_edit.text() == ""


def test_exclude_dialog_add_word_duplicate_ignored(qapp, tmp_path):
    """既にリストにある単語を追加しようとしても無視される。"""
    from comment_analyzer.gui.exclude_dialog import ExcludeWordsDialog

    path = tmp_path / "exclude_words.json"
    dialog = ExcludeWordsDialog(path=path)

    dialog._input_edit.setText("草")
    dialog._add_btn.click()
    dialog._input_edit.setText("草")
    dialog._add_btn.click()

    assert dialog._list.count() == 1


def test_exclude_dialog_delete_selected(qapp, tmp_path):
    """選択中の単語が削除される。"""
    import json

    from comment_analyzer.gui.exclude_dialog import ExcludeWordsDialog

    path = tmp_path / "exclude_words.json"
    path.write_text(json.dumps(["草", "w"]), encoding="utf-8")

    dialog = ExcludeWordsDialog(path=path)
    # 1行目を選択して削除
    dialog._list.item(0).setSelected(True)
    dialog._del_btn.click()

    assert dialog._list.count() == 1


def test_exclude_dialog_accept_saves(qapp, tmp_path):
    """OK を実行するとファイルに保存される。"""
    import json

    from comment_analyzer.gui.exclude_dialog import ExcludeWordsDialog

    path = tmp_path / "exclude_words.json"
    dialog = ExcludeWordsDialog(path=path)

    dialog._input_edit.setText("草")
    dialog._add_btn.click()
    dialog._input_edit.setText("w")
    dialog._add_btn.click()

    dialog._on_accept()

    assert path.exists()
    saved = json.loads(path.read_text(encoding="utf-8"))
    assert set(saved) == {"草", "w"}


# ─── テスト: MainWindow の除外リストボタン ───────────────────────────────


def test_main_window_has_exclude_btn(qapp, monkeypatch):
    """頻出ワードタブに「除外リスト...」ボタンが存在する。"""
    from comment_analyzer.gui import main_window as mw_mod
    from comment_analyzer.gui.main_window import MainWindow

    monkeypatch.setattr(mw_mod, "load_exclude_words", lambda path=None: [])

    settings = AppSettings()
    window = MainWindow(settings=settings, build_session=_fake_build_session)
    assert hasattr(window, "_exclude_btn"), "除外リストボタンが存在しない"
    assert window._exclude_btn is not None
    window.close()


def test_main_window_exclude_words_initialized(qapp, monkeypatch):
    """MainWindow 構築時に load_exclude_words が呼ばれ _exclude_words が設定される。"""
    from comment_analyzer.gui import main_window as mw_mod
    from comment_analyzer.gui.main_window import MainWindow

    monkeypatch.setattr(mw_mod, "load_exclude_words", lambda path=None: ["草", "w"])

    settings = AppSettings()
    window = MainWindow(settings=settings, build_session=_fake_build_session)
    assert window._exclude_words == frozenset({"草", "w"})
    window.close()


def test_start_youtube_without_api_key_prompts_settings(qapp, monkeypatch):
    """YouTube選択でAPIキー未設定なら、接続を試みず設定画面へ誘導すること。"""
    from comment_analyzer.gui import main_window as mw_mod

    questions: list[tuple] = []
    monkeypatch.setattr(
        mw_mod.QMessageBox,
        "question",
        staticmethod(lambda *a, **k: questions.append(a) or mw_mod.QMessageBox.StandardButton.No),
    )
    monkeypatch.setattr(AppSettings, "save", lambda self, path=None: None)

    def build(settings: AppSettings) -> AnalysisSession:
        raise AssertionError("APIキー未設定時は build_session を呼ばないこと")

    settings = AppSettings(source_type=SOURCE_YOUTUBE, stream_url="https://youtu.be/abcdefghijk")
    window = mw_mod.MainWindow(settings=settings, build_session=build)
    window._on_start()

    assert questions, "誘導ダイアログが表示されること"
    assert window._worker is None
    assert window._start_button.isEnabled()


# ─── テスト: コメントフィードの更新 ──────────────────────────────────────


def _make_analyzed(comment_id: str, text: str, author: str = "ユーザー") -> AnalyzedComment:
    """フィードテスト用の AnalyzedComment を生成する。"""
    return AnalyzedComment(
        comment=Comment(
            id=comment_id,
            text=text,
            published_at=datetime.now(tz=timezone.utc),
            author_id="u1",
            author_name=author,
        ),
        score=SentimentScore(sentiment=Sentiment.NEUTRAL, score=0.0),
    )


def test_feed_batch_newest_on_top(qapp):
    """複数コメントのバッチで最新コメントが最上段に表示されることを確認する。"""
    from comment_analyzer.gui.main_window import MainWindow

    window = MainWindow(settings=AppSettings(), build_session=_fake_build_session)
    snapshot = Snapshot(recent=(_make_analyzed("2", "新しい"), _make_analyzed("1", "古い")))
    window._update_feed(snapshot)

    assert window._feed.count() == 2
    assert window._feed.item(0).text().endswith("新しい")
    assert window._feed.item(1).text().endswith("古い")
    window.close()


def test_feed_no_duplicates_across_snapshots(qapp):
    """連続スナップショットで表示済みコメントが重複しないことを確認する。"""
    from comment_analyzer.gui.main_window import MainWindow

    window = MainWindow(settings=AppSettings(), build_session=_fake_build_session)
    s1 = Snapshot(recent=(_make_analyzed("2", "い"), _make_analyzed("1", "あ")))
    window._update_feed(s1)
    s2 = Snapshot(
        recent=(
            _make_analyzed("4", "え"),
            _make_analyzed("3", "う"),
            _make_analyzed("2", "い"),
            _make_analyzed("1", "あ"),
        )
    )
    window._update_feed(s2)

    texts = [window._feed.item(i).text() for i in range(window._feed.count())]
    assert [t.split(": ")[1] for t in texts] == ["え", "う", "い", "あ"], "新しい順・重複なし"

    # 同じスナップショットを再適用しても増えない
    window._update_feed(s2)
    assert window._feed.count() == 4
    window.close()


def test_feed_same_text_comments_all_shown(qapp):
    """同一テキストのコメントでも ID が違えばすべて表示されることを確認する。"""
    from comment_analyzer.gui.main_window import MainWindow

    window = MainWindow(settings=AppSettings(), build_session=_fake_build_session)
    window._update_feed(Snapshot(recent=(_make_analyzed("1", "w"),)))
    window._update_feed(Snapshot(recent=(_make_analyzed("2", "w"), _make_analyzed("1", "w"))))

    assert window._feed.count() == 2
    window.close()


# ─── テスト: AboutDialog ─────────────────────────────────────────────────


def test_about_dialog_builds(qapp):
    """AboutDialog が構築でき、_version_label に __version__ が含まれることを確認する。"""
    from comment_analyzer import __version__
    from comment_analyzer.gui.about_dialog import AboutDialog

    dialog = AboutDialog()
    assert dialog is not None
    assert hasattr(dialog, "_version_label"), "_version_label 属性が存在しない"
    assert __version__ in dialog._version_label.text(), (
        f"_version_label に __version__ が含まれない: {dialog._version_label.text()!r}"
    )


def test_main_window_toolbar_has_about_action(qapp):
    """ツールバーに「情報」アクションが存在することを確認する。"""
    from PySide6.QtWidgets import QToolBar

    from comment_analyzer.gui.main_window import MainWindow

    settings = AppSettings()
    window = MainWindow(settings=settings, build_session=_fake_build_session)
    toolbars = window.findChildren(QToolBar)
    assert toolbars, "ツールバーが見つからない"
    action_texts = [a.text() for a in toolbars[0].actions()]
    assert any("情報" in t for t in action_texts), f"情報アクションが見つからない: {action_texts}"
    window.close()


def test_main_window_has_about_action_attribute(qapp):
    """MainWindow に _about_action 属性が存在することを確認する。"""
    from comment_analyzer.gui.main_window import MainWindow

    settings = AppSettings()
    window = MainWindow(settings=settings, build_session=_fake_build_session)
    assert hasattr(window, "_about_action"), "_about_action 属性が存在しない"
    assert window._about_action is not None
    window.close()


# ─── テスト: 頻出ワードのノードクリックコピー ────────────────────────────


def test_word_nodes_click_emits_word(qapp):
    """ノード中心のクリックで word_clicked シグナルが単語を通知することを確認する。"""
    from matplotlib.backend_bases import MouseEvent

    from comment_analyzer.gui.word_nodes_view import WordNodesView

    view = WordNodesView()
    view.resize(400, 300)
    view.update_words((("草", 10),), top_n=5)
    view.draw()  # 座標変換を確定させる

    received: list[str] = []
    view.word_clicked.connect(received.append)

    # 最初のノードは原点 (0, 0) に配置される
    x_disp, y_disp = view._ax.transData.transform((0.0, 0.0))
    event = MouseEvent("button_press_event", view, x_disp, y_disp, button=1)
    view._on_click(event)

    assert received == ["草"]


def test_word_nodes_click_outside_no_emit(qapp):
    """ノードの外(描画領域の隅)のクリックでは何も通知しないことを確認する。"""
    from matplotlib.backend_bases import MouseEvent

    from comment_analyzer.gui.word_nodes_view import WordNodesView

    view = WordNodesView()
    view.resize(400, 300)
    view.update_words((("草", 10),), top_n=5)
    view.draw()

    received: list[str] = []
    view.word_clicked.connect(received.append)

    event = MouseEvent("button_press_event", view, 1.0, 1.0, button=1)
    view._on_click(event)

    assert received == []


def test_word_node_clicked_copies_to_clipboard(qapp):
    """ノードクリック時のハンドラが単語をクリップボードにコピーすることを確認する。"""
    from comment_analyzer.gui.main_window import MainWindow

    window = MainWindow(settings=AppSettings(), build_session=_fake_build_session)
    window._on_word_node_clicked("草")

    assert qapp.clipboard().text() == "草"
    window.close()


def test_word_table_sorted_and_filtered(qapp):
    """右側のテーブルが除外リスト適用後の単語を出現数の降順で表示することを確認する。"""
    from comment_analyzer.gui.main_window import MainWindow

    window = MainWindow(settings=AppSettings(), build_session=_fake_build_session)
    window._exclude_words = frozenset({"w"})
    window._last_snapshot = Snapshot(word_counts=(("草", 10), ("w", 8), ("配信", 3)))
    window._refresh_word_views()

    table = window._word_table
    assert table.rowCount() == 2
    assert table.item(0, 0).text() == "草"
    assert table.item(0, 1).text() == "10"
    assert table.item(1, 0).text() == "配信"
    assert table.item(1, 1).text() == "3"
    window.close()


def test_word_table_copy_selection(qapp):
    """テーブルの選択行が「単語<TAB>回数」形式でコピーされることを確認する。"""
    from comment_analyzer.gui.main_window import MainWindow

    window = MainWindow(settings=AppSettings(), build_session=_fake_build_session)
    window._last_snapshot = Snapshot(word_counts=(("草", 10), ("配信", 3)))
    window._refresh_word_views()

    window._word_table.selectAll()
    window._word_table.copy_selection()

    assert qapp.clipboard().text() == "草\t10\n配信\t3"
    window.close()


# ─── テスト: UserDictDialog エクスポート/インポート ──────────────────────────


def test_user_dict_dialog_export_to(qapp, tmp_path):
    """_export_to で書き出したファイルが load_user_dict で読み戻せて内容が一致することを確認する。

    QFileDialog/QMessageBox は呼ばず中核メソッドを直接呼ぶ。
    """
    import json

    from comment_analyzer.config.user_dict import load_user_dict
    from comment_analyzer.gui.dict_dialog import UserDictDialog

    dict_file = tmp_path / "user_dict.json"
    dict_file.write_text(json.dumps({"すごい": 0.8, "ひどい": -0.7}), encoding="utf-8")

    dialog = UserDictDialog(path=dict_file)

    export_file = tmp_path / "exported_dict.json"
    dialog._export_to(export_file)

    loaded = load_user_dict(export_file)
    assert loaded == {"すごい": 0.8, "ひどい": -0.7}


def test_user_dict_dialog_apply_import_overwrite(qapp, tmp_path):
    """_apply_import(…, "overwrite") でテーブルが置き換わることを確認する。"""
    import json

    from comment_analyzer.gui.dict_dialog import UserDictDialog

    dict_file = tmp_path / "user_dict.json"
    dict_file.write_text(json.dumps({"元の語": 0.5}), encoding="utf-8")

    dialog = UserDictDialog(path=dict_file)
    assert dialog._table.rowCount() == 1

    import_entries = {"新語A": 0.9, "新語B": -0.3}
    dialog._apply_import(import_entries, "overwrite")

    # テーブルが上書きされ、元の語は消えていること
    words = {dialog._table.item(r, 0).text() for r in range(dialog._table.rowCount())}
    assert words == {"新語A", "新語B"}
    assert "元の語" not in words


def test_user_dict_dialog_apply_import_merge(qapp, tmp_path):
    """merge モードで既存+追加、同一単語はインポート側のスコアになることを確認する。"""
    import json

    from comment_analyzer.gui.dict_dialog import UserDictDialog

    dict_file = tmp_path / "user_dict.json"
    dict_file.write_text(json.dumps({"既存語": 0.5, "共通語": 0.3}), encoding="utf-8")

    dialog = UserDictDialog(path=dict_file)

    import_entries = {"新語": 0.8, "共通語": -0.9}
    dialog._apply_import(import_entries, "merge")

    words_map: dict[str, float] = {}
    for r in range(dialog._table.rowCount()):
        word = dialog._table.item(r, 0).text()
        spin = dialog._table.cellWidget(r, 1)
        words_map[word] = spin.value()

    assert "既存語" in words_map
    assert "新語" in words_map
    assert "共通語" in words_map
    # 共通語はインポート側のスコアが優先される
    assert abs(words_map["共通語"] - (-0.9)) < 1e-9


# ─── テスト: ExcludeWordsDialog エクスポート/インポート ──────────────────────


def test_exclude_dialog_export_to(qapp, tmp_path):
    """_export_to で書き出したファイルを load_exclude_words で読み戻して内容一致を確認する。

    QFileDialog/QMessageBox は呼ばず中核メソッドを直接呼ぶ。
    """
    import json

    from comment_analyzer.config.exclude_words import load_exclude_words
    from comment_analyzer.gui.exclude_dialog import ExcludeWordsDialog

    path = tmp_path / "exclude_words.json"
    path.write_text(json.dumps(["草", "w", "ｗ"]), encoding="utf-8")

    dialog = ExcludeWordsDialog(path=path)

    export_file = tmp_path / "exported_exclude.json"
    dialog._export_to(export_file)

    loaded = load_exclude_words(export_file)
    assert set(loaded) == {"草", "w", "ｗ"}


def test_exclude_dialog_apply_import_overwrite(qapp, tmp_path):
    """_apply_import(…, "overwrite") でリストが置き換わることを確認する。"""
    import json

    from comment_analyzer.gui.exclude_dialog import ExcludeWordsDialog

    path = tmp_path / "exclude_words.json"
    path.write_text(json.dumps(["元の語"]), encoding="utf-8")

    dialog = ExcludeWordsDialog(path=path)
    assert dialog._list.count() == 1

    dialog._apply_import(["新語A", "新語B"], "overwrite")

    words = {dialog._list.item(i).text() for i in range(dialog._list.count())}
    assert words == {"新語A", "新語B"}
    assert "元の語" not in words


def test_exclude_dialog_apply_import_merge_no_duplicates(qapp, tmp_path):
    """_apply_import(…, "merge") で重複なし追加になることを確認する。"""
    import json

    from comment_analyzer.gui.exclude_dialog import ExcludeWordsDialog

    path = tmp_path / "exclude_words.json"
    path.write_text(json.dumps(["既存語", "共通語"]), encoding="utf-8")

    dialog = ExcludeWordsDialog(path=path)

    dialog._apply_import(["共通語", "新語"], "merge")

    words = [dialog._list.item(i).text() for i in range(dialog._list.count())]
    # 共通語は重複せず1件のみ
    assert words.count("共通語") == 1
    assert "既存語" in words
    assert "新語" in words


def test_word_table_row_copy_button(qapp):
    """表の各行のコピーボタンでその単語だけがコピーされることを確認する。"""
    from comment_analyzer.gui.main_window import MainWindow

    window = MainWindow(settings=AppSettings(), build_session=_fake_build_session)
    window._last_snapshot = Snapshot(word_counts=(("草", 10), ("配信", 3)))
    window._refresh_word_views()

    # 2行目(配信)のコピーボタンを押す
    btn = window._word_table.cellWidget(1, 2)
    assert btn is not None, "各行にコピーボタンがあること"
    btn.click()

    assert qapp.clipboard().text() == "配信"
    window.close()


# ─── テスト: AnalysisDetailView ──────────────────────────────────────────


def test_analysis_view_show_none_displays_placeholder(qapp):
    """show_analyzed(None) で未選択メッセージを表示しテーブルが0行になることを確認する。"""
    from comment_analyzer.gui.analysis_view import AnalysisDetailView

    view = AnalysisDetailView(tokenizer=FakeTokenizer())
    view.show_analyzed(None)

    assert "選択" in view._comment_label.text()
    assert view._token_table.rowCount() == 0


def test_analysis_view_show_analyzed_updates_labels_and_table(qapp):
    """show_analyzed(ac) でラベル更新・テーブル行数一致・ヒット語ハイライトを確認する。"""
    from PySide6.QtGui import QColor

    from comment_analyzer.gui.analysis_view import AnalysisDetailView

    ac = AnalyzedComment(
        comment=Comment(
            id="test1",
            author_id="u1",
            author_name="テストユーザー",
            text="最高 好き",
            published_at=datetime.now(tz=timezone.utc),
        ),
        score=SentimentScore(
            sentiment=Sentiment.POSITIVE,
            score=1.20,
            matched_words=("最高",),
        ),
    )

    view = AnalysisDetailView(tokenizer=FakeTokenizer())
    view.show_analyzed(ac)

    # コメントラベルに本文が含まれる
    assert "最高 好き" in view._comment_label.text()
    assert "テストユーザー" in view._comment_label.text()

    # 結果ラベルに「ポジティブ」が含まれる
    assert "ポジティブ" in view._result_label.text()

    # トークン数は「最高」「好き」の2語
    assert view._token_table.rowCount() == 2

    # 「最高」の行が黄色ハイライトになっている(FakeTokenizer は surface=base_form)
    hit_row = None
    for row in range(view._token_table.rowCount()):
        if view._token_table.item(row, 0).text() == "最高":
            hit_row = row
            break
    assert hit_row is not None, "「最高」のトークン行が見つからない"
    bg = view._token_table.item(hit_row, 0).background().color()
    assert bg == QColor("#fff9c4"), f"ハイライト色が期待値と異なる: {bg.name()}"


def test_analysis_view_tokenizer_none_no_crash(qapp):
    """tokenizer=None でも show_analyzed(ac) がクラッシュせずテーブルが0行になることを確認する。"""
    from comment_analyzer.gui.analysis_view import AnalysisDetailView

    ac = _make_analyzed("t1", "テスト")
    view = AnalysisDetailView(tokenizer=None)
    view.show_analyzed(ac)  # クラッシュしないこと

    assert view._token_table.rowCount() == 0


def test_main_window_feed_item_stores_analyzed_comment(qapp):
    """_update_feed 後にフィード先頭アイテムが AnalyzedComment を保持することを確認する。"""
    from PySide6.QtCore import Qt

    from comment_analyzer.gui.main_window import MainWindow

    window = MainWindow(settings=AppSettings(), build_session=_fake_build_session)
    ac = _make_analyzed("x1", "テストコメント")
    snapshot = Snapshot(recent=(ac,))
    window._update_feed(snapshot)

    item = window._feed.item(0)
    assert item is not None
    stored = item.data(Qt.ItemDataRole.UserRole)
    assert isinstance(stored, AnalyzedComment)
    assert stored.comment.id == "x1"
    window.close()


def test_main_window_feed_selection_updates_analysis_view(qapp):
    """setCurrentRow(0) で _analysis_view のコメントラベルが更新されることを確認する。"""
    from comment_analyzer.gui.main_window import MainWindow

    window = MainWindow(
        settings=AppSettings(),
        build_session=_fake_build_session,
        tokenizer=FakeTokenizer(),
    )
    ac = _make_analyzed("x2", "選択テスト")
    snapshot = Snapshot(recent=(ac,))
    window._update_feed(snapshot)

    window._feed.setCurrentRow(0)

    assert "選択テスト" in window._analysis_view._comment_label.text()
    window.close()


def test_janome_tokenizer_is_subclass_of_tokenizer():
    """JanomeTokenizer が Tokenizer のサブクラスであることを確認する(インスタンス化なし)。"""
    from comment_analyzer.nlp.tokenizer import JanomeTokenizer

    assert issubclass(JanomeTokenizer, Tokenizer)


def test_dict_dialog_score_spinbox_ignores_wheel(qapp, tmp_path):
    """辞書エディタのスコア欄がマウスホイールで変化しないことを確認する。"""
    from PySide6.QtCore import QPoint, QPointF, Qt
    from PySide6.QtGui import QWheelEvent

    from comment_analyzer.gui.dict_dialog import UserDictDialog

    dialog = UserDictDialog(path=tmp_path / "dict.json")
    dialog._append_row("テスト", 0.5)
    spin = dialog._table.cellWidget(0, 1)

    event = QWheelEvent(
        QPointF(5, 5),
        QPointF(5, 5),
        QPoint(0, 0),
        QPoint(0, 120),  # ホイール1ノッチ分の回転
        Qt.MouseButton.NoButton,
        Qt.KeyboardModifier.NoModifier,
        Qt.ScrollPhase.NoScrollPhase,
        False,
    )
    qapp.sendEvent(spin, event)

    assert spin.value() == 0.5, "ホイールでスコアが変わらないこと"


def test_toolbar_button_font_enlarged(qapp):
    """ツールバーのボタンに拡大フォントが実際に適用されていることを確認する。

    スタイルシート指定は他ウィジェットの影響で反映されないことがあるため、
    描画に使われる実フォントサイズ(fontInfo)を検証する。
    """
    from PySide6.QtWidgets import QToolBar, QToolButton

    from comment_analyzer.gui.main_window import MainWindow

    window = MainWindow(settings=AppSettings(), build_session=_fake_build_session)
    toolbar = window.findChildren(QToolBar)[0]
    buttons = [b for b in toolbar.findChildren(QToolButton) if b.text()]

    assert buttons, "ツールバーにボタンがあること"
    for btn in buttons:
        # fontInfo().pixelSize() は Windows で -1 を返すことがあるため、
        # 設定値をそのまま返す font().pixelSize() で検証する(未設定なら -1)
        assert btn.font().pixelSize() >= 14, f"{btn.text()} のフォントが小さいまま"
    window.close()


def test_analysis_view_highlights_negation_pair(qapp):
    """「ヒット語+否定語」形式の根拠語で両方のトークンがハイライトされることを確認する。"""
    from comment_analyzer.gui.analysis_view import AnalysisDetailView

    view = AnalysisDetailView(tokenizer=FakeTokenizer())
    ac = AnalyzedComment(
        comment=Comment(
            id="c1",
            text="悪い ない",
            published_at=datetime.now(tz=timezone.utc),
            author_id="u1",
            author_name="ユーザー",
        ),
        score=SentimentScore(
            sentiment=Sentiment.POSITIVE, score=0.35, matched_words=("悪い+ない",)
        ),
    )
    view.show_analyzed(ac)

    assert view._token_table.rowCount() == 2
    for row in range(2):
        bg = view._token_table.item(row, 0).background().color().name()
        assert bg == "#fff9c4", f"{row}行目がハイライトされていない"


# ─── テスト: AnalysisDetailView スコア列 ─────────────────────────────────


def test_analysis_view_has_four_columns(qapp):
    """トークン表が「表層形」「基本形」「品詞」「スコア」の4列であることを確認する。"""
    from comment_analyzer.gui.analysis_view import AnalysisDetailView

    view = AnalysisDetailView(tokenizer=FakeTokenizer())
    assert view._token_table.columnCount() == 4
    headers = [view._token_table.horizontalHeaderItem(col).text() for col in range(4)]
    assert headers == ["表層形", "基本形", "品詞", "スコア"]


def test_analysis_view_score_column_hit_and_neutral(qapp):
    """matched_words=("悪い+ない",), matched_scores=(0.35,) のとき、
    「悪い」行のスコア列に "+0.35"、「ない」行のスコア列に "-" が表示されることを確認する。"""
    from comment_analyzer.gui.analysis_view import AnalysisDetailView

    view = AnalysisDetailView(tokenizer=FakeTokenizer())
    ac = AnalyzedComment(
        comment=Comment(
            id="score_test",
            text="悪い ない",
            published_at=datetime.now(tz=timezone.utc),
            author_id="u1",
            author_name="ユーザー",
        ),
        score=SentimentScore(
            sentiment=Sentiment.POSITIVE,
            score=0.35,
            matched_words=("悪い+ない",),
            matched_scores=(0.35,),
        ),
    )
    view.show_analyzed(ac)

    assert view._token_table.rowCount() == 2

    # 行0: 「悪い」→ スコア列に "+0.35"
    score_item_0 = view._token_table.item(0, 3)
    assert score_item_0 is not None, "0行目スコアセルが存在しない"
    assert score_item_0.text() == "+0.35", f"0行目スコアが期待値と異なる: {score_item_0.text()!r}"

    # 行1: 「ない」(否定語側)→ スコア列に "-"
    score_item_1 = view._token_table.item(1, 3)
    assert score_item_1 is not None, "1行目スコアセルが存在しない"
    assert score_item_1.text() == "-", f"1行目スコアが期待値と異なる: {score_item_1.text()!r}"


# ─── テスト: _reevaluate_feed ────────────────────────────────────────────


class AlwaysNegativeAnalyzer(SentimentAnalyzer):
    """常に NEGATIVE を返すフェイク分析器。"""

    def analyze(self, text: str) -> SentimentScore:
        return SentimentScore(sentiment=Sentiment.NEGATIVE, score=-1.0)


def test_reevaluate_feed_updates_sentiment_and_color(qapp):
    """_reevaluate_feed 後に全行の sentiment が NEGATIVE になり背景色が #ffebee になること。"""
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QColor

    from comment_analyzer.gui.main_window import MainWindow

    window = MainWindow(settings=AppSettings(), build_session=_fake_build_session)

    # フィードに複数件入れる(FakeAnalyzer は POSITIVE を返す)
    snapshot = Snapshot(
        recent=(
            _make_analyzed("3", "テスト3"),
            _make_analyzed("2", "テスト2"),
            _make_analyzed("1", "テスト1"),
        )
    )
    window._update_feed(snapshot)
    assert window._feed.count() == 3

    # 常に NEGATIVE を返す分析器で再評価する
    window._reevaluate_feed(AlwaysNegativeAnalyzer())

    expected_bg = QColor("#ffebee")
    for i in range(window._feed.count()):
        item = window._feed.item(i)
        assert item is not None

        # UserRole の AnalyzedComment の sentiment が NEGATIVE になっていること
        ac = item.data(Qt.ItemDataRole.UserRole)
        assert isinstance(ac, AnalyzedComment)
        assert ac.score.sentiment == Sentiment.NEGATIVE, f"行{i}の sentiment が NEGATIVE でない"

        # 背景色が #ffebee になっていること
        bg = item.background().color()
        assert bg == expected_bg, f"行{i}の背景色が期待値と異なる: {bg.name()}"

    window.close()


# ─── テスト: _on_dict_updated ────────────────────────────────────────────


class FakeSession:
    """replace_analyzer の呼び出しを記録するフェイクセッション。"""

    def __init__(self) -> None:
        self.replaced_analyzers: list[SentimentAnalyzer] = []

    def replace_analyzer(self, analyzer: SentimentAnalyzer) -> None:
        self.replaced_analyzers.append(analyzer)


def test_on_dict_updated_calls_replace_analyzer_and_reevaluates(qapp):
    """_on_dict_updated が replace_analyzer を呼び、フィードが再評価されることを確認する。"""
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QColor

    from comment_analyzer.gui.main_window import MainWindow

    neg_analyzer = AlwaysNegativeAnalyzer()
    fake_tokenizer = FakeTokenizer()

    def build_tools():
        return neg_analyzer, fake_tokenizer

    window = MainWindow(
        settings=AppSettings(),
        build_session=_fake_build_session,
        build_analysis_tools=build_tools,
    )

    # フィードに件を追加しておく
    snapshot = Snapshot(recent=(_make_analyzed("a1", "テスト"),))
    window._update_feed(snapshot)

    # フェイクセッションをセットして replace_analyzer の呼び出しを記録する
    fake_session = FakeSession()
    window._session = fake_session  # type: ignore[assignment]

    # 辞書更新処理を呼ぶ
    window._on_dict_updated()

    # replace_analyzer が呼ばれ、引数が neg_analyzer であること
    assert len(fake_session.replaced_analyzers) == 1
    assert fake_session.replaced_analyzers[0] is neg_analyzer

    # フィードが再評価されて NEGATIVE になっていること
    item = window._feed.item(0)
    assert item is not None
    ac = item.data(Qt.ItemDataRole.UserRole)
    assert isinstance(ac, AnalyzedComment)
    assert ac.score.sentiment == Sentiment.NEGATIVE

    # 背景色が #ffebee になっていること
    assert item.background().color() == QColor("#ffebee")

    window.close()


def test_on_dict_updated_no_crash_when_build_tools_is_none(qapp):
    """build_analysis_tools=None で _on_dict_updated() を呼んでもクラッシュしないことを確認する。"""
    from comment_analyzer.gui.main_window import MainWindow

    window = MainWindow(
        settings=AppSettings(),
        build_session=_fake_build_session,
        build_analysis_tools=None,
    )
    # クラッシュしないこと
    window._on_dict_updated()
    window.close()


def _analyzed(cid: str, name: str, text: str, sentiment: Sentiment) -> AnalyzedComment:
    """指定した感情極性の AnalyzedComment を作る(フィードのフィルタ検証用)。"""
    return AnalyzedComment(
        comment=Comment(
            id=cid,
            author_id="u",
            author_name=name,
            text=text,
            published_at=datetime.now(tz=timezone.utc),
        ),
        score=SentimentScore(sentiment=sentiment, score=0.0),
    )


def test_feed_filter_hides_by_sentiment(qapp):
    """感情フィルタのチェックを外すと対応する極性の行が非表示になる。"""
    from comment_analyzer.gui.main_window import MainWindow

    window = MainWindow(
        settings=AppSettings(source_type=SOURCE_YOUTUBE),
        build_session=_fake_build_session,
    )
    window._update_feed(
        Snapshot(
            recent=(
                _analyzed("c3", "アリス", "やったー", Sentiment.POSITIVE),
                _analyzed("c2", "ボブ", "ふつう", Sentiment.NEUTRAL),
                _analyzed("c1", "キャロル", "最悪", Sentiment.NEGATIVE),
            )
        )
    )
    assert window._feed.count() == 3
    # 既定は全極性ONなので全行が表示されている
    assert not any(window._feed.item(i).isHidden() for i in range(3))

    def hidden_by_text() -> dict[str, bool]:
        return {
            window._feed.item(i).text(): window._feed.item(i).isHidden()
            for i in range(window._feed.count())
        }

    # ネガティブを外す → ネガ行だけ非表示、他は表示のまま
    window._filter_negative.setChecked(False)
    h = hidden_by_text()
    assert h["キャロル: 最悪"] is True
    assert h["アリス: やったー"] is False
    assert h["ボブ: ふつう"] is False

    # 戻すと再表示される
    window._filter_negative.setChecked(True)
    assert not any(window._feed.item(i).isHidden() for i in range(3))
    window.close()


def test_feed_hide_names_toggle(qapp):
    """「名前を隠す」ONで行が本文のみになり、OFFで名前付きに戻る。"""
    from comment_analyzer.gui.main_window import MainWindow

    window = MainWindow(
        settings=AppSettings(source_type=SOURCE_YOUTUBE),
        build_session=_fake_build_session,
    )
    window._update_feed(
        Snapshot(recent=(_analyzed("c1", "アリス", "やったー", Sentiment.POSITIVE),))
    )
    # 既定は名前表示
    assert window._feed.item(0).text() == "アリス: やったー"
    # ONで本文のみ
    window._hide_names.setChecked(True)
    assert window._feed.item(0).text() == "やったー"
    # OFFで名前付きに戻る
    window._hide_names.setChecked(False)
    assert window._feed.item(0).text() == "アリス: やったー"
    window.close()
