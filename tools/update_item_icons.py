"""Rebuilds item_icons.json, which says how to draw each item as it looks in an inventory.

Run after a Minecraft update that adds items:
    python tools/update_item_icons.py 26.4.1

Flat items are a stack of textures. Blocks are the visible faces of their 3D model,
turned the way the game turns them. Only names and numbers are saved: the images
themselves load in the visitor's browser from a public mirror of the game's assets.
"""
import concurrent.futures
import json
import math
import os
import struct
import sys

import requests

from update_block_textures import FOLIAGE, GRASS, MIRROR, TINTS

OUTPUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'item_icons.json')


# --- Geometry. Models are 16 units to a block, with the viewer looking along -z. ---

def turn(point, axis, degrees):
    x, y, z = point
    s, c = math.sin(math.radians(degrees)), math.cos(math.radians(degrees))
    return {'x': (x, y * c - z * s, y * s + z * c),
            'y': (x * c + z * s, y, z * c - x * s),
            'z': (x * c - y * s, x * s + y * c, z)}[axis]


def face_corners(side, a, b):
    """Corners of one side of a box, as the texture's top left, top right and bottom left."""
    (x0, y0, z0), (x1, y1, z1) = a, b
    return {
        'up': ((x0, y1, z0), (x1, y1, z0), (x0, y1, z1)),
        'down': ((x0, y0, z1), (x1, y0, z1), (x0, y0, z0)),
        'north': ((x1, y1, z0), (x0, y1, z0), (x1, y0, z0)),
        'south': ((x0, y1, z1), (x1, y1, z1), (x0, y0, z1)),
        'west': ((x0, y1, z0), (x0, y1, z1), (x0, y0, z0)),
        'east': ((x1, y1, z1), (x1, y1, z0), (x1, y0, z1)),
    }[side]


def default_uv(side, a, b):
    (x0, y0, z0), (x1, y1, z1) = a, b
    return {
        'up': [x0, z0, x1, z1], 'down': [x0, 16 - z1, x1, 16 - z0],
        'north': [16 - x1, 16 - y1, 16 - x0, 16 - y0], 'south': [x0, 16 - y1, x1, 16 - y0],
        'west': [z0, 16 - y1, z1, 16 - y0], 'east': [16 - z1, 16 - y1, 16 - z0, 16 - y0],
    }[side]


def project(elements, display):
    """The faces that can be seen, furthest first: (texture, tint index, uv, matrix, shade)."""
    rx, ry, rz = display.get('rotation', [0, 0, 0])
    tx, ty, _ = display.get('translation', [0, 0, 0])
    scale = display.get('scale', [1, 1, 1])
    seen = []
    for element in elements:
        for side, face in element.get('faces', {}).items():
            a, b = element['from'], element['to']
            corners, spin = face_corners(side, a, b), element.get('rotation')
            placed = []
            for corner in corners:
                if spin and 'axis' in spin:
                    origin = spin['origin']
                    corner = turn([p - o for p, o in zip(corner, origin)], spin['axis'], spin['angle'])
                    corner = [p + o for p, o in zip(corner, origin)]
                point = [(p - 8) * s for p, s in zip(corner, scale)]
                for axis, angle in (('z', rz), ('y', ry), ('x', rx)):
                    point = turn(point, axis, angle)
                placed.append((point[0] + tx, -(point[1] + ty), point[2]))
            p00, p10, p01 = placed
            p11 = tuple(p10[i] + p01[i] - p00[i] for i in range(3))
            across = [p10[i] - p00[i] for i in range(3)]
            down = [p01[i] - p00[i] for i in range(3)]
            if across[0] * down[1] - across[1] * down[0] <= 0.01:
                continue  # facing away, or edge on

            # A turned texture starts from a different corner.
            ring = [p00, p10, p11, p01]
            steps = face.get('rotation', 0) // 90
            p00, p10, p11, p01 = (ring[(i - steps) % 4] for i in range(4)) if steps else ring
            u0, v0, u1, v1 = face.get('uv') or default_uv(side, a, b)
            if u0 > u1:
                u0, u1, p00, p10, p01, p11 = u1, u0, p10, p00, p11, p01
            if v0 > v1:
                v0, v1, p00, p01, p10, p11 = v1, v0, p01, p00, p11, p10
            if u0 == u1 or v0 == v1:
                continue
            ax, ay = ((p10[i] - p00[i]) / (u1 - u0) for i in (0, 1))
            bx, by = ((p01[i] - p00[i]) / (v1 - v0) for i in (0, 1))
            matrix = [ax, ay, bx, by, p00[0] - ax * u0 - bx * v0, p00[1] - ay * u0 - by * v0]
            depth = sum(p[2] for p in (p00, p10, p01, p11)) / 4
            # Lit from above and to the left, like the game's inventory.
            facing = across[1] * down[2] - across[2] * down[1]
            shade = 0 if side in ('up', 'down') else 0.2 if facing < 0 else 0.42
            seen.append((depth, face['texture'], face.get('tintindex'),
                         [u0, v0, u1 - u0, v1 - v0], matrix, shade))
    seen.sort(key=lambda f: f[0])
    return [f[1:] for f in seen]


