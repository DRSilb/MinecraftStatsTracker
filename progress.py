"""Turns the dated copies made by tools/save_daily_stats.py into line charts.

Nothing here draws pixels: charts come out as percentages and labels, and
templates/_chart.html turns those into SVG and HTML.
"""

import datetime
import gzip
import json
import logging
import math
import os
import re

import stat_display as display

# Every copy from the last month, one a week for a year, then one a month. Reading each
# takes a moment, and this happens on every reload, so it has to stay quick for years.
DAILY_DAYS, WEEKLY_DAYS = 31, 366
CHART_PLAYERS = 5

# Heights in pixels. Labels are spaced out by the server, so it has to know them.
TALL, SHORT = 240, 112
LABEL_GAP = 27


# --- Loading ---

def copies(folder, today):
    """(date, path) for the copies worth reading, oldest first. Today's is left to the live stats."""
    if not os.path.isdir(folder):
        return []
    found, periods = [], set()
    for filename in sorted(os.listdir(folder)):
        match = re.fullmatch(r'(\d{4}-\d{2}-\d{2})\.json\.gz', filename)
        if not match:
            continue
        try:
            date = datetime.date.fromisoformat(match[1])
        except ValueError:
            continue
        age = (today - date).days
        # The first copy in each day, week or month stands for it.
        period = date if age <= DAILY_DAYS else date.isocalendar()[:2] if age <= WEEKLY_DAYS else (date.year, date.month)
        if age > 0 and period not in periods:
            periods.add(period)
            found.append((date, os.path.join(folder, filename)))
    return found


def load(folder, players, today):
    """Everything the charts need. Values are kept only where they change, which is rarely."""
    history = {'dates': [], 'first': {}, 'changes': {p['id']: {} for p in players}}

    def add(date, stats_by_player):
        index = len(history['dates'])
        history['dates'].append(date)
        for player_id, data in stats_by_player.items():
            if player_id not in history['changes'] or not data:
                continue
            history['first'].setdefault(player_id, index)
            changes = history['changes'][player_id]
            values = {(category, stat): value
                      for category, stats in data.get('stats', {}).items() for stat, value in stats.items()}
            for key, value in display.player_totals({'stats_data': data}).items():
                values['total', key] = value
            for key, value in values.items():
                series = changes.setdefault(key, [])
                if not series or series[-1][1] != value:
                    series.append((index, value))

    for date, path in copies(folder, today):
        try:
            with gzip.open(path, 'rt', encoding='utf-8') as f:
                saved = json.load(f)['players']
            add(date, {player_id: p['stats_data'] for player_id, p in saved.items()})
        except (OSError, EOFError, ValueError, KeyError, TypeError, AttributeError) as e:
            logging.warning(f"Skipped the saved stats in {path}: {e!r}")
    add(today, {p['id']: p['stats_data'] for p in players})
    return history


def values_over_time(history, player_id, key):
    """One value per date, or None for dates before the player turns up."""
    first = history['first'].get(player_id)
    if first is None:
        return [None] * len(history['dates'])
    changes = dict(history['changes'][player_id].get(key, []))
    values, current = [None] * first, 0
    for index in range(first, len(history['dates'])):
        current = changes.get(index, current)
        values.append(current)
    return values


# --- Deaths, day by day ---

DEATH_KEYS = [('total', 'deaths'), ('minecraft:custom', 'minecraft:deaths')]


def add_deaths(history, deaths):
    """Keeps the days of the deaths in the server's logs, under the stats that count them."""
    days = history['days'] = {}

    def add(key, player_id, day):
        days.setdefault(key, {}).setdefault(player_id, []).append(day)

    for death in deaths:
        for key in DEATH_KEYS:
            add(key, death['player'], death['day'])
        kind, killer = death['killer'] or (None, None)
        if kind == 'player':
            add(('minecraft:killed_by', 'minecraft:player'), death['player'], death['day'])
            add(('minecraft:custom', 'minecraft:player_kills'), killer, death['day'])
        elif kind == 'mob':
            add(('minecraft:killed_by', killer), death['player'], death['day'])


