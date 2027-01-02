#!/usr/bin/env bash
set -euo pipefail

if [[ $# -ne 2 ]]; then
    printf 'Uso: bash reproducir.sh /ruta/al/clon /ruta/a/un/temporal-nuevo\n' >&2
    exit 2
fi
repo=$(realpath "$1")
trabajo=$(realpath -m "$2")
evidencia=$(cd -- "$(dirname -- "$0")" && pwd)
base=4b106d596b30fe6e8f5576d7a9dccdbd8a33837d
comp_base=142e0be56c4ead06e9ec0c28fc455f3c37dfa58b
pareja=ba753b292e62aaa88c70ff4914ee0e785f2d9da9
c_original=7c7c908e1205d160f69fa81c9592359880dc6f7e
export NEXO_CACHE=no

mkdir -- "$trabajo"
mkdir -- "$trabajo/base" "$trabajo/pair" "$trabajo/pre"
git -C "$repo" archive "$base" Nexo.Image Nexo.UI | tar -x -C "$trabajo/base"
git -C "$repo" archive "$comp_base" Nexo.Compression | tar -x -C "$trabajo/base"
git -C "$repo" archive "$pareja" Nexo.Image Nexo.Compression Nexo.UI | tar -x -C "$trabajo/pair"
git -C "$repo" archive "$c_original" Nexo.Image | tar -x -C "$trabajo/pre"
cp -- "$evidencia/comprobar.py" "$trabajo/"
cd -- "$trabajo"
taskset -c 0,1 python3 -B comprobar.py
