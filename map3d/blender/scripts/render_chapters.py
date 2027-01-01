"""Render the remaining itinerary chapters, in the style of render_postcards.py.

blender -b --factory-startup --python-exit-code 1 -P map3d/blender/scripts/render_chapters.py
Add "-- akaroa haast" to render only some of them.
"""
from math import cos, exp, hypot, pi, sin
from pathlib import Path
from random import Random
import sys

import bpy
from mathutils import Vector, noise

sys.path.insert(0, str(Path(__file__).resolve().parent))
import render_postcards as base  # noqa: E402

W, D, TAU = base.W, base.D, 2*pi
EXTRA = {
    'lake': '#4fb1b6', 'forest': '#3a5d49', 'green': '#5a7d63', 'grass': '#c2a56c',
    'lawn': '#86a566', 'hill': '#9dab6b', 'bush': '#4b7052', 'gravel': '#b7b4a5',
    'road': '#5b6262', 'line': '#f2eedd', 'red': '#a8402f', 'roof': '#7f8a88',
    'white': '#f3f1e8', 'timber': '#8a5b3c', 'rope': '#cdb893', 'steel': '#8e9c9d',
    'daffodil': '#f0c33c', 'glass': '#31566a', 'cloud': '#f7f8f5', 'dolphin': '#6f7f86',
    'blue': '#5cc3cf', 'rug': '#d9a093', 'rendang': '#8a4527', 'leaf': '#6d9a4a', 'tea': '#a5673a', 'bread': '#c98f50', 'pine': '#1f5a49', 'concrete': '#c3c2b7', 'lamp': '#ffd98a',
}


def rough(x, y, scale=1.0, seed=3.6):
    return noise.fractal(Vector((x*.93*scale, y*1.22*scale, seed)), 1.05, 2.0, 3)


def ridge(x, y, peaks, steep=1.18):
    top = max(h - hypot((x-a)*.91, (y-b)*1.36)*steep for a, b, h in peaks)
    return top + .25*rough(x, y) + .095*sin(x*8+y*3)


def river(x, y, bend=.5, width=.42, centre=0.0):
    return abs(x-(centre+bend*sin(y*1.27)))-width


# ---- land shapes: height at a point, and the colour of a face at that height ----
def christchurch(x, y):
    hills = ridge(x, y, [(-3.6, 2.2, .78), (-1.9, 2.5, .95), (.2, 2.6, .8), (2.1, 2.45, .98), (3.9, 1.9, .7)], .8)
    avon = abs(y+1.72+.26*sin(x*1.35))-.3
    return max(hills, min(.2+.03*rough(x, y), avon*1.1-.06))


def teanau(x, y):
    peaks = ridge(x, y, [(-3.9, .9, 1.5), (-2.7, 1.7, 1.75), (-1.2, 2.2, 1.45), (.5, 2.3, 1.7), (2.0, 2.0, 1.5), (3.4, 1.4, 1.65)])
    return max(peaks, -.18, .42*(-2.2-x)+.1*rough(x, y)-.1*y)


def queenstown(x, y):
    # The Remarkables: a serrated wall behind the lake.
    teeth = .34*abs(sin(x*3.1))+.16*abs(sin(x*7.3+1))
    wall = 1.75+teeth-hypot((x-1.2)*.33, (y-2.0)*1.5)*1.25+.16*rough(x, y, 1.6)
    left = 1.25-hypot((x+4.3)*.8, (y-1.3)*1.0)*.85+.14*rough(x, y)
    town = min(.2, (-1.02-x)*1.5+.35*sin(y*1.4)+.1)
    return max(wall, left, town, -.18)


def glenorchy(x, y):
    peaks = ridge(x, y, [(-3.8, 1.3, 1.7), (-2.5, 2.0, 2.15), (-1.0, 2.35, 1.75), (.9, 2.3, 2.2), (2.3, 1.95, 1.8), (3.8, 1.2, 1.6)], 1.25)
    shore = (-1.28-y+.16*sin(x*1.7))*.9
    return max(peaks, min(.2, shore)+.03*rough(x, y), -.18)


def haast(x, y):
    gorge = river(x, y, .34, .62, .1)
    banks = min(.62+.16*rough(x, y), gorge*1.5-.1)
    peaks = ridge(x, y, [(-3.4, 1.6, 1.9), (-1.9, 2.2, 1.6), (1.9, 2.2, 1.75), (3.5, 1.5, 1.95)])
    return max(peaks, banks, -.2)


def arthurs(x, y):
    peaks = ridge(x, y, [(-3.6, .9, 1.75), (-2.6, 1.8, 2.35), (-1.1, 2.4, 1.5), (1.2, 2.4, 1.55), (2.6, 1.8, 2.3), (3.7, .8, 1.85)], 1.15)
    valley = min(.9, max(-.2, (abs(x-.15*sin(y*2))-.5)*.52))+.12*rough(x, y)
    return max(peaks, valley-.03*(y+1))


def akaroa(x, y):
    rim = ridge(x, y, [(-4.0, .4, 1.15), (-3.0, 1.5, 1.3), (-1.4, 2.2, 1.12), (.4, 2.4, 1.25), (2.2, 2.0, 1.1), (3.8, 1.0, 1.0)], .92)
    head = .98-hypot((x-2.75)*.85, (y+.75)*1.25)*.82+.1*rough(x, y)
    return max(rim, min(head, .72+.05*rough(x, y)), -.18)