def day_by_day(history, player_ids, key):
    """(dates, {player ID: values}) with the logged days filled in between the saved copies.

    The saved numbers are always kept. The logs only say when, in between two of them,
    the number went up, and can never take it past either one.
    """
    logged = {p: sorted(history['days'][key].get(p, [])) for p in player_ids}
    copies_of = {p: [(d, v) for d, v in zip(history['dates'], values_over_time(history, p, key)) if v is not None]
                 for p in player_ids}
    dates = set(history['dates'])
    starts = {}
    for p, days in logged.items():
        if days and copies_of[p]:
            dates.update(d for d in days if d < history['dates'][-1])
            # Start the line from before the first one.
            starts[p] = min(days[0] - datetime.timedelta(days=1), copies_of[p][0][0])
            dates.add(starts[p])
    dates = sorted(dates)

    def value(p, date):
        before, after = 0, None
        for day, saved in copies_of[p]:
            if day == date:
                return saved
            if day > date:
                after = day, saved
                break
            before = saved
        if not after or date < starts.get(p, after[0]):
            return None
        day, saved = after
        still_to_come = sum(date < d <= day for d in logged[p])
        return max(before, min(saved, saved - still_to_come))

    return dates, {p: [value(p, date) for date in dates] for p in player_ids}


# --- Axes ---

def axis_unit(category, stat, top):
    """(how many raw units make one axis unit, its name)"""
    if category == 'minecraft:custom':
        if stat.endswith('_one_cm'):
            return (100000, ' km') if top >= 100000 else (100, ' m')
        if stat in display.TICK_STATS:
            return (display.TICKS_PER_HOUR, ' h') if top >= display.TICKS_PER_HOUR else (1200, ' min')
        if stat.startswith('minecraft:damage_'):
            return 20, ' hearts'
    return 1, ''


def short_number(value):
    for size, letter in ((1_000_000, 'M'), (1_000, 'k')):
        if value >= 10 * size or (value >= size and size > 1_000):
            return f'{value / size:g}{letter}'
    return f'{value:,g}'


def value_axis(category, stat, top):
    """(the raw value at the top of the chart, its grid lines)"""
    size, name = axis_unit(category, stat, top)
    target = max(top / size / 3, 1)
    power = 10 ** math.floor(math.log10(target))
    step = next(m * power for m in (1, 2, 5, 10) if m * power >= target)
    count = max(math.ceil(top / size / step), 1)
    return step * count * size, [
        {'y': 100 - 100 * i / count, 'label': short_number(step * i) + name if i else ''} for i in range(count + 1)]


def date_axis(start, end):
    """Month labels, spaced so that they always fit on a phone."""
    span = (end - start).days
    months = []
    for gap in (1, 2, 3, 6, 12, 24, 60, 120):
        months = [datetime.date(year, month, 1) for year in range(start.year, end.year + 1)
                  for month in range(1, 13) if (year * 12 + month - 1) % gap == 0]
        months = [m for m in months if 0.06 < (m - start).days / span < 0.94]
        if len(months) <= 4:
            break
    if not months:
        return [{'x': 0, 'label': f'{start:%b} {start.day}'}, {'x': 100, 'label': f'{end:%b} {end.day}'}]
    return [{'x': 100 * (m - start).days / span, 'label': f'{m:%b %Y}'} for m in months]


# --- Charts ---

def spread(wanted, height):
    """Moves label positions, given in pixels from the top, so that none overlap."""
    order = sorted(range(len(wanted)), key=lambda i: wanted[i])
    placed = {}
    edge = -math.inf
    for i in order:
        edge = placed[i] = max(wanted[i], edge + LABEL_GAP)
    edge = height
    for i in reversed(order):
        edge = placed[i] = min(placed[i], edge)
        edge -= LABEL_GAP
    return [placed[i] for i in range(len(wanted))]


