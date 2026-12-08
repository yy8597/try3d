#!/bin/zsh
# Independent instance; does not replace an already-open Blender document.
project_dir="$(cd "$(dirname "$0")/.." && pwd)"
exec /Applications/Blender.app/Contents/MacOS/Blender -p 80 80 1100 850 "$project_dir/output/v23-connected-partition/eevee/bathroom-eevee.blend"
