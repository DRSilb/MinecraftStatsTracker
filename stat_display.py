"""Turns loaded player data into what the pages show: labels, units, totals and ranks.

Nothing here loads or changes stats. It only reads the player dicts built by
minecraft_stats_analyzer.process_player_files_from_dirs().
"""

import json
import os
import random

from mob_faces import FACES, ICONS

# --- Category and stat names ---

# Order here is the order of the category links on the stats page.
CATEGORIES = {
    'minecraft:custom': 'General',
    'minecraft:mined': 'Blocks mined',
    'minecraft:killed': 'Mobs killed',
    'minecraft:killed_by': 'Killed by',
    'minecraft:crafted': 'Items crafted',
    'minecraft:used': 'Items used',
    'minecraft:picked_up': 'Items picked up',
    'minecraft:dropped': 'Items dropped',
    'minecraft:broken': 'Tools broken',
}

TRAVEL = {
    'minecraft:walk_one_cm': 'Walked',
    'minecraft:sprint_one_cm': 'Sprinted',
    'minecraft:crouch_one_cm': 'Crouched',
    'minecraft:swim_one_cm': 'Swum',
    'minecraft:walk_under_water_one_cm': 'Walked underwater',
    'minecraft:walk_on_water_one_cm': 'Walked on water',
    'minecraft:climb_one_cm': 'Climbed',
    'minecraft:fall_one_cm': 'Fallen',
    'minecraft:fly_one_cm': 'Flown',
    'minecraft:aviate_one_cm': 'Flown by elytra',
    'minecraft:horse_one_cm': 'Ridden by horse',
    'minecraft:boat_one_cm': 'Travelled by boat',
    'minecraft:minecart_one_cm': 'Travelled by minecart',
    'minecraft:pig_one_cm': 'Ridden by pig',
    'minecraft:strider_one_cm': 'Ridden by strider',
    'minecraft:happy_ghast_one_cm': 'Ridden by happy ghast',
    'minecraft:nautilus_one_cm': 'Ridden by nautilus',
}

GENERAL_LABELS = {
    'minecraft:play_time': 'Time played',
    'minecraft:total_world_time': 'Time with world open',
    'minecraft:sneak_time': 'Time spent sneaking',
    'minecraft:time_since_death': 'Time since last death',
    'minecraft:time_since_rest': 'Time since last sleep',
    'minecraft:jump': 'Jumps',
    'minecraft:drop': 'Items thrown',
    'minecraft:leave_game': 'Times left the game',
    'minecraft:sleep_in_bed': 'Times slept in a bed',
    'minecraft:eat_cake_slice': 'Cake slices eaten',
    'minecraft:raid_trigger': 'Raids started',
    'minecraft:raid_win': 'Raids won',
    'minecraft:target_hit': 'Targets hit',
    'minecraft:enchant_item': 'Items enchanted',
    'minecraft:traded_with_villager': 'Villager trades',
    'minecraft:talked_to_villager': 'Villagers talked to',
    'minecraft:animals_bred': 'Animals bred',
    'minecraft:bell_ring': 'Bells rung',
    'minecraft:clean_armor': 'Armor pieces washed',
    'minecraft:clean_shulker_box': 'Shulker boxes washed',
    'minecraft:fill_cauldron': 'Cauldrons filled',
    'minecraft:play_noteblock': 'Note blocks played',
    'minecraft:play_record': 'Music discs played',
    'minecraft:pot_flower': 'Flowers potted',
    'minecraft:tune_noteblock': 'Note blocks tuned',
    'minecraft:open_chest': 'Chests opened',
    'minecraft:open_barrel': 'Barrels opened',
    'minecraft:open_enderchest': 'Ender chests opened',
    'minecraft:open_shulker_box': 'Shulker boxes opened',
    'minecraft:interact_with_brewingstand': 'Brewing stand uses',
}

