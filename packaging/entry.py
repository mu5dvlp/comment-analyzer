"""PyInstaller 用のエントリポイント。

パッケージ外の単一スクリプトとして PyInstaller に渡すためのランチャー。
アプリ本体のロジックは comment_analyzer.main に置くこと。
"""

from comment_analyzer.main import main

if __name__ == "__main__":
    main()
