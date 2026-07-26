"""メインウィンドウ。

ライブ配信コメント分析ダッシュボードの中心 UI を構成する。
具象実装(sources/nlp)は build_session ファクトリ経由で注入されるため、
このモジュールは domain / core / config / utils / gui 内部にのみ依存する。
"""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import QElapsedTimer, Qt
from PySide6.QtGui import QAction, QColor, QKeySequence
from PySide6.QtWidgets import (
    QApplication,
    QButtonGroup,
    QCheckBox,
    QComboBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QToolBar,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from comment_analyzer.config.exclude_words import load_exclude_words
from comment_analyzer.config.settings import (
    SOURCE_DEMO,
    SOURCE_TWITCASTING,
    SOURCE_YOUTUBE,
    AppSettings,
)
from comment_analyzer.core.pipeline import AnalysisSession
from comment_analyzer.domain.interfaces import SentimentAnalyzer, Tokenizer
from comment_analyzer.domain.models import AnalyzedComment, Sentiment, Snapshot
from comment_analyzer.gui.about_dialog import AboutDialog
from comment_analyzer.gui.analysis_view import AnalysisDetailView
from comment_analyzer.gui.charts import SentimentIndexChart, TimelineChart
from comment_analyzer.gui.dict_dialog import UserDictDialog
from comment_analyzer.gui.exclude_dialog import ExcludeWordsDialog
from comment_analyzer.gui.settings_dialog import SettingsDialog
from comment_analyzer.gui.word_nodes_view import WordNodesView
from comment_analyzer.gui.worker import AnalysisWorker

# コメントフィードの最大表示件数
_FEED_MAX_ROWS = 200

# ツールバーの文字サイズ(ピクセル)。絵文字アイコンもこのサイズに連動する
_TOOLBAR_FONT_PX = 14

# チャート更新間隔(ミリ秒)
_CHART_THROTTLE_MS = 2000
# 頻出ワード更新間隔(ミリ秒)
_WORD_THROTTLE_MS = 3000

# 感情別背景色
_COLOR_POSITIVE = QColor("#e8f5e9")
_COLOR_NEGATIVE = QColor("#ffebee")
_COLOR_NEUTRAL = QColor("white")

# 取得元ラベルとコードのマッピング
_SOURCE_OPTIONS: list[tuple[str, str]] = [
    ("デモ(お試し)", SOURCE_DEMO),
    ("YouTube", SOURCE_YOUTUBE),
    ("ツイキャス", SOURCE_TWITCASTING),
]


def filter_word_counts(
    word_counts: tuple[tuple[str, int], ...],
    excluded: frozenset[str],
) -> tuple[tuple[str, int], ...]:
    """除外リストに載っている単語を word_counts から取り除く。

    excluded が空の場合はそのまま返す。
    """
    if not excluded:
        return word_counts
    return tuple((word, count) for word, count in word_counts if word not in excluded)


class WordCountTable(QTableWidget):
    """頻出ワード一覧のテーブル。

    QTableWidget は標準ではコピー操作を持たないため、Ctrl+C(コピーの
    標準ショートカット)で選択行を「単語<TAB>回数」の行形式でコピーする。
    """

    def copy_selection(self) -> int:
        """選択中の行をクリップボードへコピーし、コピーした行数を返す。"""
        rows = sorted({index.row() for index in self.selectedIndexes()})
        lines = []
        for row in rows:
            word_item = self.item(row, 0)
            count_item = self.item(row, 1)
            word = word_item.text() if word_item else ""
            count = count_item.text() if count_item else ""
            lines.append(f"{word}\t{count}")
        if lines:
            QApplication.clipboard().setText("\n".join(lines))
        return len(lines)

    def keyPressEvent(self, event) -> None:  # type: ignore[override]
        """Ctrl+C で選択行をコピーする。それ以外は既定の動作。"""
        if event.matches(QKeySequence.StandardKey.Copy):
            self.copy_selection()
            return
        super().keyPressEvent(event)


class MainWindow(QMainWindow):
    """ライブ配信コメント分析ダッシュボードのメインウィンドウ。

    Parameters
    ----------
    settings:
        ロード済みの AppSettings。
    build_session:
        AppSettings を受け取り AnalysisSession を返すファクトリ関数。
        具象実装(sources/nlp)への依存はここに集約される。
    tokenizer:
        形態素解析タブで使うトークナイザ。None のとき形態素解析タブのトークン表は空。
    build_analysis_tools:
        SentimentAnalyzer とトークナイザのペアを返すファクトリ。辞書エディタ保存後に
        呼び出して分析器を即時差し替えるために使う。None の場合は即時反映機能を無効にする。
    """

    def __init__(
        self,
        settings: AppSettings,
        build_session: Callable[[AppSettings], AnalysisSession],
        tokenizer: Tokenizer | None = None,
        build_analysis_tools: Callable[[], tuple[SentimentAnalyzer, Tokenizer]] | None = None,
    ) -> None:
        super().__init__()
        self._settings = settings
        self._build_session = build_session
        self._tokenizer = tokenizer
        self._build_analysis_tools = build_analysis_tools
        self._worker: AnalysisWorker | None = None
        self._session: AnalysisSession | None = None
        self._last_snapshot: Snapshot = Snapshot()
        self._exclude_words: frozenset[str] = frozenset(load_exclude_words())
        # フィードに表示済みの最新コメント ID(新着判定用)
        self._feed_last_id: str | None = None
        # 頻出ワード一覧テーブルの現在の内容(不要な作り直しを避けるキャッシュ)
        self._word_table_rows: list[tuple[str, int]] = []

        # チャートスロットル用タイマー
        self._chart_timer = QElapsedTimer()
        # 初回は必ず描画させるため、十分に過去の値に初期化
        self._chart_timer.start()
        # タイマーを十分過去扱いにするため elapsed をオーバーフロー相当にリセット
        # (QElapsedTimer.start() 直後は 0 ms のため、初回更新を強制するには別フラグで管理)
        self._chart_last_ms: int = -_CHART_THROTTLE_MS
        self._wc_last_ms: int = -_WORD_THROTTLE_MS

        self.setWindowTitle("Comment Analyzer")
        self.resize(1200, 700)
        self._build_ui()

    def _build_ui(self) -> None:
        """ウィンドウ全体のレイアウトを構築する。"""
        # ─── ツールバー ───────────────────────────────────────────────────
        toolbar = QToolBar("メインツールバー", self)
        toolbar.setMovable(False)
        self.addToolBar(toolbar)

        settings_action = QAction("⚙ 設定", self)
        settings_action.setToolTip("アプリケーションの設定を開く")
        settings_action.triggered.connect(self._on_settings)
        toolbar.addAction(settings_action)
        self._settings_action = settings_action

        dict_action = QAction("📖 辞書", self)
        dict_action.setToolTip("ユーザー辞書を編集する")
        dict_action.triggered.connect(self._on_dict)
        toolbar.addAction(dict_action)
        self._dict_action = dict_action

        about_action = QAction("ℹ️ 情報", self)
        about_action.setToolTip("バージョンやライセンスの情報を表示する")
        about_action.triggered.connect(self._on_about)
        toolbar.addAction(about_action)
        self._about_action = about_action

        # 文字とアイコン(絵文字)の拡大。スタイルシートやツールバーへの setFont は
        # 他ウィジェットのスタイルシートの影響でボタンに反映されないことがあるため、
        # 各 QToolButton へ直接フォントを設定する(実測で確認済みの確実な方法)
        button_font = toolbar.font()
        button_font.setPixelSize(_TOOLBAR_FONT_PX)
        for button in toolbar.findChildren(QToolButton):
            button.setFont(button_font)

        # ─── 中央ウィジェット ─────────────────────────────────────────────
        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(8, 8, 8, 4)
        root.setSpacing(6)

        # ─── 上部コントロールバー ────────────────────────────────────────
        top_bar = QHBoxLayout()
        top_bar.setSpacing(8)

        top_bar.addWidget(QLabel("取得元:"))

        self._source_combo = QComboBox()
        for label, code in _SOURCE_OPTIONS:
            self._source_combo.addItem(label, userData=code)
        # 保存済みの取得元を選択
        self._set_combo_by_code(self._settings.source_type)
        top_bar.addWidget(self._source_combo)

        top_bar.addWidget(QLabel("配信URL:"))
        self._url_edit = QLineEdit(self._settings.stream_url)
        self._url_edit.setPlaceholderText("https://www.youtube.com/watch?v=...")
        self._url_edit.setMinimumWidth(280)
        top_bar.addWidget(self._url_edit, 1)

        self._start_button = QPushButton("▶ 開始")
        self._start_button.setFixedWidth(80)
        self._start_button.clicked.connect(self._on_start)
        top_bar.addWidget(self._start_button)

        self._stop_button = QPushButton("■ 停止")
        self._stop_button.setFixedWidth(80)
        self._stop_button.setEnabled(False)
        self._stop_button.clicked.connect(self._on_stop)
        top_bar.addWidget(self._stop_button)

        root.addLayout(top_bar)

        # ─── 中央スプリッター ─────────────────────────────────────────────
        splitter = QSplitter()

        # 左: コメントフィード(上部に感情フィルタ + 名前を隠すトグル)
        feed_panel = QWidget()
        feed_layout = QVBoxLayout(feed_panel)
        feed_layout.setContentsMargins(0, 0, 0, 0)

        filter_bar = QHBoxLayout()
        self._filter_positive = QCheckBox("ポジティブ")
        self._filter_neutral = QCheckBox("中立")
        self._filter_negative = QCheckBox("ネガティブ")
        for cb in (self._filter_positive, self._filter_neutral, self._filter_negative):
            cb.setChecked(True)  # 既定は全極性を表示
            cb.toggled.connect(self._apply_feed_filter)
            filter_bar.addWidget(cb)
        filter_bar.addStretch(1)
        self._hide_names = QCheckBox("名前を隠す")
        self._hide_names.setChecked(False)  # 既定は名前を表示
        self._hide_names.toggled.connect(self._apply_hide_names)
        filter_bar.addWidget(self._hide_names)
        feed_layout.addLayout(filter_bar)

        self._feed = QListWidget()
        self._feed.setAlternatingRowColors(False)
        feed_layout.addWidget(self._feed)
        splitter.addWidget(feed_panel)

        # 右: タブウィジェット
        tabs = QTabWidget()

        # タブ1: ポジネガ指標
        self._sentiment_chart = SentimentIndexChart()
        tabs.addTab(self._sentiment_chart, "ポジネガ指標")

        # タブ2: 頻出ワード(ノード表示 + 表示数スピンボックス)
        word_tab = QWidget()
        word_layout = QVBoxLayout(word_tab)
        word_layout.setContentsMargins(4, 4, 4, 4)
        word_layout.setSpacing(4)

        word_ctrl = QHBoxLayout()
        word_ctrl.addWidget(QLabel("表示数:"))
        self._word_top_n_spin = QSpinBox()
        self._word_top_n_spin.setRange(5, 100)
        self._word_top_n_spin.setValue(30)
        self._word_top_n_spin.setSuffix(" 語")
        self._word_top_n_spin.valueChanged.connect(self._on_word_top_n_changed)
        word_ctrl.addWidget(self._word_top_n_spin)

        self._exclude_btn = QPushButton("🚫 除外リスト...")
        self._exclude_btn.clicked.connect(self._on_exclude_words)
        word_ctrl.addWidget(self._exclude_btn)

        copy_hint = QLabel("ノードをクリックで単語をコピー")
        copy_hint.setStyleSheet("color: #757575;")
        word_ctrl.addWidget(copy_hint)

        word_ctrl.addStretch()
        word_layout.addLayout(word_ctrl)

        self._word_nodes = WordNodesView()
        self._word_nodes.word_clicked.connect(self._on_word_node_clicked)

        # 右側: 出現数の降順一覧(読み取り専用テーブル。行番号がそのまま順位)
        self._word_table = WordCountTable(0, 3)
        self._word_table.setHorizontalHeaderLabels(["単語", "回数", "コピー"])
        self._word_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self._word_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self._word_table.setSelectionMode(QTableWidget.SelectionMode.ExtendedSelection)
        header = self._word_table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        self._word_table.setToolTip(
            "表示中の単語一覧(出現数の降順)。行を選択して Ctrl+C でもコピーできます"
        )

        word_splitter = QSplitter()
        word_splitter.addWidget(self._word_nodes)
        word_splitter.addWidget(self._word_table)
        word_splitter.setSizes([600, 200])
        word_layout.addWidget(word_splitter, 1)
        tabs.addTab(word_tab, "頻出ワード")

        # タブ3: コメント量推移(集計間隔・表示範囲コントロール付き)
        timeline_tab = QWidget()
        timeline_layout = QVBoxLayout(timeline_tab)
        timeline_layout.setContentsMargins(4, 4, 4, 4)
        timeline_layout.setSpacing(4)

        timeline_ctrl = QHBoxLayout()
        timeline_ctrl.addWidget(QLabel("間隔:"))
        self._bucket_combo = QComboBox()
        self._bucket_combo.addItem("10秒ごと", userData=10)
        self._bucket_combo.addItem("1分ごと", userData=60)
        self._bucket_combo.addItem("10分ごと", userData=600)
        self._bucket_combo.setCurrentIndex(1)  # 初期値: 1分ごと
        self._bucket_combo.currentIndexChanged.connect(self._on_timeline_options_changed)
        timeline_ctrl.addWidget(self._bucket_combo)

        timeline_ctrl.addWidget(QLabel("表示範囲:"))
        self._range_combo = QComboBox()
        self._range_combo.addItem("直近5分", userData=300)
        self._range_combo.addItem("直近15分", userData=900)
        self._range_combo.addItem("直近1時間", userData=3600)
        self._range_combo.addItem("全体", userData=None)
        self._range_combo.setCurrentIndex(1)  # 初期値: 直近15分
        self._range_combo.currentIndexChanged.connect(self._on_timeline_options_changed)
        timeline_ctrl.addWidget(self._range_combo)

        # ─── 合計 / ポジネガ セグメントコントロール ───────────────────────
        # 2つのボタンを隙間0で横に並べ、排他トグルとして使う
        _SEG_BASE = (
            "QPushButton {"
            "  padding: 3px 10px;"
            "  border: 1px solid #9e9e9e;"
            "  background: white;"
            "  font-size: 12px;"
            "}"
            "QPushButton:checked {"
            "  background: #1976d2;"
            "  color: white;"
            "  border-color: #1976d2;"
            "}"
        )
        _SEG_LEFT = _SEG_BASE + (
            "QPushButton { border-radius: 0px;"
            "  border-top-left-radius: 4px;"
            "  border-bottom-left-radius: 4px;"
            "  border-right: none; }"
        )
        _SEG_RIGHT = _SEG_BASE + (
            "QPushButton { border-radius: 0px;"
            "  border-top-right-radius: 4px;"
            "  border-bottom-right-radius: 4px; }"
        )

        self._mode_total_btn = QPushButton("合計")
        self._mode_total_btn.setCheckable(True)
        self._mode_total_btn.setChecked(True)
        self._mode_total_btn.setStyleSheet(_SEG_LEFT)

        self._mode_stacked_btn = QPushButton("ポジネガ")
        self._mode_stacked_btn.setCheckable(True)
        self._mode_stacked_btn.setStyleSheet(_SEG_RIGHT)

        self._timeline_mode_group = QButtonGroup(self)
        self._timeline_mode_group.setExclusive(True)
        self._timeline_mode_group.addButton(self._mode_total_btn, 0)
        self._timeline_mode_group.addButton(self._mode_stacked_btn, 1)
        self._timeline_mode_group.idToggled.connect(self._on_timeline_mode_changed)

        seg_layout = QHBoxLayout()
        seg_layout.setSpacing(0)
        seg_layout.addWidget(self._mode_total_btn)
        seg_layout.addWidget(self._mode_stacked_btn)

        timeline_ctrl.addLayout(seg_layout)
        timeline_ctrl.addStretch()
        timeline_layout.addLayout(timeline_ctrl)

        self._timeline_chart = TimelineChart()
        timeline_layout.addWidget(self._timeline_chart, 1)
        tabs.addTab(timeline_tab, "コメント量推移")

        # タブ4: 形態素解析
        self._analysis_view = AnalysisDetailView(tokenizer=self._tokenizer)
        tabs.addTab(self._analysis_view, "形態素解析")

        splitter.addWidget(tabs)
        splitter.setSizes([400, 800])
        root.addWidget(splitter, 1)

        # フィード選択変更シグナルを接続
        self._feed.currentItemChanged.connect(self._on_feed_selection_changed)

        # ─── ステータスバー ───────────────────────────────────────────────
        # QMainWindow は statusBar() を内蔵しているので、それを使う
        self._status_label = QLabel("コメント: 0件 | ポジ: 0 | ネガ: 0 | 中立: 0")
        self.statusBar().addWidget(self._status_label)

    # ──────────────────────────────────────────────────────────────────────
    # コントロール操作
    # ──────────────────────────────────────────────────────────────────────

    def _set_combo_by_code(self, code: str) -> None:
        """コード値(SOURCE_DEMO / SOURCE_YOUTUBE / SOURCE_TWITCASTING)でコンボを選択する。"""
        for i in range(self._source_combo.count()):
            if self._source_combo.itemData(i) == code:
                self._source_combo.setCurrentIndex(i)
                return

    def _on_start(self) -> None:
        """「▶ 開始」ボタン押下時の処理。"""
        # 設定を更新して保存
        self._settings.source_type = self._source_combo.currentData()
        self._settings.stream_url = self._url_edit.text().strip()
        self._settings.save()

        # YouTube は APIキーが必須。未設定なら接続を試みず設定画面へ誘導する
        if self._settings.source_type == SOURCE_YOUTUBE and not self._settings.youtube_api_key:
            answer = QMessageBox.question(
                self,
                "APIキー未設定",
                "YouTube のコメント取得には APIキーが必要です。\n設定画面を開きますか?",
            )
            if answer == QMessageBox.StandardButton.Yes:
                self._on_settings()
            return

        # ツイキャスは ClientID と ClientSecret が必須。未設定なら設定画面へ誘導する
        source_type = self._settings.source_type
        client_id = self._settings.twitcasting_client_id
        client_secret = self._settings.twitcasting_client_secret
        if source_type == SOURCE_TWITCASTING and not (client_id and client_secret):
            msg = (
                "ツイキャスのコメント取得には ClientID と ClientSecret が必要です。\n"
                "設定画面を開きますか?"
            )
            answer = QMessageBox.question(self, "認証情報未設定", msg)
            if answer == QMessageBox.StandardButton.Yes:
                self._on_settings()
            return

        # セッションを構築
        try:
            session = self._build_session(self._settings)
        except Exception as exc:  # noqa: BLE001
            QMessageBox.warning(self, "エラー", f"セッションの構築に失敗しました:\n{exc}")
            return

        self._session = session

        # ワーカーを起動
        self._worker = AnalysisWorker(session)
        self._worker.snapshot_ready.connect(self._on_snapshot)
        self._worker.error.connect(self._on_worker_error)
        self._worker.finished.connect(self._on_worker_finished)
        self._worker.start()

        # UI を稼働状態に
        self._start_button.setEnabled(False)
        self._stop_button.setEnabled(True)
        self._source_combo.setEnabled(False)
        self._url_edit.setEnabled(False)
        # タイマーリセット(初回から描画させる)
        self._chart_last_ms = -_CHART_THROTTLE_MS
        self._wc_last_ms = -_WORD_THROTTLE_MS
        self._chart_timer.restart()

    def _on_stop(self) -> None:
        """「■ 停止」ボタン押下時の処理。"""
        self._stop_worker()
        self._set_stopped_ui()

    def _stop_worker(self) -> None:
        """ワーカーに停止要求を送り、安全に解放する。"""
        if self._worker is not None:
            self._worker.stop()
        self._release_worker()

    def _release_worker(self) -> None:
        """ワーカーの終了を待ってから参照を破棄する。

        実行中の QThread への最後の参照を落とすと Qt が強制終了する
        (QThread: Destroyed while thread is still running)ため、
        参照破棄の前に必ず wait() で終了を確認する。
        """
        if self._worker is not None:
            self._worker.wait(5000)  # 最大5秒待機
            self._worker = None
        self._session = None

    def _set_stopped_ui(self) -> None:
        """UI を停止状態に戻す。"""
        self._start_button.setEnabled(True)
        self._stop_button.setEnabled(False)
        self._source_combo.setEnabled(True)
        self._url_edit.setEnabled(True)

    def _on_settings(self) -> None:
        """「設定」アクション実行時の処理。"""
        dialog = SettingsDialog(self._settings, parent=self)
        if dialog.exec():
            # 設定が更新・保存された後に UI に反映
            self._set_combo_by_code(self._settings.source_type)
            self._url_edit.setText(self._settings.stream_url)

    def _on_dict(self) -> None:
        """「辞書」アクション実行時の処理。ユーザー辞書エディタを開く。"""
        dialog = UserDictDialog(parent=self)
        if dialog.exec():
            self._on_dict_updated()

    def _on_about(self) -> None:
        """「情報」アクション実行時の処理。About ダイアログを開く。"""
        AboutDialog(parent=self).exec()

    def _on_dict_updated(self) -> None:
        """辞書エディタ保存後の処理。分析器を作り直して即時反映する。

        - 実行中セッションの分析器を差し替え(以降の新着コメントに適用)
        - フィード表示中のコメントを新しい辞書で再評価(色・判定を更新)
        - 形態素解析タブのトークナイザを更新
        集計済みの指標・推移グラフの過去分は再計算しない(新着から反映)。
        """
        if self._build_analysis_tools is None:
            return
        analyzer, tokenizer = self._build_analysis_tools()
        if self._session is not None:
            self._session.replace_analyzer(analyzer)
        self._analysis_view.set_tokenizer(tokenizer)
        self._reevaluate_feed(analyzer)
        # 形態素解析タブの表示中コメントも更新
        self._on_feed_selection_changed(self._feed.currentItem(), None)
        self.statusBar().showMessage("辞書を再読み込みし、表示中のコメントを再評価しました", 5000)

    def _apply_sentiment_background(self, item: QListWidgetItem, sentiment: Sentiment) -> None:
        """感情極性に応じてリストアイテムの背景色を設定する。"""
        if sentiment == Sentiment.POSITIVE:
            item.setBackground(_COLOR_POSITIVE)
        elif sentiment == Sentiment.NEGATIVE:
            item.setBackground(_COLOR_NEGATIVE)
        else:
            item.setBackground(_COLOR_NEUTRAL)

    def _sentiment_enabled(self, sentiment: Sentiment) -> bool:
        """感情フィルタで現在その極性が表示対象かどうか。"""
        if sentiment == Sentiment.POSITIVE:
            return self._filter_positive.isChecked()
        if sentiment == Sentiment.NEGATIVE:
            return self._filter_negative.isChecked()
        return self._filter_neutral.isChecked()

    def _format_feed_text(self, ac: AnalyzedComment) -> str:
        """フィード1行の表示テキスト。「名前を隠す」がONなら本文のみにする。"""
        if self._hide_names.isChecked():
            return ac.comment.text
        return f"{ac.comment.author_name}: {ac.comment.text}"

    def _apply_feed_filter(self) -> None:
        """感情フィルタを全行に適用し、対象外の極性の行を非表示にする。"""
        for i in range(self._feed.count()):
            item = self._feed.item(i)
            if item is None:
                continue
            ac: AnalyzedComment | None = item.data(Qt.ItemDataRole.UserRole)
            if ac is None:
                continue
            item.setHidden(not self._sentiment_enabled(ac.score.sentiment))

    def _apply_hide_names(self) -> None:
        """「名前を隠す」の状態を全行の表示テキストに反映する。"""
        for i in range(self._feed.count()):
            item = self._feed.item(i)
            if item is None:
                continue
            ac: AnalyzedComment | None = item.data(Qt.ItemDataRole.UserRole)
            if ac is None:
                continue
            item.setText(self._format_feed_text(ac))

    def _reevaluate_feed(self, analyzer: SentimentAnalyzer) -> None:
        """フィードの全行を新しい分析器で再評価し、AnalyzedComment と背景色を更新する。"""
        for i in range(self._feed.count()):
            item = self._feed.item(i)
            if item is None:
                continue
            ac: AnalyzedComment | None = item.data(Qt.ItemDataRole.UserRole)
            if ac is None:
                continue
            new_score = analyzer.analyze(ac.comment.text)
            new_ac = AnalyzedComment(comment=ac.comment, score=new_score)
            item.setData(Qt.ItemDataRole.UserRole, new_ac)
            self._apply_sentiment_background(item, new_score.sentiment)
            # 極性が変わった可能性があるためフィルタの表示/非表示も更新する
            item.setHidden(not self._sentiment_enabled(new_score.sentiment))

    def _on_word_node_clicked(self, word: str) -> None:
        """頻出ワードのノードクリック・行のコピーボタン押下時の処理。

        その単語をクリップボードへコピーし、ステータスバーに表示する。
        """
        QApplication.clipboard().setText(word)
        self.statusBar().showMessage(f"「{word}」をコピーしました", 3000)

    def _on_exclude_words(self) -> None:
        """「除外リスト...」ボタン押下時の処理。除外リストエディタを開く。"""
        dialog = ExcludeWordsDialog(parent=self)
        if dialog.exec():
            self._exclude_words = frozenset(load_exclude_words())
            # キャッシュ済み Snapshot から頻出ワードを即時再描画
            self._refresh_word_views()

    # ──────────────────────────────────────────────────────────────────────
    # ワーカーシグナル受信
    # ──────────────────────────────────────────────────────────────────────

    def _on_snapshot(self, snapshot: Snapshot) -> None:
        """snapshot_ready シグナルを受け取り、UI を更新する。"""
        self._last_snapshot = snapshot
        self._update_feed(snapshot)
        self._update_status(snapshot)

        elapsed_ms = self._chart_timer.elapsed()

        # チャート: 2秒以上経過したら更新
        if elapsed_ms - self._chart_last_ms >= _CHART_THROTTLE_MS:
            self._chart_last_ms = elapsed_ms
            self._sentiment_chart.update_snapshot(snapshot)
            self._timeline_chart.update_snapshot(snapshot)

        # 頻出ワード: 3秒以上経過したら更新
        if elapsed_ms - self._wc_last_ms >= _WORD_THROTTLE_MS:
            self._wc_last_ms = elapsed_ms
            self._refresh_word_views()

    def _refresh_word_views(self) -> None:
        """キャッシュ済み Snapshot から頻出ワードのノード表示と右側の一覧を更新する。"""
        words = filter_word_counts(self._last_snapshot.word_counts, self._exclude_words)
        top_n = self._word_top_n_spin.value()
        self._word_nodes.update_words(words, top_n)

        # 一覧は表示中と同じ単語を出現数の降順で表示(word_counts は降順だが念のためソート)
        top_words = sorted(words[:top_n], key=lambda wc: wc[1], reverse=True)
        # 内容が変わらない限り作り直さない(選択状態・スクロール位置を保つ)
        if top_words == self._word_table_rows:
            return
        self._word_table_rows = top_words

        self._word_table.setRowCount(len(top_words))
        for row, (word, count) in enumerate(top_words):
            self._word_table.setItem(row, 0, QTableWidgetItem(word))
            count_item = QTableWidgetItem(str(count))
            count_item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)

            # 行ごとの単語コピーボタン(押すとその単語だけをコピー)
            copy_btn = QToolButton()
            copy_btn.setText("📋")
            copy_btn.setAutoRaise(True)
            copy_btn.setToolTip(f"「{word}」をコピー")
            copy_btn.clicked.connect(lambda _=False, w=word: self._on_word_node_clicked(w))
            self._word_table.setCellWidget(row, 2, copy_btn)
            self._word_table.setItem(row, 1, count_item)

    def _on_word_top_n_changed(self) -> None:
        """「表示数」スピンボックス変更時にキャッシュ済み Snapshot から即時再描画する。"""
        self._refresh_word_views()

    def _on_timeline_options_changed(self) -> None:
        """集計間隔・表示範囲コンボ変更時にキャッシュ済み Snapshot から即時再描画する。"""
        bucket = self._bucket_combo.currentData()
        range_sec = self._range_combo.currentData()
        self._timeline_chart.set_display_options(bucket, range_sec)

    def _on_timeline_mode_changed(self, button_id: int, checked: bool) -> None:
        """合計/ポジネガ切替ボタンの選択変更時に表示モードを切り替える。"""
        if not checked:
            return
        mode = "stacked" if button_id == 1 else "total"
        self._timeline_chart.set_mode(mode)

    def _on_worker_error(self, message: str) -> None:
        """error シグナルを受け取り、警告を表示して UI を停止状態に戻す。

        error はスレッド終了前に emit されるため、実行中のスレッドを
        破棄しないよう _release_worker() で終了を待ってから解放する。
        """
        self._release_worker()
        QMessageBox.warning(self, "取得エラー", message)
        self._set_stopped_ui()

    def _on_worker_finished(self) -> None:
        """ワーカー終了時に UI を停止状態に戻す。"""
        self._release_worker()
        self._set_stopped_ui()

    # ──────────────────────────────────────────────────────────────────────
    # フィード・ステータス更新
    # ──────────────────────────────────────────────────────────────────────

    def _update_feed(self, snapshot: Snapshot) -> None:
        """コメントフィードを最新スナップショットで更新する。

        snapshot.recent(新しい順)を、表示済みの最新コメント ID に当たるまで
        走査して新規分だけを取り出す。テキスト比較だと同文のコメント
        (「w」など)を取りこぼすため、ID で判定する。
        """
        to_add = []
        for ac in snapshot.recent:
            if ac.comment.id == self._feed_last_id:
                break
            to_add.append(ac)

        if not to_add:
            return

        # to_add は新しい順。先頭が今回の最新コメント
        self._feed_last_id = to_add[0].comment.id

        # 古い順に先頭へ挿入し、最新のコメントが最上段に来るようにする
        for ac in reversed(to_add):
            item = QListWidgetItem(self._format_feed_text(ac))
            item.setData(Qt.ItemDataRole.UserRole, ac)
            self._apply_sentiment_background(item, ac.score.sentiment)
            # 現在の感情フィルタに従って新規行の表示/非表示を設定する
            item.setHidden(not self._sentiment_enabled(ac.score.sentiment))
            self._feed.insertItem(0, item)

        # 最大行数を超えた古い行を削除
        while self._feed.count() > _FEED_MAX_ROWS:
            self._feed.takeItem(self._feed.count() - 1)

    def _update_status(self, snapshot: Snapshot) -> None:
        """ステータスバーを最新スナップショットで更新する。"""
        self._status_label.setText(
            f"コメント: {snapshot.total_comments}件 | "
            f"ポジ: {snapshot.positive} | "
            f"ネガ: {snapshot.negative} | "
            f"中立: {snapshot.neutral}"
        )

    def _on_feed_selection_changed(self, current, previous) -> None:
        """フィードの選択コメントが変わったら形態素解析タブを更新する。"""
        ac = current.data(Qt.ItemDataRole.UserRole) if current is not None else None
        self._analysis_view.show_analyzed(ac)

    # ──────────────────────────────────────────────────────────────────────
    # ウィンドウイベント
    # ──────────────────────────────────────────────────────────────────────

    def closeEvent(self, event) -> None:  # type: ignore[override]
        """ウィンドウを閉じる前にワーカーを安全に停止する。"""
        self._stop_worker()
        super().closeEvent(event)
