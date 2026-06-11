#!/usr/bin/env bash
# Restore lost IFC raw files into the boq3d_ifc-storage volume.
#
# Context: the IFC raw files were lost when production switched compose stacks
# (boq-platform -> boq3d); only the PARSED data survived in Postgres, so the 3D
# viewer (GET /models/{id}/file) 500s with FileNotFoundError. This script takes
# the original .ifc files you re-supply and places each one at the EXACT
# storage_key its model_version row expects — matching BY sha256, so filenames
# don't matter and one shared file (e.g. AC20-FZK-Haus.ifc) fills every slot
# that needs it. Existing model + BOQ links are preserved (no new model rows).
#
# Safe: only writes, never deletes. Idempotent. Verifies on-disk hash + the API.
#
# Usage:  bash deploy/restore-ifc-files.sh [SRC_DIR]   (default SRC_DIR=/tmp/ifc-restore)
set -euo pipefail

cd "$(dirname "$0")/.."                    # repo root (for .env)
SRC_DIR="${1:-/tmp/ifc-restore}"
PG=boq3d-postgres-1
API=boq3d-api-1
FRONT=http://127.0.0.1:8080

echo "Source dir: $SRC_DIR"
[ -d "$SRC_DIR" ] || { echo "ERROR: $SRC_DIR not found"; exit 1; }

# 1) Hash every candidate file the user dropped in.
declare -A SRC_BY_SHA
shopt -s nullglob
found_any=0
for f in "$SRC_DIR"/*; do
  [ -f "$f" ] || continue
  h=$(sha256sum "$f" | cut -d' ' -f1)
  SRC_BY_SHA["$h"]="$f"
  echo "  candidate: $(basename "$f")  sha=$h"
  found_any=1
done
[ "$found_any" = 1 ] || { echo "No files in $SRC_DIR — upload your .ifc files there first."; exit 1; }
echo ""

# 2) Walk model_version rows; place a sha-matching file at each storage_key.
restored=0; missing=0
while IFS='|' read -r mid fname skey sha; do
  [ -n "$skey" ] || continue
  src="${SRC_BY_SHA[$sha]:-}"
  if [ -z "$src" ]; then
    echo "MISSING source for '$fname' (sha=${sha:0:12}…) — model $mid"
    missing=$((missing+1)); continue
  fi
  docker exec -u root "$API" mkdir -p "/data/ifc-storage/$(dirname "$skey")"
  docker cp "$src" "$API:/data/ifc-storage/$skey"
  docker exec -u root "$API" chown app:app "/data/ifc-storage/$skey"   # api runs as uid 999; chown needs root
  ondisk=$(docker exec "$API" sha256sum "/data/ifc-storage/$skey" | cut -d' ' -f1)
  if [ "$ondisk" = "$sha" ]; then
    echo "OK   '$fname' -> $skey  (sha verified)"
    restored=$((restored+1))
  else
    echo "WARN placed but sha mismatch for $skey (on-disk ${ondisk:0:12}… != ${sha:0:12}…)"
  fi
done < <(docker exec "$PG" psql -U boq -d boq -t -A -F'|' \
         -c "SELECT id, original_filename, storage_key, file_sha256 FROM model_version;")

echo ""
echo "Restored: $restored   Still missing: $missing"
echo ""

# 3) Verify through the API (same path the browser uses).
EMAIL=$(grep -E "^BOOTSTRAP_ADMIN_EMAIL=" .env | cut -d= -f2)
PASS=$(grep -E "^BOOTSTRAP_ADMIN_PASSWORD=" .env | cut -d= -f2-)
TOKEN=$(curl -s -X POST "$FRONT/api/v1/auth/login" -H "Content-Type: application/json" \
        -d "{\"email\":\"$EMAIL\",\"password\":\"$PASS\"}" \
        | python3 -c "import sys,json;print(json.load(sys.stdin).get('access_token',''))")
echo "API check (GET /models/{id}/file — expect 200):"
docker exec "$PG" psql -U boq -d boq -t -A -c "SELECT id, original_filename FROM model_version;" \
  | while IFS='|' read -r mid fname; do
      [ -n "$mid" ] || continue
      code=$(curl -s -o /dev/null -w "%{http_code}" "$FRONT/api/v1/models/$mid/file" -H "Authorization: Bearer $TOKEN")
      echo "  $fname ($mid) -> HTTP $code"
    done
