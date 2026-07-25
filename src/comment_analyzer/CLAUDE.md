# src/comment_analyzer/ 詳細設計

## データフロー

```
CommentSource.fetch()                     ← poll_interval 秒間隔でポーリング
      │ list[Comment]
      ▼
AnalysisSession.poll()  (core/pipeline.py)
      │ ├─ SentimentAnalyzer.analyze(text) → SentimentScore(極性・スコア・根拠語)
      │ └─ KeywordExtractor.extract(text)  → 内容語リスト
      ▼
CommentAggregator.add()  (core/aggregator.py)
      │ ユーザー別分布 / 単語頻度 / 時系列バケット / 直近コメント を更新
      ▼
CommentAggregator.snapshot() → Snapshot(不変)
      │ AnalysisWorker(QThread) が snapshot_ready シグナルで emit
      ▼
MainWindow  →  フィード / SentimentIndexChart / WordNodesView / TimelineChart
```

## スレッドモデル

- 取得・分析・集計はすべて `gui/worker.py` の **AnalysisWorker(QThread)** 内で実行する
- GUIスレッドへは **frozen dataclass の Snapshot** をシグナル経由で渡すだけ。CommentAggregator 自体はスレッド安全ではないため、ワーカースレッド以外から触らないこと
- ワーカーは poll_interval を0.1秒刻みで分割して待機し、停止要求(`stop()`)に即応する
- チャート再描画は2秒、ワードノード再配置は3秒にスロットルしてUI負荷を抑える(main_window.py)。
  MainWindow は最新Snapshotを `_last_snapshot` にキャッシュし、タブ内コントロール変更時は
  ポーリングを待たずに即時再描画する

## モジュール別の役割

### domain/ — 契約(他層に依存しない)
- `models.py`: `Comment` / `SentimentScore` / `AnalyzedComment` / `Token` / `UserSentimentStats` / `Snapshot`。全てfrozen
- `interfaces.py`: `CommentSource` / `SentimentAnalyzer` / `KeywordExtractor` / `Tokenizer` の抽象と `CommentSourceError`。エラーmessageはGUIに直接表示されるため日本語必須

### core/ — 純粋ロジック
- `aggregator.py`: 集計本体。時系列は `bucket_seconds`(既定10秒)単位のバケット、直近コメントは `recent_limit`(既定200件)のdeque
- `pipeline.py`: `AnalysisSession`。依存はすべてコンストラクタ注入。GUIはこのクラスと Snapshot しか知らない

### sources/ — CommentSource 実装
- `youtube.py`: YouTube Data API v3 をRESTで直接呼ぶ(google-api-python-client不使用)
  - `connect()`: `/videos?part=liveStreamingDetails` で `activeLiveChatId` を解決
  - `fetch()`: `/liveChat/messages?part=snippet,authorDetails`。`nextPageToken` を引き継ぎ、`pollingIntervalMillis` を `poll_interval` に反映(最低1.0秒、未取得時5.0秒)
  - `parse_video_id()`: `watch?v=` / `youtu.be/` / `/live/` / 素のID(11文字)に対応
  - クォータ注意: liveChat/messages は呼び出しコストが高め。ポーリング間隔はAPIの指示値に従う
- `twitcasting.py`: TwitCasting API v2 をRESTで直接呼ぶ。認証はClientID/ClientSecretの**Basic認証(アプリ単位)**でユーザーOAuth不要。ヘッダーに `X-Api-Version: 2.0` 必須
  - `connect()`: `/users/{user_id}/current_live` で配信中のムービーIDを解決(非配信時は404)
  - `fetch()`: `/movies/{movie_id}/comments?limit=20`。レスポンスは**新しい順なので時系列順に反転**して返し、最新コメントIDを `slice_id` として次回に引き継いで増分取得。境界の再送に備えて返却済みIDを記録(上限200件)し重複排除する
  - **APIの罠(2026-07実測)**: limit はドキュメント上最大50だが、**26以上を指定すると HTTP 200 のまま空の comments が返り**、slice_id が進まず取得が完全に止まる。limit は 20 に固定すること。また slice_id の境界コメントは実測では再送されない(exclusive)が、ドキュメントは「以降」表記で曖昧なため重複排除は維持
  - `parse_user_id()`: `twitcasting.tv/{ユーザーID}` URL(www/sslホスト・末尾パス付き可)/ 素のID(`c:`・`g:` プレフィックス可)に対応
  - レートリミットは60リクエスト/60秒のため `poll_interval` は固定5.0秒
- `demo.py`: APIキー不要の動作確認用。内蔵コメントプールからランダム生成。`rng` 注入でテスト時にシード固定可

