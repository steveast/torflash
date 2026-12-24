#!/bin/bash
set -euo pipefail

# Build TorFlash AppImage
# Prerequisites: built binary at dist/TorFlash

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"
APPDIR="$PROJECT_DIR/TorFlash.AppDir"

echo "==> Preparing AppDir..."
rm -rf "$APPDIR"
mkdir -p "$APPDIR/usr/bin"
mkdir -p "$APPDIR/usr/share/icons/hicolor/scalable/apps"
mkdir -p "$APPDIR/usr/share/applications"

# Copy binary
cp "$PROJECT_DIR/dist/TorFlash" "$APPDIR/usr/bin/TorFlash"
chmod +x "$APPDIR/usr/bin/TorFlash"

# Copy desktop file and icon
cp "$PROJECT_DIR/torflash.desktop" "$APPDIR/usr/share/applications/"
cp "$PROJECT_DIR/torflash.desktop" "$APPDIR/"
cp "$PROJECT_DIR/assets/torflash.svg" "$APPDIR/usr/share/icons/hicolor/scalable/apps/"
cp "$PROJECT_DIR/assets/torflash.svg" "$APPDIR/torflash.svg"

# Create AppRun
cat > "$APPDIR/AppRun" << 'APPRUN'
#!/bin/bash
SELF="$(readlink -f "$0")"
HERE="${SELF%/*}"
exec "$HERE/usr/bin/TorFlash" "$@"
APPRUN
chmod +x "$APPDIR/AppRun"

# Инструменты сборки закреплены по версии и SHA-256. Раньше appimagetool
# брался из плавающего релиза «continuous» без проверки, а сам он при сборке
# докачивал оттуда же runtime — код, с которого стартует AppImage у
# пользователя. Всё это происходит в джобе, где дальше применяется ключ
# подписи релиза, так что подменённый файл уехал бы в релиз подписанным.
# Обновление: взять новые версии и хэши со страниц релизов
# github.com/AppImage/appimagetool и github.com/AppImage/type2-runtime
# (поле digest у ассета) и поправить четыре переменные ниже.
APPIMAGETOOL_VERSION="1.9.1"
APPIMAGETOOL_SHA256="ed4ce84f0d9caff66f50bcca6ff6f35aae54ce8135408b3fa33abfc3cb384eb0"
RUNTIME_VERSION="20251108"
RUNTIME_SHA256="2fca8b443c92510f1483a883f60061ad09b46b978b2631c807cd873a47ec260d"

# fetch_verified URL ФАЙЛ SHA256 — скачивает файл, если его нет или хэш не тот;
# несовпадение хэша у скачанного останавливает сборку.
fetch_verified() {
    local url="$1" dest="$2" sum="$3"
    if [ -f "$dest" ] && echo "$sum  $dest" | sha256sum -c --status -; then
        return 0
    fi
    echo "==> Downloading $(basename "$dest")..."
    curl -fL --retry 3 -o "$dest.tmp" "$url"
    echo "$sum  $dest.tmp" | sha256sum -c -
    mv "$dest.tmp" "$dest"
}

TOOL="$PROJECT_DIR/scripts/appimagetool"
RUNTIME="$PROJECT_DIR/scripts/appimage-runtime"
fetch_verified \
    "https://github.com/AppImage/appimagetool/releases/download/${APPIMAGETOOL_VERSION}/appimagetool-x86_64.AppImage" \
    "$TOOL" "$APPIMAGETOOL_SHA256"
fetch_verified \
    "https://github.com/AppImage/type2-runtime/releases/download/${RUNTIME_VERSION}/runtime-x86_64" \
    "$RUNTIME" "$RUNTIME_SHA256"
chmod +x "$TOOL"

echo "==> Building AppImage..."
# --runtime-file: без него appimagetool сам качает runtime из «continuous».
ARCH=x86_64 "$TOOL" --runtime-file "$RUNTIME" "$APPDIR" "$PROJECT_DIR/dist/TorFlash-x86_64.AppImage"

rm -rf "$APPDIR"
echo "==> Done: dist/TorFlash-x86_64.AppImage"
