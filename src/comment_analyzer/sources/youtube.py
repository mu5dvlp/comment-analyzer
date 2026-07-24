"""YouTube ライブチャットのコメント取得実装。

YouTube Data API v3 を直接 REST 呼び出しして取得する。
google-api-python-client には依存しない。
"""

from __future__ import annotations

import re
from datetime import datetime
from urllib.parse import parse_qs, urlparse

import requests

from comment_analyzer.domain.interfaces import CommentSource, CommentSourceError
from comment_analyzer.domain.models import Comment

# YouTube Data API v3 のベース URL
_YT_API_BASE = "https://www.googleapis.com/youtube/v3"

# 素の動画 ID として認められる正規表現(11文字の英数字・-・_)
_VIDEO_ID_RE = re.compile(r"^[A-Za-z0-9_\-]{11}$")


def parse_video_id(url: str) -> str:
    """YouTube の URL または動画 ID から動画 ID を取り出す。

    対応フォーマット:
    - https://www.youtube.com/watch?v=VIDEOID (他クエリ混在も可)
    - https://youtu.be/VIDEOID
    - https://www.youtube.com/live/VIDEOID (クエリ付きも可)
    - 素の動画 ID (11文字の英数字・-・_)

    解釈できない場合は CommentSourceError を送出する。
    """
    stripped = url.strip()

    # 素の動画 ID かどうかを先にチェック
    if _VIDEO_ID_RE.match(stripped):
        return stripped

    try:
        parsed = urlparse(stripped)
    except Exception as exc:
        raise CommentSourceError(f"URLの解析に失敗しました: {url}") from exc

    hostname = parsed.hostname or ""

    # youtu.be/VIDEOID 形式
    if hostname == "youtu.be":
        video_id = parsed.path.lstrip("/").split("/")[0]
        if _VIDEO_ID_RE.match(video_id):
            return video_id

    # youtube.com/watch?v=VIDEOID 形式
    if hostname in ("www.youtube.com", "youtube.com", "m.youtube.com"):
        path = parsed.path.rstrip("/")

        if path == "/watch":
            qs = parse_qs(parsed.query)
            ids = qs.get("v", [])
            if ids and _VIDEO_ID_RE.match(ids[0]):
                return ids[0]

        # youtube.com/live/VIDEOID 形式
        if path.startswith("/live/"):
            video_id = path[len("/live/") :].split("/")[0]
            if _VIDEO_ID_RE.match(video_id):
                return video_id

    raise CommentSourceError(
        f"YouTube の動画 ID を取得できませんでした。URL または動画 ID を確認してください: {url}"
    )


def _raise_for_api_error(response: requests.Response) -> None:
    """API レスポンスの HTTP エラーを日本語の CommentSourceError に変換する。"""
    if response.status_code == 200:
        return

    # エラー理由を JSON から取り出す試み
    reason: str = ""
    try:
        body = response.json()
        errors = body.get("error", {}).get("errors", [])
        if errors:
            reason = errors[0].get("reason", "")
    except Exception:
        pass

    if response.status_code == 400 and reason == "keyInvalid":
        raise CommentSourceError("APIキーが無効です")

    if response.status_code == 403:
        if reason == "quotaExceeded":
            raise CommentSourceError("APIの利用上限(クォータ)を超えました")
        if reason in ("liveChatEnded", "liveChatNotFound"):
            raise CommentSourceError("配信(チャット)が終了しました")

    if response.status_code == 404 and reason in ("liveChatEnded", "liveChatNotFound"):
        raise CommentSourceError("配信(チャット)が終了しました")

    # その他のエラー
    raise CommentSourceError(f"YouTube API からエラーが返されました (HTTP {response.status_code})")


