#!/usr/bin/env bash
# Off-device tests of Parse and Market on a plain JVM. Needs the reference org.json jar: JSON_JAR=path/to/json.jar
set -euo pipefail
cd "$(dirname "$0")"
: "${JSON_JAR:?set JSON_JAR to org.json json-*.jar (Maven Central org.json:json)}"
T=build/test; rm -rf "$T"; mkdir -p "$T"
javac -encoding UTF-8 -cp "$JSON_JAR" -d "$T" src/com/xauclock/Parse.java src/com/xauclock/Market.java src/com/xauclock/SpotClose.java src/com/xauclock/SpotRef.java test/com/xauclock/OffDeviceTest.java
java -cp "$T:$JSON_JAR" com.xauclock.OffDeviceTest