TICK_STATS = {
    'minecraft:play_time',
    'minecraft:total_world_time',
    'minecraft:sneak_time',
    'minecraft:time_since_death',
    'minecraft:time_since_rest',
}

TICKS_PER_HOUR = 72000


def short_key(key):
    """'minecraft:stone' -> 'stone', for URLs. Other namespaces keep their prefix."""
    return key[len('minecraft:'):] if key.startswith('minecraft:') else key


def full_key(key):
    return key if ':' in key else f'minecraft:{key}'


def category_label(category):
    return CATEGORIES.get(category) or short_key(category).replace('_', ' ').capitalize()


def stat_label(category, stat):
    if category == 'minecraft:custom':
        known = TRAVEL.get(stat) or GENERAL_LABELS.get(stat)
        if known:
            return known
        stat = short_key(stat).removesuffix('_one_cm')
        if stat.startswith('interact_with_'):
            stat = stat.removeprefix('interact_with_') + '_uses'
    return short_key(stat).replace('_', ' ').capitalize()


# --- Number formatting ---

def number(value):
    return f'{round(value):,}'


def distance(cm):
    metres = cm / 100
    if metres < 1000:
        return f'{round(metres):,} m'
    km = metres / 1000
    return f'{km:,.1f} km' if km < 100 else f'{round(km):,} km'


def duration(ticks):
    hours = ticks / TICKS_PER_HOUR
    if hours < 1:
        return f'{round(hours * 60)} min'
    return f'{hours:,.1f} h' if hours < 100 else f'{round(hours):,} h'


def format_stat(category, stat, value):
    """Formats a raw stat in the unit a player would expect."""
    if category == 'minecraft:custom':
        if stat.endswith('_one_cm'):
            return distance(value)
        if stat in TICK_STATS:
            return duration(value)
        if stat.startswith('minecraft:damage_'):
            # Stored as tenths of a health point; one heart is two health points.
            return f'{round(value / 20):,} hearts'
    return number(value)


def ordinal(n):
    suffix = 'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')
    return f'{n}{suffix}'


def ago(seconds):
    """Loose on purpose: stats only reach the site every 15 minutes."""
    hours = seconds / 3600
    if hours < 1:
        return 'in the last hour'
    if hours < 24:
        count, unit = int(hours), 'hour'
    elif hours < 24 * 14:
        count, unit = int(hours / 24), 'day'
    else:
        count, unit = int(hours / (24 * 7)), 'week'
    return f"{count} {unit}{'' if count == 1 else 's'} ago"


# --- Reading player data ---

def player_stats(player):
    return (player.get('stats_data') or {}).get('stats') or {}


def player_totals(player):
    """Raw totals for one player, in the game's own units."""
    stats = player_stats(player)
    custom = stats.get('minecraft:custom', {})

    def total(category):
        return sum(stats.get(category, {}).values())

    return {
        'play_time': custom.get('minecraft:play_time', 0),
        'crafted': total('minecraft:crafted'),
        'dropped': total('minecraft:dropped'),
        'picked_up': total('minecraft:picked_up'),
        'used': total('minecraft:used'),
        'broken': total('minecraft:broken'),
        'mined': total('minecraft:mined'),
        'mob_kills': custom.get('minecraft:mob_kills', 0),
        'deaths': custom.get('minecraft:deaths', 0),
        'distance': sum(v for k, v in custom.items() if 'one_cm' in k),
    }


def completed_advancements(player, advancements):
    """IDs from the master list that this player has finished."""
    done = player.get('advancements_data') or {}
    return {
        a['id'] for a in advancements
        if isinstance(done.get(a['id']), dict) and done[a['id']].get('done')
    }


def with_ids(advancements):
    return [{**a, 'id': f"minecraft:{a['orig']}"} for a in advancements]


# --- Who's online ---

RECENT_LIMIT = 4
RECENT_SECONDS = 60 * 60 * 24 * 60