def changi(x, y):
    coast = (y+2.05+.12*sin(x*1.6))*1.4
    return min(.16, coast) if coast > -.18 else -.18


def lakeside(x, y):
    peaks = ridge(x, y, [(-3.4, 1.6, 1.2), (-2.1, 2.1, 1.6), (-.7, 2.4, 1.2), (.8, 2.35, 1.5), (2.2, 2.05, 1.25), (3.5, 1.6, 1.05)])
    shore = (.18-y+.2*sin(x*1.1+.6))*.9
    return max(peaks, min(.22, shore), -.18)


def alps(x, y):
    return max(ridge(x, y, [(-3.5, .6, 1.2), (-2.4, 1.3, 1.7), (-1.1, .7, 1.4), (.2, 1.5, 1.95), (1.3, .4, 1.35), (2.5, 1.2, 1.8), (3.6, .3, 1.15), (-1.9, -.8, .85), (.6, -.9, .9), (2.4, -.8, .8)], 1.05), .1+.08*rough(x, y))


def tint(snow=1.05, rock=.95, low='green', shore=None, water='lake', mid='stone'):
    def pick(x, y, z):
        if z < .019:
            return water
        if shore and z < .12:
            return shore
        if z > snow+.16*sin(x*4+y*3)+.18*abs(cos(x*3-y)):
            return 'snow'
        if z > rock:
            return 'granite' if z > rock+.25 else mid
        return low(x, y, z) if callable(low) else low
    return pick


def patches(a, b):
    return lambda x, y, z: a if rough(x, y, .85, 11.3) > .02 else b


SCENES = {
    'christchurch': dict(land=christchurch, look=tint(9, 9, lambda x, y, z: 'lawn' if z < .32 else ('hill' if rough(x, y, .9, 8.1) > -.05 else 'meadow'), water='lake')),
    'teanau': dict(land=teanau, look=tint(1.2, .95, lambda x, y, z: 'forest' if z < .5 else 'green', water='fiord'), dusk=True),
    'queenstown': dict(land=queenstown, look=tint(1.12, .55, patches('bush', 'green'), 'gravel', mid='stone')),
    'glenorchy': dict(land=glenorchy, look=tint(1.15, .7, patches('meadow', 'grass'), 'gravel')),
    'haast': dict(land=haast, look=tint(1.35, 1.12, patches('forest', 'bush'), 'gravel', 'blue')),
    'arthurs': dict(land=arthurs, look=tint(1.25, .95, patches('bush', 'grass'), 'gravel', 'blue')),
    'akaroa': dict(land=akaroa, look=tint(9, 9, lambda x, y, z: 'hill' if rough(x, y, .8, 7.7) > -.12 else ('bush' if z > .35 else 'lawn'), 'beach')),
    'changi': dict(land=changi, look=tint(9, 9, 'lawn', 'beach'), dusk=True),
    'picnic': dict(land=lakeside, look=tint(.95, .62, lambda x, y, z: 'lawn' if y < .4 else 'hill', 'beach')),
    'homeward': dict(land=alps, look=tint(.72, .5, 'bush', mid='stone'), dawn=True),
}


def ground(land, look, mats):
    rings, segments = 74, 200
    verts, faces, colors = [(0, 0, max(land(0, 0), 0))], [], []

    def ix(i, j):
        return 1+(i-1)*segments+j % segments
    for i in range(1, rings+1):
        r = i/rings
        for j in range(segments):
            a = TAU*j/segments
            edge = 1+.018*sin(5*a+1)+.012*sin(9*a)
            x, y = W*r*cos(a)*edge, D*r*sin(a)*edge
            verts.append((x, y, max(land(x, y), 0)))

    def surface(tri):
        x, y, z = [sum(verts[i][k] for i in tri)/3 for k in range(3)]
        faces.append(tri)
        colors.append(look(x, y, z))
    for j in range(segments):
        surface((0, ix(1, j), ix(1, j+1)))
    for i in range(1, rings):
        for j in range(segments):
            a, b, c, d = ix(i, j), ix(i+1, j), ix(i+1, j+1), ix(i, j+1)
            surface((a, b, c))
            surface((a, c, d))
    previous = [ix(rings, j) for j in range(segments)]
    for z, scale, color in [(-.14, 1., 'strata'), (-.22, .994, 'earth'), (-.29, .985, 'strata'), (-.45, .96, 'earth')]:
        current = []
        for j in range(segments):
            a = TAU*j/segments
            edge = (1+.018*sin(5*a+1)+.012*sin(9*a))*scale
            current.append(len(verts))
            verts.append((W*cos(a)*edge, D*sin(a)*edge, z+.016*sin(7*a)))
        for j, p in enumerate(previous):
            k = (j+1) % segments
            faces.append((p, current[j], current[k], previous[k]))
            colors.append(color)
        previous = current
    faces.append(tuple(reversed(previous)))
    colors.append('earth')
    base.mesh('Land', verts, faces, colors, mats)


