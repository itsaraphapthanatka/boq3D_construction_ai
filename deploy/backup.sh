#!/usr/bin/env bash
# Daily backup for the boq3d production stack. Two artifacts, timestamped:
#   • db-<ts>.dump     — Postgres logical dump (custom format; restore w/ pg_restore)
#   • ifc-<ts>.tar.gz  — tarball of the ifc-storage volume (raw IFC files)
#
# WHY both: a lost ifc-storage volume is UNRECOVERABLE — the parsed data lives in
# Postgres, but the raw .ifc files do not. (This is exactly what bit us on
# 2026-06-11.) Keep these backups on durable storage, ideally copied off-host.
#
# Writes to BACKUP_DIR (default /var/backups/boq3d, OUTSIDE the repo so dumps are
# never committed) and prunes anything older than RETENTION_DAYS.
#
# Run manually:  bash deploy/backup.sh
# Scheduled:     see deploy/boq3d-backup.cron (installed to /etc/cron.d/).
# Restore:       pg_restore into a fresh DB; untar ifc-*.tar.gz into the volume.
set -euo pipefail
export PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin

BACKUP_DIR="${BACKUP_DIR:-/var/backups/boq3d}"
RETENTION_DAYS="${RETENTION_DAYS:-14}"
PG=boq3d-postgres-1
IFC_VOL=boq3d_ifc-storage
TS="$(date +%Y%m%d-%H%M%S)"

mkdir -p "$BACKUP_DIR"
echo "[$(date -Is)] backup start -> $BACKUP_DIR"

# 1) Postgres dump (local socket uses trust auth; no password needed).
db_out="$BACKUP_DIR/db-$TS.dump"
docker exec "$PG" pg_dump -U boq -d boq -Fc > "$db_out"
echo "  db dump:  $(du -h "$db_out" | cut -f1)  ->  $db_out"

# 2) IFC storage volume tarball (mounted read-only).
docker run --rm -v "$IFC_VOL":/data:ro -v "$BACKUP_DIR":/backup alpine \
  tar czf "/backup/ifc-$TS.tar.gz" -C /data .
echo "  ifc tar:  $(du -h "$BACKUP_DIR/ifc-$TS.tar.gz" | cut -f1)  ->  $BACKUP_DIR/ifc-$TS.tar.gz"

# 3) Prune old backups.
find "$BACKUP_DIR" -maxdepth 1 -name 'db-*.dump'   -mtime +"$RETENTION_DAYS" -delete
find "$BACKUP_DIR" -maxdepth 1 -name 'ifc-*.tar.gz' -mtime +"$RETENTION_DAYS" -delete

echo "[$(date -Is)] backup done. Current backups (newest first):"
ls -1t "$BACKUP_DIR" | head -10