def presence(players, online, last_seen, now):
    """Who is playing, and who was on most recently for when nobody is.

    There is nearly always someone to show after a quiet spell, so the page never has
    to say that nobody is on. After two months without anyone, it's left out.
    """
    by_id = {p['id']: p['display_name'] for p in players}
    playing = [{'id': p['uuid'] if p['uuid'] in by_id else None, 'name': by_id.get(p['uuid'], p['name'])}
               for p in online]
    playing.sort(key=lambda p: p['name'].lower())
    recent = [(now - seen, player_id) for player_id, seen in last_seen.items()
              if player_id in by_id and now - seen < RECENT_SECONDS]
    return {
        'playing': playing,
        'recent': [{'id': player_id, 'name': by_id[player_id], 'ago': ago(max(age, 0))}
                   for age, player_id in sorted(recent)[:RECENT_LIMIT]],
    }


# --- Standings ---

# key, column heading, formatter. 'hours' is the default sort.
COLUMNS = [
    ('hours', 'Hours', lambda v: f'{v / TICKS_PER_HOUR:,.1f}'),
    ('mined', 'Blocks mined', number),
    ('crafted', 'Items crafted', number),
    ('kills', 'Mob kills', number),
    ('deaths', 'Deaths', number),
    ('distance', 'Distance (km)', lambda v: f'{v / 100000:,.1f}'),
    ('advancements', 'Advancements', number),
]
COLUMN_KEYS = [key for key, _, _ in COLUMNS]


def rank_of(value, values):
    """1 for the highest value. Ties share a rank; zero is unranked."""
    return 1 + sum(1 for v in values if v > value) if value > 0 else None


def standings(players, advancements, sort='hours', ascending=False):
    advancements = with_ids(advancements)
    rows = []
    for player in players:
        totals = player_totals(player)
        rows.append({
            'id': player['id'],
            'name': player['display_name'],
            'values': {
                'hours': totals['play_time'],
                'mined': totals['mined'],
                'crafted': totals['crafted'],
                'kills': totals['mob_kills'],
                'deaths': totals['deaths'],
                'distance': totals['distance'],
                'advancements': len(completed_advancements(player, advancements)),
            },
        })

    for key, _, fmt in COLUMNS:
        column = [row['values'][key] for row in rows]
        for row in rows:
            row.setdefault('text', {})[key] = fmt(row['values'][key])
            row.setdefault('rank', {})[key] = rank_of(row['values'][key], column)

    rows.sort(key=lambda row: row['name'].lower())
    rows.sort(key=lambda row: row['values'][sort], reverse=not ascending)
    return rows


def server_totals(rows):
    """Sums every standings column except advancements, which don't add up to anything."""
    return [
        (label, number(sum(row['values'][key] for row in rows) / divisor))
        for key, label, divisor in [
            ('hours', 'hours played', TICKS_PER_HOUR),
            ('mined', 'blocks mined', 1),
            ('crafted', 'items crafted', 1),
            ('kills', 'mobs killed', 1),
            ('deaths', 'deaths', 1),
            ('distance', 'km travelled', 100000),
        ]
    ]


# --- Single-stat rankings ---

RECORDS = [
    ('Farthest flown by elytra', 'custom', 'aviate_one_cm'),
    ('Farthest fallen', 'custom', 'fall_one_cm'),
    ('Longest since last death', 'custom', 'time_since_death'),
    ('Most damage taken', 'custom', 'damage_taken'),
    ('Most players killed', 'custom', 'player_kills'),
    ('Most deaths to other players', 'killed_by', 'player'),
    ('Most deaths to creepers', 'killed_by', 'creeper'),
    ('Most ender dragons killed', 'killed', 'ender_dragon'),
    ('Most deepslate diamond ore mined', 'mined', 'deepslate_diamond_ore'),
    ('Most villager trades', 'custom', 'traded_with_villager'),
    ('Most bats killed', 'killed', 'bat'),
    ('Most fish caught', 'custom', 'fish_caught'),
    ('Most jumps', 'custom', 'jump'),
    ('Most cake slices eaten', 'custom', 'eat_cake_slice'),
]


