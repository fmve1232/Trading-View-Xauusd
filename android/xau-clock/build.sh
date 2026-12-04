#!/usr/bin/env bash
# Builds dist/GoldClock.apk with no Gradle and no Google SDK download.
# Needs (Ubuntu/Debian): openjdk, android-sdk-platform-23 aapt dalvik-exchange zipalign apksigner, python3-pil.
# Signing key: $KEYSTORE (default ~/.goldclock/release.jks, created on first run). Keep it: an update installs
# over the old app only when it is signed with the same key.
set -euo pipefail
cd "$(dirname "$0")"
ANDROID_JAR=${ANDROID_JAR:-/usr/lib/android-sdk/platforms/android-23/android.jar}
KEYSTORE=${KEYSTORE:-$HOME/.goldclock/release.jks}
B=build; rm -rf "$B"; mkdir -p "$B/classes" "$B/gen" dist

python3 tools/make_icon.py res
aapt package -f -m -J "$B/gen" -M AndroidManifest.xml -S res -I "$ANDROID_JAR" -F "$B/unsigned.apk"
javac --release 8 -Xlint:-options -encoding UTF-8 -classpath "$ANDROID_JAR" -d "$B/classes" \
      $(find src "$B/gen" -name '*.java')
dalvik-exchange --dex --min-sdk-version=21 --output="$B/classes.dex" "$B/classes"
( cd "$B" && aapt add unsigned.apk classes.dex >/dev/null )
zipalign -f -p 4 "$B/unsigned.apk" "$B/aligned.apk"

if [ ! -f "$KEYSTORE" ]; then
  mkdir -p "$(dirname "$KEYSTORE")"
  keytool -genkeypair -keystore "$KEYSTORE" -alias goldclock -keyalg RSA -keysize 3072 -validity 10000 \
          -storepass goldclock -keypass goldclock -dname "CN=Gold Clock" >/dev/null
fi
apksigner sign --ks "$KEYSTORE" --ks-key-alias goldclock --ks-pass pass:goldclock --key-pass pass:goldclock \
               --min-sdk-version 21 --out dist/GoldClock.apk "$B/aligned.apk"
apksigner verify --verbose dist/GoldClock.apk | head -6
rm -f dist/GoldClock.apk.idsig
sha256sum dist/GoldClock.apk
