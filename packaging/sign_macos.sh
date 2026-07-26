#!/bin/bash
# CommentAnalyzer.app を Developer ID で署名する(ローカル / CI 共通スクリプト)。
#
# 使い方:
#   SIGN_IDENTITY="Developer ID Application: ..." bash packaging/sign_macos.sh [対象.app]
#   対象.app 省略時は dist/CommentAnalyzer.app。
#
# 【敗因メモ(繰り返さない)】
#   PyInstaller が同梱する Qt の .framework 内には「拡張子なしの Mach-O バイナリ」
#   (例: QtCore.framework/Versions/A/QtCore)がある。*.dylib / *.so だけを署名すると
#   これらを取りこぼし、ad-hoc 署名のまま残って公証が Invalid になる。
#   → file 判定で全 Mach-O を署名し、.framework 単位でも署名する。
#   ※ codesign --verify はローカルでは通ってしまい、公証で初めて弾かれる罠に注意。
set -euo pipefail

APP="${1:-dist/CommentAnalyzer.app}"
ID="${SIGN_IDENTITY:?SIGN_IDENTITY が未設定です}"
ENT="$(cd "$(dirname "$0")" && pwd)/entitlements.plist"

# 1) 内部の Mach-O を全署名(拡張子に依存しない)
while IFS= read -r -d '' f; do
  if file -b "$f" | grep -q 'Mach-O'; then
    codesign --force --timestamp --options runtime --sign "$ID" "$f"
  fi
done < <(find "$APP" -type f -print0)

# 2) .framework をバンドル単位でも署名(内部シールを正す)
while IFS= read -r -d '' fw; do
  codesign --force --timestamp --options runtime --sign "$ID" "$fw"
done < <(find "$APP" -type d -name "*.framework" -print0)

# 3) アプリ本体を署名(entitlements 付き・最後)
codesign --force --timestamp --options runtime \
  --entitlements "$ENT" --sign "$ID" "$APP"

# 4) 検証(通っても公証で弾かれることがある点に注意 = 上記の罠)
codesign --verify --deep --strict --verbose=2 "$APP"