def ranking(players, category, stat):
    """Everyone's value for one stat, highest first, with bar widths as a share of the leader."""
    scored = [(player_stats(p).get(category, {}).get(stat, 0), p) for p in players]
    values = [value for value, _ in scored]
    top = max(values, default=0)
    scored.sort(key=lambda pair: (-pair[0], pair[1]['display_name'].lower()))
    return {
        'category': category,
        'stat': stat,
        'label': stat_label(category, stat),
        'total': format_stat(category, stat, sum(values)),
        'rows': [{
            'id': p['id'],
            'name': p['display_name'],
            'rank': rank_of(value, values),
            'text': format_stat(category, stat, value),
            'share': 100 * value / top,
        } for value, p in scored if value > 0],
        'without': [p['display_name'] for value, p in scored if value <= 0],
    }


def records(players):
    found = []
    for title, category, stat in RECORDS:
        rows = ranking(players, full_key(category), full_key(stat))['rows']
        if rows:
            holders = [row for row in rows if row['rank'] == 1]
            found.append({
                'title': title, 'category': category, 'stat': stat,
                'holders': holders, 'text': holders[0]['text'],
            })
    return found


# How a stat reads on its own, away from its category heading.
STANDALONE = {
    'minecraft:mined': '{} mined',
    'minecraft:killed': '{} kills',
    'minecraft:killed_by': 'Deaths by {}',
    'minecraft:crafted': '{} crafted',
    'minecraft:used': '{} used',
    'minecraft:picked_up': '{} picked up',
}


def random_stat(players):
    """One player's number for one stat, different on each call.

    Picks the player first so everyone turns up equally often, then favours
    general stats, where the odd ones live. Other categories stick to the
    player's own top stats, so it never lands on a single block mined.
    """
    players = [p for p in players if player_stats(p).get('minecraft:custom')]
    if not players:
        return None
    player = random.choice(players)
    stats = player_stats(player)
    options = [c for c in STANDALONE if any(v > 0 for v in stats.get(c, {}).values())]
    category = random.choice(['minecraft:custom'] * max(len(options), 1) + options)
    if category == 'minecraft:custom':
        # Anything in the standings table is already on the same page.
        shown = {'minecraft:play_time', 'minecraft:mob_kills', 'minecraft:deaths',
                 'minecraft:total_world_time', 'minecraft:leave_game'}
        entries = top_stats(player, category, limit=None, only=lambda k: k not in shown)
    else:
        entries = top_stats(player, category, limit=12)
    # Tiny distances and damage round down to nothing.
    entries = [e for e in entries if not e['text'].startswith('0 ')]
    if not entries:
        return None

    entry = random.choice(entries)
    label = entry['label']
    if category == 'minecraft:killed_by':
        label = label.lower()
        label = 'other players' if label == 'player' else label
    board = ranking(players, category, entry['stat'])
    row = next(r for r in board['rows'] if r['id'] == player['id'])
    return {
        'id': player['id'], 'name': player['display_name'],
        'category': category, 'stat': entry['stat'],
        'label': STANDALONE.get(category, '{}').format(label),
        'text': entry['text'], 'rank': ordinal(row['rank']),
        'alone': len(board['rows']) == 1,
    }


def stat_index(players):
    """{category: {stat: server total}} for every stat anyone has."""
    index = {}
    for player in players:
        for category, stats in player_stats(player).items():
            if isinstance(stats, dict):
                totals = index.setdefault(category, {})
                for stat, value in stats.items():
                    totals[stat] = totals.get(stat, 0) + value
    order = list(CATEGORIES)
    return dict(sorted(
        index.items(),
        key=lambda item: (order.index(item[0]) if item[0] in order else len(order), item[0]),
    ))


