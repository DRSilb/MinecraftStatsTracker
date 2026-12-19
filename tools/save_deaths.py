"""Picks the death messages out of the Minecraft server's logs, for the graveyards.

    python3 tools/save_deaths.py /path/to/the/server/logs

Adds any new deaths to history/deaths.json. Deaths already saved are kept, even once
their log is gone, so it can run as often as you like. Meant for cron.

Only death messages and the names and IDs of players who joined are saved, never chat
or IP addresses. latest.log is left out because its name doesn't say what day it's
from: the server renames it at midnight or when it restarts, and it's read after that.
Needs nothing beyond Python itself.
"""

import glob
import gzip
import json
import os
import re
import sys

PROJECT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUTPUT = os.path.join(PROJECT, 'history', 'deaths.json')

# Bedrock players have a dot in front of their names. Chat can't match: it has <> around the name.
LINE = re.compile(r'\[(\d\d:\d\d:\d\d)\] \[Server thread/INFO\]: (\.?\w{2,17}) (.+)')
PLAYER_ID = re.compile(r'UUID of player (\S+) is ([0-9a-f-]{36})')
# How the game's death messages start, after the player's name.
DEATH = re.compile(
    r"was (?!kicked|expected|moved)\w|died|drowned|fell (?:from|off|while|out|too)|hit the ground|blew up|burned to|"
    r"went (?:up in flames|off with a bang)|walked into|tried to swim|discovered the floor|suffocated|"
    r"starved|froze to|withered away|experienced kinetic|didn't want to live|left the confines")


def read_logs(folder):
    ids, joined, lines, broken = {}, set(), [], []
    for path in glob.glob(os.path.join(folder, '*.log.gz')):
        day = os.path.basename(path)[:10]
        if not re.fullmatch(r'\d{4}-\d\d-\d\d', day):
            continue
        try:
            with gzip.open(path, 'rt', encoding='utf-8', errors='replace') as f:
                text = f.read()
        except (OSError, EOFError):
            broken.append(path)
            continue
        ids.update(PLAYER_ID.findall(text))
        for line in text.splitlines():
            match = LINE.fullmatch(line)
            if not match:
                continue
            time, name, message = match.groups()
            if message == 'joined the game':
                joined.add(name)
            elif DEATH.match(message):
                lines.append((day, time, name, message))
    # Plenty of strangers try to connect and some server messages start like a name, so only count who got in.
    names = {name: ids.get(name) for name in joined}
    return names, [line for line in lines if line[2] in joined], broken


def main(folder):
    if not os.path.isdir(folder):
        sys.exit(f'Nothing saved: there is no folder {folder}')
    names, deaths, broken = read_logs(folder)

    saved = {'names': {}, 'deaths': []}
    if os.path.exists(OUTPUT):
        with open(OUTPUT, encoding='utf-8') as f:
            saved = json.load(f)
    before = {tuple(d) for d in saved['deaths']}
    after = sorted(before | set(deaths))
    names = {**saved['names'], **{n: i for n, i in names.items() if i or n not in saved['names']}}

    os.makedirs(os.path.dirname(OUTPUT), exist_ok=True)
    # Written to one side first, so a crash can't leave half a file behind.
    unfinished = f'{OUTPUT}.{os.getpid()}.tmp'
    with open(unfinished, 'w', encoding='utf-8', newline='\n') as f:
        json.dump({'names': dict(sorted(names.items())), 'deaths': after}, f, ensure_ascii=False, indent=0)
    os.replace(unfinished, OUTPUT)
    print(f'Saved {len(after)} deaths, {len(after) - len(before)} of them new, to {OUTPUT}')

    if broken:
        sys.exit('Left out, could not be read: ' + ', '.join(broken))


if __name__ == '__main__':
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
