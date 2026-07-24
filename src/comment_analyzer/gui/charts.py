"""matplotlib 埋め込みチャートウィジェット。

SentimentIndexChart : 全ユーザー平均のポジ/中立/ネガ指標を1本の水平積み上げバーで表示
TimelineChart       : コメント量の時系列グラフ
rebucket_timeline   : タイムライン再集計の純関数
"""

from __future__ import annotations

from datetime import datetime

import matplotlib.pyplot as plt
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg

from comment_analyzer.domain.models import Snapshot

# 感情別カラー
_COLOR_POSITIVE = "#4caf50"
_COLOR_NEGATIVE = "#f44336"
_COLOR_NEUTRAL = "#9e9e9e"

# セグメントにラベルを表示する最小幅(割合)
_LABEL_MIN_PCT = 0.08


class SentimentIndexChart(FigureCanvasQTAgg):
    """全ユーザー平均のポジ/中立/ネガ指標を1本の水平積み上げバーで表示するチャート。

    Snapshot.sentiment_index の (ポジ, 中立, ネガ) を合計100%の積み上げバーとして描画する。
    1ユーザー=1票の重み付けになるため、コメント数の多いユーザーに支配されない。
    """

    def __init__(self) -> None:
        self._fig, self._ax = plt.subplots(figsize=(5, 2))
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


class TimelineChart(FigureCanvasQTAgg):
    """コメント量の時系列グラフ(折れ線グラフ)。

    x 軸は HH:MM:SS 形式の時刻ラベルを表示する。
    """

    def __init__(self) -> None:
        self._fig, self._ax = plt.subplots(figsize=(5, 3))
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
        """スナップショットを受け取り、時系列グラフを再描画する。"""
        timeline = snapshot.timeline
        if not timeline:
            self._show_waiting()
            return

        self._ax.clear()

        times: list[datetime] = [t for t, _ in timeline]
        counts: list[int] = [c for _, c in timeline]
        labels = [t.strftime("%H:%M:%S") for t in times]

        self._ax.plot(
            range(len(counts)), counts, color="#2196f3", linewidth=1.5, marker="o", markersize=3
        )
        self._ax.fill_between(range(len(counts)), counts, alpha=0.2, color="#2196f3")

        # x 軸ラベルは多い場合は間引き
        step = max(1, len(labels) // 8)
        tick_pos = list(range(0, len(labels), step))
        self._ax.set_xticks(tick_pos)
        self._ax.set_xticklabels([labels[i] for i in tick_pos], rotation=30, ha="right", fontsize=7)

        self._ax.set_ylabel("コメント数", fontsize=8)
        self._ax.set_title("コメント量推移", fontsize=9)
        self._fig.tight_layout()
        self.draw_idle()
