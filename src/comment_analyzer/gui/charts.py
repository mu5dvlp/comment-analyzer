"""matplotlib 埋め込みチャートウィジェット。

UserRatioChart  : ユーザー別ポジ/ネガ/中立の積み上げ横棒グラフ
TimelineChart   : コメント量の時系列グラフ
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

# グラフに表示するユーザー上位数
_TOP_N_USERS = 10


class UserRatioChart(FigureCanvasQTAgg):
    """ユーザー別ポジ/ネガ/中立 コメント比率の積み上げ横棒グラフ。

    1位ユーザーが最上段になるよう描画する。
    """

    def __init__(self) -> None:
        self._fig, self._ax = plt.subplots(figsize=(5, 4))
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
        """スナップショットを受け取り、グラフを再描画する。"""
        users = snapshot.top_users[:_TOP_N_USERS]
        if not users:
            self._show_waiting()
            return

        self._ax.clear()

        # 1位が最上段になるよう逆順で描画
        users_rev = list(reversed(users))
        names = [u.author_name for u in users_rev]
        positives = [u.positive for u in users_rev]
        negatives = [u.negative for u in users_rev]
        neutrals = [u.neutral for u in users_rev]

        y = range(len(names))

        bars_pos = self._ax.barh(y, positives, color=_COLOR_POSITIVE, label="ポジティブ")
        bars_neu = self._ax.barh(y, neutrals, left=positives, color=_COLOR_NEUTRAL, label="中立")
        left_neg = [p + n for p, n in zip(positives, neutrals, strict=True)]
        bars_neg = self._ax.barh(
            y, negatives, left=left_neg, color=_COLOR_NEGATIVE, label="ネガティブ"
        )

        # 未使用変数の警告抑制 (描画には barh の副作用を使う)
        _ = bars_pos, bars_neu, bars_neg

        self._ax.set_yticks(list(y))
        self._ax.set_yticklabels(names, fontsize=8)
        self._ax.set_xlabel("コメント数", fontsize=8)
        self._ax.set_title("ユーザー別ポジ/ネガ/中立", fontsize=9)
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
