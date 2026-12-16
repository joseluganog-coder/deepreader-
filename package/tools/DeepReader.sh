#!/bin/sh
BASE=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)/deepreader
export DEEPREADER_BOOKS=/roms/books
mkdir -p "$DEEPREADER_BOOKS"
export SDL_VIDEODRIVER=kmsdrm SDL_KMSDRM_DEVICE_INDEX=1 SDL_RENDER_DRIVER=software
cd "$BASE" || exit 1
chmod +x ./deepreader
exec ./deepreader > "$DEEPREADER_BOOKS/deepreader.log" 2>&1