def chart(history, players, category, stat, text, key=None, height=TALL):
    """A line for each player, or None if there's nothing to see yet.

    category and stat decide the units; key is where the values are, when that's a total.
    """
    key = key or (category, stat)
    # Deaths are known to the day, and stay the same until the next one, so those lines go up in steps.
    steps = key in history.get('days', {})
    if steps:
        dates, values = day_by_day(history, [p['id'] for p in players], key)
    else:
        dates, values = history['dates'], {p['id']: values_over_time(history, p['id'], key) for p in players}
    lines = [{'id': p['id'], 'name': p['display_name'], 'values': values[p['id']]} for p in players]
    lines = [line for line in lines if line['values'][-1]]
    lines.sort(key=lambda line: (-line['values'][-1], line['name'].lower()))
    lines = lines[:CHART_PLAYERS]
    # Dates from before any of these players were around would only be empty space.
    start = min((sum(v is None for v in line['values']) for line in lines), default=0)
    dates = dates[start:]
    for line in lines:
        line['values'] = line['values'][start:]
    if len(dates) < 2 or not any(len({v for v in line['values'] if v is not None}) > 1 for line in lines):
        return None

    top, grid = value_axis(category, stat, max(v for line in lines for v in line['values'] if v is not None))
    span = (dates[-1] - dates[0]).days
    labels = [f'{d:%b} {d.day}, {d.year}' for d in dates[:-1]] + ['Now']
    xs = [100 * (d - dates[0]).days / span for d in dates]
    for line in lines:
        points = [(x, 100 - 100 * v / top) for x, v in zip(xs, line['values']) if v is not None]
        if steps:
            line['path'] = f'M{points[0][0]:.2f} {points[0][1]:.2f}' + ''.join(f'H{x:.2f}V{y:.2f}' for x, y in points[1:])
        else:
            line['path'] = 'M' + 'L'.join(f'{x:.2f} {y:.2f}' for x, y in points)
        line['area'] = f"{line['path']}L{points[-1][0]:.2f} 100L{points[0][0]:.2f} 100Z"
        # Nightly copies would run together, so only dot the ones with room around them.
        dots, last = [], -math.inf
        for x, y in [] if steps else points:
            if x - last >= 2:
                dots.append((x, y))
                last = x
        line['dots'] = ''.join(f'M{x:.2f} {y:.2f}h0' for x, y in dots)
        line['text'] = [None if v is None else text(v) for v in line['values']]
    for line, y in zip(lines, spread([height * (1 - line['values'][-1] / top) for line in lines], height)):
        line['label_y'] = y
    return {
        'height': height, 'lines': lines, 'grid': grid, 'months': date_axis(dates[0], dates[-1]),
        'dates': labels, 'steps': steps,
        'hover': {
            'x': [round(x, 2) for x in xs],
            'dates': labels,
            'lines': [{'name': line['name'], 'text': line['text']} for line in lines],
        },
    }


def stat_chart(history, players, category, stat):
    return chart(history, players, category, stat, lambda v: display.format_stat(category, stat, v))


# title, total from player_totals, and a stat with the same units
PLAYER_CHARTS = [
    ('Hours', 'play_time', 'minecraft:play_time'),
    ('Blocks mined', 'mined', ''),
    ('Items crafted', 'crafted', ''),
    ('Mob kills', 'mob_kills', ''),
    ('Deaths', 'deaths', ''),
    ('Distance', 'distance', 'minecraft:walk_one_cm'),
]


def player_charts(history, player):
    found = []
    for title, total, like in PLAYER_CHARTS:
        drawn = chart(history, [player], 'minecraft:custom', like,
                      lambda v, like=like: display.format_stat('minecraft:custom', like, v),
                      key=('total', total), height=SHORT)
        if drawn:
            found.append({'title': title, **drawn})
    return found


def chart_columns(charts):
    """(dates, a column for each of a player's charts) for one table. Deaths have extra dates, which are left out."""
    if not charts:
        return [], []
    dates = min((c['dates'] for c in charts), key=len)
    columns = []
    for c in charts:
        text = dict(zip(c['dates'], c['lines'][0]['text']))
        columns.append({'name': c['title'], 'text': [text.get(date) for date in dates]})
    return dates, columns
