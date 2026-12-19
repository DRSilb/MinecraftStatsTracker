"""Where each mob's face is on its texture.

The game keeps this in its model code, so it can't be generated the way
block_textures.json is. A few faces are cut wide because the eyes sit on the
sides of the head. Each entry is (texture, texture size in model pixels,
pieces), and each piece is (x, y, width, height, left, top): the rectangle to
cut out, and where to put it. Later pieces go on top. A piece can end with
another texture of the same size, for layers such as eyes and clothes.
"""

HUMAN = [(8, 8, 8, 8, 0, 0)]
HATTED = HUMAN + [(40, 8, 8, 8, 0, 0)]
# Villager-shaped heads are taller, with a nose that hangs below.
VILLAGER = [(8, 8, 8, 10, 0, 0), (26, 2, 2, 4, 3, 7)]
PIGLIN = [(8, 8, 10, 8, 0, 0), (32, 2, 4, 4, 3, 4)]
CAT = [(5, 5, 5, 4, 0, 0), (2, 26, 3, 2, 1, 2)]
COW = [(6, 6, 8, 8, 0, 0), (2, 34, 6, 3, 1, 5)]
CHICKEN = [(3, 3, 4, 6, 0, 0), (16, 2, 4, 2, 0, 2), (16, 6, 2, 2, 1, 4)]
GUARDIAN = [(16, 16, 12, 12, 0, 0), (9, 1, 2, 2, 5, 5)]
HORSE = [(7, 20, 6, 5, 0, 0), (5, 30, 4, 5, 1, 2)]
HOGLIN = [(80, 20, 14, 6, 0, 0)]
LLAMA = [(6, 20, 8, 10, 0, 0), (9, 9, 4, 4, 2, 3)]
SQUID = [(12, 12, 12, 16, 0, 0)]
SPIDER = [(40, 12, 8, 8, 0, 0)]
# The outer jelly goes first here, or it would cover the eyes.
SLIME = [(6, 22, 6, 6, 1, 1), (8, 8, 8, 8, 0, 0), (34, 2, 2, 2, 1, 2), (34, 6, 2, 2, 5, 2), (33, 9, 1, 1, 4, 5)]
# Built from eight slices, one pixel tall each.
MAGMA_CUBE = [(8 if i < 4 else 40, 8 + 9 * (i % 4), 8, 1, 0, i) for i in range(8)]

# These swim side-on or stand still, so their inventory icon says more than a face.
ICONS = {'armor_stand', 'cod', 'pufferfish', 'salmon', 'tropical_fish'}