def unwrapped_box(texture, size, at, dims, corner):
    """A box whose texture is laid out the way the game's entity models do it, upside down."""
    (u, v), (w, h, d), (x, y, z) = at, dims, corner
    k = 16 / size

    def part(left, top, width, height):
        return {'texture': texture, 'uv': [left * k, (top + height) * k, (left + width) * k, top * k]}
    return {'from': [x, y, z], 'to': [x + w, y + h, z + d], 'faces': {
        'up': part(u + d + w, v, w, d), 'south': part(u + d, v + d, w, h),
        'east': part(u + d + w, v + d, d, h), 'west': part(u, v + d, d, h),
    }}


def chest(texture):
    return [unwrapped_box(texture, 64, (0, 19), (14, 10, 14), (1, 0, 1)),
            unwrapped_box(texture, 64, (0, 0), (14, 5, 14), (1, 9, 1)),
            unwrapped_box(texture, 64, (0, 0), (2, 4, 1), (7, 7, 15))]


def flat_part(texture, uv):
    """A piece of a texture, shown face on and as large as it can be."""
    u, v, w, h = uv
    k = 14 / max(w, h)
    return [(texture, None, uv, [k, 0, 0, k, -k * (u + w / 2), -k * (v + h / 2)], 0)]


def main(version):
    base = MIRROR.format(version)

    def get(path):
        response = requests.get(base + path, timeout=60)
        response.raise_for_status()
        return response.json()

    items = get('items/_all.json')
    models = {f'{kind}/{name}': model for kind in ('item', 'block')
              for name, model in get(f'models/{kind}/_all.json').items()}

    def clean(name):
        return name.split(':')[-1]

    def flatten(name):
        """A model with everything it inherits: (textures, elements, display, whether it's flat)"""
        textures, elements, gui, flat = {}, None, None, False
        name = clean(name)
        while name:
            if name in ('builtin/generated', 'item/generated'):
                flat = True
            model = models.get(name)
            if not model:
                break
            textures = {**model.get('textures', {}), **textures}
            elements = elements or model.get('elements')
            gui = gui or model.get('display', {}).get('gui')
            name = clean(model.get('parent', ''))
        return textures, elements, gui or {}, flat and not elements

    def resolve(textures, name):
        value = name
        for _ in range(10):
            if isinstance(value, dict):
                value = value.get('sprite')
            # A few models leave the # off.
            if not isinstance(value, str) or value.lstrip('#') not in textures:
                break
            value = textures[value.lstrip('#')]
        return clean(value) if value and not value.startswith('#') else None

    def colour(tint, item):
        if tint['type'].endswith('grass'):
            return GRASS
        value = tint.get('value', tint.get('default'))
        if isinstance(value, int):
            return f'#{value & 0xFFFFFF:06x}'
        return TINTS.get(item, FOLIAGE)

    def simplest(model):
        """Follows the game's rules to how an item looks when nothing special is going on."""
        while True:
            kind = clean(model['type'])
            if kind == 'select' or kind == 'range_dispatch':
                model = model.get('fallback') or (model.get('cases') or model['entries'])[0]['model']
            elif kind == 'condition':
                model = model['on_false']
            else:
                return kind, model

    def special(model):
        what, gui = model['model'], flatten(model['base'])[2]
        kind = clean(what['type'])
        if kind == 'chest':
            return project(chest(f"entity/chest/{clean(what['texture'])}"), gui)
        if kind == 'shulker_box':
            colour_name = clean(what['texture']).removeprefix('shulker').strip('_')
            texture = f'block/{colour_name}_shulker_box' if colour_name else 'block/shulker_box'
            faces = {side: {'texture': texture} for side in ('up', 'down', 'north', 'south', 'east', 'west')}
            return project([{'from': [0, 0, 0], 'to': [16, 16, 16], 'faces': faces}], flatten('block/block')[2])
        if kind == 'shield':
            return flat_part('entity/shield/shield_base_nopattern', [0.25, 0.25, 3, 5.5])
        if kind == 'trident':
            return ['item/trident']
        return None

    def draw(item, model):
        """A list of textures for a flat item, or a list of faces for anything else."""
        kind, model = simplest(model)
        if kind == 'composite':
            faces = []
            for part in model['models']:
                drawn = draw(item, {**part, 'shift': part.get('transformation', {}).get('translation')})
                if not drawn or isinstance(drawn[0], str):
                    return drawn
                faces += drawn
            return faces
        if kind == 'special':
            return special(model)
        if kind != 'model':
            return None
        textures, elements, gui, flat = flatten(model['model'])
        tints = [colour(t, item) for t in model.get('tints', [])]
        if flat:
            layers = []
            for i in range(5):
                texture = resolve(textures, f'#layer{i}')
                if texture:
                    tint = tints[i] if i < len(tints) and tints[i] != '#ffffff' else None
                    layers.append((texture, tint) if tint else texture)
            return layers
        if not elements:
            return None
        shift = [16 * s for s in model.get('shift') or (0, 0, 0)]
        if any(shift):
            elements = [{**e, 'from': [p + s for p, s in zip(e['from'], shift)],
                         'to': [p + s for p, s in zip(e['to'], shift)],
                         # The texture stays where it was on the model.
                         'faces': {side: {'uv': default_uv(side, e['from'], e['to']), **f}
                                   for side, f in e['faces'].items()}} for e in elements]
        return [(resolve(textures, texture), tints[index] if index is not None and index < len(tints) else None,
                 uv, matrix, shade) for texture, index, uv, matrix, shade in project(elements, gui)]

    # Many blocks share a shape, so shapes are kept once, with numbered slots for their textures.
    shapes, icons, missing, used = {}, {}, [], set()
    for item, definition in sorted(items.items()):
        if item == 'air':
            continue
        drawn = draw(item, definition['model'])
        if not drawn:
            missing.append(item)
            continue
        if isinstance(drawn[0], str) or len(drawn[0]) == 2:
            icons[item] = [list(layer) if isinstance(layer, tuple) else layer for layer in drawn]
            used.update(layer if isinstance(layer, str) else layer[0] for layer in drawn)
            continue
        slots, shape = [], []
        for texture, tint, uv, matrix, shade in drawn:
            slot = [texture, tint] if tint else texture
            if slot not in slots:
                slots.append(slot)
            shape.append([slots.index(slot), [round(n, 3) for n in uv], [round(n, 4) for n in matrix], shade])
            used.add(texture)
        key = json.dumps(shape)
        icons[item] = {'shape': shapes.setdefault(key, len(shapes)), 'textures': slots}

    # Older stats files can still use an item's previous name.
    for old, new in (('chain', 'iron_chain'),):
        icons.setdefault(old, icons.get(new))

    # Animated textures are a column of frames. Only the first is shown, but the height is needed.
    animated = set()
    for folder in sorted({t.rsplit('/', 1)[0] for t in used}):
        animated |= {f"{folder}/{f.removesuffix('.png.mcmeta')}" for f in get(f'textures/{folder}/_list.json')['files']
                     if f.endswith('.png.mcmeta')}

    def frames(texture):
        response = requests.get(f'{base}textures/{texture}.png', headers={'Range': 'bytes=0-32'}, timeout=60)
        response.raise_for_status()
        width, height = struct.unpack('>II', response.content[16:24])
        return texture, height // width

    with concurrent.futures.ThreadPoolExecutor(8) as pool:
        tall = {t: n for t, n in pool.map(frames, sorted(used & animated)) if n > 1}

    with open(OUTPUT, 'w', encoding='utf-8', newline='\n') as f:
        f.write('{"textures":' + json.dumps(f'{base}textures/') + ',\n"frames":' + json.dumps(tall, separators=(',', ':')))
        f.write(',\n"shapes":[\n' + ',\n'.join(json.dumps(json.loads(s), separators=(',', ':')) for s in shapes))
        f.write('\n],\n"items":{\n' + ',\n'.join(
            f'{json.dumps(i)}:{json.dumps(icon, separators=(",", ":"))}' for i, icon in icons.items()) + '\n}}\n')
    print(f'{len(icons)} items mapped with {len(shapes)} shapes. No icon for: {", ".join(missing) or "none"}')


if __name__ == '__main__':
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
