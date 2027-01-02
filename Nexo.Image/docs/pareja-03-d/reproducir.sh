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
pareja=7c7c908e1205d160f69fa81c9592359880dc6f7e
esperado=ff95276cff37b3c66de5087b071cdfc99f5105df3b2b55352bd83eaf1c92c910
binario=$(command -v nexo)
printf '%s  %s\n' "$esperado" "$binario" | sha256sum -c -
nexo --version --json
export NEXO_CACHE=no

mkdir -- "$trabajo"
mkdir -- "$trabajo/base" "$trabajo/pair"
git -C "$repo" archive "$base" Nexo.Image Nexo.UI | tar -x -C "$trabajo/base"
git -C "$repo" archive "$comp_base" Nexo.Compression | tar -x -C "$trabajo/base"
git -C "$repo" archive "$pareja" Nexo.Image Nexo.Compression Nexo.UI | tar -x -C "$trabajo/pair"
cp -- "$evidencia"/{checks.py,exercise.py,summarize.py,oracle.py,matrix.n.in,helpers.n.in} "$trabajo/"
cd -- "$trabajo"
taskset -c 0,1 python3 -B oracle.py
taskset -c 0,1 python3 -B checks.py
taskset -c 0,1 python3 -B exercise.py
taskset -c 0,1 python3 -B summarize.py
