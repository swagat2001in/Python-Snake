#!/usr/bin/env bash
# Produce a release AAB for Play Console. Run in WSL from a Linux-disk copy.
set -euo pipefail
cd "$(dirname "$0")/.."

if grep -Eiq '^[[:space:]]*android\.(keystore|keyalias)_passwd[[:space:]]*=' buildozer.spec; then
  echo "Refusing to build: signing passwords must not be stored in buildozer.spec."
  echo "Export P4A_RELEASE_KEYSTORE_PASSWD and P4A_RELEASE_KEYALIAS_PASSWD instead."
  exit 1
fi

if [[ ! -f "$HOME/.keystore/pythonsnake-upload.keystore" ]]; then
  echo "Create an upload keystore first (once):"
  echo "  mkdir -p ~/.keystore"
  echo "  keytool -genkey -v -keystore ~/.keystore/pythonsnake-upload.keystore -alias upload -keyalg RSA -keysize 2048 -validity 10000"
  echo "Passwords: export P4A_RELEASE_KEYSTORE_PASSWD and P4A_RELEASE_KEYALIAS_PASSWD"
  echo "(do not write them into buildozer.spec)."
  echo "Optional path/alias in buildozer.spec:"
  echo "  android.keystore = ~/.keystore/pythonsnake-upload.keystore"
  echo "  android.keystore_alias = upload"
  exit 1
fi

# Bump the numeric version before each Play upload (versionCode).
# Edit version= in buildozer.spec (e.g. 0.1.1) then rebuild.

export P4A_RELEASE_KEYSTORE="$HOME/.keystore/pythonsnake-upload.keystore"
export P4A_RELEASE_KEYALIAS=upload
buildozer android release
echo "AAB should be under bin/. Upload that file to Play Console (App Signing by Google Play)."
