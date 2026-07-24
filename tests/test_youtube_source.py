"""YouTubeCommentSource と parse_video_id のテスト。

実ネットワークアクセスは禁止。requests.Session を模したスタブを注入して検証する。
"""

from __future__ import annotations

from datetime import datetime, timezone

import pytest

from comment_analyzer.domain.interfaces import CommentSourceError
from comment_analyzer.sources.youtube import YouTubeCommentSource, parse_video_id

# テスト用の固定動画 ID (11文字)
_VALID_ID = "dQw4w9WgXcY"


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

    呼び出された URL とパラメータを記録し、
    あらかじめ登録されたレスポンスを返す。
    """

    def __init__(self, responses: list[_FakeResponse]) -> None:
        # FIFO でレスポンスを返す
        self._responses = list(responses)
        self.calls: list[dict] = []

    def get(self, url: str, params: dict | None = None, timeout: int = 10) -> _FakeResponse:
        self.calls.append({"url": url, "params": params or {}, "timeout": timeout})
        return self._responses.pop(0)


# ---------------------------------------------------------------------------
# テスト用レスポンスのファクトリ
# ---------------------------------------------------------------------------


def _videos_response(chat_id: str | None = "chatId123") -> _FakeResponse:
    """videos エンドポイントの成功レスポンスを生成する。"""
    live_details: dict = {}
    if chat_id is not None:
        live_details["activeLiveChatId"] = chat_id
    return _FakeResponse(
        200,
        {
            "items": [
                {
                    "id": _VALID_ID,
                    "liveStreamingDetails": live_details,
                }
            ]
        },
    )


def _videos_empty_response() -> _FakeResponse:
    """動画が見つからない(items が空)レスポンスを生成する。"""
    return _FakeResponse(200, {"items": []})


def _chat_messages_response(
    items: list[dict],
    polling_ms: int = 3000,
    next_page_token: str | None = "token_next",
) -> _FakeResponse:
    """liveChat/messages エンドポイントの成功レスポンスを生成する。"""
    body: dict = {
        "pollingIntervalMillis": polling_ms,
        "items": items,
    }
    if next_page_token:
        body["nextPageToken"] = next_page_token
    return _FakeResponse(200, body)


def _make_chat_item(
    item_id: str,
    text: str,
    published_at: str = "2026-07-25T10:00:00Z",
    channel_id: str = "UCuser1",
    display_name: str = "テストユーザー",
) -> dict:
    """ライブチャットのアイテム dict を生成する。"""
    return {
        "id": item_id,
        "snippet": {
            "displayMessage": text,
            "publishedAt": published_at,
        },
        "authorDetails": {
            "channelId": channel_id,
            "displayName": display_name,
        },
    }


def _api_error_response(status_code: int, reason: str) -> _FakeResponse:
    """API エラーレスポンスを生成する。"""
    return _FakeResponse(
        status_code,
        {
            "error": {
                "code": status_code,
                "errors": [{"reason": reason}],
            }
        },
    )


# ---------------------------------------------------------------------------
# parse_video_id のテスト
# ---------------------------------------------------------------------------


class TestParseVideoId:
    """parse_video_id 関数のテスト群。"""

    def test_watch_url(self) -> None:
        """youtube.com/watch?v= 形式を解析できる。"""
        assert parse_video_id(f"https://www.youtube.com/watch?v={_VALID_ID}") == _VALID_ID

    def test_watch_url_with_extra_params(self) -> None:
        """クエリパラメータが混在した watch URL を解析できる。"""
        url = f"https://www.youtube.com/watch?v={_VALID_ID}&t=42s&list=PLxxx"
        assert parse_video_id(url) == _VALID_ID

    def test_short_url(self) -> None:
        """youtu.be/VIDEOID 形式を解析できる。"""
        assert parse_video_id(f"https://youtu.be/{_VALID_ID}") == _VALID_ID

    def test_live_url(self) -> None:
        """youtube.com/live/VIDEOID 形式を解析できる。"""
        assert parse_video_id(f"https://www.youtube.com/live/{_VALID_ID}") == _VALID_ID

    def test_live_url_with_query(self) -> None:
        """クエリ付きの live URL を解析できる。"""
        assert parse_video_id(f"https://www.youtube.com/live/{_VALID_ID}?si=abc") == _VALID_ID

    def test_plain_video_id(self) -> None:
        """素の動画 ID (11文字) をそのまま返す。"""
        assert parse_video_id(_VALID_ID) == _VALID_ID

    def test_invalid_url_raises(self) -> None:
        """解釈できない URL で CommentSourceError を送出する。"""
        with pytest.raises(CommentSourceError):
            parse_video_id("https://www.example.com/not-youtube")

    def test_invalid_short_id_raises(self) -> None:
        """11文字未満の文字列は動画 ID と見なさずエラーを送出する。"""
        with pytest.raises(CommentSourceError):
            parse_video_id("tooshort")

    def test_empty_string_raises(self) -> None:
        """空文字列で CommentSourceError を送出する。"""
        with pytest.raises(CommentSourceError):
            parse_video_id("")


# ---------------------------------------------------------------------------
# YouTubeCommentSource.connect() のテスト
# ---------------------------------------------------------------------------


class TestConnect:
    """connect() メソッドのテスト群。"""

    def test_connect_success(self) -> None:
        """正常な接続でライブチャット ID が保持される。"""
        session = _FakeSession([_videos_response("chatId123")])
        source = YouTubeCommentSource("MY_KEY", _VALID_ID, session=session)
        source.connect()

        assert source._live_chat_id == "chatId123"
        # API キーとビデオ ID がリクエストに含まれているか確認
        call = session.calls[0]
        assert call["params"]["key"] == "MY_KEY"
        assert call["params"]["id"] == _VALID_ID
        assert call["timeout"] == 10

    def test_connect_video_not_found(self) -> None:
        """items が空のとき「動画が見つかりません」エラーを送出する。"""
        session = _FakeSession([_videos_empty_response()])
        source = YouTubeCommentSource("MY_KEY", _VALID_ID, session=session)
        with pytest.raises(CommentSourceError, match="動画が見つかりません"):
            source.connect()

    def test_connect_not_live(self) -> None:
        """activeLiveChatId が無いとき「ライブ配信中ではないか」エラーを送出する。"""
        session = _FakeSession([_videos_response(chat_id=None)])
        source = YouTubeCommentSource("MY_KEY", _VALID_ID, session=session)
        with pytest.raises(CommentSourceError, match="ライブ配信中ではないか"):
            source.connect()

    def test_connect_invalid_key(self) -> None:
        """HTTP 400 / keyInvalid で「APIキーが無効です」エラーを送出する。"""
        session = _FakeSession([_api_error_response(400, "keyInvalid")])
        source = YouTubeCommentSource("BAD_KEY", _VALID_ID, session=session)
        with pytest.raises(CommentSourceError, match="APIキーが無効です"):
            source.connect()

    def test_connect_quota_exceeded(self) -> None:
        """HTTP 403 / quotaExceeded で「クォータ」エラーを送出する。"""
        session = _FakeSession([_api_error_response(403, "quotaExceeded")])
        source = YouTubeCommentSource("MY_KEY", _VALID_ID, session=session)
        with pytest.raises(CommentSourceError, match="クォータ"):
            source.connect()

    def test_connect_network_error(self) -> None:
        """ネットワーク例外を CommentSourceError に変換する。"""
        import requests as req

        class _ErrorSession:
            def get(self, url: str, params=None, timeout=10):
                raise req.RequestException("接続タイムアウト")

        source = YouTubeCommentSource("MY_KEY", _VALID_ID, session=_ErrorSession())
        with pytest.raises(CommentSourceError, match="ネットワークエラー"):
            source.connect()


# ---------------------------------------------------------------------------
# YouTubeCommentSource.fetch() のテスト
# ---------------------------------------------------------------------------


class TestFetch:
    """fetch() メソッドのテスト群。"""

    def _connected_source(
        self, fetch_responses: list[_FakeResponse]
    ) -> tuple[YouTubeCommentSource, _FakeSession]:
        """connect 済みのソースを返すヘルパー。"""
        connect_resp = _videos_response("chatId123")
        session = _FakeSession([connect_resp, *fetch_responses])
        source = YouTubeCommentSource("MY_KEY", _VALID_ID, session=session)
        source.connect()
        return source, session

    def test_fetch_comments_built_correctly(self) -> None:
        """コメントのフィールドが正しく構築される。"""
        items = [
            _make_chat_item(
                "msg001",
                "こんにちは",
                published_at="2026-07-25T10:00:00Z",
                channel_id="UCabc",
                display_name="テストさん",
            )
        ]
        source, _ = self._connected_source([_chat_messages_response(items)])
        comments = source.fetch()

        assert len(comments) == 1
        c = comments[0]
        assert c.id == "msg001"
        assert c.text == "こんにちは"
        assert c.author_id == "UCabc"
        assert c.author_name == "テストさん"
        assert c.published_at == datetime(2026, 7, 25, 10, 0, 0, tzinfo=timezone.utc)

    def test_fetch_skips_items_without_display_message(self) -> None:
        """displayMessage が無いアイテムをスキップする。"""
        items = [
            {
                "id": "msg_no_text",
                "snippet": {"publishedAt": "2026-07-25T10:00:00Z"},
                "authorDetails": {"channelId": "UCabc", "displayName": "誰か"},
            },
            _make_chat_item("msg_ok", "有効なコメント"),
        ]
        source, _ = self._connected_source([_chat_messages_response(items)])
        comments = source.fetch()

        assert len(comments) == 1
        assert comments[0].id == "msg_ok"

    def test_fetch_page_token_passed_on_second_call(self) -> None:
        """2回目の fetch に nextPageToken が付与される。"""
        items1 = [_make_chat_item("msg001", "一回目")]
        items2 = [_make_chat_item("msg002", "二回目")]
        resp1 = _chat_messages_response(items1, next_page_token="TOKEN_A")
        resp2 = _chat_messages_response(items2, next_page_token=None)

        source, session = self._connected_source([resp1, resp2])
        source.fetch()
        source.fetch()

        # 2回目の fetch リクエストに pageToken が含まれている
        fetch_call_2 = session.calls[2]  # calls[0]=connect, [1]=1回目fetch, [2]=2回目fetch
        assert fetch_call_2["params"]["pageToken"] == "TOKEN_A"

    def test_poll_interval_from_polling_interval_millis(self) -> None:
        """pollingIntervalMillis から poll_interval が正しく計算される。"""
        items = [_make_chat_item("msg001", "テスト")]
        source, _ = self._connected_source([_chat_messages_response(items, polling_ms=4000)])
        source.fetch()

        assert source.poll_interval == 4.0

    def test_poll_interval_minimum_1_second(self) -> None:
        """pollingIntervalMillis が 1000 未満でも poll_interval は最低 1.0 秒。"""
        items = [_make_chat_item("msg001", "テスト")]
        source, _ = self._connected_source([_chat_messages_response(items, polling_ms=500)])
        source.fetch()

        assert source.poll_interval == 1.0

    def test_poll_interval_default_before_fetch(self) -> None:
        """fetch() 前は poll_interval のデフォルト値 5.0 が返る。"""
        session = _FakeSession([_videos_response("chatId123")])
        source = YouTubeCommentSource("MY_KEY", _VALID_ID, session=session)
        source.connect()

        assert source.poll_interval == 5.0

    def test_fetch_live_chat_ended(self) -> None:
        """HTTP 403 / liveChatEnded で「配信(チャット)が終了しました」エラーを送出する。"""
        source, _ = self._connected_source([_api_error_response(403, "liveChatEnded")])
        with pytest.raises(CommentSourceError, match="終了しました"):
            source.fetch()

    def test_fetch_live_chat_not_found(self) -> None:
        """HTTP 404 / liveChatNotFound で「配信(チャット)が終了しました」エラーを送出する。"""
        source, _ = self._connected_source([_api_error_response(404, "liveChatNotFound")])
        with pytest.raises(CommentSourceError, match="終了しました"):
            source.fetch()

    def test_fetch_network_error(self) -> None:
        """fetch() 中のネットワーク例外を CommentSourceError に変換する。"""
        import requests as req

        class _PartialErrorSession:
            """connect は成功するが fetch でネットワークエラーになるセッション。"""

            def __init__(self) -> None:
                self._call_count = 0

            def get(self, url: str, params=None, timeout=10):
                self._call_count += 1
                if self._call_count == 1:
                    # connect() の呼び出し
                    return _videos_response("chatId123")
                raise req.RequestException("タイムアウト")

        source = YouTubeCommentSource("MY_KEY", _VALID_ID, session=_PartialErrorSession())
        source.connect()
        with pytest.raises(CommentSourceError, match="ネットワークエラー"):
            source.fetch()

    def test_fetch_published_at_utc_offset(self) -> None:
        """publishedAt の末尾 Z が正しく +00:00 に変換される。"""
        items = [_make_chat_item("msg001", "テスト", published_at="2026-01-15T08:30:00Z")]
        source, _ = self._connected_source([_chat_messages_response(items)])
        comments = source.fetch()

        assert comments[0].published_at.tzinfo is not None
        assert comments[0].published_at == datetime(2026, 1, 15, 8, 30, 0, tzinfo=timezone.utc)
