"""Reads the deaths saved by tools/save_deaths.py and works out who or what did it."""

import datetime
import json
import logging
import re

from mob_faces import FACES, ICONS

KILLER = re.compile(r'(?:by|escape|fighting|hurt) (.+?)(?: (?:using|with) .+)?')


def load(path, players):
    """Every logged death, oldest first. An empty list if none have been saved.

    'player' is the victim's ID, or their name if they aren't on the site. 'killer' is
    ('player', ID or name), ('mob', stat key), ('unknown', name) or None.
    """
    try:
        with open(path, encoding='utf-8') as f:
            saved = json.load(f)
        ids, lines = saved['names'], saved['deaths']
    except FileNotFoundError:
        return []
    except (OSError, ValueError, KeyError, TypeError):
        logging.exception(f'Could not read {path}')
        return []

    current = {p['id']: p['display_name'] for p in players}

    def who(name):
        return ids[name] if ids.get(name) in current else name

    deaths = []
    for day, _, victim, message in lines:
        victim, killer = who(victim), None
        match = re.search(KILLER.pattern + '$', message)
        if match:
            name = match[1]
            mob = 'warden' if name == 'a sonically-charged shriek' else name.lower().replace(' ', '_')
            if name in ids:
                killer = ('player', who(name))
                # People change their names. Show the one they have now.
                start, end = match.span(1)
                message = message[:start] + current.get(killer[1], name) + message[end:]
            elif mob in FACES or mob in ICONS:
                killer = ('mob', f'minecraft:{mob}')
            else:
                killer = ('unknown', name)
        date = datetime.date.fromisoformat(day)
        deaths.append({
            'day': date, 'date': f'{date:%B} {date.day}, {date.year}', 'player': victim, 'killer': killer,
            'killer_name': current.get(killer[1], killer[1]) if killer else None,
            'story': f'{current.get(victim, victim)} {message}',
        })
    return deaths


def rivalries(deaths, players):
    """Who killed whom, between players on the site. None if nobody has killed anybody."""
    names = {p['id']: p['display_name'] for p in players}
    counts = {}
    for death in deaths:
        if death['killer'] and death['killer'][0] == 'player':
            killer, victim = death['killer'][1], death['player']
            if killer in names and victim in names:
                counts[killer, victim] = counts.get((killer, victim), 0) + 1
    if not counts:
        return None

    def ranked(side):
        totals = {}
        for pair, n in counts.items():
            totals[pair[side]] = totals.get(pair[side], 0) + n
        return sorted(totals.items(), key=lambda item: (-item[1], names[item[0]].lower()))

    victims, most = ranked(1), max(counts.values())
    return {
        'since': deaths[0]['date'],
        'victims': [{'id': v, 'name': names[v], 'total': n} for v, n in victims],
        'killers': [{
            'id': k, 'name': names[k], 'total': n,
            'cells': [{'count': counts.get((k, v), 0), 'share': counts.get((k, v), 0) / most, 'self': k == v}
                      for v, _ in victims],
        } for k, n in ranked(0)],
    }
