"""matplotlib 埋め込みチャートウィジェット。

SentimentIndexChart : 全ユーザー平均のポジ/中立/ネガ指標を1本の水平積み上げバーで表示
TimelineChart       : コメント量の時系列グラフ
rebucket_timeline   : タイムライン再集計の純関数
"""

from __future__ import annotations

from datetime import datetime

from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg
from matplotlib.figure import Figure

from comment_analyzer.domain.models import Snapshot, TimelineBucket

# 感情別カラー
_COLOR_POSITIVE = "#4caf50"
_COLOR_NEGATIVE = "#f44336"
_COLOR_NEUTRAL = "#9e9e9e"

# セグメントにラベルを表示する最小幅(割合)
_LABEL_MIN_PCT = 0.08

# 積み上げ棒グラフの上側余白(最大合計値に掛ける倍率)
_STACKED_Y_HEADROOM = 1.15


class SentimentIndexChart(FigureCanvasQTAgg):
    """全ユーザー平均のポジ/中立/ネガ指標を1本の水平積み上げバーで表示するチャート。

    Snapshot.sentiment_index の (ポジ, 中立, ネガ) を合計100%の積み上げバーとして描画する。
    1ユーザー=1票の重み付けになるため、コメント数の多いユーザーに支配されない。
    """

    def __init__(self) -> None:
        self._fig = Figure(figsize=(5, 2))
        self._ax = self._fig.add_subplot(111)
        super().__init__(self._fig)
        self._fig.patch.set_facecolor("white")
        self._ax.set_facecolor("white")
        self._show_waiting()

    def _show_waiting(self) -> None:
        """データ待機中メッセージを中央に表示する。"""
        self._ax.clear()
        self._ax.set_axis_off()
        self._ax.text(
            0.5,
            0.5,
            "データ待機中...",
            ha="center",
            va="center",
            transform=self._ax.transAxes,
            fontsize=12,
            color="gray",
        )
        self.draw_idle()

    def update_snapshot(self, snapshot: Snapshot) -> None:
        """スナップショットを受け取り、ポジネガ指標バーを再描画する。"""
        if snapshot.user_count == 0:
            self._show_waiting()
            return

        pos, neu, neg = snapshot.sentiment_index
        total = pos + neu + neg
        if total == 0:
            self._show_waiting()
            return

        # 合計1に正規化してパーセント表示用の値を計算
        pos_pct = pos / total * 100
        neu_pct = neu / total * 100
        neg_pct = neg / total * 100

        self._ax.clear()

        # 1本の水平積み上げバーを描画
        y = [0]
        self._ax.barh(y, [pos_pct], color=_COLOR_POSITIVE, label="ポジティブ")
        self._ax.barh(y, [neu_pct], left=[pos_pct], color=_COLOR_NEUTRAL, label="中立")
        self._ax.barh(
            y, [neg_pct], left=[pos_pct + neu_pct], color=_COLOR_NEGATIVE, label="ネガティブ"
        )

        # 各セグメントに割合ラベルを白字で表示(幅が狭い場合は省略)
        segments = [
            (pos_pct, 0.0, _COLOR_POSITIVE),
            (neu_pct, pos_pct, _COLOR_NEUTRAL),
            (neg_pct, pos_pct + neu_pct, _COLOR_NEGATIVE),
        ]
        for pct, left, _color in segments:
            if pct / 100 >= _LABEL_MIN_PCT:
                self._ax.text(
                    left + pct / 2,
                    0,
                    f"{pct:.0f}%",
                    ha="center",
                    va="center",
                    color="white",
                    fontsize=10,
                    fontweight="bold",
                )

        self._ax.set_xlim(0, 100)
        self._ax.set_xlabel("割合 (%)", fontsize=8)
        self._ax.set_yticks([])
        n = snapshot.user_count
        self._ax.set_title(
            f"全ユーザー平均のポジネガ指標(1ユーザー=1票・{n}人)",
            fontsize=9,
        )
        self._ax.legend(fontsize=7, loc="lower right")
        self._fig.tight_layout()
        self.draw_idle()


def rebucket_timeline(
    timeline: tuple[TimelineBucket, ...],
    bucket_seconds: int,
    range_seconds: int | None,
    now: datetime,
) -> tuple[TimelineBucket, ...]:
    """タイムラインを再集計する純関数。

    Snapshot.timeline(10秒バケット)を感情別カウントを保ったまま bucket_seconds 単位に
    合算し、range_seconds が None でなければ now - range_seconds より古いバケットを除外する。

    Parameters
    ----------
    timeline:
        感情別コメント数のバケット列(10秒バケット)。
    bucket_seconds:
        再集計する粒度(10 / 60 / 600 秒)。
    range_seconds:
        表示範囲(秒)。None なら全期間。
    now:
        現在時刻(範囲フィルタの基準点)。
    """
    if not timeline:
        return ()

    # 範囲フィルタ
    if range_seconds is not None:
        cutoff = now.timestamp() - range_seconds
        timeline = tuple(b for b in timeline if b.start.timestamp() >= cutoff)

    if not timeline:
        return ()

    # bucket_seconds 単位に感情別で合算
    merged: dict[int, list[int]] = {}
    for b in timeline:
        key = int(b.start.timestamp()) // bucket_seconds * bucket_seconds
        acc = merged.setdefault(key, [0, 0, 0])
        acc[0] += b.positive
        acc[1] += b.neutral
        acc[2] += b.negative

    tz = timeline[0].start.tzinfo
    return tuple(
        TimelineBucket(
            start=datetime.fromtimestamp(key, tz=tz), positive=pos, neutral=neu, negative=neg
        )
        for key, (pos, neu, neg) in sorted(merged.items())
    )