def stat_list(index, category, query=''):
    """Entries for the stat picker: one category, or a search across all of them."""
    words = query.lower().split()
    entries = []
    for cat, totals in index.items():
        if not words and cat != category:
            continue
        for stat, total in totals.items():
            label = stat_label(cat, stat)
            haystack = f'{label} {category_label(cat)} {short_key(stat)}'.lower()
            if all(word in haystack for word in words):
                entries.append({
                    'category': cat, 'stat': stat, 'label': label, 'total': total,
                    'text': format_stat(cat, stat, total),
                })
    if words or category == 'minecraft:custom':
        # General stats mix units, so a sort by size would be meaningless.
        entries.sort(key=lambda e: (e['label'], e['category']))
    else:
        entries.sort(key=lambda e: (-e['total'], e['label']))
    return entries


# --- Textures ---

# Built by tools/update_block_textures.py.
with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'block_textures.json'), encoding='utf-8') as f:
    BLOCK_TEXTURES = json.load(f)

# Built by tools/update_item_icons.py.
with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'item_icons.json'), encoding='utf-8') as f:
    ITEM_ICONS = json.load(f)


def item_icon(item):
    """The pieces that draw an item as it looks in an inventory, for the item macro."""
    icon = ITEM_ICONS['items'].get(short_key(item))
    if not icon:
        return None

    def piece(layer, **extra):
        texture, tint = (layer, None) if isinstance(layer, str) else layer
        return {'texture': f"{ITEM_ICONS['textures']}{texture}.png", 'tint': tint,
                'height': 16 * ITEM_ICONS['frames'].get(texture, 1), **extra}

    if isinstance(icon, list):
        return {'flat': True, 'pieces': [piece(layer) for layer in icon]}
    return {'flat': False, 'pieces': [
        piece(icon['textures'][slot], part=part, matrix=matrix, shade=shade)
        for slot, part, matrix, shade in ITEM_ICONS['shapes'][icon['shape']]]}


def mob_face(category, stat):
    """The pieces that make up a mob's face, for the mob macro. None if there isn't one."""
    if category not in ('minecraft:killed', 'minecraft:killed_by'):
        return None
    mob = short_key(stat)
    root = BLOCK_TEXTURES['textures'].removesuffix('block/')
    if mob in ICONS:
        texture, size, pieces = f'item/{mob}', (16, 16), [(0, 0, 16, 16, 0, 0)]
    elif mob in FACES:
        texture, size, pieces = FACES[mob]
        texture = f'entity/{texture}'
    else:
        return None
    return {
        'width': max(left + w for _, _, w, _, left, *_ in pieces),
        'height': max(top + h for _, _, _, h, _, top, *_ in pieces),
        'texture_width': size[0], 'texture_height': size[1],
        'pieces': [{
            'x': x, 'y': y, 'w': w, 'h': h, 'left': left, 'top': top,
            'texture': f"{root}{f'entity/{layer[0]}' if layer else texture}.png",
        } for x, y, w, h, left, top, *layer in pieces],
    }


# --- Block wall ---

WALL_TILES = 100


def block_tile(block):
    texture, *tint = BLOCK_TEXTURES['blocks'].get(short_key(block)) or [None]
    return {
        'block': block,
        'label': stat_label('minecraft:mined', block),
        'texture': f"{BLOCK_TEXTURES['textures']}{texture}.png" if texture else None,
        'tint': tint[0] if tint else None,
    }


