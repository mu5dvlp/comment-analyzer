"""エントリポイント。

`comment-analyzer` コマンド(pyproject.toml の scripts 定義)から呼び出される。
具象実装(sources/nlp)の import はここに集約し、GUI モジュールには漏らさない。
"""

from __future__ import annotations

import sys
from pathlib import Path


def main() -> None:
    """アプリケーションを起動する。"""
    # PySide6 の QApplication は他のどの Qt オブジェクトよりも先に生成する必要がある
    from PySide6.QtGui import QIcon
    from PySide6.QtWidgets import QApplication

    app = QApplication(sys.argv)
    app.setApplicationName("Comment Analyzer")

    icon_path = Path(__file__).parent / "assets" / "icon.png"
    if icon_path.exists():
        app.setWindowIcon(QIcon(str(icon_path)))

    # matplotlib を日本語対応フォントで初期化
    from comment_analyzer.utils.fonts import configure_matplotlib_japanese_font

    configure_matplotlib_japanese_font()

    # 設定を読み込む
    from comment_analyzer.config.settings import SOURCE_DEMO, SOURCE_TWITCASTING, AppSettings

    settings = AppSettings.load()

    # ─── build_session ファクトリ ──────────────────────────────────────────
    # GUI は build_session の中身を知らない。
    # 具象実装(sources/nlp)はここだけでインポートする。
    def build_session(s: AppSettings):  # type: ignore[return]
        from comment_analyzer.config.user_dict import load_user_dict
        from comment_analyzer.core.aggregator import CommentAggregator
        from comment_analyzer.core.pipeline import AnalysisSession
        from comment_analyzer.nlp.analyzer import DictionarySentimentAnalyzer
        from comment_analyzer.nlp.keywords import JanomeKeywordExtractor

        analyzer = DictionarySentimentAnalyzer(extra_scores=load_user_dict())
        extractor = JanomeKeywordExtractor()
        aggregator = CommentAggregator()

        if s.source_type == SOURCE_DEMO:
            from comment_analyzer.sources.demo import DemoCommentSource

            source = DemoCommentSource()
        elif s.source_type == SOURCE_TWITCASTING:
            from comment_analyzer.sources.twitcasting import TwitCastingCommentSource

            source = TwitCastingCommentSource(
                client_id=s.twitcasting_client_id,
                client_secret=s.twitcasting_client_secret,
                url=s.stream_url,
            )
        else:
            from comment_analyzer.sources.youtube import YouTubeCommentSource

            source = YouTubeCommentSource(api_key=s.youtube_api_key, url=s.stream_url)

        return AnalysisSession(
            source=source,
            analyzer=analyzer,
            extractor=extractor,
            aggregator=aggregator,
        )

    # ─── メインウィンドウ ──────────────────────────────────────────────────
    # 具象実装(nlp)はここだけでインポートする
    from comment_analyzer.config.user_dict import load_user_dict
    from comment_analyzer.gui.main_window import MainWindow
    from comment_analyzer.nlp.analyzer import build_dict_aware_tokenizer, load_builtin_scores

    # 形態素解析タブの表示も分析と同じ分割になるよう、辞書語を組み込んだトークナイザを使う
    view_tokenizer = build_dict_aware_tokenizer({**load_builtin_scores(), **load_user_dict()})
    window = MainWindow(settings=settings, build_session=build_session, tokenizer=view_tokenizer)
    window.show()

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