class Kit:
    """Small triangle builder shared by the hand-made props."""

    def __init__(self):
        self.verts, self.faces, self.colors = [], [], []

    def face(self, points, color):
        start = len(self.verts)
        self.verts.extend(tuple(p) for p in points)
        self.faces.append(tuple(range(start, start+len(points))))
        self.colors.append(color)

    def beam(self, a, b, half, color, tall=None):
        """A box from a to b."""
        a, b = Vector(a), Vector(b)
        along = (b-a).normalized()
        side = along.cross(Vector((0, 0, 1)))
        side = side.normalized() if side.length > .01 else Vector((1, 0, 0))
        up = side.cross(along).normalized()*(tall or half)
        side *= half
        ring = [side+up, -side+up, -side-up, side-up]
        for i in range(4):
            j = (i+1) % 4
            self.face([a+ring[i], a+ring[j], b+ring[j], b+ring[i]], color)
        self.face([a+r for r in ring], color)
        self.face([b+r for r in reversed(ring)], color)

    def drum(self, centre, radii, heights, color, sides=12):
        x, y, z = centre
        rows = [[(x+r*cos(TAU*j/sides), y+r*sin(TAU*j/sides), z+h) for j in range(sides)]
                for r, h in zip(radii, heights)]
        for low, high in zip(rows, rows[1:]):
            for j in range(sides):
                k = (j+1) % sides
                self.face([low[j], low[k], high[k], high[j]], color)
        self.face(rows[-1], color)

    def ball(self, centre, radius, color, squash=.8, rng=None):
        x, y, z = centre
        rows = []
        for i in range(1, 6):
            t = pi*i/6
            rows.append([(x+radius*sin(t)*cos(TAU*j/9+i*.3)*(1+(rng.uniform(-.08, .08) if rng else 0)),
                          y+radius*sin(t)*sin(TAU*j/9+i*.3), z+radius*squash*cos(t)) for j in range(9)])
        top, bottom = (x, y, z+radius*squash), (x, y, z-radius*squash)
        for j in range(9):
            k = (j+1) % 9
            self.face([top, rows[0][j], rows[0][k]], color)
            self.face([bottom, rows[-1][k], rows[-1][j]], color)
            for a, b in zip(rows, rows[1:]):
                self.face([a[j], b[j], b[k], a[k]], color)

    def done(self, name, mats):
        base.mesh(name, self.verts, self.faces, self.colors, mats)


def scatter(name, spots, land):
    """Import one tree and place linked copies: (x, y, height)."""
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(base.ASSETS/(name+'.glb')))
    parts = [o for o in set(bpy.data.objects)-before if o.type == 'MESH']
    bpy.context.view_layer.update()
    shapes = [(o.data, o.matrix_world.copy()) for o in parts]
    for o in set(bpy.data.objects)-before:
        bpy.data.objects.remove(o)
    rng = Random(len(spots))
    for x, y, height in spots:
        root = bpy.data.objects.new(name, None)
        bpy.context.scene.collection.objects.link(root)
        root.location = (x, y, max(land(x, y), 0)-.02)
        root.scale = (height,)*3
        root.rotation_euler.z = rng.random()*TAU
        for data, matrix in shapes:
            o = bpy.data.objects.new(name, data)
            bpy.context.scene.collection.objects.link(o)
            o.parent = root
            o.matrix_basis = matrix


def spread(land, count, seed, accept, size):
    """Random spots inside the plate that satisfy accept(x, y, z)."""
    rng, spots = Random(seed), []
    for _ in range(count*60):
        if len(spots) == count:
            break
        x, y = rng.uniform(-W, W), rng.uniform(-D, D)
        z = land(x, y)
        if (x/W)**2+(y/D)**2 > .9 or z < .1 or not accept(x, y, z):
            continue
        if any(hypot(x-a, y-b) < size[0]*.62 for a, b, _ in spots):
            continue
        spots.append((x, y, rng.uniform(*size)))
    return sorted(spots, key=lambda s: -s[1])


def ripples(land, mats, seed=5, color='foam'):
    kit, rng = Kit(), Random(seed)
    for _ in range(900):
        x, y = rng.uniform(-W, W), rng.uniform(-D, D)
        if (x/W)**2+(y/D)**2 > .92 or land(x, y) > -.06:
            continue
        s = rng.uniform(.04, .15)
        kit.face([(x-s, y, .024), (x+s, y+.01, .024), (x+.018, y+.022, .024)], color)
        if len(kit.faces) > 150:
            break
    kit.done('Ripples', mats)


def road(land, path, mats, half=.1, lift=.03, markings=True):
    """A sealed strip through path(t) -> (x, y, z or None), t in 0..1."""
    kit, points = Kit(), []
    for i in range(61):
        x, y, z = path(i/60)
        points.append(Vector((x, y, (max(land(x, y), 0) if z is None else z)+lift)))
    for i in range(60):
        a, b = points[i], points[i+1]
        side = (b-a).cross(Vector((0, 0, 1))).normalized()
        kit.face([a+side*half, a-side*half, b-side*half, b+side*half], 'road')
        if markings and i % 4 < 2:
            up = Vector((0, 0, .008))
            kit.face([a+side*.008+up, a-side*.008+up, b-side*.008+up, b+side*.008+up], 'line')
    kit.done('Road', mats)


