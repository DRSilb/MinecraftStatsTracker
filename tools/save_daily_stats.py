"""Saves a dated copy of every player's stats, so progress can be shown over time.

    python3 tools/save_daily_stats.py
        Saves today's stats to history/YYYY-MM-DD.json.gz. Running it again on the
        same day replaces that day's copy with the newer one. Meant for cron.

    python3 tools/save_daily_stats.py --from OLD_COPY [--date YYYY-MM-DD]
        Adds an older copy: a folder holding a stats folder and, if you have it, an
        advancements folder. Without --date, it uses the day the newest stats file
        was last written. Never replaces a day that is already saved.

Only reads the stats. Needs nothing beyond Python itself.
"""

import argparse
import datetime
import gzip
import json
import os
import sys

PROJECT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HISTORY = os.path.join(PROJECT, 'history')


def read_folder(folder):
    """{player ID: (contents, time written)} and the names of any files that couldn't be read."""
    found, broken = {}, []
    if not os.path.isdir(folder):
        return found, broken
    for filename in sorted(os.listdir(folder)):
        if not filename.endswith('.json'):
            continue
        path = os.path.join(folder, filename)
        try:
            written = os.path.getmtime(path)
            with open(path, encoding='utf-8') as f:
                found[filename[:-5]] = (json.load(f), written)
        except (OSError, ValueError):
            broken.append(path)
    return found, broken


def timestamp(seconds):
    return datetime.datetime.fromtimestamp(seconds, datetime.timezone.utc).isoformat(timespec='seconds')


def main():
    parser = argparse.ArgumentParser(description='Saves a dated copy of every player\'s stats.')
    parser.add_argument('--from', dest='source', metavar='FOLDER', help='an older copy to add')
    parser.add_argument('--date', type=datetime.date.fromisoformat, help='the day that older copy is from')
    args = parser.parse_args()
    if args.date and not args.source:
        parser.error('--date only goes with --from')

    source = args.source or os.path.join(PROJECT, 'data')
    stats, broken = read_folder(os.path.join(source, 'stats'))
    advancements, broken_advancements = read_folder(os.path.join(source, 'advancements'))
    broken += broken_advancements
    if not stats:
        sys.exit(f'Nothing saved: no readable stats in {os.path.join(source, "stats")}')

    if args.source:
        newest = max(written for _, written in stats.values())
        day = args.date or datetime.date.fromtimestamp(newest)
    else:
        day = datetime.date.today()

    path = os.path.join(HISTORY, f'{day.isoformat()}.json.gz')
    if args.source and os.path.exists(path):
        sys.exit(f'Nothing saved: {path} already exists')

    copy = {
        'date': day.isoformat(),
        'players': {
            player: {
                'stats_data': stats.get(player, (None,))[0],
                'advancements_data': advancements.get(player, (None,))[0],
                'last_seen': timestamp(stats[player][1]) if player in stats else None,
            } for player in sorted(stats.keys() | advancements.keys())
        },
    }
    os.makedirs(HISTORY, exist_ok=True)
    # Written to one side first, so a crash can't leave half a file behind.
    unfinished = f'{path}.{os.getpid()}.tmp'
    with gzip.open(unfinished, 'wt', encoding='utf-8') as f:
        json.dump(copy, f, separators=(',', ':'))
    os.replace(unfinished, path)
    print(f'Saved {len(copy["players"])} players to {path} ({os.path.getsize(path) // 1024} KB)')

    if broken:
        sys.exit('Left out, could not be read: ' + ', '.join(broken))


if __name__ == '__main__':
    main()
