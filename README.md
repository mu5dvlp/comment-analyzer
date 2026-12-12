<p align="center">
  <img src="src/comment_analyzer/assets/icon.png" alt="Comment Analyzer" width="160">
</p>

<h1 align="center">Comment Analyzer</h1>

<p align="center">
  <img alt="Python" src="https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white">
  <img alt="License: MIT" src="https://img.shields.io/badge/License-MIT-green">
  <img alt="GUI: PySide6" src="https://img.shields.io/badge/GUI-PySide6-41CD52?logo=qt&logoColor=white">
  <a href="https://github.com/astral-sh/ruff"><img alt="Ruff" src="https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/ruff/main/assets/badge/v2.json"></a>
  <img alt="Platform" src="https://img.shields.io/badge/Platform-Windows%20%7C%20macOS%20%7C%20Linux-lightgrey">
</p>

<p align="center">
  <a href="https://github.com/mu5dvlp/comment-analyzer/actions/workflows/ci.yml"><img alt="CI" src="https://github.com/mu5dvlp/comment-analyzer/actions/workflows/ci.yml/badge.svg"></a>
  <a href="https://github.com/mu5dvlp/comment-analyzer/releases/latest"><img alt="Release" src="https://img.shields.io/github/v/release/mu5dvlp/comment-analyzer"></a>
</p>

ライブ配信のコメントをリアルタイムに取得し、ポジティブ/ネガティブを自動判定して可視化するデスクトップGUIツールです。

- **ポジネガ指標** — 全ユーザーの発言傾向を「1ユーザー=1票」で平均した単一の積み上げバー。特定のヘビーコメンターに指標が支配されません
- **頻出ワード** — よく使われている単語を出現回数に応じた円ノードの集まりで表示(表示数はタブ内で変更可)。ノードをクリックするとその単語をコピーできます。右側には出現数の降順の表(単語・回数)があり、各行の📋ボタンでその単語をコピーできます(行を選択して Ctrl+C/⌘C も可)。表示したくない単語はタブ内の「除外リスト」に登録して非表示にできます(除外を解除すれば集計済みの状態で表示に戻ります)
- **コメント量推移** — 盛り上がりの波を時系列グラフで表示。集計間隔(10秒/1分/10分)・表示範囲・「合計 / ポジネガ積み上げ」の表示切替がタブ内で可能
- **コメントフィード** — 感情判定つきの新着コメント一覧(ポジ=緑、ネガ=赤)
- **形態素解析** — フィードで選択したコメントについて、判定の内訳(極性・スコア・根拠語)と形態素解析の結果(単語分割と品詞)を表示。判定根拠となった単語はハイライトされます

YouTubeライブ・ツイキャス(TwitCasting)に対応しています(他プラットフォームも追加できる設計です)。
APIキーがなくても「デモ(お試し)」モードで動作を確認できます。

## インストール

### 配布バイナリを使う(推奨・Python不要)

[Releases](../../releases) から お使いのOSのアーカイブをダウンロードして展開してください。

- Windows: `CommentAnalyzer-windows.zip` → 展開したフォルダ内の `CommentAnalyzer.exe` を実行
- macOS (Apple Silicon / M1以降): `CommentAnalyzer-macos-arm64.zip` → `CommentAnalyzer.app` を実行
- macOS (Intel): `CommentAnalyzer-macos-intel.zip` → `CommentAnalyzer.app` を実行
- Linux: `CommentAnalyzer-linux.tar.gz` → `CommentAnalyzer/CommentAnalyzer` を実行

> **macOS 版は署名・公証済み**
>
> macOS 版(arm64 / Intel)は Apple の Developer ID 署名 + 公証(notarization)を施しているため、Gatekeeper の警告なしでそのまま開けます。
>
> **Windows で SmartScreen の警告が出る場合**
>
> Windows 版は未署名のため、初回起動時に「WindowsによってPCが保護されました」と表示されることがあります。「**詳細情報**」→「**実行**」で起動できます。

### ソースから動かす(開発者向け)

