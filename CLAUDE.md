# CLAUDE.md

ライブ配信コメントをリアルタイム取得してポジ/ネガ判定・可視化するPySide6製GUIツール。
ユーザー向けの説明は README.md、モジュール単位の詳細設計は src/comment_analyzer/CLAUDE.md を参照。

## コマンド

```bash
make setup        # uv sync (.venv 作成)
make run          # GUI起動 (uv run comment-analyzer)
make test         # uv run pytest
make lint         # uv run ruff check + format --check
make format       # uv run ruff format + check --fix
make build        # PyInstallerで配布バイナリをビルド (dist/ に出力)
uv run pytest tests/test_nlp_analyzer.py -q   # 単一ファイルのテスト
```

## ブランチ運用 / CI / リリース

- **デフォルトブランチは `develop`**。日常の開発・コミット・pushはすべて develop(または作業ブランチ→develop)へ行う
- **`main` への直接pushは禁止**(GitHubルールセットで強制。オーナーもバイパス不可)。main が動くのは**リリース時に develop→main の Pull Request をマージする時だけ**
- `.github/workflows/ci.yml`: main/develop へのpushとPRで lint・format・pytest(3OSマトリクス)。`uv sync --locked` を使うため **uv.lock を必ずコミットする**こと
- `.github/workflows/release.yml`: `vX.Y.Z` タグのpushで、pyproject.toml の version と一致検証 → 3OSのPyInstallerバイナリをビルド → GitHub Release に添付
- **リリース手順**: develop 上で pyproject.toml と `src/comment_analyzer/__init__.py` の `__version__` を**両方**上げ(ずれは test_version.py が検出)、`CHANGELOG.md` の `[未リリース]` を該当バージョン見出しに繰り下げる → develop→main の PR を作成・マージ → main 上で `git tag vX.Y.Z && git push origin vX.Y.Z`

- パッケージ管理は **uv**(依存追加は `uv add`、pyproject.toml 直編集はしない)
- 依存関係は必ず **.venv** を使用。Python は `.python-version`(3.12)に従う
- GUIの動作確認は `QT_QPA_PLATFORM=offscreen` でヘッドレス起動可能

## アーキテクチャ

src/ レイアウト + レイヤー分割。依存方向は必ず「外側 → domain」の一方向。

| 層 | 場所 | 責務 |
|---|---|---|
| domain | `src/comment_analyzer/domain/` | 共有モデル(frozen dataclass)とインターフェース。他層に依存しない |
| core | `src/comment_analyzer/core/` | 集計(aggregator)・パイプライン(pipeline)。純粋ロジック |
| sources | `src/comment_analyzer/sources/` | CommentSource 実装(YouTube / ツイキャス / デモ) |
| nlp | `src/comment_analyzer/nlp/` | SentimentAnalyzer / KeywordExtractor 実装(Janome + 自作辞書) |
| config | `src/comment_analyzer/config/` | ユーザー設定のJSON永続化(OS標準の設定ディレクトリ) |
| gui | `src/comment_analyzer/gui/` | PySide6 ウィジェット群。具象実装(sources/nlp)を import しない |
| utils | `src/comment_analyzer/utils/` | 日本語フォント探索などOS差異の吸収 |

**重要な設計原則**(初期要件より):

- コメント取得元と言語解析は**インターフェース(domain/interfaces.py)経由のDI**で疎結合にする。具象実装の組み立ては `main.py` の `build_session` ファクトリだけが知る
- **.env やトークンの埋め込みは禁止**。APIキー等はGUIから入力させ、`config/settings.py` でユーザー設定ディレクトリに保存する
- ワーカースレッド → GUIスレッドへは **不変の Snapshot** だけを渡す(スレッド安全性の要)

## 規約

- docstring・コメント・UI文言・エラーメッセージは日本語(CommentSourceError の message はGUIにそのまま表示される)
- lint/format は ruff(line-length=100)。テストは pytest、**実ネットワークアクセス禁止**(セッション注入でスタブ化)
- 依存ライブラリは寛容ライセンス(MIT/Apache/BSD/LGPL)のみ。GPL系は不可(MITで公開予定のため)
- 極性辞書 `nlp/sentiment_dict.json` への追加はオリジナル作成のみ。既存極性辞書からのコピー禁止
- 対応プラットフォームは Windows > macOS > Linux の優先順。OS依存処理は utils に隔離する
- エンドユーザーは非プログラマー想定。GUIでできる操作を増やし、CLI必須の機能を作らない

## エージェント運用

- 計画・設計・契約(インターフェース)定義は上位モデル(Fable等)が行い、実装はSonnet等のサブエージェントに委譲する
- 並列化で効率が見込める場合はサブエージェントを並列起動する。その際、担当ディレクトリを重複させず、共有する型・コンストラクタのシグネチャを事前に固定して指示すること