# ---- what stands in each scene ----
def dress_christchurch(land, mats, rng):
    base.model('mosque', 2.05, (-1.35, .05), .17, -.32)
    base.model('city', 1.55, (2.35, .95), .12, .22)
    scatter('beech_tree', [(-3.35, .3, .85), (-2.9, -.65, .7), (.45, .75, .8), (.95, -.35, .72), (3.55, .1, .75), (2.2, -.55, .66), (-3.75, -.35, .62), (1.25, 1.25, .75)], land)
    kit = Kit()
    for _ in range(420):  # daffodils along the Avon
        x = rng.uniform(-3.6, 3.7)
        side = rng.choice((-1, 1))
        y = -1.72-.26*sin(x*1.35)+side*rng.uniform(.52, .8)
        if (x/W)**2+(y/D)**2 > .88 or sin(x*2.4+side) < -.1:
            continue
        z = max(land(x, y), .02)
        h = rng.uniform(.07, .11)
        kit.face([(x-.008, y, z), (x+.008, y, z), (x, y, z+h)], 'bush')
        kit.ball((x, y, z+h), .026, 'daffodil', .9)
    # A footbridge over the river.
    bx = .15
    by = -1.72-.26*sin(bx*1.35)
    last = None
    for i in range(13):
        t = i/12
        p = Vector((bx+.12*t, by-.62+1.24*t, .17+.2*sin(pi*t)))
        if last:
            kit.beam(last, p, .15, 'timber', .022)
            for s in (-.14, .14):
                kit.beam(last+Vector((s, 0, .15)), p+Vector((s, 0, .15)), .012, 'white')
        for s in (-.14, .14):
            kit.beam(p+Vector((s, 0, 0)), p+Vector((s, 0, .16)), .01, 'white')
        last = p
    kit.done('Riverside', mats)
    ripples(land, mats)


def dress_teanau(land, mats, rng):
    base.model('glowworm_cave', 3.0, (-1.55, -.3), -.03, .12)
    base.model('boat', 1.3, (1.75, -1.15), .004, -1.02)
    scatter('pine_tree', spread(land, 46, 8, lambda x, y, z: z < .85 and hypot(x+1.55, y+.3) > 1.5, (.3, .5)), land)
    kit = Kit()
    for _ in range(46):  # glow-worm lights under the arch
        a, r = rng.random()*pi, rng.uniform(.2, .72)
        kit.ball((-1.62+r*cos(a)*.9, -.55+rng.uniform(-.2, .35), .62+r*sin(a)*.42), .014, 'glow', 1)
    kit.done('Glow-worms', mats)
    ripples(land, mats)


def dress_queenstown(land, mats, rng):
    for row in range(4):
        for i in range(5):
            x, y = -3.75+i*.6+rng.uniform(-.08, .08)+(row % 2)*.26, -1.25+row*.56+rng.uniform(-.06, .06)
            if x < -1.42 and land(x, y) > .1 and (x/W)**2+(y/D)**2 < .86:
                cottage(land, x, y, rng, mats, .15, ('roof', 'timber', 'roof', 'red'))
    scatter('pine_tree', [(-3.05, -1.55, .3), (-2.2, -.68, .34), (-3.35, -.42, .36), (-1.75, -.12, .32), (-2.75, .18, .38)], land)
    base.model('boat', 1.45, (.75, -1.3), .004, -1.15)
    scatter('pine_tree', spread(land, 58, 4, lambda x, y, z: z < .75 and y > .55, (.26, .46)), land)
    kit = Kit()
    for i in range(6):  # the town wharf
        kit.beam((-1.15+i*.24, -1.42, .13), (-1.15+(i+1)*.24, -1.42, .13), .14, 'timber', .02)
        for s in (-.12, .12):
            kit.beam((-1.05+i*.24, -1.42+s, -.02), (-1.05+i*.24, -1.42+s, .24), .016, 'timber')
    kit.done('Wharf', mats)
    ripples(land, mats)