FACES = {
    'allay': ('allay/allay', (32, 32), [(5, 5, 5, 5, 0, 0)]),
    'armadillo': ('armadillo/armadillo', (64, 64), [(44, 17, 5, 5, 0, 0)]),
    'axolotl': ('axolotl/axolotl_lucy', (64, 64), [(5, 6, 8, 5, 0, 0)]),
    'bat': ('bat/bat', (32, 32), [(2, 9, 4, 3, 0, 0)]),
    'bee': ('bee/bee', (64, 64), [(10, 10, 7, 7, 0, 0)]),
    'blaze': ('blaze/blaze', (64, 32), HUMAN),
    'bogged': ('skeleton/bogged', (64, 32), HUMAN + [(8, 8, 8, 8, 0, 0, 'skeleton/bogged_overlay')]),
    'breeze': ('breeze/breeze', (32, 32), HUMAN + [(8, 8, 8, 8, 0, 0, 'breeze/breeze_eyes')]),
    'camel': ('camel/camel', (128, 128), [(26, 7, 10, 9, 0, 0)]),
    'cat': ('cat/cat_tabby', (64, 32), CAT),
    'cave_spider': ('spider/cave_spider', (64, 32), SPIDER),
    'chicken': ('chicken/chicken_temperate', (64, 32), CHICKEN),
    'copper_golem': ('copper_golem/copper_golem', (64, 64), [(10, 10, 8, 5, 0, 0)]),
    'cow': ('cow/cow_temperate', (64, 64), COW),
    'creaking': ('creaking/creaking', (64, 64), [(6, 6, 6, 10, 0, 0)]),
    'creeper': ('creeper/creeper', (64, 32), HUMAN),
    'dolphin': ('dolphin/dolphin', (64, 64), [(6, 6, 8, 7, 0, 0), (4, 17, 2, 2, 3, 5)]),
    'donkey': ('horse/donkey', (64, 64), HORSE),
    'drowned': ('zombie/drowned', (64, 64), HUMAN + [(8, 8, 8, 8, 0, 0, 'zombie/drowned_outer_layer')]),
    'elder_guardian': ('guardian/guardian_elder', (64, 64), GUARDIAN),
    'ender_dragon': ('enderdragon/dragon', (256, 256), [(128, 46, 16, 16, 0, 0), (192, 60, 12, 5, 2, 8)]),
    'enderman': ('enderman/enderman', (64, 32), HUMAN + [(8, 24, 8, 8, 0, 0), (8, 8, 8, 8, 0, 0, 'enderman/enderman_eyes')]),
    'endermite': ('endermite/endermite', (64, 32), [(2, 2, 4, 3, 0, 0)]),
    'evoker': ('illager/evoker', (64, 64), VILLAGER),
    'fox': ('fox/fox', (48, 32), [(7, 11, 8, 6, 0, 2), (9, 21, 4, 2, 2, 6), (9, 2, 2, 2, 0, 0), (16, 2, 2, 2, 6, 0)]),
    'frog': ('frog/frog_temperate', (48, 48), [(9, 22, 7, 3, 0, 2), (3, 3, 3, 2, 0, 0), (3, 8, 3, 2, 4, 0)]),
    'ghast': ('ghast/ghast', (64, 32), [(16, 16, 16, 16, 0, 0)]),
    'glow_squid': ('squid/glow_squid', (64, 32), SQUID),
    'goat': ('goat/goat', (64, 64), [(44, 56, 5, 7, 0, 0)]),
    'guardian': ('guardian/guardian', (64, 64), GUARDIAN),
    'happy_ghast': ('ghast/happy_ghast', (64, 64), [(16, 16, 16, 16, 0, 0)]),
    'hoglin': ('hoglin/hoglin', (128, 64), HOGLIN),
    'horse': ('horse/horse_brown', (64, 64), HORSE),
    'husk': ('zombie/husk', (64, 64), HATTED),
    'illusioner': ('illager/illusioner', (64, 64), VILLAGER),
    'iron_golem': ('iron_golem/iron_golem', (128, 128), VILLAGER),
    'llama': ('llama/llama_creamy', (128, 64), LLAMA),
    'magma_cube': ('slime/magmacube', (64, 64), MAGMA_CUBE),
    'mooshroom': ('cow/mooshroom_red', (64, 64), COW),
    'mule': ('horse/mule', (64, 64), HORSE),
    'ocelot': ('cat/ocelot', (64, 32), CAT),
    'panda': ('panda/panda', (64, 64), [(9, 15, 13, 10, 0, 0), (47, 18, 7, 5, 3, 5)]),
    'parched': ('skeleton/parched', (64, 64), HUMAN),
    'parrot': ('parrot/parrot_red_blue', (32, 32), [(3, 4, 4, 3, 0, 0)]),
    'phantom': ('phantom/phantom', (64, 64), [(5, 5, 7, 3, 0, 0), (5, 5, 7, 3, 0, 0, 'phantom/phantom_eyes')]),
    'pig': ('pig/pig_temperate', (64, 64), HUMAN + [(17, 17, 4, 3, 2, 4)]),
    'piglin': ('piglin/piglin', (64, 64), PIGLIN),
    'piglin_brute': ('piglin/piglin_brute', (64, 64), PIGLIN),
    'pillager': ('illager/pillager', (64, 64), VILLAGER),
    'player': ('player/wide/steve', (64, 64), HATTED),
    'polar_bear': ('bear/polarbear', (128, 64), [(7, 7, 7, 7, 0, 0), (3, 47, 5, 3, 1, 4)]),
    'rabbit': ('rabbit/rabbit_brown', (64, 64), [(5, 21, 5, 5, 0, 4), (27, 1, 2, 4, 0, 0), (34, 1, 2, 4, 3, 0)]),
    'ravager': ('illager/ravager', (128, 128), [(16, 16, 16, 20, 0, 0), (4, 4, 4, 8, 6, 12)]),
    'sheep': ('sheep/sheep', (64, 32), [(8, 8, 6, 6, 0, 0)]),
    'shulker': ('shulker/shulker', (64, 64), [(6, 58, 6, 6, 0, 0)]),
    'silverfish': ('silverfish/silverfish', (64, 32), [(2, 2, 3, 2, 0, 0)]),
    'skeleton': ('skeleton/skeleton', (64, 32), HUMAN),
    'skeleton_horse': ('horse/horse_skeleton', (64, 64), HORSE),
    'slime': ('slime/slime', (64, 32), SLIME),
    'snow_golem': ('snow_golem/snow_golem', (64, 64), HUMAN),
    'spider': ('spider/spider', (64, 32), SPIDER + [(40, 12, 8, 8, 0, 0, 'spider/spider_eyes')]),
    'squid': ('squid/squid', (64, 32), SQUID),
    'stray': ('skeleton/stray', (64, 32), HUMAN + [(8, 8, 8, 8, 0, 0, 'skeleton/stray_overlay')]),
    'strider': ('strider/strider', (64, 128), [(16, 16, 16, 14, 0, 0)]),
    'trader_llama': ('llama/llama_brown', (128, 64), LLAMA),
    'turtle': ('turtle/turtle', (128, 64), [(6, 6, 12, 5, 0, 0)]),
    'vex': ('illager/vex', (32, 32), [(5, 5, 5, 5, 0, 0)]),
    'villager': ('villager/villager', (64, 64), VILLAGER),
    'vindicator': ('illager/vindicator', (64, 64), VILLAGER),
    'wandering_trader': ('wandering_trader/wandering_trader', (64, 64), VILLAGER),
    'warden': ('warden/warden', (128, 128), [(10, 42, 16, 16, 0, 0)]),
    'witch': ('witch/witch', (64, 128), VILLAGER),
    'wither': ('wither/wither', (64, 64), HUMAN),
    'wither_skeleton': ('skeleton/wither_skeleton', (64, 32), HUMAN),
    'wolf': ('wolf/wolf', (64, 32), [(4, 4, 6, 6, 0, 2), (4, 14, 3, 3, 1, 5), (17, 15, 2, 2, 0, 0), (17, 15, 2, 2, 4, 0)]),
    'zoglin': ('hoglin/zoglin', (128, 64), HOGLIN),
    'zombie': ('zombie/zombie', (64, 64), HATTED),
    'zombie_horse': ('horse/horse_zombie', (64, 64), HORSE),
    'zombie_villager': ('zombie_villager/zombie_villager', (64, 64), VILLAGER),
    'zombified_piglin': ('piglin/zombified_piglin', (64, 64), PIGLIN),
}