def block_wall(player):
    """What a player has mined as 100 blocks, so each one stands for 1%.

    Blocks under 1% share a mixed group, drawn with one tile each of the most
    mined among them. Returns None if the player hasn't mined anything.
    """
    mined = player_stats(player).get('minecraft:mined', {})
    mined = sorted(((b, n) for b, n in mined.items() if n > 0), key=lambda item: (-item[1], item[0]))
    total = sum(n for _, n in mined)
    if not total:
        return None

    main = [(b, n) for b, n in mined if n / total >= 1 / WALL_TILES]
    rest = mined[len(main):]
    groups = [{**block_tile(b), 'count': n} for b, n in main]
    if rest:
        groups.append({'block': None, 'count': sum(n for _, n in rest), 'kinds': len(rest)})

    # Round down, then give the leftover tiles to whoever lost the most, so it's always 100.
    for group in groups:
        exact = WALL_TILES * group['count'] / total
        group['tiles'] = int(exact)
        group['lost'] = exact - int(exact)
    spare = WALL_TILES - sum(g['tiles'] for g in groups)
    for group in sorted(groups, key=lambda g: -g['lost'])[:spare]:
        group['tiles'] += 1

    tiles = []
    for group in groups:
        if group['block']:
            tiles += [group] * group['tiles']
        else:
            tiles += [{**block_tile(rest[i % len(rest)][0]), 'mixed': True} for i in range(group['tiles'])]
    return {'tiles': tiles, 'groups': groups, 'total': number(total)}


# --- Chest ---

CHEST_ROW = 9
SMALL_CHEST, LARGE_CHEST = 3 * CHEST_ROW, 6 * CHEST_ROW


def stack_count(n):
    """Short enough for the corner of a slot: 845, 9.8k, 225k, 1.2M."""
    for size, unit in ((1_000_000, 'M'), (1000, 'k')):
        if n >= size:
            # Rounded down, so nobody is shown more than they have.
            return f'{n // size}{unit}' if n >= 10 * size else f'{n * 10 // size / 10:g}{unit}'
    return str(n)


def chest(player):
    """What a player has crafted most, filling a chest. It's a large chest if a small one is too small."""
    crafted = player_stats(player).get('minecraft:crafted', {})
    crafted = sorted(((i, n) for i, n in crafted.items() if n > 0), key=lambda item: (-item[1], item[0]))
    size = LARGE_CHEST if len(crafted) > SMALL_CHEST else SMALL_CHEST
    items = [{
        'item': item, 'label': stat_label('minecraft:crafted', item),
        'icon': item_icon(item), 'text': number(n), 'count': stack_count(n),
    } for item, n in crafted[:size]]
    return {
        'items': items, 'kinds': len(crafted), 'empty': size - len(items),
        'tints': sorted({p['tint'] for i in items if i['icon'] for p in i['icon']['pieces'] if p['tint']}),
    }


# --- Graveyard ---

MOST_GRAVES = 200


