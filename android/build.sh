#!/usr/bin/env bash
# Standalone Android SDK build, no network or application dependencies.
set -euo pipefail
umask 077
cd "$(dirname "$0")/.."
sdk=${ANDROID_HOME:?Set ANDROID_HOME}
tools="$sdk/build-tools/35.0.0"
platform="$sdk/platforms/android-35/android.jar"
src=android/app/src/main
out=dist/alisa-gpt-android.apk
keys=${ALISA_SIGNING_DIR:?Set ALISA_SIGNING_DIR to a private directory outside the repository}
if [[ $(realpath -m "$keys")/ == "$(pwd)"/* ]]; then
    echo "Keep ALISA_SIGNING_DIR outside this repository" >&2
    exit 1
fi
mkdir -p build dist
tmp=$(mktemp -d "$PWD/build/android.XXXXXXXX")
trap 'python3 -c "import shutil,sys; shutil.rmtree(sys.argv[1])" "$tmp"' EXIT
mkdir "$tmp/classes" "$tmp/dex"
"$tools/aapt2" compile --dir "$src/res" -o "$tmp/res.zip"
"$tools/aapt2" link -I "$platform" --manifest "$src/AndroidManifest.xml" \
    -o "$tmp/resources.apk" "$tmp/res.zip"
find "$src/java" -name '*.java' -print | sort > "$tmp/sources"
javac -encoding UTF-8 -source 8 -target 8 -bootclasspath "$platform:$tools/core-lambda-stubs.jar" -d "$tmp/classes" @"$tmp/sources"
jar cf "$tmp/classes.jar" -C "$tmp/classes" .
"$tools/d8" --release --min-api 26 --lib "$platform" --output "$tmp/dex" "$tmp/classes.jar"
python3 - "$tmp" <<'PY'
from pathlib import Path
import sys, zipfile
base=Path(sys.argv[1])
with zipfile.ZipFile(base/'resources.apk','a') as apk:
    apk.write(base/'dex/classes.dex','classes.dex',compress_type=zipfile.ZIP_DEFLATED)
PY
"$tools/zipalign" -f -p 4 "$tmp/resources.apk" "$tmp/aligned.apk"
if [[ ${1:-} == --init-key ]]; then
    mkdir -p "$keys"
    if [[ -e "$keys/panel.p12" || -e "$keys/password" ]]; then
        echo "This signing directory is already in use. Omit --init-key." >&2
        exit 1
    fi
    openssl rand -hex 32 > "$keys/password"
    keytool -genkeypair -storetype PKCS12 -keystore "$keys/panel.p12" -alias panel \
        -storepass:file "$keys/password" -keypass:file "$keys/password" \
        -dname "CN=Alisa GPT Android" -keyalg RSA -keysize 3072 -validity 10000
fi
"$tools/apksigner" sign --ks "$keys/panel.p12" --ks-key-alias panel --ks-pass "file:$keys/password" \
    --v4-signing-enabled false --out "$tmp/signed.apk" "$tmp/aligned.apk"
"$tools/apksigner" verify --verbose --print-certs "$tmp/signed.apk"
"$tools/zipalign" -c -p 4 "$tmp/signed.apk"
"$tools/aapt" dump permissions "$tmp/signed.apk"
mv "$tmp/signed.apk" "$out"
(cd dist && sha256sum alisa-gpt-android.apk > alisa-gpt-android.apk.sha256 && cat alisa-gpt-android.apk.sha256)
