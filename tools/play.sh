#!/bin/sh
# Opens the game in Mesen.
#   tools/play.sh                    opens build/lolo-enhanced.nes, rebuilt first if it is
#                                    missing or older than asm/, tools/*.py or the original ROM
#   tools/play.sh --room FLOOR-ROOM  the same, and the new game starts in that room (1-1 to
#                                    10-5) with the game's counters shown on screen (tools/room.lua)
#   tools/play.sh --original         opens the original ROM, to compare
# The ROM is read from rom/Adventures of Lolo (USA).nes, and `mesen` must be on PATH.
set -eu
root=$(cd "$(dirname "$0")/.." && pwd)
source="$root/rom/Adventures of Lolo (USA).nes"
built="$root/build/lolo-enhanced.nes"
room_script="$root/build/room.lua"

usage() {
    echo "usage: tools/play.sh [--original | --room FLOOR-ROOM]" >&2
    exit 2
}

build_if_needed() {
    if [ ! -f "$built" ] || [ -n "$(find "$root/asm" "$root/tools" "$source" -type f \
            \( -path "$root/asm/*" -o -name '*.py' -o -path "$source" \) \
            -newer "$built" | head -n 1)" ]; then
        (cd "$root" && python3 -m tools.build > /dev/null)
        echo "rebuilt build/lolo-enhanced.nes"
    else
        echo "build/lolo-enhanced.nes is up to date"
    fi
}

case "${1:-}" in
    "")
        build_if_needed
        exec mesen "$built"
        ;;
    --room)
        case "${2:-}" in
            [1-9]-[1-5] | 10-[1-5]) ;;
            *) usage ;;
        esac
        floor=${2%-*}
        room=${2#*-}
        build_if_needed
        { echo "local ROOM = $(( (floor - 1) * 5 + room - 1 ))"; cat "$root/tools/room.lua"; } > "$room_script"
        exec mesen "$built" "$room_script"
        ;;
    --original)
        exec mesen "$source"
        ;;
    *)
        usage
        ;;
esac