class TimelineChart(FigureCanvasQTAgg):
    """コメント量の時系列グラフ。

    set_display_options(bucket_seconds, range_seconds) で集計間隔と表示範囲を設定し、
    update_snapshot でキャッシュした timeline を rebucket して描画する。
    set_mode("total" | "stacked") で合計折れ線とポジネガ積み上げ棒を切り替えられる。
    """

    def __init__(self) -> None:
        self._fig = Figure(figsize=(5, 3))
        self._ax = self._fig.add_subplot(111)
        super().__init__(self._fig)
        self._fig.patch.set_facecolor("white")
        self._ax.set_facecolor("white")
        # 集計間隔(秒): 初期値 1分
        self._bucket_seconds: int = 60
        # 表示範囲(秒): 初期値 直近15分
        self._range_seconds: int | None = 900
        # キャッシュ済みの生タイムライン
        self._cached_timeline: tuple[TimelineBucket, ...] = ()
        # 表示モード: "total"(合計折れ線) | "stacked"(ポジネガ積み上げ棒)
        self._mode: str = "total"
        self._show_waiting()

    def _show_waiting(self) -> None:
        """データ待機中メッセージを中央に表示する。"""
        self._ax.clear()
        self._ax.set_axis_off()
        self._ax.text(
            0.5,
            0.5,
            "データ待機中...",
            ha="center",
            va="center",
            transform=self._ax.transAxes,
            fontsize=12,
            color="gray",
        )
        self.draw_idle()

    def set_display_options(self, bucket_seconds: int, range_seconds: int | None) -> None:
        """集計間隔と表示範囲を設定する。キャッシュ済みタイムラインを即時再描画する。"""
        self._bucket_seconds = bucket_seconds
        self._range_seconds = range_seconds
        self._redraw()

    def set_mode(self, mode: str) -> None:
        """表示モードを設定する。キャッシュ済みタイムラインを即時再描画する。

        Parameters
        ----------
        mode:
            "total" で合計の折れ線+塗り、"stacked" でポジネガ積み上げ棒グラフを表示する。
        """
        self._mode = mode
        self._redraw()

    def update_snapshot(self, snapshot: Snapshot) -> None:
        """スナップショットを受け取り、キャッシュして再描画する。"""
        self._cached_timeline = snapshot.timeline
        self._redraw()

    def _redraw(self) -> None:
        """キャッシュ済みタイムラインを現在の設定で再描画する。"""
        now = datetime.now().astimezone()
        timeline = rebucket_timeline(
            self._cached_timeline, self._bucket_seconds, self._range_seconds, now
        )

        if not timeline:
            self._show_waiting()
            return

        self._ax.clear()

        # x 軸ラベルのフォーマット: 10分バケットは HH:MM、それ以外は HH:MM:SS
        fmt = "%H:%M" if self._bucket_seconds >= 600 else "%H:%M:%S"
        labels = [b.start.strftime(fmt) for b in timeline]
        xs = list(range(len(timeline)))

        if self._mode == "stacked":
            self._draw_stacked(timeline, xs, labels)
        else:
            self._draw_total(timeline, xs, labels)

        self._ax.set_ylabel("コメント数", fontsize=8)
        self._ax.set_title("コメント量推移", fontsize=9)
        self._fig.tight_layout()
        self.draw_idle()

    def _draw_total(
        self,
        timeline: tuple[TimelineBucket, ...],
        xs: list[int],
        labels: list[str],
    ) -> None:
        """合計の折れ線グラフ+塗りを描画する。"""
        counts = [b.total for b in timeline]
        self._ax.plot(xs, counts, color="#2196f3", linewidth=1.5, marker="o", markersize=3)
        self._ax.fill_between(xs, counts, alpha=0.2, color="#2196f3")
        self._set_xticks(xs, labels)

    def _draw_stacked(
        self,
        timeline: tuple[TimelineBucket, ...],
        xs: list[int],
        labels: list[str],
    ) -> None:
        """ポジ/中立/ネガの積み上げ棒グラフを描画する。"""
        pos_vals = [b.positive for b in timeline]
        neu_vals = [b.neutral for b in timeline]
        neg_vals = [b.negative for b in timeline]

        # 下からポジ / 中立 / ネガの順で積み上げ
        pos_bottom = [0] * len(xs)
        neu_bottom = pos_vals
        neg_bottom = [p + n for p, n in zip(pos_vals, neu_vals, strict=True)]

        self._ax.bar(xs, pos_vals, bottom=pos_bottom, color=_COLOR_POSITIVE, label="ポジティブ")
        self._ax.bar(xs, neu_vals, bottom=neu_bottom, color=_COLOR_NEUTRAL, label="中立")
        self._ax.bar(xs, neg_vals, bottom=neg_bottom, color=_COLOR_NEGATIVE, label="ネガティブ")

        # 棒グラフは下端0に吸着し上側の自動マージンが狭いため、最大値が上端に
        # 張り付かないよう明示的に余白を確保する(凡例との重なり回避も兼ねる)
        max_total = max(b.total for b in timeline)
        self._ax.set_ylim(0, max(max_total, 1) * _STACKED_Y_HEADROOM)

        self._ax.legend(fontsize=7, loc="upper right")
        self._set_xticks(xs, labels)

    def _set_xticks(self, xs: list[int], labels: list[str]) -> None:
        """x 軸ラベルを設定する。多い場合は間引く。"""
        step = max(1, len(labels) // 8)
        tick_pos = list(range(0, len(labels), step))
        self._ax.set_xticks(tick_pos)
        self._ax.set_xticklabels([labels[i] for i in tick_pos], rotation=30, ha="right", fontsize=7)
