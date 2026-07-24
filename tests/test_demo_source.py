"""DemoCommentSource のテスト。"""

from __future__ import annotations

import random
from datetime import datetime, timezone

from comment_analyzer.domain.models import Comment
from comment_analyzer.sources.demo import DemoCommentSource


class TestDemoCommentSource:
    """DemoCommentSource のテスト群。"""

    def test_connect_does_nothing(self) -> None:
        """connect() は例外を送出せず正常終了する。"""
        source = DemoCommentSource()
        source.connect()  # 何も起きなければ OK

    def test_poll_interval_is_1_second(self) -> None:
        """poll_interval は常に 1.0 秒を返す。"""
        source = DemoCommentSource()
        assert source.poll_interval == 1.0

    def test_fetch_returns_list_of_comment(self) -> None:
        """fetch() は Comment のリストを返す。"""
        source = DemoCommentSource(rng=random.Random(42))
        result = source.fetch()

        assert isinstance(result, list)
        assert len(result) >= 1
        assert all(isinstance(c, Comment) for c in result)

    def test_fetch_returns_1_to_4_comments(self) -> None:
        """fetch() を繰り返すと 1〜4 件の範囲でコメントが返る。"""
        rng = random.Random(0)
        source = DemoCommentSource(rng=rng)

        counts = {source.fetch().__len__() for _ in range(40)}
        # シード固定・40回呼べば 1〜4 全ての値が出現するはず
        assert counts <= {1, 2, 3, 4}
        assert len(counts) > 1  # 少なくとも複数の値が出ること

    def test_fetch_comment_ids_are_unique(self) -> None:
        """複数回 fetch() しても ID が重複しない。"""
        source = DemoCommentSource(rng=random.Random(1))
        ids: list[str] = []
        for _ in range(10):
            ids.extend(c.id for c in source.fetch())

        assert len(ids) == len(set(ids)), "コメント ID が重複している"

    def test_fetch_published_at_is_utc(self) -> None:
        """published_at は UTC タイムゾーン付きの datetime である。"""
        source = DemoCommentSource(rng=random.Random(7))
        before = datetime.now(tz=timezone.utc)
        comments = source.fetch()
        after = datetime.now(tz=timezone.utc)

        for c in comments:
            assert c.published_at.tzinfo is not None
            assert before <= c.published_at <= after

    def test_fetch_comment_fields_are_non_empty(self) -> None:
        """fetch() で返る Comment のフィールドが空でない。"""
        source = DemoCommentSource(rng=random.Random(5))
        for _ in range(5):
            for c in source.fetch():
                assert c.id
                assert c.author_id
                assert c.author_name
                assert c.text

    def test_rng_seed_produces_deterministic_results(self) -> None:
        """同じシードの rng を与えると同じ結果になる。"""
        source_a = DemoCommentSource(rng=random.Random(999))
        source_b = DemoCommentSource(rng=random.Random(999))

        result_a = source_a.fetch()
        result_b = source_b.fetch()

        assert [c.text for c in result_a] == [c.text for c in result_b]
        assert [c.author_name for c in result_a] == [c.author_name for c in result_b]

    def test_default_rng_is_used_when_none(self) -> None:
        """rng=None のとき DemoCommentSource が正常に動作する。"""
        source = DemoCommentSource(rng=None)
        result = source.fetch()
        assert len(result) >= 1

    def test_close_does_nothing(self) -> None:
        """close() は例外を送出せず正常終了する(デフォルト実装の確認)。"""
        source = DemoCommentSource()
        source.close()  # 例外が起きなければ OK
