#!/usr/bin/env bash
# Requires JDK 17 and org.json for JVM only. The APK uses Android's own org.json.
set -euo pipefail
cd "$(dirname "$0")/.."
json=${JSON_JAR:?Set JSON_JAR to the org.json jar}
src=android/app/src/main/java/io/github/alsygaev/alisagpt
mkdir -p build/android-tests
javac -encoding UTF-8 -cp "$json" -d build/android-tests "$src"/{Station,Demo}.java android/tests/ContractTest.java
java -cp "build/android-tests:$json" io.github.alsygaev.alisagpt.ContractTest "$@"