def dress_glenorchy(land, mats, rng):
    kit = Kit()
    # The red wharf shed.
    x0, x1, y0, y1, z0, eave, top = -1.2, .3, -1.3, -.5, .2, .82, 1.2
    ym = (y0+y1)/2
    for x in (x0, x1):
        kit.face([(x, y0, z0), (x, y1, z0), (x, y1, eave), (x, ym, top), (x, y0, eave)], 'red')
    for y in (y0, y1):
        kit.face([(x0, y, z0), (x1, y, z0), (x1, y, eave), (x0, y, eave)], 'red')
    for y, s in ((y0, -1), (y1, 1)):
        o = .1
        kit.face([(x0-o, y+s*o, eave-.08), (x1+o, y+s*o, eave-.08), (x1+o, ym, top+.03), (x0-o, ym, top+.03)], 'roof')
    for x in (-.98, -.02):  # white-framed doors facing the lake
        kit.face([(x-.15, y0-.012, z0+.02), (x+.15, y0-.012, z0+.02), (x+.15, y0-.012, .66), (x-.15, y0-.012, .66)], 'white')
        kit.face([(x-.12, y0-.018, z0+.02), (x+.12, y0-.018, z0+.02), (x+.12, y0-.018, .63), (x-.12, y0-.018, .63)], 'timber')
    for a, b in (((x0, y0, eave-.03), (x1, y0, eave-.03)), ((x0, y0, z0), (x0, y0, eave)), ((x1, y0, z0), (x1, y0, eave))):
        kit.beam(Vector(a)-Vector((0, .01, 0)), Vector(b)-Vector((0, .01, 0)), .018, 'white')
    kit.face([(-.74, y0-.014, .46), (-.24, y0-.014, .46), (-.24, y0-.014, .62), (-.74, y0-.014, .62)], 'white')
    # The jetty runs out over the lake.
    for i in range(17):
        y = -.62-i*.02
        x = .42+i*.17
        kit.beam((x, -1.12, .2), (x+.155, -1.12, .2), .2, 'timber', .02)
        if i % 3 == 0:
            for s in (-.18, .18):
                kit.beam((x+.05, -1.12+s, -.02), (x+.05, -1.12+s, .3), .02, 'timber')
    kit.beam((x0-.2, -1.18, .185), (.45, -1.18, .185), .28, 'timber', .02)
    kit.done('Wharf shed', mats)
    base.model('lone_tree', 1.5, (-2.95, -1.1), -.1, .6)
    scatter('pine_tree', spread(land, 34, 12, lambda x, y, z: .25 < z < .75 and y > .2, (.24, .42)), land)
    scatter('beech_tree', [(-3.8, -.35, .6), (-2.1, -1.75, .5)], land)
    ripples(land, mats)


def dress_haast(land, mats, rng):
    kit = Kit()
    a, b, z = Vector((-1.35, -.72, .86)), Vector((1.5, -.72, .86)), .86
    n = 22
    deck = [a.lerp(b, i/n)-Vector((0, 0, .1*sin(pi*i/n))) for i in range(n+1)]
    for p, q in zip(deck, deck[1:]):
        kit.beam(p, q.lerp(p, .12), .13, 'timber', .018)
    for s in (-.15, .15):
        rail = [p+Vector((0, s, .2+.42*(2*i/n-1)**2)) for i, p in enumerate(deck)]
        for i, (p, q) in enumerate(zip(rail, rail[1:])):
            kit.beam(p, q, .016, 'rope')
            kit.beam(p, deck[i]+Vector((0, s, 0)), .007, 'steel')
        for end in (a, b):
            kit.beam(end+Vector((0, s*1.15, -.5)), end+Vector((0, s*1.15, .68)), .045, 'timber')
    for end in (a, b):
        kit.beam(end+Vector((0, -.22, .66)), end+Vector((0, .22, .66)), .05, 'timber')
    for _ in range(46):  # river stones
        y = rng.uniform(-2.5, 1.2)
        x = .1+.34*sin(y*1.27)+rng.choice((-1, 1))*rng.uniform(.42, .74)
        kit.ball((x, y, .03), rng.uniform(.04, .12), 'gravel', .55, rng)
    kit.done('Swing bridge', mats)
    scatter('beech_tree', spread(land, 30, 21, lambda x, y, z: .3 < z < 1 and abs(x) > 1.35 and hypot(x, y+.72) > 1.3, (.5, .78)), land)
    scatter('pine_tree', spread(land, 74, 9, lambda x, y, z: .4 < z < 1.05 and abs(x) > 1.2 and y > -.4, (.3, .52)), land)
    ripples(land, mats)


def dress_arthurs(land, mats, rng):
    def path(t):  # the Otira Viaduct sweeps across the valley on tall piers
        x = -2.9+5.8*t
        return x, -.75-.62*sin(pi*t)+.18*(t-.5), .98-.16*t+.05*sin(pi*t)
    road(land, path, mats, .15, .03)
    kit = Kit()
    for i in range(60):
        p, q = Vector(path(i/60)), Vector(path((i+1)/60))
        kit.beam(p-Vector((0, 0, .06)), q-Vector((0, 0, .06)), .17, 'concrete', .075)
        side = (q-p).cross(Vector((0, 0, 1))).normalized()*.165
        for s in (-1, 1):
            kit.beam(p+side*s+Vector((0, 0, .09)), q+side*s+Vector((0, 0, .09)), .012, 'white', .03)
    for t in (.2, .37, .54, .71, .86):
        x, y, z = path(t)
        foot = max(land(x, y), -.05)-.05
        if z-foot > .25:
            kit.drum((x, y, foot), (.13, .085, .1, .16), (0, .12, z-foot-.18, z-foot-.08), 'concrete', 8)
    for _ in range(60):  # Otira River boulders
        y = rng.uniform(-2.5, 1)
        kit.ball((.15*sin(y*2)+rng.gauss(0, .3), y, .03), rng.uniform(.04, .13), rng.choice(('gravel', 'granite')), .6, rng)
    kit.done('Viaduct', mats)
    x, y, z = path(.6)
    base.model('car', .5, (x, y), z+.035, -1.42)
    scatter('beech_tree', spread(land, 40, 31, lambda x, y, z: .22 < z < .85 and (y < -1.45 or y > .1), (.32, .56)), land)
    ripples(land, mats)


