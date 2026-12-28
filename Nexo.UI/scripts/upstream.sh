#!/usr/bin/env bash
# Actualiza referencias remotas sin alterar el árbol ni la versión validada.
set -euo pipefail
cd "$(dirname "$0")/.."
repo=${NEXO_REPO:-../Nexo-seguimiento}
git -C "$repo" fetch origin
base=$(cat nexo.rev)
head=$(git -C "$repo" rev-parse origin/main)
echo "Nexo validado $base, origin/main $head"
if [[ "$base" != "$head" ]]; then
    git -C "$repo" log --oneline "$base..$head"
    git -C "$repo" diff --stat "$base" "$head" -- compilador
    exit 1
fi
