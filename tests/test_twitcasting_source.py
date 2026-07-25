"""TwitCastingCommentSource と parse_user_id のテスト。

実ネットワークアクセスは禁止。requests.Session を模したスタブを注入して検証する。
"""

from __future__ import annotations

from datetime import datetime, timezone

import pytest

from comment_analyzer.domain.interfaces import CommentSourceError
from comment_analyzer.sources.twitcasting import TwitCastingCommentSource, parse_user_id

# テスト用の固定ユーザー ID
_VALID_USER_ID = "twitcasting_jp"
_VALID_MOVIE_ID = "189037369"


# ---------------------------------------------------------------------------
# スタブ: requests.Response と requests.Session の最小実装
# ---------------------------------------------------------------------------


class _FakeResponse:
    """テスト用の HTTP レスポンス偽装クラス。"""

    def __init__(self, status_code: int, body: dict) -> None:
        self.status_code = status_code
        self._body = body

    def json(self) -> dict:
        return self._body


class _FakeSession:
    """requests.Session を模したスタブ。

    呼び出された URL・パラメータ・ヘッダーを記録し、
    あらかじめ登録されたレスポンスを返す。
    """

    def __init__(self, responses: list[_FakeResponse]) -> None:
        # FIFO でレスポンスを返す
        self._responses = list(responses)
        self.calls: list[dict] = []

    def get(
        self,
        url: str,
        params: dict | None = None,
        headers: dict | None = None,
        timeout: int = 10,
    ) -> _FakeResponse:
        self.calls.append(
            {"url": url, "params": params or {}, "headers": headers or {}, "timeout": timeout}
        )
        return self._responses.pop(0)


# ---------------------------------------------------------------------------
# テスト用レスポンスのファクトリ
# ---------------------------------------------------------------------------


def _current_live_response(movie_id: str = _VALID_MOVIE_ID) -> _FakeResponse:
    """current_live エンドポイントの成功レスポンスを生成する。"""
    return _FakeResponse(
        200,
        {
            "movie": {
                "id": movie_id,
                "user_id": _VALID_USER_ID,
                "title": "テスト配信",
                "is_live": True,
            },
            "broadcaster": {
                "id": _VALID_USER_ID,
                "name": "テストユーザー",
            },
        },
    )


def _current_live_no_movie_id_response() -> _FakeResponse:
    """movie.id が無いレスポンスを生成する。"""
    return _FakeResponse(
        200,
        {
            "movie": {},
            "broadcaster": {},
        },
    )


def _comments_response(
    comments: list[dict],
    all_count: int = 100,
) -> _FakeResponse:
    """comments エンドポイントの成功レスポンスを生成する。"""
    return _FakeResponse(
        200,
        {
            "movie_id": _VALID_MOVIE_ID,
            "all_count": all_count,
            "comments": comments,
        },
    )


def _make_comment(
    comment_id: str,
    message: str,
    created: int = 1479579471,
    user_id: str = "testuser",
    user_name: str = "テストユーザー",
) -> dict:
    """コメントの dict を生成する。"""
    return {
        "id": comment_id,
        "message": message,
        "from_user": {
            "id": user_id,
            "screen_id": user_id,
            "name": user_name,
        },
        "created": created,
    }


def _api_error_response(status_code: int, error_code: int) -> _FakeResponse:
    """API エラーレスポンスを生成する。"""
    return _FakeResponse(
        status_code,
        {
            "error": {
                "code": error_code,
                "message": "エラーメッセージ",
            }
        },
    )


# ---------------------------------------------------------------------------
# parse_user_id のテスト
# ---------------------------------------------------------------------------