def dress_akaroa(land, mats, rng):
    kit = Kit()
    x, y = 2.75, -.78
    z = land(x, y)-.03
    kit.drum((x, y, z), (.36, .36, .33), (0, .1, .12), 'concrete', 6)
    kit.drum((x, y, z+.1), (.27, .2), (0, .72), 'white', 6)
    kit.drum((x, y, z+.82), (.3, .3), (0, .05), 'red', 6)
    kit.drum((x, y, z+.87), (.17, .17), (0, .2), 'lamp', 6)
    kit.drum((x, y, z+1.07), (.24, .13, .02), (0, .1, .2), 'red', 6)
    kit.face([(x-.07, y-.262, z+.12), (x+.05, y-.262, z+.12), (x+.05, y-.25, z+.36), (x-.07, y-.25, z+.36)], 'glass')
    for cx, cy, turn, size in ((-.2, -1.75, .3, .36), (.55, -2.05, .1, .3), (1.05, -1.62, .5, .25)):  # Hector's dolphins
        spine = []
        for i in range(11):
            t = i/10
            spine.append((Vector((cx+(t-.5)*size*1.9*cos(turn), cy+(t-.5)*size*1.9*sin(turn), .02+size*.52*sin(pi*(.08+.84*t)))), size*.23*sin(pi*(.12+.86*t))**.8))
        rows = [[p+Vector((-sin(turn)*r*cos(TAU*j/8), cos(turn)*r*cos(TAU*j/8), r*sin(TAU*j/8))) for j in range(8)] for p, r in spine]
        for low, high in zip(rows, rows[1:]):
            for j in range(8):
                k = (j+1) % 8
                kit.face([low[j], low[k], high[k], high[j]], 'white' if 4 <= j <= 6 else 'dolphin')
        mid, r = spine[4]
        fwd = Vector((cos(turn), sin(turn), 0))
        kit.face([mid+Vector((0, 0, r*.9))+fwd*size*.16, mid+Vector((0, 0, r*.9))-fwd*size*.2, mid+Vector((0, 0, r+size*.24))-fwd*size*.12], 'steel')
    kit.done('Lighthouse and dolphins', mats)
    base.model('boat', 1.35, (-1.7, -.95), .004, -1.9)
    for hx, hy in ((-3.1, .15), (-2.75, .35), (-2.4, .55), (-2.0, .75), (-3.35, -.2), (-1.55, .92)):
        cottage(land, hx, hy, rng, mats)
    scatter('beech_tree', spread(land, 30, 17, lambda x, y, z: .2 < z < .95 and hypot(x-2.75, y+.78) > .9, (.22, .4)), land)
    ripples(land, mats)


def cottage(land, x, y, rng, mats, s=.15, roofs=('red', 'roof')):
    kit = Kit()
    z = max(land(x, y), 0)-.03
    wall = rng.choice(('white', 'line', 'concrete'))
    h = z+s*1.35
    corners = [(x-s*1.25, y-s), (x+s*1.25, y-s), (x+s*1.25, y+s), (x-s*1.25, y+s)]
    for i in range(4):
        a, b = corners[i], corners[(i+1) % 4]
        kit.face([(*a, z), (*b, z), (*b, h), (*a, h)], wall)
    for x0 in (x-s*1.25, x+s*1.25):
        kit.face([(x0, y-s, h), (x0, y+s, h), (x0, y, h+s*.9)], wall)
    roof = rng.choice(roofs)
    for t in (-1, 1):
        kit.face([(x-s*1.4, y+t*s*1.15, h-s*.12), (x+s*1.4, y+t*s*1.15, h-s*.12), (x+s*1.4, y, h+s*.95), (x-s*1.4, y, h+s*.95)], roof)
    kit.face([(x-s*.3, y-s*1.02, z), (x+s*.3, y-s*1.02, z), (x+s*.3, y-s*1.02, z+s*.95), (x-s*.3, y-s*1.02, z+s*.95)], 'glass')
    kit.done('Cottage', mats)


def dress_changi(land, mats, rng):
    road(land, lambda t: (-4.0+7.9*t, -.55+.42*t, None), mats, .36, .015, False)
    kit = Kit()
    for i in range(15):  # runway centreline and edge lights
        t = (i+.5)/15
        x, y = -4.0+7.9*t, -.55+.42*t
        kit.beam((x-.13, y-.007, .185), (x+.13, y+.007, .185), .018, 'line', .002)
        for s in (-.42, .42):
            kit.ball((x-.02, y+s, .2), .03, 'lamp', 1)
    # Changi's control tower.
    x, y, z = 2.55, .95, .15
    kit.drum((x, y, z), (.17, .13, .13), (0, .25, 1.5), 'white', 14)
    kit.drum((x, y, z+1.5), (.14, .36, .4), (0, .16, .2), 'concrete', 14)
    kit.drum((x, y, z+1.7), (.36, .42), (0, .2), 'glass', 14)
    kit.drum((x, y, z+1.9), (.46, .44, .12), (0, .06, .13), 'white', 14)
    kit.beam((x, y, z+2.0), (x, y, z+2.38), .014, 'steel')
    # The terminal: a long low roof with a lit front.
    kit.beam((-3.1, 1.35, .32), (1.5, 1.62, .32), .34, 'lamp', .17)
    kit.beam((-3.3, 1.33, .54), (1.7, 1.63, .54), .46, 'white', .045)
    for i in range(19):
        t = i/18
        cx, cy = -3.1+4.6*t, 1.35+.27*t-.35
        kit.beam((cx, cy, .15), (cx, cy, .5), .014, 'white')
    kit.done('Airport', mats)
    for px, py in ((-3.4, -1.35), (-2.7, -1.6), (-1.9, -1.45), (-.9, -1.68), (.2, -1.5), (1.2, -1.68), (2.1, -1.45), (3.0, -1.4), (3.55, .75), (-3.9, .55)):
        palm(land, px, py, rng, mats)
    base.model('plane', 2.35, (-.35, -.35), 1.35, -1.32)
    plane = bpy.data.objects['plane placement']
    plane.rotation_euler.rotate_axis('X', .2)
    ripples(land, mats)