class YouTubeCommentSource(CommentSource):
    """YouTube ライブチャットのコメントを YouTube Data API v3 で取得するソース。

    コンストラクタ引数:
        api_key: YouTube Data API v3 の API キー
        url:     YouTube 動画の URL または動画 ID
        session: テスト用に差し替え可能な requests.Session
                 (None の場合は内部で新規生成する)
    """

    def __init__(
        self,
        api_key: str,
        url: str,
        session: requests.Session | None = None,
    ) -> None:
        self._api_key = api_key
        self._video_id = parse_video_id(url)
        self._session = session if session is not None else requests.Session()

        # connect() 後に設定される値
        self._live_chat_id: str | None = None

        # fetch() 後に更新される値
        self._next_page_token: str | None = None
        self._polling_interval_ms: float | None = None

    # ------------------------------------------------------------------
    # CommentSource の実装
    # ------------------------------------------------------------------

    def connect(self) -> None:
        """YouTube Data API v3 で動画情報を取得し、ライブチャット ID を確認する。

        - 動画が見つからない場合、またはチャットが無効な場合は CommentSourceError を送出。
        """
        endpoint = f"{_YT_API_BASE}/videos"
        params = {
            "part": "liveStreamingDetails",
            "id": self._video_id,
            "key": self._api_key,
        }
        try:
            response = self._session.get(endpoint, params=params, timeout=10)
        except requests.RequestException as exc:
            raise CommentSourceError(f"ネットワークエラー: {exc}") from exc

        _raise_for_api_error(response)

        data = response.json()
        items = data.get("items", [])
        if not items:
            raise CommentSourceError("動画が見つかりません")

        live_details = items[0].get("liveStreamingDetails", {})
        chat_id = live_details.get("activeLiveChatId")
        if not chat_id:
            raise CommentSourceError("ライブ配信中ではないか、チャットが無効です")

        self._live_chat_id = chat_id

    def fetch(self) -> list[Comment]:
        """ライブチャットから新着コメントを取得して返す。

        connect() を呼び出す前に使うと CommentSourceError を送出する。
        """
        if self._live_chat_id is None:
            raise CommentSourceError("connect() を先に呼び出してください")

        endpoint = f"{_YT_API_BASE}/liveChat/messages"
        params: dict[str, str | int] = {
            "liveChatId": self._live_chat_id,
            "part": "snippet,authorDetails",
            "maxResults": 200,
            "key": self._api_key,
        }
        if self._next_page_token:
            params["pageToken"] = self._next_page_token

        try:
            response = self._session.get(endpoint, params=params, timeout=10)
        except requests.RequestException as exc:
            raise CommentSourceError(f"ネットワークエラー: {exc}") from exc

        _raise_for_api_error(response)

        data = response.json()

        # ポーリング間隔を更新
        polling_ms = data.get("pollingIntervalMillis")
        if polling_ms is not None:
            self._polling_interval_ms = float(polling_ms)

        # 次ページトークンを更新
        self._next_page_token = data.get("nextPageToken")

        comments: list[Comment] = []
        for item in data.get("items", []):
            snippet = item.get("snippet", {})
            author_details = item.get("authorDetails", {})

            text = snippet.get("displayMessage")
            if not text:
                # displayMessage が無いアイテムはスキップ
                continue

            raw_published = snippet.get("publishedAt", "")
            # 末尾の Z を +00:00 に変換して fromisoformat で解析
            if raw_published.endswith("Z"):
                raw_published = raw_published[:-1] + "+00:00"
            published_at = datetime.fromisoformat(raw_published)

            comments.append(
                Comment(
                    id=item["id"],
                    text=text,
                    published_at=published_at,
                    author_id=author_details.get("channelId", ""),
                    author_name=author_details.get("displayName", ""),
                )
            )

        return comments

    @property
    def poll_interval(self) -> float:
        """YouTube API が指定するポーリング間隔(秒)。最低 1.0 秒、未取得時は 5.0 秒。"""
        if self._polling_interval_ms is None:
            return 5.0
        return max(1.0, self._polling_interval_ms / 1000.0)
