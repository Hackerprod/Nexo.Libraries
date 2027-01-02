#!/usr/bin/env bash
set -euo pipefail
if [[ $# -ne 12 ]]; then
  echo 'usage: launch-pilot.sh EVIDENCE_DIR PILOT_DIR PACKAGE BASE_COMPILER CANDIDATE_COMPILER MEASURE BASE_OPS CANDIDATE_OPS BASE_PRIMITIVES CANDIDATE_PRIMITIVES BASE_LANGARENA CANDIDATE_LANGARENA' >&2
  exit 2
fi
EVIDENCE=$1; PILOT_DIR=$2; PACKAGE=$3; BASE_COMPILER=$4; CANDIDATE_COMPILER=$5; MEASURE=$6
BASE_OPS=$7; CANDIDATE_OPS=$8; BASE_PRIMITIVES=$9; CANDIDATE_PRIMITIVES=${10}; BASE_LANGARENA=${11}; CANDIDATE_LANGARENA=${12}
if ! python -c 'import os,sys;sys.exit(0 if os.sched_getaffinity(0)=={2} else 1)'; then echo 'pilot must run only on CPU 2' >&2; exit 2; fi
if [[ ${NEXO_CACHE-} != no || -n ${NEXO_PROPIO-} || -n ${NEXO_UNIT-} || -n ${NEXO_CC-} ]]; then
  echo 'invalid Nexo cache or generator override environment' >&2
  exit 2
fi
if [[ ! -f $EVIDENCE/schedule.json || ! -f $EVIDENCE/schedule-inputs.json || ! -f $EVIDENCE/source-manifest.json || ! -f $EVIDENCE/generator-routes.json ]]; then
  echo 'missing prepared campaign evidence' >&2
  exit 2
fi
if [[ -e $PILOT_DIR ]]; then echo 'pilot output directory already exists' >&2; exit 2; fi
python identity.py --source-manifest "$EVIDENCE/source-manifest.json" --schedule "$EVIDENCE/schedule.json" \
  --data-manifest "$EVIDENCE/schedule-inputs.json" --routes-manifest "$EVIDENCE/generator-routes.json" --output "$EVIDENCE/identity-cpu2.json" \
  --binary base_ops="$BASE_OPS" --binary candidate_ops="$CANDIDATE_OPS" \
  --binary base_primitives="$BASE_PRIMITIVES" --binary candidate_primitives="$CANDIDATE_PRIMITIVES" \
  --binary base_langarena="$BASE_LANGARENA" --binary candidate_langarena="$CANDIDATE_LANGARENA" \
  --binary compiler_base="$BASE_COMPILER" --binary compiler_candidate="$CANDIDATE_COMPILER" \
  --tool worker=worker.py --tool collect=collect.py --tool schedule=schedule.py --tool journal=journal.py \
  --tool recover=recover.py --tool verify=verify_records.py --tool campaign=campaign.py --tool confirm=confirm.py \
  --tool stats=stats.py --tool identity=identity.py --tool seal=seal.py --tool pilot=pilot.py --tool launch_pilot=launch-pilot.sh --tool measure="$MEASURE"
exec python pilot.py --folder "$PILOT_DIR" --package "$PACKAGE" --schedule "$EVIDENCE/schedule.json" --identity "$EVIDENCE/identity-cpu2.json" \
  --source-manifest "$EVIDENCE/source-manifest.json" --routes-manifest "$EVIDENCE/generator-routes.json" \
  --measure "$MEASURE" --compiler-base "$BASE_COMPILER" --compiler-candidate "$CANDIDATE_COMPILER" \
  --binary "A:operations:$BASE_OPS" --binary "B:operations:$CANDIDATE_OPS" \
  --binary "A:primitives:$BASE_PRIMITIVES" --binary "B:primitives:$CANDIDATE_PRIMITIVES" \
  --binary "A:langarena:$BASE_LANGARENA" --binary "B:langarena:$CANDIDATE_LANGARENA"