### nlp/ — 言語解析実装
- `tokenizer.py`: Janomeのラッパー。`Token(surface, base_form, 品詞大分類)` に正規化。
  `user_words` で追加語彙(スラング等)を簡易ユーザー定義辞書(カスタム名詞)として組み込める
- **辞書語の自動カスタム語化**(`analyzer.build_dict_aware_tokenizer`): IPADIC が知らない語
  (「うざい」「きもい」「神回」等)は素の janome で細切れになり照合不能のため、素の janome で
  1トークンにならない辞書語を自動でユーザー定義辞書に組み込む。ルール:
  - 複数トークンに割れる語 → 組み込む
  - 1トークンだが基本形が別語(截断形「うるさ」等)→ **基本形が同スコアで辞書にある場合のみ**
    組み込む(「帰れ」のような活用形を組み込むと「帰れる」を 帰れ+る に割って誤爆するため)
  - **スコア0のエントリは「分割ヒント」**: 判定・根拠語に影響せず分割だけ守る
    (例: 「きもち」0.0 は「きも」が「きもちいい」を食うのを防ぐ保護エントリ)
  - 注意: カスタム語は低コストで貪欲なため、部分文字列衝突がありうる
    (例: 「うざ」はひらがな書きの「こうざ」を割ってしまう。実コメントでは稀として許容)
- `sentiment_dict.json`: `{"単語": スコア}`(-1.0〜1.0、正=ポジ)のフラットJSON、400語超。**オリジナル作成。既存極性辞書のコピー禁止**。動詞・形容詞は基本形で登録(base_form照合のため)
- ユーザー辞書: `DictionarySentimentAnalyzer(extra_scores=...)` で内蔵辞書の上に重ねる。
  同じ単語は追加分が優先。実体は `config/user_dict.py` が管理する設定ディレクトリの
  `user_dict.json`(同形式)で、GUIの辞書エディタから編集する。
  **保存時に即時反映**: main.py 注入の `build_analysis_tools` で分析器を作り直し、
  実行中セッションは `AnalysisSession.replace_analyzer`(属性代入=アトミック)で差し替え、
  フィード表示中のコメントは `MainWindow._reevaluate_feed` で再評価する。
  集計済み(指標・タイムライン)の過去分は再計算しない(新着から反映)
- `analyzer.py`: `DictionarySentimentAnalyzer`
  - base_form → surface の順で辞書照合。合計スコアの符号で POSITIVE / NEGATIVE / NEUTRAL
  - 否定処理: ヒット語の直後2トークン以内の「ない/ぬ/ん(助動詞)」でスコアを**反転して半減**
    (「嫌いじゃない」→ +0.4 の弱い肯定)。否定検出時の matched_words は
    「ヒット語+否定語」形式(例: 悪い+ない)。「ではない」は3トークンで窓外だが、窓を広げると
    「いいんじゃない?」(肯定の反語)を誤反転するため**意図的に対応しない**
  - 絵文字・記号(草の「w」等)は部分文字列照合で補足(トークン照合との二重カウント防止あり)
- `keywords.py`: `JanomeKeywordExtractor`。名詞/形容詞/動詞の基本形を抽出し、非自立・代名詞・数・接尾・ストップワード・1文字ひらがなを除外

### config/
- `settings.py`: `AppSettings`(source_type / youtube_api_key / stream_url)。platformdirs でOS標準の設定ディレクトリにJSON保存。壊れたファイルは黙ってデフォルトに戻す
- `user_dict.py`: ユーザー辞書(追加極性辞書)の読み書き。壊れたファイル・不正エントリは無視し、スコアは-1.0〜1.0に丸める
- `exclude_words.py`: 頻出ワード除外リスト(`exclude_words.json`、文字列配列)の読み書き。壊れたファイルは空リスト扱い、strip・順序保持で重複除去

### gui/
- `worker.py`: AnalysisWorker。`snapshot_ready(Snapshot)` / `error(str)` シグナル
- `main_window.py`: QMainWindow。ツールバー(⚙設定/📖辞書/ℹ️情報) + 上部バー(取得元/URL/開始停止) +
  左フィード + 右4タブ(ポジネガ指標/頻出ワード/コメント量推移/形態素解析) + ステータスバー。
  フィードの新着判定は表示済みの最新コメントID(`_feed_last_id`)で行う
  (テキスト比較だと同文コメントの取りこぼし・重複が起きる)
