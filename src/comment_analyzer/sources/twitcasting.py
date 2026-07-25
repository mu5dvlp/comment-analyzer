"""ツイキャス(TwitCasting)のライブコメント取得実装。

TwitCasting API v2 を直接 REST 呼び出しして取得する。
アプリ単位認証(Basic 認証)を使用するため、ユーザーの OAuth は不要。
"""

from __future__ import annotations

import base64
import re
from collections import deque
from datetime import datetime, timezone
from urllib.parse import urlparse

import requests

from comment_analyzer.domain.interfaces import CommentSource, CommentSourceError
from comment_analyzer.domain.models import Comment

# TwitCasting API v2 のベース URL
_TC_API_BASE = "https://apiv2.twitcasting.tv"

# TwitCasting API バージョン
_API_VERSION = "2.0"

# ポーリング間隔(秒)。レートリミット 60回/60秒 に対して十分安全な値
_POLL_INTERVAL_SECONDS = 5.0

# 1回の取得件数。API ドキュメント上の最大は 50 だが、実際には 26 以上を指定すると
# エラーではなく HTTP 200 + 空の comments が返ってくる(2026-07 実測)。
# 空応答だと slice_id が進まず取得が止まるため、安全側の 20 に抑える
_FETCH_LIMIT = 20

# 返却済みコメント ID を記録する件数。slice_id は「その ID 以降(境界を含む)」の
# 仕様のため前回の最新コメントが毎回再送される。重複窓は最大でも limit(50)件
# なので、この件数を覚えておけば十分に重複を排除できる
_SEEN_IDS_MAX = 200

# 素のユーザー ID として認められる正規表現
# ツイキャスの ID は英数字・アンダースコアで、キャスアカウントは c: プレフィックス付き
_USER_ID_RE = re.compile(r"^(?:c:|g:)?[A-Za-z0-9_]{1,20}$")

# ツイキャスで認められるホスト名
_TWITCASTING_HOSTS = {"twitcasting.tv", "www.twitcasting.tv", "ssl.twitcasting.tv"}


def parse_user_id(url: str) -> str:
    """ツイキャスの URL またはユーザー ID からユーザー ID を取り出す。

    対応フォーマット:
    - https://twitcasting.tv/USERID
    - https://twitcasting.tv/USERID/movie/123456 (末尾パス付きも可)
    - www.twitcasting.tv / ssl.twitcasting.tv のホスト名も受け入れる
    - 素のユーザー ID (英数字・アンダースコア・c:/g: プレフィックス)

    解釈できない場合は CommentSourceError を送出する。
    """
    stripped = url.strip()

    # 素のユーザー ID かどうかを先にチェック
    if _USER_ID_RE.match(stripped):
        return stripped

    try:
        parsed = urlparse(stripped)
    except Exception as exc:
        raise CommentSourceError(f"URLの解析に失敗しました: {url}") from exc

    hostname = parsed.hostname or ""

    if hostname in _TWITCASTING_HOSTS:
        # 最初のパスセグメントをユーザー ID として採用
        # 例: /USERID または /USERID/movie/123456
        path_segment = parsed.path.lstrip("/").split("/")[0]
        if path_segment and _USER_ID_RE.match(path_segment):
            return path_segment

    raise CommentSourceError(
        f"ツイキャスのユーザー ID を取得できませんでした。"
        f"URL またはユーザー ID を確認してください: {url}"
    )