- Python 3.11 以上
- [uv](https://docs.astral.sh/uv/)(セットアップに使用)

## セットアップと起動

```bash
make setup   # 依存関係を .venv にインストール
make run     # アプリを起動
```

make が使えない環境(Windows等)では:

```bash
uv sync
uv run comment-analyzer
```

## 使い方

1. アプリを起動し、まずは取得元「**デモ(お試し)**」のまま「▶ 開始」を押すと、サンプルコメントで各グラフの動きを確認できます。
2. YouTubeライブを分析するには:
   1. ツールバーの「⚙ 設定」から **YouTube APIキー** を入力して保存(取得方法は下記)
   2. 取得元を「**YouTube**」に切り替え、配信URL(例: `https://www.youtube.com/watch?v=XXXX`)を入力
   3. 「▶ 開始」を押す
3. ツイキャスを分析するには:
   1. ツールバーの「⚙ 設定」から **ツイキャスの ClientID / ClientSecret** を入力して保存(取得方法は下記)
   2. 取得元を「**ツイキャス**」に切り替え、配信者のURL(例: `https://twitcasting.tv/ユーザーID`)またはユーザーIDを入力
   3. 「▶ 開始」を押す
4. スラングや造語の判定を追加したいときは、ツールバーの「**📖 辞書**」からユーザー辞書を編集できます。内蔵辞書はそのままに、単語とスコア(-1.0=ネガティブ〜1.0=ポジティブ)を追加でき、同じ単語なら追加分が優先されます(内蔵判定の上書きも可能)。登録した単語は「うざい」のような一般辞書にない俗語でも自動的にひとかたまりとして認識されます(スコア0で登録すると、判定に影響させず単語の区切りだけを教えるヒントとして使えます)。保存すると**その場で反映**され、実行中の取得にも、コメント欄に表示中のコメントの再評価にも即座に適用されます(ポジネガ指標・推移グラフの過去分は当時の判定のまま、新着コメントから新しい辞書が使われます)。辞書と除外リストはJSONファイルへの**エクスポート/インポート**に対応しており、別のPCへの持ち運びや共有ができます(インポートは「上書き」と「追加」を選べます)。

### YouTube APIキーの取得方法

1. [Google Cloud Console](https://console.cloud.google.com/) にGoogleアカウントでログインし、プロジェクトを作成
2. 「APIとサービス」→「ライブラリ」から **YouTube Data API v3** を検索して「有効にする」
3. 「APIとサービス」→「認証情報」→「認証情報を作成」→「APIキー」で発行されたキーをコピー
4. アプリの「設定」画面に貼り付けて保存

> **注意**: APIキーはお使いのPC内の設定ファイルに**平文で保存**されます。キーを他人と共有しないでください。また、YouTube Data API には1日あたりの無料利用枠(クォータ)があり、長時間の連続取得で上限に達する場合があります。

### ツイキャスの ClientID / ClientSecret の取得方法

1. [ツイキャスのデベロッパーページ](https://twitcasting.tv/developer.php) にログインし、「新しいアプリケーションを作成」からアプリを登録(名称は任意。Callback URL は本アプリでは使われないため `http://localhost/` などでOK)
2. 作成したアプリの **ClientID** と **ClientSecret** をコピー
3. アプリの「設定」画面に貼り付けて保存

> **注意**: ClientID / ClientSecret も設定ファイルに**平文で保存**されます。また、TwitCasting API には60秒あたり60リクエストの利用制限があります(本アプリは5秒間隔で取得するため通常は問題ありません)。

## アーキテクチャ

コメント取得(プラットフォーム)と言語解析(感情分析)はインターフェースを介した依存性注入で疎結合になっており、実装を差し替え・追加できます。詳細な設計は [src/comment_analyzer/CLAUDE.md](src/comment_analyzer/CLAUDE.md) を参照してください。

```
sources (YouTube/ツイキャス/デモ) → core (パイプライン/集計) → gui (PySide6ダッシュボード)
                          ↑
                nlp (Janome形態素解析 + 自作極性辞書)
```

## 開発

```bash
make test    # テスト実行 (pytest)
make lint    # Lintチェック (ruff)
make format  # コード整形 (ruff)
make build   # 配布用バイナリをビルド (PyInstaller、dist/ に出力)
```

### CI / リリース

- push / Pull Request ごとに GitHub Actions で lint・format・テスト(Windows/macOS/Linux)を実行します
- リリースは `pyproject.toml` の `version` を上げてから `vX.Y.Z` 形式のタグを push すると、
  3OS分のバイナリが自動ビルドされ GitHub Release に添付されます

```bash
git tag v0.2.0
git push origin v0.2.0
```

## コントリビュート

バグ報告・機能提案は [Issues](../../issues) へお気軽にどうぞ。
開発に参加したい方は [CONTRIBUTING.md](CONTRIBUTING.md) をご覧ください。
コミュニティの行動規範は [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md)、脆弱性の報告は [SECURITY.md](SECURITY.md) を参照してください。

## ライセンス

本アプリ本体は **MIT License** です([LICENSE](LICENSE))。主な依存ライブラリのライセンス:

| ライブラリ | ライセンス | 用途 |
|---|---|---|
| PySide6 / shiboken6 | **LGPL-3.0** | GUIフレームワーク(Qt) |
| Janome | Apache-2.0 | 日本語形態素解析 |
| matplotlib | Matplotlib License(BSD互換) | グラフ描画 |
| requests | Apache-2.0 | YouTube / TwitCasting API通信 |
| platformdirs | MIT | 設定ファイルの保存先解決 |

> **PySide6 / Qt は LGPL-3.0** の条件で利用しています。改変せず同梱しており、利用者は自分で改変した
> PySide6 / Qt に差し替えて動かせます。ソースの入手先・差し替え方法・全同梱ライブラリのライセンス一覧は
> [THIRD_PARTY_LICENSES.md](THIRD_PARTY_LICENSES.md) を参照してください。

感情判定に使う極性辞書(`sentiment_dict.json`)は本プロジェクトのオリジナルで、外部辞書由来のデータを含みません。
アプリアイコンはAI(ChatGPT)で生成した画像です。
