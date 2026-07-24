"""AnalysisWorker — 分析セッションを別スレッドで実行する QThread。

ワーカーはコメント取得・分析のループを担い、
集計スナップショットを snapshot_ready シグナルで GUI スレッドへ渡す。
"""

from __future__ import annotations

import threading
import time

from PySide6.QtCore import QThread, Signal

from comment_analyzer.core.pipeline import AnalysisSession
from comment_analyzer.domain.interfaces import CommentSourceError


class AnalysisWorker(QThread):
    """分析セッションをバックグラウンドスレッドで実行するワーカー。

    使い方:
        worker = AnalysisWorker(session)
        worker.snapshot_ready.connect(on_snapshot)
        worker.error.connect(on_error)
        worker.start()
        # 停止時:
        worker.stop()
        worker.wait()
    """

    # Snapshot オブジェクトを GUI スレッドへ渡すシグナル
    snapshot_ready = Signal(object)
    # エラーメッセージ(日本語)を GUI スレッドへ渡すシグナル
    error = Signal(str)

    def __init__(self, session: AnalysisSession) -> None:
        super().__init__()
        self._session = session
        self._stop_event = threading.Event()

    def run(self) -> None:
        """スレッドのメインループ。start() → poll ループ → stop() まで継続する。"""
        try:
            self._session.start()
        except CommentSourceError as exc:
            self.error.emit(str(exc))
            return

        try:
            while not self._stop_event.is_set():
                try:
                    self._session.poll()
                except CommentSourceError as exc:
                    self.error.emit(str(exc))
                    return

                snapshot = self._session.aggregator.snapshot()
                self.snapshot_ready.emit(snapshot)

                # poll_interval 秒を 0.1 秒刻みで停止要求をチェックしながら待機
                interval = self._session.poll_interval
                elapsed = 0.0
                step = 0.1
                while elapsed < interval and not self._stop_event.is_set():
                    time.sleep(step)
                    elapsed += step
        finally:
            self._session.stop()

    def stop(self) -> None:
        """停止要求を送る。実際の終了は wait() で確認すること。"""
        self._stop_event.set()
        self.requestInterruption()
