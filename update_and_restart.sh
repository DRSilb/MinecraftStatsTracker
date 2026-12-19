#!/bin/bash
set -euo pipefail

MC_WORLD="/DATA/AppData/crafty/servers/142ffd1b-1563-4322-90fe-5ad52d5a0708/world/players"
TRACKER="/home/drs/MinecraftStatsTracker"

rsync -a --delete "$MC_WORLD/stats/"        "$TRACKER/data/stats/"
rsync -a --delete "$MC_WORLD/advancements/" "$TRACKER/data/advancements/"
chown -R drs:drs "$TRACKER/data"

date -u --iso-8601=seconds > "$TRACKER/last_update.log"

# Gracefully reload gunicorn: new workers re-run load_all_data(), no downtime
systemctl kill --kill-whom=main -s HUP stats_tracker
echo "$(date -u --iso-8601=seconds) stats synced"