- `charts.py`: matplotlib埋め込み
  - `SentimentIndexChart`: `Snapshot.sentiment_index`(1ユーザー=1票で平均したポジ/中立/ネガ)を
    1本の水平積み上げバーで表示
  - `TimelineChart` + 純関数 `rebucket_timeline`: 最小粒度10秒の timeline(感情別カウントを
    持つ `TimelineBucket`)をGUI選択の集計間隔(10秒/1分/10分、既定1分)に合算し、
    表示範囲(直近5分/15分/1時間/全体)でフィルタ。表示モードはセグメント風トグルで
    「合計(折れ線)」⇔「ポジネガ積み上げ(積み上げ棒)」を切替(`set_mode`)
  - Figure は pyplot を使わず `matplotlib.figure.Figure` を直接生成すること
    (pyplot はグローバルに FigureManager=隠しウィンドウを作るため)
- `word_nodes_view.py`: `WordNodesView`。頻出語を円ノードの集まりで描画(半径∝√出現回数、
  螺旋走査の単純円充填)。表示数はタブ内のスピンボックス(5〜100、既定30)で変更。
  ノードクリックで `word_clicked(str)` シグナルを emit し、MainWindow がその単語を
  クリップボードへコピー(ヒットテストは mpl_connect + Circle.contains)。
  キャンバス上の文字はテキスト選択不可のため、右側に読み取り専用テーブル
  (`WordCountTable`、単語/回数/📋の降順)を併設。各行の📋ボタンでその単語だけをコピー。
  QTableWidget は標準コピー非対応のため Ctrl+C で選択行を「単語\t回数」形式でコピーする
  実装も持つ(更新は `_refresh_word_views`)。
  除外リストの適用は main_window.py の純関数 `filter_word_counts` が表示レベルで行う
  (集計は継続するため、除外解除で蓄積済みカウントのまま表示に戻る)
- タブ内コントロール方針: 表示に関する設定(表示数・間隔・範囲)は設定ダイアログではなく
  各タブのコンテンツ内に置く。設定ダイアログはAPIキー等の接続設定のみ
- 日本語表示は main.py の `configure_matplotlib_japanese_font()`(utils/fonts.py)に依存
- `settings_dialog.py`: APIキー(パスワード表示)・デフォルトURL・取得元の編集
- `analysis_view.py`: `AnalysisDetailView`(形態素解析タブ)。フィードで選択したコメントの
  判定内訳(極性・スコア・根拠語)とトークン表(表層形/基本形/品詞)を表示。辞書ヒット語の行は
  黄背景でハイライト。トークナイザは `domain.interfaces.Tokenizer` 経由で main.py から注入
  (フィード各行は UserRole に AnalyzedComment を保持し、選択変更で即更新)
- `dict_dialog.py`: ユーザー辞書エディタ(単語+スコアのテーブル編集、ツールバー「📖 辞書」から起動)
- `exclude_dialog.py`: 頻出ワード除外リストエディタ(頻出ワードタブの「🚫 除外リスト...」から起動。OK で保存し即時再描画)
- 両エディタとも保存形式と同じJSONでエクスポート/インポート可。インポートは「上書き」と
  「追加」(辞書は同語ならインポート側優先、除外リストは未登録のみ末尾追加)の2モードで、
  エディタに取り込むだけ・確定は OK 時。中核ロジックは `_export_to` / `_apply_import` に分離
  (ファイルダイアログなしでテスト可能)
- `about_dialog.py`: About ダイアログ(ツールバー「ℹ️ 情報」から起動)。バージョンは `__init__.py` の
  `__version__` を表示。**リリース時は pyproject.toml と `__version__` の両方を上げる**こと
  (ずれると test_version.py が落ちる)

### main.py — 組み立て(Composition Root)
具象実装(sources/nlp)のimportはここの `build_session` ファクトリに集約。GUI部品には漏らさない。

## 拡張ガイド

### 新しい配信プラットフォームを追加する
1. `sources/` に `CommentSource` 実装を追加(`connect`/`fetch`/`poll_interval`。エラーは日本語messageの `CommentSourceError`)
2. `config/settings.py` に `SOURCE_XXX` 定数を追加
3. `main.py` の `build_session` に分岐を追加し、`gui/main_window.py` の取得元コンボに表示名を追加
4. テストはフェイクセッション注入で実ネットワークなしで書く(`tests/test_youtube_source.py` 参照)

### 感情分析エンジンを差し替える(例: MLモデル)
1. `nlp/` に `SentimentAnalyzer` 実装を追加(`analyze(text) -> SentimentScore`)
2. `main.py` の `build_session` で注入を切り替える
3. 外部APIやHugging Faceトークンが必要な場合は**コードに埋め込まず**、`AppSettings` にフィールドを追加して設定ダイアログから入力させること

## テスト方針

- `tests/` はレイヤーごとにファイル分割。105件以上
- ネットワーク・実API禁止。YouTubeはフェイクセッション、時刻依存はdatetime固定、乱数はシード注入
- GUIは `QT_QPA_PLATFORM=offscreen` でのスモークテスト(構築・空Snapshot更新・ワーカーのシグナル発火)
