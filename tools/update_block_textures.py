"""Rebuilds block_textures.json, which says which texture stands for each block.

Run after a Minecraft update that adds blocks:
    python tools/update_block_textures.py 26.4.1

Only names are saved. The images themselves load in the visitor's browser from
the same public mirror of the game's assets.
"""
import json
import os
import sys

import requests

MIRROR = 'https://cdn.jsdelivr.net/gh/InventivetalentDev/minecraft-assets@{}/assets/minecraft/'
OUTPUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'block_textures.json')

# Which face to show, best first.
FACES = ['all', 'front', 'side', 'north', 'cross', 'crop', 'plant', 'flowerbed', 'wall', 'texture', 'pane', 'particle']

# These textures are grey in the files and coloured by the game, depending on biome.
GRASS, FOLIAGE = '#91bd59', '#77ab2f'
TINTS = {
    'spruce_leaves': '#619961', 'birch_leaves': '#80a755', 'lily_pad': '#208030',
    'cherry_leaves': None, 'pale_oak_leaves': None, 'leaf_litter': '#a17448', 'redstone_wire': '#e01800', 'vine': FOLIAGE,
}


def main(version):
    base = MIRROR.format(version)

    def get(path):
        response = requests.get(base + path, timeout=60)
        response.raise_for_status()
        return response.json()

    states = get('blockstates/_all.json')
    models = get('models/block/_all.json')
    files = {f[:-4] for f in get('textures/block/_list.json')['files'] if f.endswith('.png')}

    def model_for(state):
        if 'variants' in state:
            variants = state['variants']
            # Crops: show them fully grown.
            key = max(variants, key=lambda k: int(k.split('age=')[1].split(',')[0]) if 'age=' in k else -1)
            chosen = variants[key]
        else:
            chosen = state['multipart'][0]['apply']
        chosen = chosen[0] if isinstance(chosen, list) else chosen
        return chosen['model'].split(':')[-1].removeprefix('block/')

    def textures_for(name):
        textures, elements = {}, None
        while name in models:
            model = models[name]
            textures = {**model.get('textures', {}), **textures}
            elements = elements or model.get('elements')
            name = model.get('parent', '').split(':')[-1].removeprefix('block/')
        return textures, elements or []

    def resolve(textures, face):
        value = textures.get(face)
        for _ in range(10):
            if isinstance(value, dict):
                value = value.get('sprite')
            if not isinstance(value, str) or not value.startswith('#'):
                break
            value = textures.get(value[1:])
        name = (value or '').split(':')[-1].removeprefix('block/')
        return name if name in files else None

    blocks, missing = {}, []
    for block, state in sorted(states.items()):
        textures, elements = textures_for(model_for(state))
        picked = next((t for t in (resolve(textures, f) for f in FACES + sorted(textures)) if t), None)
        if not picked:
            missing.append(block)
            continue
        tint = TINTS.get(block, FOLIAGE if block.endswith('_leaves') else GRASS)
        tinted = any(
            'tintindex' in face and resolve(textures, face['texture'].lstrip('#')) == picked
            for element in elements for face in element.get('faces', {}).values()
        )
        blocks[block] = [picked, tint] if tinted and tint else [picked]

    # Older stats files can still use a block's previous name.
    blocks['chain'] = blocks.get('iron_chain', blocks.get('chain'))

    with open(OUTPUT, 'w', encoding='utf-8', newline='\n') as f:
        json.dump({'textures': base + 'textures/block/', 'blocks': blocks}, f, indent=0, separators=(',', ':'))
        f.write('\n')
    print(f'{len(blocks)} blocks mapped. No texture for: {", ".join(missing) or "none"}')


if __name__ == '__main__':
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