def palm(land, x, y, rng, mats):
    kit = Kit()
    z = max(land(x, y), 0)-.02
    lean, h = rng.uniform(-.1, .1), rng.uniform(.55, .8)
    last = Vector((x, y, z))
    for i in range(1, 6):
        p = Vector((x+lean*(i/5)**2, y, z+h*i/5))
        kit.beam(last, p, .026-.002*i, 'timber')
        last = p
    for j in range(9):
        a = TAU*j/9+rng.random()*.3
        out = Vector((cos(a), sin(a), 0))
        side = Vector((-sin(a), cos(a), 0))*.045
        p0, p1, p2 = last, last+out*.19+Vector((0, 0, .06)), last+out*.37-Vector((0, 0, .09))
        kit.face([p0, p1+side, p2], 'green')
        kit.face([p0, p2, p1-side], 'bush')
    kit.done('Palm', mats)


def dress_picnic(land, mats, rng):
    kit = Kit()
    z = .235
    turn = .12
    across, back = Vector((cos(turn), sin(turn), 0)), Vector((-sin(turn), cos(turn), 0))
    centre = Vector((-.1, -1.2, z))

    def at(u, v, h=0.0):
        return centre+across*u+back*v+Vector((0, 0, h))
    nx, ny, w, d = 12, 7, 3.3, 1.75
    for i in range(nx):  # the checked rug
        for j in range(ny):
            u0, v0 = -w/2+w*i/nx, -d/2+d*j/ny
            color = 'red' if i % 2 and j % 2 else ('white' if not (i % 2 or j % 2) else 'rug')
            kit.face([at(u0, v0), at(u0+w/nx, v0), at(u0+w/nx, v0+d/ny), at(u0, v0+d/ny)], color)

    def slab(u, v, half_u, half_v, h0, h1, color):
        kit.beam(at(u-half_u, v, (h0+h1)/2), at(u+half_u, v, (h0+h1)/2), half_v, color, (h1-h0)/2)
    # A lunchbox: rice, rendang, greens and an egg.
    slab(-.35, -.3, .58, .33, .01, .17, 'steel')
    slab(-.35, -.3, .54, .29, .17, .175, 'glass')
    slab(-.36, -.3, .012, .29, .17, .2, 'steel')
    slab(-.05, -.29, .24, .012, .17, .2, 'steel')
    for _ in range(26):
        kit.ball(at(-.63+rng.uniform(-.15, .15), -.3+rng.uniform(-.16, .16), .19), .062, 'white', .8)
    for _ in range(15):
        kit.ball(at(-.08+rng.uniform(-.15, .15), -.43+rng.uniform(-.06, .06), .19), rng.uniform(.045, .07), 'rendang', .8, rng)
    for _ in range(15):
        kit.ball(at(-.09+rng.uniform(-.16, .16), -.16+rng.uniform(-.06, .06), .19), rng.uniform(.04, .06), 'leaf', .8, rng)
    # Flask and two mugs.
    p = at(.72, .22)
    kit.drum(p, (.15, .15), (0, .62), 'pine', 18)
    kit.drum(p, (.155, .155), (.05, .1), 'steel', 18)
    kit.drum(p, (.13, .15, .15, .13), (.62, .65, .82, .85), 'steel', 18)
    for u, v, color in ((.62, -.42, 'red'), (1.05, -.3, 'pine')):
        p = at(u, v)
        kit.drum(p, (.105, .12, .12), (0, .03, .24), color, 16)
        kit.drum(p, (.1, .1), (.235, .243), 'tea', 16)
        for i in range(6):
            a, b = -1.25+i*.5, -1.25+(i+1)*.5
            q = [p+across*(.12+.075*cos(t))+Vector((0, 0, .13+.075*sin(t))) for t in (a, b)]
            kit.beam(q[0], q[1], .016, color)
    # A woven basket with a loaf inside.
    p = at(-1.15, .3)
    for i in range(7):
        r = .3+.014*i
        kit.drum(p, (r, r+.02, r), (i*.055, i*.055+.028, i*.055+.055), 'timber' if i % 2 else 'rope', 22)
    last = None
    for i in range(15):
        t = pi*i/14
        q = p+across*(.36*cos(t))+Vector((0, 0, .36+.42*sin(t)))
        if last:
            kit.beam(last, q, .022, 'timber')
        last = q
    kit.ball(p+Vector((0, 0, .4)), .22, 'bread', .6)
    kit.ball(p+across*.16+back*.08+Vector((0, 0, .42)), .12, 'red', .95)
    kit.ball(p-across*.16+back*.02+Vector((0, 0, .42)), .11, 'leaf', .95)
    big = 1.46  # larger than life, so the food reads at card size
    kit.verts = [tuple(centre+(Vector(v)-centre)*big) for v in kit.verts]
    kit.done('Picnic', mats)
    for u, v in ((.62, -.42), (1.05, -.3)):
        q = centre+(at(u, v, .26)-centre)*big
        base.steam(q.x-.12, q.y, q.z)
    scatter('pine_tree', [(-3.7, -.35, .95), (-3.15, .05, .75), (3.55, -.35, .9), (3.05, .02, .7), (-3.85, -.95, .6), (3.8, -.9, .62)], land)
    ripples(land, mats)