def graveyard(player, deaths):
    """A headstone for each death, grouped by killer, with its story if the server's logs have it.

    The stats say how many deaths there were and which mobs did it. The logs add the
    dates, the messages and which player it was, but may not go back far enough to
    have every death. Past MOST_GRAVES, each stone stands for several.
    """
    stats = player_stats(player)
    counts = {k: n for k, n in stats.get('minecraft:killed_by', {}).items() if n > 0}
    logged = [d for d in deaths if d['player'] == player['id']]
    accidents = stats.get('minecraft:custom', {}).get('minecraft:deaths', 0) - sum(counts.values())

    stories, renamed = {}, []
    for death in logged:
        kind, killer = death['killer'] or (None, None)
        if kind == 'unknown':
            renamed.append(death)
        else:
            stories.setdefault((kind, killer), []).append(death)
    # A mob with a name tag is logged by that name. If the logs are short of just one mob, that's the one.
    short = [k for k, n in counts.items() if k != 'minecraft:player' and n > len(stories.get(('mob', k), []))]
    for death in renamed:
        stories.setdefault(('mob', short[0]) if len(short) == 1 else (None, None), []).append(death)

    groups = []

    def add(key, label, count, found=(), player=None, mob=None):
        if count > 0:
            lines = [f"{d['date']}: {d['story']}" for d in found]
            groups.append({'key': key, 'label': label, 'count': count, 'player': player, 'mob': mob,
                           'stones': lines + [f'{label}, date unknown'] * (count - len(lines))})

    players = {killer: found for (kind, killer), found in stories.items() if kind == 'player'}
    for killer, found in players.items():
        add(killer, found[0]['killer_name'], len(found), found, player=killer)
    add('minecraft:player', 'Unknown player' if players else 'Other players',
        counts.get('minecraft:player', 0) - sum(map(len, players.values())), mob='minecraft:player')
    for mob in (counts.keys() | {k for kind, k in stories if kind == 'mob'}) - {'minecraft:player'}:
        found = stories.get(('mob', mob), [])
        add(mob, stat_label('minecraft:killed_by', mob), max(counts.get(mob, 0), len(found)), found, mob=mob)
    groups.sort(key=lambda g: (-g['count'], g['label'].lower()))
    # The game only names the killer when something did the killing.
    found = stories.get((None, None), [])
    add('accident', 'Falls, lava and other accidents', max(accidents, len(found)), found)

    total = sum(g['count'] for g in groups)
    each = -(-total // MOST_GRAVES) or 1
    if each > 1:
        for group in groups:
            group['stones'] = [group['label']] * max(1, round(group['count'] / each))
    return {'deaths': total, 'each': each, 'groups': groups, 'stories': bool(logged) and each == 1}


# --- Player sheet ---

def top_stats(player, category, limit=8, only=None):
    stats = player_stats(player).get(category, {})
    items = [(k, v) for k, v in stats.items() if v > 0 and (only is None or only(k))]
    items.sort(key=lambda item: (-item[1], item[0]))
    top = items[0][1] if items else 0
    return [{
        'category': category, 'stat': stat,
        'label': stat_label(category, stat),
        'text': format_stat(category, stat, value),
        'share': 100 * value / top,
    } for stat, value in items[:limit]]


def player_sheet(player, players, advancements, deaths=()):
    row = next(r for r in standings(players, advancements) if r['id'] == player['id'])
    custom = 'minecraft:custom'

    sections = [{'title': 'Distance travelled', 'category': custom,
                 'entries': top_stats(player, custom, only=lambda k: k.endswith('_one_cm'))}]
    # Blocks mined, items crafted and deaths have the wall, the chest and the graveyard instead.
    for category in ['minecraft:killed', 'minecraft:used', 'minecraft:picked_up']:
        sections.append({'title': category_label(category), 'category': category,
                         'entries': top_stats(player, category)})

    # Distances have their own section above, so leave them out here.
    general = top_stats(player, custom, limit=None, only=lambda k: not k.endswith('_one_cm'))
    general.sort(key=lambda e: e['label'])

    advancements = with_ids(advancements)
    done = completed_advancements(player, advancements)
    progress = []
    for cat in dict.fromkeys(a['cat'] for a in advancements):
        group = [a for a in advancements if a['cat'] == cat]
        progress.append({
            'title': cat.capitalize(),
            'done': sum(a['id'] in done for a in group),
            'total': len(group),
            'missing': [a for a in group if a['id'] not in done],
        })

    return {
        'id': player['id'],
        'name': player['display_name'],
        'figures': [{
            'key': key, 'label': label, 'text': row['text'][key],
            'place': row['rank'][key],
            'rank': ordinal(row['rank'][key]) if row['rank'][key] else None,
        } for key, label, _ in COLUMNS],
        'wall': block_wall(player),
        'chest': chest(player) if player_stats(player) else None,
        'graveyard': graveyard(player, deaths) if player_stats(player) else None,
        'sections': [s for s in sections if s['entries']],
        'general': general,
        'progress': progress,
    }


# --- Advancements page ---

def advancement_groups(players, advancements):
    advancements = with_ids(advancements)
    done = [(p, completed_advancements(p, advancements)) for p in players]
    groups = {}
    for a in advancements:
        holders = [{'id': p['id'], 'name': p['display_name']} for p, ids in done if a['id'] in ids]
        holders.sort(key=lambda h: h['name'].lower())
        groups.setdefault(a['cat'], []).append({**a, 'holders': holders})
    for group in groups.values():
        group.sort(key=lambda a: (len(a['holders']), a['name']))
    return groups
