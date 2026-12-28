#!/usr/bin/env bash
# Actualiza referencias remotas sin alterar el árbol ni la versión validada.
set -euo pipefail
scripts=$(CDPATH= cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P) || exit "$?"
repo=$(python3 -B "$scripts/ui_paths.py" tracking) || exit "$?"
CDPATH= cd -- "$scripts/.."
git -C "$repo" fetch origin
base=$(cat nexo.rev)
head=$(git -C "$repo" rev-parse --verify origin/main) || exit "$?"
echo "Nexo validado $base, origin/main $head"
if [[ "$base" != "$head" ]]; then
    git -C "$repo" log --oneline "$base..$head"
    git -C "$repo" diff --stat "$base" "$head" -- compilador
    exit 1
fi