class TestParseUserId:
    """parse_user_id 関数のテスト群。"""

    def test_plain_user_id(self) -> None:
        """素のユーザー ID をそのまま返す。"""
        assert parse_user_id("twitcasting_jp") == "twitcasting_jp"

    def test_url_format(self) -> None:
        """https://twitcasting.tv/USERID 形式を解析できる。"""
        assert parse_user_id("https://twitcasting.tv/twitcasting_jp") == "twitcasting_jp"

    def test_url_with_trailing_path(self) -> None:
        """末尾に /movie/123456 が付いていても最初のパスセグメントを採用する。"""
        url = "https://twitcasting.tv/twitcasting_jp/movie/189037369"
        assert parse_user_id(url) == "twitcasting_jp"

    def test_cast_prefix_user_id(self) -> None:
        """c: プレフィックス付きユーザー ID を受け入れる。"""
        assert parse_user_id("c:mycastid") == "c:mycastid"

    def test_group_prefix_user_id(self) -> None:
        """g: プレフィックス付きユーザー ID を受け入れる。"""
        assert parse_user_id("g:mygroupid") == "g:mygroupid"

    def test_www_host(self) -> None:
        """www.twitcasting.tv ホストを受け入れる。"""
        assert parse_user_id("https://www.twitcasting.tv/someuser") == "someuser"

    def test_ssl_host(self) -> None:
        """ssl.twitcasting.tv ホストを受け入れる。"""
        assert parse_user_id("https://ssl.twitcasting.tv/someuser") == "someuser"

    def test_empty_string_raises(self) -> None:
        """空文字列で CommentSourceError を送出する。"""
        with pytest.raises(CommentSourceError):
            parse_user_id("")

    def test_other_domain_url_raises(self) -> None:
        """他ドメインの URL で CommentSourceError を送出する。"""
        with pytest.raises(CommentSourceError):
            parse_user_id("https://www.example.com/someuser")

    def test_special_chars_in_id_raises(self) -> None:
        """記号(ハイフン等)が含まれる ID で CommentSourceError を送出する。"""
        with pytest.raises(CommentSourceError):
            parse_user_id("invalid-user-id!")

    def test_id_too_long_raises(self) -> None:
        """21文字以上のユーザー ID で CommentSourceError を送出する。"""
        long_id = "a" * 21
        with pytest.raises(CommentSourceError):
            parse_user_id(long_id)


# ---------------------------------------------------------------------------
# TwitCastingCommentSource.connect() のテスト
# ---------------------------------------------------------------------------


class TestConnect:
    """connect() メソッドのテスト群。"""

    def _make_source(
        self, responses: list[_FakeResponse]
    ) -> tuple[TwitCastingCommentSource, _FakeSession]:
        """テスト用のソースとセッションを返すヘルパー。"""
        session = _FakeSession(responses)
        source = TwitCastingCommentSource(
            "MY_CLIENT_ID", "MY_CLIENT_SECRET", _VALID_USER_ID, session=session
        )
        return source, session

    def test_connect_success_movie_id_stored(self) -> None:
        """正常な接続で movie_id が保持される。"""
        source, _ = self._make_source([_current_live_response(_VALID_MOVIE_ID)])
        source.connect()

        assert source._movie_id == _VALID_MOVIE_ID

    def test_connect_success_authorization_header(self) -> None:
        """Authorization ヘッダーが Basic で始まることを確認する。"""
        source, session = self._make_source([_current_live_response()])
        source.connect()

        call = session.calls[0]
        auth_header = call["headers"].get("Authorization", "")
        assert auth_header.startswith("Basic ")

    def test_connect_success_api_version_header(self) -> None:
        """X-Api-Version ヘッダーが送信されることを確認する。"""
        source, session = self._make_source([_current_live_response()])
        source.connect()

        call = session.calls[0]
        assert call["headers"].get("X-Api-Version") == "2.0"

    def test_connect_timeout(self) -> None:
        """リクエストのタイムアウトが 10 秒であることを確認する。"""
        source, session = self._make_source([_current_live_response()])
        source.connect()

        assert session.calls[0]["timeout"] == 10

    def test_connect_no_movie_id_raises(self) -> None:
        """movie.id が無い場合に「配信情報を取得できませんでした」エラーを送出する。"""
        source, _ = self._make_source([_current_live_no_movie_id_response()])
        with pytest.raises(CommentSourceError, match="配信情報を取得できませんでした"):
            source.connect()

    def test_connect_404_not_live(self) -> None:
        """HTTP 404 で「配信中ではありません」エラーを送出する。"""
        source, _ = self._make_source([_api_error_response(404, 404)])
        with pytest.raises(CommentSourceError, match="配信中ではありません"):
            source.connect()

    def test_connect_401_invalid_credentials(self) -> None:
        """HTTP 401 で「ClientID または ClientSecret が無効です」エラーを送出する。"""
        source, _ = self._make_source([_api_error_response(401, 1000)])
        with pytest.raises(CommentSourceError, match="ClientID または ClientSecret が無効です"):
            source.connect()

    def test_connect_403_rate_limit(self) -> None:
        """HTTP 403 かつ error.code==2000 で「レートリミット」エラーを送出する。"""
        source, _ = self._make_source([_api_error_response(403, 2000)])
        with pytest.raises(CommentSourceError, match="レートリミット"):
            source.connect()

    def test_connect_other_error(self) -> None:
        """その他の非200レスポンスで汎用エラーを送出する。"""
        source, _ = self._make_source([_api_error_response(500, 9999)])
        with pytest.raises(CommentSourceError, match="HTTP 500"):
            source.connect()

    def test_connect_network_error(self) -> None:
        """ネットワーク例外を CommentSourceError に変換する。"""
        import requests as req

        class _ErrorSession:
            def get(self, url: str, params=None, headers=None, timeout=10):
                raise req.RequestException("接続タイムアウト")

        source = TwitCastingCommentSource(
            "MY_CLIENT_ID", "MY_CLIENT_SECRET", _VALID_USER_ID, session=_ErrorSession()
        )
        with pytest.raises(CommentSourceError, match="ネットワークエラー"):
            source.connect()