def dress_homeward(land, mats, rng):
    base.model('plane', 2.9, (.15, -.6), 2.35, -1.3)
    plane = bpy.data.objects['plane placement']
    plane.rotation_euler.rotate_axis('Y', -.12)
    for cx, cy, cz, size in ((-3.2, -1.15, .78, .36), (3.25, -1.05, .86, .4), (.5, -2.0, .5, .3), (-3.7, .55, 1.32, .28), (3.75, .45, 1.28, .3)):
        for i in range(6):
            t = i/5-.5
            bpy.ops.mesh.primitive_uv_sphere_add(segments=28, ring_count=16, radius=size*(1.02-1.25*abs(t))*rng.uniform(.88, 1.1),
                                                 location=(cx+t*size*4.1, cy+rng.uniform(-.1, .1), cz+size*.16*(1-4*t*t)))
            puff = bpy.context.object
            puff.scale.z = .68
            puff.data.materials.append(mats['cloud'])
            bpy.ops.object.shade_smooth()
    scatter('pine_tree', spread(land, 40, 6, lambda x, y, z: z < .4 and y < -.9, (.2, .34)), land)


def light(scene, spec):
    lamps = [((-4, -5, 8), 1950, 6, (1, .91, .79)), ((4, 1, 6), 840, 5, (.79, .9, 1))]
    if spec.get('dusk'):
        lamps = [((-6, 1.5, 3.6), 1750, 4, (1, .62, .42)), ((3, -5, 6), 1150, 6, (.7, .76, 1))]
    if spec.get('dawn'):
        lamps = [((6, -2.5, 4.4), 1950, 4, (1, .74, .53)), ((-4, -5, 7), 1050, 6, (.76, .84, 1))]
    for pos, energy, size, color in lamps:
        bpy.ops.object.light_add(type='AREA', location=pos)
        lamp = bpy.context.object
        lamp.data.energy, lamp.data.shape, lamp.data.size, lamp.data.color = energy, 'DISK', size, color
        lamp.rotation_euler = (-lamp.location).to_track_quat('-Z', 'Y').to_euler()
    world = scene.world or bpy.data.worlds.new('South Island daylight')
    scene.world = world
    world.use_nodes = True
    bg = next(n for n in world.node_tree.nodes if n.type == 'BACKGROUND')
    bg.inputs['Color'].default_value = (.77, .86, .92, 1)
    bg.inputs['Strength'].default_value = .54


def render(name, out):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene, spec = bpy.context.scene, SCENES[name]
    palette = dict(base.PALETTE, **EXTRA)
    if spec.get('dusk'):
        palette.update(snow='#f0dfe0', granite='#8f98a3', stone='#737f88', foam='#c5cfd6')
    if spec.get('dawn'):
        palette.update(snow='#fbeee4', granite='#a7a3a6')
    mats = {k: base.material(k, v) for k, v in palette.items()}
    for key, color, power in (('glow', (.45, 1, .86, 1), 9), ('lamp', (1, .78, .42, 1), 1.6)):
        mats[key] = mats.get(key) or base.material(key, '#9ff5dc')
        shader = next(n for n in mats[key].node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
        shader.inputs['Emission Color'].default_value = color
        shader.inputs['Emission Strength'].default_value = power
    ground(spec['land'], spec['look'], mats)
    globals()['dress_'+name](spec['land'], mats, Random(197))
    target = Vector((0, 0, .94))
    bpy.ops.object.camera_add(location=(1.25, -14.3, 8.7))
    cam = bpy.context.object
    cam.rotation_euler = (target-cam.location).to_track_quat('-Z', 'Y').to_euler()
    cam.data.type, cam.data.ortho_scale = 'ORTHO', 9.85
    scene.camera = cam
    light(scene, spec)
    scene.render.engine = 'CYCLES'
    scene.cycles.samples = 48
    scene.cycles.use_denoising = True
    scene.render.film_transparent = True
    scene.render.resolution_x, scene.render.resolution_y, scene.render.resolution_percentage = 900, 530, 100
    scene.render.image_settings.file_format = 'WEBP'
    scene.render.image_settings.color_mode = 'RGBA'
    scene.render.image_settings.quality = 91
    scene.render.filepath = str(Path(out)/(name+'-scene.webp'))
    bpy.ops.render.render(write_still=True)


if __name__ == '__main__':
    if not bpy.app.background:
        raise RuntimeError('Render the chapters with Blender in background mode.')
    args = sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
    folder = base.ART
    if args and args[0].startswith('out='):
        folder = args.pop(0)[4:]
    for scene_name in args or SCENES:
        render(scene_name, folder)
