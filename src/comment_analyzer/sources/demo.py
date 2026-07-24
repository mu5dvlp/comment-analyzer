"""デモ用のフェイクコメントソース。

APIキー不要で GUI の動作確認ができるように、
ランダムな日本語コメントを生成して返す。
"""

from __future__ import annotations

import random
from datetime import datetime, timezone
from itertools import count

from comment_analyzer.domain.interfaces import CommentSource
from comment_analyzer.domain.models import Comment

# デモ用のユーザー名プール(8人)
_DEMO_USERS = [
    ("UC0001", "さくらファン"),
    ("UC0002", "配信好き太郎"),
    ("UC0003", "夜更かし組"),
    ("UC0004", "リスナー花子"),
    ("UC0005", "コメ職人"),
    ("UC0006", "まったりマン"),
    ("UC0007", "爆笑ガール"),
    ("UC0008", "応援団長"),
]

# デモ用コメントプール(ポジ/ネガ/中立が混ざった30件、配信チャット風)
_DEMO_COMMENTS = [
    # ポジティブ系
    "初見です!よろしくお願いします",
    "神プレイ!すごすぎる",
    "今日もかわいい",
    "最高すぎてワロタ",
    "センスの塊だ",
    "こんばんは!毎回楽しみにしてます",
    "やばい、面白すぎる",
    "天才じゃん",
    "配信いつも見てます!好き",
    "感動した…泣きそう",
    "これは神回確定",
    "テンション上がってきた!",
    # ネガティブ系
    "それはひどいw",
    "えー、そっちを選ぶの?",
    "もったいない操作だった",
    "ちょっと音声が聞こえにくい",
    "なんでそこ行くんww",
    "うーん、微妙かも",
    "ここは違うと思う",
    "難しそうで見てて辛い",
    # 中立/雑談系
    "こんにちは",
    "お疲れ様です",
    "今日も来たよ",
    "ながら見してます",
    "今どのへん?",
    "飯食いながら見てる",
    "あ、そこそこ",
    "おつかれ〜",
    "ちょっと席外します",
    "戻ってきた!",
]


class DemoCommentSource(CommentSource):
    """APIキー不要のデモ用フェイクコメントソース。

    コンストラクタ引数:
        rng: テストでシードを固定するための random.Random インスタンス。
             None の場合はデフォルトの乱数生成器を使用する。
    """

    def __init__(self, rng: random.Random | None = None) -> None:
        self._rng = rng if rng is not None else random.Random()
        # コメント ID 生成用のカウンター
        self._counter = count(1)

    # ------------------------------------------------------------------
    # CommentSource の実装
    # ------------------------------------------------------------------

    def connect(self) -> None:
        """デモ用のため何もしない。"""

    def fetch(self) -> list[Comment]:
        """1〜4件のランダムなデモコメントを返す。

        published_at は fetch() が呼ばれた現在時刻を使用する。
        """
        now = datetime.now(tz=timezone.utc)
        # 1〜4件をランダムに選択
        count_ = self._rng.randint(1, 4)
        # ユーザーとコメントを独立してランダム選択(重複あり)
        results: list[Comment] = []
        for _ in range(count_):
            author_id, author_name = self._rng.choice(_DEMO_USERS)
            text = self._rng.choice(_DEMO_COMMENTS)
            comment_id = f"demo-{next(self._counter)}"
            results.append(
                Comment(
                    id=comment_id,
                    author_id=author_id,
                    author_name=author_name,
                    text=text,
                    published_at=now,
                )
            )
        return results

    @property
    def poll_interval(self) -> float:
        """デモ用の固定ポーリング間隔(1.0秒)。"""
        return 1.0