# ---------------------------------------------------------------------------
# TwitCastingCommentSource.fetch() のテスト
# ---------------------------------------------------------------------------


class TestFetch:
    """fetch() メソッドのテスト群。"""

    def _connected_source(
        self, fetch_responses: list[_FakeResponse]
    ) -> tuple[TwitCastingCommentSource, _FakeSession]:
        """connect 済みのソースを返すヘルパー。"""
        connect_resp = _current_live_response(_VALID_MOVIE_ID)
        session = _FakeSession([connect_resp, *fetch_responses])
        source = TwitCastingCommentSource(
            "MY_CLIENT_ID", "MY_CLIENT_SECRET", _VALID_USER_ID, session=session
        )
        source.connect()
        return source, session

    def test_fetch_before_connect_raises(self) -> None:
        """connect() 前に fetch() を呼ぶと CommentSourceError を送出する。"""
        session = _FakeSession([])
        source = TwitCastingCommentSource(
            "MY_CLIENT_ID", "MY_CLIENT_SECRET", _VALID_USER_ID, session=session
        )
        with pytest.raises(CommentSourceError, match="connect\\(\\) を先に"):
            source.fetch()

    def test_fetch_comments_field_conversion(self) -> None:
        """コメントのフィールドが正しく構築される。"""
        created_ts = 1479579471
        raw = [
            _make_comment(
                "123456", "こんにちは", created=created_ts, user_id="uid1", user_name="テストさん"
            )
        ]
        source, _ = self._connected_source([_comments_response(raw)])
        comments = source.fetch()

        assert len(comments) == 1
        c = comments[0]
        assert c.id == "123456"
        assert c.text == "こんにちは"
        assert c.author_id == "uid1"
        assert c.author_name == "テストさん"
        assert c.published_at == datetime.fromtimestamp(created_ts, tz=timezone.utc)

    def test_fetch_created_unix_to_utc_datetime(self) -> None:
        """created の unix タイムスタンプが UTC datetime に正しく変換される。"""
        ts = 1609459200  # 2021-01-01T00:00:00Z
        raw = [_make_comment("1", "テスト", created=ts)]
        source, _ = self._connected_source([_comments_response(raw)])
        comments = source.fetch()

        assert comments[0].published_at == datetime(2021, 1, 1, 0, 0, 0, tzinfo=timezone.utc)
        assert comments[0].published_at.tzinfo is not None

    def test_fetch_descending_response_returned_ascending(self) -> None:
        """降順レスポンスが昇順(古い順)で返されることを確認する。"""
        # API は新しい順(降順)で返す
        raw = [
            _make_comment("300", "最新", created=1000300),
            _make_comment("200", "中間", created=1000200),
            _make_comment("100", "最古", created=1000100),
        ]
        source, _ = self._connected_source([_comments_response(raw)])
        comments = source.fetch()

        # 返却は古い順(昇順)でなければならない
        assert len(comments) == 3
        assert comments[0].id == "100"
        assert comments[1].id == "200"
        assert comments[2].id == "300"

    def test_fetch_slice_id_updated_after_first_fetch(self) -> None:
        """最初の fetch 後に slice_id が最新コメントの id に更新される。"""
        raw = [
            _make_comment("999", "最新"),
            _make_comment("888", "古い"),
        ]
        source, _ = self._connected_source([_comments_response(raw)])
        source.fetch()

        # 反転前の先頭(= 降順の最初 = 最新)の id が slice_id になる
        assert source._slice_id == "999"

    def test_fetch_slice_id_passed_on_second_call(self) -> None:
        """2回目の fetch に slice_id が渡されることを確認する。"""
        raw1 = [_make_comment("999", "1回目")]
        raw2 = [_make_comment("1000", "2回目")]
        resp1 = _comments_response(raw1)
        resp2 = _comments_response(raw2)

        source, session = self._connected_source([resp1, resp2])
        source.fetch()
        source.fetch()

        # 2回目の fetch リクエストに slice_id が含まれている
        fetch_call_2 = session.calls[2]  # calls[0]=connect, [1]=1回目fetch, [2]=2回目fetch
        assert fetch_call_2["params"].get("slice_id") == "999"

    def test_fetch_boundary_comment_not_duplicated(self) -> None:
        """slice_id の境界再送(ID以降=境界を含む)で前回の最新コメントが重複しない。"""
        raw1 = [
            _make_comment("200", "1回目の最新"),
            _make_comment("100", "1回目の古い方"),
        ]
        # API は slice_id のコメント自身も再送してくる
        raw2 = [
            _make_comment("300", "2回目の新着"),
            _make_comment("200", "1回目の最新"),
        ]
        source, _ = self._connected_source([_comments_response(raw1), _comments_response(raw2)])

        first = source.fetch()
        second = source.fetch()

        assert [c.id for c in first] == ["100", "200"]
        # 2回目は新着のみが返り、境界の 200 は重複しない
        assert [c.id for c in second] == ["300"]

    def test_fetch_no_new_comments_returns_empty(self) -> None:
        """新着がない間、境界コメントだけの再送が続いても空リストを返す。"""
        raw1 = [_make_comment("200", "最新")]
        raw2 = [_make_comment("200", "最新")]
        raw3 = [_make_comment("200", "最新")]
        source, _ = self._connected_source(
            [_comments_response(raw1), _comments_response(raw2), _comments_response(raw3)]
        )

        assert len(source.fetch()) == 1
        assert source.fetch() == []
        assert source.fetch() == []

    def test_seen_ids_bounded(self) -> None:
        """返却済み ID の記録が上限件数を超えて増えないことを確認する。"""
        from comment_analyzer.sources.twitcasting import _SEEN_IDS_MAX

        source, _ = self._connected_source([])
        for i in range(_SEEN_IDS_MAX + 50):
            source._remember_id(str(i))

        assert len(source._seen_ids) == _SEEN_IDS_MAX
        assert len(source._seen_order) == _SEEN_IDS_MAX
        # 直近の ID は覚えていて、最古の ID は捨てられている
        assert str(_SEEN_IDS_MAX + 49) in source._seen_ids
        assert "0" not in source._seen_ids

    def test_fetch_empty_response_slice_id_unchanged(self) -> None:
        """空レスポンスで slice_id が維持されることを確認する。"""
        raw1 = [_make_comment("500", "コメント")]
        resp1 = _comments_response(raw1)
        resp2 = _comments_response([])  # 空レスポンス

        source, _ = self._connected_source([resp1, resp2])
        source.fetch()
        assert source._slice_id == "500"

        source.fetch()
        # 空レスポンスでも slice_id は変わらない
        assert source._slice_id == "500"

    def test_fetch_skips_items_without_message(self) -> None:
        """message が無いアイテムをスキップする。"""
        raw = [
            {"id": "no_msg", "from_user": {"id": "u1", "name": "誰か"}, "created": 1000},
            _make_comment("ok_msg", "有効なコメント"),
        ]
        source, _ = self._connected_source([_comments_response(raw)])
        comments = source.fetch()

        assert len(comments) == 1
        assert comments[0].id == "ok_msg"

    def test_fetch_skips_items_with_empty_message(self) -> None:
        """message が空文字のアイテムをスキップする。"""
        raw = [
            _make_comment("empty", ""),
            _make_comment("ok", "有効"),
        ]
        source, _ = self._connected_source([_comments_response(raw)])
        comments = source.fetch()

        assert len(comments) == 1
        assert comments[0].id == "ok"

    def test_fetch_from_user_missing_fallback(self) -> None:
        """from_user が欠落している場合、author_id/author_name を空文字にする。"""
        raw = [
            {
                "id": "789",
                "message": "コメント",
                "created": 1000000,
                # from_user なし
            }
        ]
        source, _ = self._connected_source([_comments_response(raw)])
        comments = source.fetch()

        assert len(comments) == 1
        assert comments[0].author_id == ""
        assert comments[0].author_name == ""

    def test_fetch_404_movie_ended(self) -> None:
        """HTTP 404 で「配信が見つかりません(終了した可能性があります)」エラーを送出する。"""
        source, _ = self._connected_source([_api_error_response(404, 404)])
        with pytest.raises(CommentSourceError, match="配信が見つかりません"):
            source.fetch()

    def test_fetch_401_invalid_credentials(self) -> None:
        """HTTP 401 で「ClientID または ClientSecret が無効です」エラーを送出する。"""
        source, _ = self._connected_source([_api_error_response(401, 1000)])
        with pytest.raises(CommentSourceError, match="ClientID または ClientSecret が無効です"):
            source.fetch()

    def test_fetch_403_rate_limit(self) -> None:
        """HTTP 403 かつ error.code==2000 で「レートリミット」エラーを送出する。"""
        source, _ = self._connected_source([_api_error_response(403, 2000)])
        with pytest.raises(CommentSourceError, match="レートリミット"):
            source.fetch()

    def test_fetch_network_error(self) -> None:
        """fetch() 中のネットワーク例外を CommentSourceError に変換する。"""
        import requests as req

        class _PartialErrorSession:
            """connect は成功するが fetch でネットワークエラーになるセッション。"""

            def __init__(self) -> None:
                self._call_count = 0

            def get(self, url: str, params=None, headers=None, timeout=10):
                self._call_count += 1
                if self._call_count == 1:
                    return _current_live_response(_VALID_MOVIE_ID)
                raise req.RequestException("タイムアウト")

        source = TwitCastingCommentSource(
            "MY_CLIENT_ID", "MY_CLIENT_SECRET", _VALID_USER_ID, session=_PartialErrorSession()
        )
        source.connect()
        with pytest.raises(CommentSourceError, match="ネットワークエラー"):
            source.fetch()

    def test_fetch_limit_param_sent(self) -> None:
        """fetch リクエストの limit が 25 以下であることを確認する。

        TwitCasting API はドキュメント上 limit 最大 50 だが、実際には 26 以上を
        指定すると HTTP 200 のまま空の comments を返し、取得が止まる(2026-07 実測)。
        """
        source, session = self._connected_source([_comments_response([])])
        source.fetch()

        fetch_call = session.calls[1]
        assert 1 <= fetch_call["params"]["limit"] <= 25

    def test_fetch_no_slice_id_on_first_call(self) -> None:
        """初回の fetch に slice_id が含まれないことを確認する。"""
        source, session = self._connected_source([_comments_response([])])
        source.fetch()

        fetch_call = session.calls[1]
        assert "slice_id" not in fetch_call["params"]


# ---------------------------------------------------------------------------
# poll_interval のテスト
# ---------------------------------------------------------------------------


class TestPollInterval:
    """poll_interval プロパティのテスト群。"""

    def test_poll_interval_is_5_seconds(self) -> None:
        """poll_interval が固定値 5.0 秒を返す。"""
        session = _FakeSession([])
        source = TwitCastingCommentSource(
            "MY_CLIENT_ID", "MY_CLIENT_SECRET", _VALID_USER_ID, session=session
        )
        assert source.poll_interval == 5.0

    def test_poll_interval_unchanged_after_fetch(self) -> None:
        """fetch 後も poll_interval が 5.0 秒のままであることを確認する。"""
        connect_resp = _current_live_response(_VALID_MOVIE_ID)
        fetch_resp = _comments_response([_make_comment("1", "テスト")])
        session = _FakeSession([connect_resp, fetch_resp])
        source = TwitCastingCommentSource(
            "MY_CLIENT_ID", "MY_CLIENT_SECRET", _VALID_USER_ID, session=session
        )
        source.connect()
        source.fetch()

        assert source.poll_interval == 5.0
