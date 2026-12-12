# サードパーティ ライセンス表記

Comment Analyzer 本体は **MIT License** です([LICENSE](LICENSE))。
一方、配布バイナリ(`Releases` の各アーカイブ)には以下のサードパーティ製ライブラリを同梱しています。
本書はその順守情報とライセンス一覧です。

> バージョンはリリース時点(`uv.lock`)のものです。正確な同梱バージョンは各リリースの `uv.lock` を参照してください。

---

## PySide6 / Qt(LGPL-3.0)について ★重要

本アプリの GUI は **PySide6**(および `shiboken6`)を利用しており、PySide6 が同梱する **Qt** ライブラリ本体を
含みます。PySide6 / Qt は「LGPL-3.0 / GPL-2.0 / GPL-3.0 のいずれかを選択」できますが、本アプリは
**GNU Lesser General Public License, version 3.0(LGPL-3.0)** を選択して利用します。

- LGPL-3.0 全文: [`licenses/LGPL-3.0.txt`](licenses/LGPL-3.0.txt)
- LGPL-3.0 が参照する GPL-3.0 全文: [`licenses/GPL-3.0.txt`](licenses/GPL-3.0.txt)

### 対応するソースコードの入手先

PySide6 / Qt は**改変せず**そのまま同梱しています。対応するソースは以下から入手できます。

- Qt for Python(PySide6): <https://download.qt.io/official_releases/QtForPython/> (同梱バージョン: **6.11.1**)
- Qt 本体: <https://download.qt.io/official_releases/qt/> / <https://code.qt.io/>
- Qt のライセンス情報: <https://www.qt.io/licensing/>

### ライブラリの差し替え(LGPL-3.0 の再リンクの自由)

LGPL-3.0 は、利用者が PySide6 / Qt を**自分で改変した版に差し替えて本アプリを動かす自由**を保証します。
本アプリはこれを次の2通りで担保します。

1. **ソースから再ビルドする**
   本アプリ自体が MIT ライセンスの OSS で、全ソースを公開しています。
   [README のセットアップ手順](README.md#セットアップと起動)に従い、任意の(改変した)PySide6 を
   インストールしたうえで `make build` すれば、差し替えた PySide6 でアプリを再生成できます。

2. **同梱された共有ライブラリを置き換える**
   配布バイナリ内で PySide6 / Qt は単一実行ファイルへ静的リンクされておらず、
   個別の共有ライブラリ(`.so` / `.dylib` / Qt `.framework` / `.dll`)として同梱されています。
   同一バージョン系列で ABI 互換な自前ビルドに、これらのファイルを置き換えて動作させられます。

---

## 同梱ライブラリ一覧

配布バイナリに同梱される実行時依存(および推移的依存)の一覧です。開発・テスト専用の依存(pytest, ruff 等)は
配布物に含まれないため除外しています。

| ライブラリ | バージョン | ライセンス | 入手先 |
|---|---|---|---|
| PySide6 | 6.11.1 | LGPL-3.0(選択) | <https://pyside.org> |
| PySide6_Essentials | 6.11.1 | LGPL-3.0(選択) | <https://pyside.org> |
| PySide6_Addons | 6.11.1 | LGPL-3.0(選択) | <https://pyside.org> |
| shiboken6 | 6.11.1 | LGPL-3.0(選択) | <https://pyside.org> |
| Janome | 0.5.0 | Apache-2.0 | <https://mocobeta.github.io/janome/> |
| matplotlib | 3.11.1 | Matplotlib License(PSF ベース・BSD 互換) | <https://matplotlib.org> |
| numpy | 2.5.1 | BSD-3-Clause | <https://numpy.org> |
| contourpy | 1.3.3 | BSD-3-Clause | <https://github.com/contourpy/contourpy> |
| cycler | 0.12.1 | BSD-3-Clause | <https://matplotlib.org/cycler/> |
| fonttools | 4.63.0 | MIT | <https://github.com/fonttools/fonttools> |
| kiwisolver | 1.5.0 | BSD-3-Clause | <https://github.com/nucleic/kiwi> |
| packaging | 26.2 | Apache-2.0 / BSD-2-Clause | <https://github.com/pypa/packaging> |
| pillow | 13.0.0 | MIT-CMU(HPND) | <https://python-pillow.github.io> |
| pyparsing | 3.3.2 | MIT | <https://github.com/pyparsing/pyparsing> |
| python-dateutil | 2.9.0 | Apache-2.0 / BSD-3-Clause | <https://github.com/dateutil/dateutil> |
| six | 1.17.0 | MIT | <https://github.com/benjaminp/six> |
| requests | 2.34.2 | Apache-2.0 | <https://github.com/psf/requests> |
| certifi | 2026.11.20 | MPL-2.0 | <https://github.com/certifi/python-certifi> |
| charset-normalizer | 3.4.9 | MIT | <https://github.com/jawah/charset_normalizer> |
| idna | 3.18 | BSD-3-Clause | <https://github.com/kjd/idna> |
| urllib3 | 2.8.0 | MIT | <https://github.com/urllib3/urllib3> |
| platformdirs | 4.11.0 | MIT | <https://github.com/tox-dev/platformdirs> |

上記のうち PySide6 / shiboken6 以外はすべて寛容ライセンス(MIT / Apache-2.0 / BSD / PSF / MPL-2.0)で、
GPL 系の強いコピーレフトを持つ同梱物はありません。
