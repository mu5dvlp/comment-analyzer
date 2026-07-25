"""頻出ワードのノード表示ウィジェット。

WordNodesView は matplotlib を使い、頻出ワードを円ノードの集まりとして描画する。
円の半径は出現回数の平方根に比例し、アルキメデス螺旋で重ならない位置に配置する。
"""

from __future__ import annotations

import math

import numpy as np
from matplotlib import colormaps
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg
from matplotlib.figure import Figure
from matplotlib.patches import Circle
from PySide6.QtCore import Signal

# ノードの最小半径(フォントが読める最小サイズ)
_MIN_RADIUS = 0.05
# ノードの最大半径
_MAX_RADIUS = 0.4
# ノード間の余白(半径の合計に加算する隙間)
_GAP = 0.02
# 螺旋の探索ステップ(ラジアン)
_SPIRAL_STEP = 0.1
# 螺旋の半径増加係数
_SPIRAL_A = 0.05
# 螺旋探索の最大試行数
_SPIRAL_MAX_ITER = 5000


def _compute_radius(count: int, max_count: int) -> float:
    """出現回数から円の半径を計算する。最大語を基準に正規化し最小値を保証する。"""
    if max_count <= 0:
        return _MIN_RADIUS
    ratio = math.sqrt(count) / math.sqrt(max_count)
    return _MIN_RADIUS + ratio * (_MAX_RADIUS - _MIN_RADIUS)


def _place_nodes(
    words: list[tuple[str, int]],
) -> list[tuple[str, int, float, float, float]]:
    """各単語の (単語, 出現回数, x, y, 半径) リストを返す。

    最初のノードは原点に置き、以降はアルキメデス螺旋を走査して
    既存ノードと重ならない最初の位置に配置する。
    """
    if not words:
        return []

    max_count = max(c for _, c in words)
    placed: list[tuple[float, float, float]] = []  # (x, y, radius)
    result: list[tuple[str, int, float, float, float]] = []

    for word, count in words:
        r = _compute_radius(count, max_count)

        if not placed:
            x, y = 0.0, 0.0
        else:
            x, y = _find_position(r, placed)

        placed.append((x, y, r))
        result.append((word, count, x, y, r))

    return result


def _find_position(
    radius: float,
    placed: list[tuple[float, float, float]],
) -> tuple[float, float]:
    """アルキメデス螺旋を走査して既存ノードと重ならない位置を返す。"""
    theta = 0.0
    for _ in range(_SPIRAL_MAX_ITER):
        a = _SPIRAL_A * theta
        cx = a * math.cos(theta)
        cy = a * math.sin(theta)
        # 全既存ノードとの重なりチェック
        if all(math.hypot(cx - px, cy - py) >= radius + pr + _GAP for px, py, pr in placed):
            return cx, cy
        theta += _SPIRAL_STEP
    # 見つからなければ螺旋の末端を使う
    a = _SPIRAL_A * theta
    return a * math.cos(theta), a * math.sin(theta)


class WordNodesView(FigureCanvasQTAgg):
    """頻出ワードを円ノードの集まりとして描画するウィジェット。

    update_words(word_counts, top_n) を呼ぶと上位 top_n 語を描画する。
    単語リストと top_n が前回と同じなら再描画をスキップする。
    空なら「コメント待機中...」テキストを表示する。
    ノードをクリックすると word_clicked シグナルでその単語を通知する。
    """

    # クリックされたノードの単語
    word_clicked = Signal(str)

    def __init__(self) -> None:
        self._fig = Figure(figsize=(5, 4))
        self._ax = self._fig.add_subplot(111)
        super().__init__(self._fig)
        self._fig.patch.set_facecolor("white")
        self._ax.set_facecolor("white")
        # キャッシュ(前回の描画条件を保持して再描画をスキップする)
        self._last_word_counts: tuple[tuple[str, int], ...] = ()
        self._last_top_n: int = -1
        # 描画中のノード(単語と円パッチ)。クリックのヒットテストに使う
        self._word_patches: list[tuple[str, Circle]] = []
        self.mpl_connect("button_press_event", self._on_click)
        self._show_waiting()

    def _on_click(self, event) -> None:
        """クリック位置に重なるノードを探し、その単語を word_clicked で通知する。

        ノード同士は重ならない配置のため、最初に当たった1件だけを通知する。
        """
        if event.inaxes is not self._ax:
            return
        for word, circle in self._word_patches:
            contains, _ = circle.contains(event)
            if contains:
                self.word_clicked.emit(word)
                return

    def _show_waiting(self) -> None:
        """コメント待機中メッセージを中央に表示する。"""
        self._word_patches = []
        self._ax.clear()
        self._ax.set_axis_off()
        self._ax.text(
            0.5,
            0.5,
            "コメント待機中...",
            ha="center",
            va="center",
            transform=self._ax.transAxes,
            fontsize=12,
            color="gray",
        )
        self.draw_idle()

    def update_words(
        self,
        word_counts: tuple[tuple[str, int], ...],
        top_n: int = 30,
    ) -> None:
        """ワードカウントを受け取り、ノード表示を更新する。

        word_counts と top_n が前回と同じなら再描画をスキップする。
        空なら「コメント待機中...」を表示する。
        """
        if not word_counts:
            if self._last_word_counts:
                self._last_word_counts = ()
                self._last_top_n = -1
                self._show_waiting()
            return

        # 前回と同じなら再描画をスキップ
        if word_counts == self._last_word_counts and top_n == self._last_top_n:
            return

        self._last_word_counts = word_counts
        self._last_top_n = top_n

        words = list(word_counts[:top_n])
        self._render(words)

    def _render(self, words: list[tuple[str, int]]) -> None:
        """単語リストを円ノードとして描画する。"""
        self._word_patches = []
        self._ax.clear()
        self._ax.set_aspect("equal")
        self._ax.set_axis_off()

        if not words:
            self._show_waiting()
            return

        nodes = _place_nodes(words)
        max_count = max(c for _, c in words)

        cmap = colormaps["Blues"]

        for word, count, x, y, radius in nodes:
            # 頻度に応じた色(薄め: 0.2〜0.7 の範囲)
            intensity = 0.2 + 0.5 * math.sqrt(count) / math.sqrt(max_count)
            color = cmap(intensity)

            circle = Circle(
                (x, y),
                radius,
                color=color,
                ec="#bdbdbd",
                linewidth=0.5,
                zorder=2,
            )
            self._ax.add_patch(circle)
            self._word_patches.append((word, circle))

            # フォントサイズは半径に比例(最小6pt)
            font_size = max(6.0, radius * 28)
            self._ax.text(
                x,
                y,
                word,
                ha="center",
                va="center",
                fontsize=font_size,
                color="#424242",
                zorder=3,
            )

        # 軸範囲を全ノードが収まるよう自動調整
        xs = np.array([x for _, _, x, _, r in nodes])
        ys = np.array([y for _, _, _, y, r in nodes])
        rs = np.array([r for _, _, _, _, r in nodes])
        margin = 0.1
        self._ax.set_xlim(float((xs - rs).min()) - margin, float((xs + rs).max()) + margin)
        self._ax.set_ylim(float((ys - rs).min()) - margin, float((ys + rs).max()) + margin)

        self._fig.tight_layout()
        self.draw_idle()