class TwitCastingCommentSource(CommentSource):
    """ツイキャスのライブコメントを TwitCasting API v2 で取得するソース。

    コンストラクタ引数:
        client_id:     TwitCasting API の ClientID
        client_secret: TwitCasting API の ClientSecret
        url:           ツイキャスのユーザー URL またはユーザー ID
        session:       テスト用に差し替え可能な requests.Session
                       (None の場合は内部で新規生成する)
    """

    def __init__(
        self,
        client_id: str,
        client_secret: str,
        url: str,
        session: requests.Session | None = None,
    ) -> None:
        self._user_id = parse_user_id(url)
        self._session = session if session is not None else requests.Session()

        # Basic 認証ヘッダーを構築する
        credentials = f"{client_id}:{client_secret}"
        encoded = base64.b64encode(credentials.encode()).decode()
        self._headers = {
            "Accept": "application/json",
            "X-Api-Version": _API_VERSION,
            "Authorization": f"Basic {encoded}",
        }

        # connect() 後に設定される値
        self._movie_id: str | None = None

        # fetch() 後に更新される値
        self._slice_id: str | None = None

        # 返却済みコメント ID(重複排除用)。挿入順を deque で管理し古いものから捨てる
        self._seen_ids: set[str] = set()
        self._seen_order: deque[str] = deque()

    # ------------------------------------------------------------------
    # CommentSource の実装
    # ------------------------------------------------------------------

    def connect(self) -> None:
        """TwitCasting API v2 でユーザーの現在のライブ配信情報を取得する。

        - 配信が見つからない場合や認証エラーの場合は CommentSourceError を送出。
        """
        endpoint = f"{_TC_API_BASE}/users/{self._user_id}/current_live"
        try:
            response = self._session.get(endpoint, headers=self._headers, timeout=10)
        except requests.RequestException as exc:
            raise CommentSourceError(f"ネットワークエラー: {exc}") from exc

        self._raise_for_api_error(response, context="connect")

        data = response.json()
        movie = data.get("movie", {})
        movie_id = movie.get("id")
        if not movie_id:
            raise CommentSourceError("配信情報を取得できませんでした")

        self._movie_id = movie_id

    def fetch(self) -> list[Comment]:
        """ライブコメントから新着コメントを取得して返す。

        connect() を呼び出す前に使うと CommentSourceError を送出する。
        レスポンスは新しい順(降順)のため、時系列順(古い順)に反転して返す。
        slice_id の境界コメントが再送されても二重にならないよう、
        返却済み ID を記録して重複を取り除く。
        """
        if self._movie_id is None:
            raise CommentSourceError("connect() を先に呼び出してください")

        endpoint = f"{_TC_API_BASE}/movies/{self._movie_id}/comments"
        params: dict[str, str | int] = {"limit": _FETCH_LIMIT}
        if self._slice_id is not None:
            params["slice_id"] = self._slice_id

        try:
            response = self._session.get(endpoint, params=params, headers=self._headers, timeout=10)
        except requests.RequestException as exc:
            raise CommentSourceError(f"ネットワークエラー: {exc}") from exc

        self._raise_for_api_error(response, context="fetch")

        data = response.json()
        raw_comments: list[dict] = data.get("comments", [])

        if raw_comments:
            # 反転前の先頭(= 最新のコメント)の id で slice_id を更新する
            self._slice_id = str(raw_comments[0]["id"])

        # API レスポンスは降順(新しい順)なので昇順(古い順)に反転する
        comments: list[Comment] = []
        for item in reversed(raw_comments):
            comment_id = str(item["id"])
            if comment_id in self._seen_ids:
                # slice_id の境界再送などで返却済みのコメントはスキップ
                continue
            self._remember_id(comment_id)

            message = item.get("message")
            if not message:
                # message が無い、または空のアイテムはスキップ
                continue

            from_user = item.get("from_user") or {}
            author_id = from_user.get("id", "")
            author_name = from_user.get("name", "")

            published_at = datetime.fromtimestamp(item["created"], tz=timezone.utc)

            comments.append(
                Comment(
                    id=comment_id,
                    text=message,
                    published_at=published_at,
                    author_id=author_id,
                    author_name=author_name,
                )
            )

        return comments

    @property
    def poll_interval(self) -> float:
        """ポーリング間隔(秒)。レートリミットを考慮して固定値を返す。"""
        return _POLL_INTERVAL_SECONDS

    # ------------------------------------------------------------------
    # 内部ヘルパー
    # ------------------------------------------------------------------

    def _remember_id(self, comment_id: str) -> None:
        """返却済みコメント ID を記録する。上限を超えたら古いものから捨てる。"""
        if len(self._seen_order) >= _SEEN_IDS_MAX:
            oldest = self._seen_order.popleft()
            self._seen_ids.discard(oldest)
        self._seen_order.append(comment_id)
        self._seen_ids.add(comment_id)

    def _raise_for_api_error(self, response: requests.Response, context: str) -> None:
        """API レスポンスの HTTP エラーを日本語の CommentSourceError に変換する。

        context は "connect" または "fetch" を指定する。
        """
        if response.status_code == 200:
            return

        # エラーコードを JSON から取り出す試み
        error_code: int | None = None
        try:
            body = response.json()
            error_code = body.get("error", {}).get("code")
        except Exception:
            pass

        if response.status_code == 404:
            if context == "fetch":
                raise CommentSourceError("配信が見つかりません(終了した可能性があります)")
            raise CommentSourceError("配信中ではありません(ライブ配信が見つかりません)")

        if response.status_code == 401:
            raise CommentSourceError("ClientID または ClientSecret が無効です")

        if response.status_code == 403 and error_code == 2000:
            raise CommentSourceError("APIの利用上限(レートリミット)を超えました")

        raise CommentSourceError(
            f"ツイキャス API からエラーが返されました (HTTP {response.status_code})"
        )
