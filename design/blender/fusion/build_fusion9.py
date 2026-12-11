"""Fusion stage 9: BODY open at both ends + FRONT PANEL and REAR COVER that SLIDE UP from below on T-slot rails.
No screws on the faces: each panel is held by T-tongues (rails) and by two M3 screws from BELOW.
Front: tongues full height, the panel is an L: front plate + a floor plate that fills a cut-out in the body floor (so the LED board, posts and reflector flanges that hang on the
panel pass the floor on the way up); two M3 from below go through a flange under the floor into the base of the battery bulkhead.
Rear: tongues only in the upper part (z 100 .. 165.5) so the rails never touch the 18650 holders (z <= 93.2); two floor plugs with a flange and two M3 from below.
Runs INSIDE Fusion. mm everywhere."""
import adsk.core, adsk.fusion, math, time, json

NS9 = {}
exec(open(r'E:\Kolledge\red-green-light\design\blender\fusion\build_fusion4.py', encoding='utf-8').read(), NS9)
BASE_NS = NS9['BASE_NS']
globals().update({k: v for k, v in NS9.items() if not k.startswith('__')})

FRONT_END, REAR_END = -22.0, 24.0
FLOOR_TOP = 6.5
# T-slot (x symmetric): neck / chamber in x, depths along y from the end face
NECK_X = (31.6, 33.2)
CHAM_X = (30.6, 34.2)
STEM_X = (31.7, 33.1)
HEAD_X = (30.8, 34.0)
TAB_X = 12.0                  # the two bottom screws of each panel sit at x = +-12
FSY = -0.9                    # front screws: y (inside the base of the bulkhead)
RSY = 17.2                    # rear screws: y
SPEC['iso7046_m3'] = SPEC.get('iso7046_m3', (3.0, 'M3x0.5'))


def yrange(a, b):
    return (min(a, b), max(a, b))


def front_geom():
    # end face y = -22, material goes toward +y
    return dict(end=FRONT_END, n=+1, ln=1.6, lc=3.0, z0=0.9, z1=165.6, bz0=FLOOR_TOP, bz1=161.5, depth=6.6)


def rear_geom():
    return dict(end=REAR_END, n=-1, ln=1.2, lc=2.0, z0=0.9, z1=165.6, bz0=99.0, bz1=161.5, depth=3.4)      # slot also cut through the floor strip: the tongues rise through it


def slot_cutters(g):
    out = []
    for sx in (-1, 1):
        nx = sorted((sx * NECK_X[0], sx * NECK_X[1]))
        cx = sorted((sx * CHAM_X[0], sx * CHAM_X[1]))
        y_n = yrange(g['end'] - g['n'] * 0.6, g['end'] + g['n'] * g['ln'])
        y_c = yrange(g['end'] + g['n'] * g['ln'], g['end'] + g['n'] * (g['ln'] + g['lc']))
        out.append(bx_(nx[0], nx[1], y_n[0], y_n[1], g['z0'], g['z1']))
        out.append(bx_(cx[0], cx[1], y_c[0], y_c[1], g['z0'], g['z1']))
    return out


def rail_blocks(g):
    out = []
    for sx in (-1, 1):
        xs = sorted((sx * 29.4, sx * 34.2))
        y = yrange(g['end'], g['end'] + g['n'] * g['depth'])
        out.append(bx_(xs[0], xs[1], y[0], y[1], g['bz0'], g['bz1']))
    return out


def tongues(g, z0, z1):
    """stem + head on a panel whose rear (inner) face is at y = g['end']"""
    out = []
    for sx in (-1, 1):
        sxs = sorted((sx * STEM_X[0], sx * STEM_X[1]))
        hxs = sorted((sx * HEAD_X[0], sx * HEAD_X[1]))
        e, n = g['end'], g['n']
        y_s = yrange(e - n * 0.2, e + n * (g['ln'] + 0.1))                      # stem passes the neck (1.4 mm in a 1.6 mm neck)
        y_h = yrange(e + n * (g['ln'] + 0.1), e + n * (g['ln'] + g['lc'] - 0.1))
        st = bx_(sxs[0], sxs[1], y_s[0], y_s[1], z0, z1)
        hd = bx_(hxs[0], hxs[1], y_h[0], y_h[1], z0, z1)
        union(st, hd)
        out.append(st)
    return out


def holes():
    H = []
    for sx in (-1, 1):                                              # bottom screws of the panels (tapped into the body)
        H.append(dict(tag='front', axis='Z', c=(sx * TAB_X, FSY), plug=None, drill=(2.7, 8.2, 1.25), thr='M3x0.5'))
        H.append(dict(tag='rear', axis='Z', c=(sx * TAB_X, RSY), plug=None, drill=(2.7, 6.4, 1.25), thr='M3x0.5'))
    for x in (6.4, 25.8):
        H.append(dict(tag='ctrlpcb', axis='Z', c=(x, -0.8), plug=None, drill=(159.0, 164.1, 0.8), thr='M2x0.4'))
    for x in (-20.0, 0.0, 20.0):                                    # removable partition: 3 x M3 into the top of the bulkhead
        H.append(dict(tag='partition', axis='Z', c=(x, -0.2), plug=None, drill=(92.4, 98.6, 1.25), thr='M3x0.5'))
    for sx in (-1, 1):
        H.append(dict(tag='foot', axis='Z', c=(sx * 28.0, 18.0), plug=None, drill=(1.0, 5.5, 1.25), thr='M3x0.5'))
    for sx in (-1, 1):                                              # handle axle: tapped M1.6 in the roof, x 29.0 .. 24.8
        H.append(dict(tag='handle', axis='X', c=(17.0, 163.6), plug=None, drill=(sx * 29.0, sx * 24.8, 0.625), thr='M1.6x0.35'))
    return H


def screws():
    S = []
    for sx in (-1, 1):                                              # front panel + rear cover: M3x10 countersunk FROM BELOW (head flush with the bottom face)
        S.append(('front', 'iso7046_m3', (sx * TAB_X, FSY, Z0), (0, 0, 1), 6.5))
    for sx in (-1, 1):
        S.append(('rear', 'iso7046_m3', (sx * TAB_X, RSY, Z0), (0, 0, 1), 5.0))
    for z in LENS_Z:
        for (x, zz) in lens_screw_pos(z):
            S.append(('lens', 'iso7380_m25', (x, -28.4, zz), (0, 1, 0), 10.0))
    for sx in (-1, 1):
        for z in (42.5, 126.5):
            S.append(('ledboard', 'iso7045_m2', (sx * 25.5, -6.4, z), (0, -1, 0), 8.0))
    for x in (6.4, 25.8):
        S.append(('ctrlpcb', 'iso7045_m2', (x, -0.8, 157.9), (0, 0, 1), 6.0))
    for sx in (-1, 1):
        S.append(('foot', 'iso7046_m3', (sx * 28.0, 18.0, 0.0), (0, 0, 1), 5.0))
    for x in (-20.0, 0.0, 20.0):
        S.append(('partition', 'iso7046_m3', (x, -0.2, 100.8), (0, 0, -1), 8.0))
    for x in (-23.25, 23.25):
        S.append(('bar', 'iso7046_m3', (x, 16.0, 100.8), (0, 0, -1), 6.0))
    for sx in (-1, 1):
        S.append(('handle', 'iso7046_m16', (sx * 39.0, 17.0, 163.6), (-sx, 0, 0), 14.0))
    return S


BASE_NS['holes'] = holes
BASE_NS['screws'] = screws


# ----------------------------------------------------------------------------- BODY
def native_body9(r):
    w = filleted_shell(r)
    cut(w, bx_(-45.0, 45.0, -30.0, FRONT_END, 0.5, 170.0))                        # front end open (the panel closes it)
    cut(w, bx_(-45.0, 45.0, REAR_END, 30.0, 0.5, 170.0))                          # rear end open (the cover closes it)
    cut(w, rrect_z(0.0, 4.0, 68.0, 52.0, 6.0, Z0 + 5.0, ZT - 5.0))
    gF, gR = front_geom(), rear_geom()
    # ---- material
    for blk in rail_blocks(gF) + rail_blocks(gR):
        union(w, blk)
    union(w, _obb((0, -0.9, 52.2), XV, YV, 69.0, 5.0, 92.4))                         # battery bulkhead
    for (x0, x1, y0, y1, z0, z1, g) in RAILS:                                        # body-fixed PCB rails
        union(w, bx_(x0, x1, y0, y1, z0, z1))
    union(w, U_strip(4.3, ZT - 9.0, ZT - 4.9))
    for sx in (-1, 1):
        union(w, rod((sx * 32.0, 17.0, ZT - 9.0), (sx * 32.0, 17.0, 160.9), 4.4))
    for x in (6.4, 25.8):
        union(w, rod((x, -0.8, 159.5), (x, -0.8, 161.6), 1.8))
    # ---- cuts
    for c in slot_cutters(gF) + slot_cutters(gR):                                    # T-slots (open at the top face z = 166.5)
        cut(w, c)
    for sx in (-1, 0, 1):
        xh, zh = sx * 23.0, 50.0
        for xs, ys, dd in ((-35.8, 8.0, 1.6), (-27.6, -8.0, 3.6), (27.6, 8.0, 3.6)):
            cut(w, rod((xh + ys, -2.1, zh + xs), (xh + ys, 1.6, zh + xs), (dd + 0.3) / 2.0))
    for (x0, x1, y0, y1, z0, z1, g) in RAILS:
        cut(w, bx_(g[0], g[1], g[2], g[3], z0 - 0.5, z1 + 0.5))
    cut(w, bx_(-15.2, 14.2, 1.5, 7.1, 160.9, 165.1))
    cut(w, bx_(-17.2, 4.6, 8.6, 14.6, 160.9, 165.1))
    cut(w, rrect_z(0.0, 6.0, 53.6, 23.0, 3.0, 165.6, 167.0))
    outl = json.load(open(DESIGN + 'port_outlines_e.json'))
    for o in outl:
        poly = offset_poly(simplify([tuple(p) for p in o['hull']]), 0.12)
        cut(w, poly_tool(r, poly, 161.0, 166.8))
    cut(w, rrect_z(20.0, -3.25, 6.4, 2.8, 0.6, 160.5, 168.5))
    for x in (10.2, 14.2):
        cut(w, rod((x, -3.25, 160.5), (x, -3.25, 168.5), 1.25))
    cut(w, rod((BZX, BZY, 160.7), (BZX, BZY, 164.7), 6.2))
    for k in range(7):
        a = math.radians(60 * (k - 1))
        rr = 0.0 if k == 0 else 2.6
        cut(w, rod((BZX + rr * math.cos(a), BZY + rr * math.sin(a), 164.6), (BZX + rr * math.cos(a), BZY + rr * math.sin(a), 165.8), 0.5))
    cut(w, U_strip(3.1, ZT - 5.6, ZT + 1.0))
    for sx in (-1, 1):
        cut(w, rod((sx * 32.0, 17.0, ZT - 5.6), (sx * 32.0, 17.0, ZT + 1.2), 3.1))
        cut(w, rod((sx * 34.5, 17.0, 163.6), (sx * 39.6, 17.0, 163.6), 0.95))
        cut(w, rod((sx * 39.0, 17.0, 163.6), (sx * 38.35, 17.0, 163.6), 1.6, 0.95))
        cut(w, rod((sx * 39.6, 17.0, 163.6), (sx * 39.0, 17.0, 163.6), 1.6))
    # floor cut-outs the panels' floor plates / plugs fill, and the rebates under the floor for their screw flanges
    cut(w, bx_(-29.4, 29.4, FRONT_END - 0.5, -3.5, 0.5, 6.6))
    for sx in (-1, 1):
        cut(w, bx_(sx * TAB_X - 4.7, sx * TAB_X + 4.7, -3.5, 1.4, 0.5, 2.7))
        cut(w, bx_(sx * TAB_X - 3.7, sx * TAB_X + 3.7, 18.8, REAR_END + 0.5, 0.5, 6.6))
        cut(w, bx_(sx * TAB_X - 4.2, sx * TAB_X + 4.2, 15.4, 19.4, 0.5, 2.7))
    H = holes()
    for h in H:
        a, b, rd = h['drill']
        cut(w, rod(along(h['axis'], h['c'], a), along(h['axis'], h['c'], b), rd))
    return w


# ----------------------------------------------------------------------------- FRONT PANEL
def front_panel9(r):
    w = filleted_shell(r)
    tm.booleanOperation(w, bx_(-45.0, 45.0, -27.5, FRONT_END, Z0, 166.5), BOOL.IntersectionBooleanType)
    for z in LENS_Z:
        cut(w, rod((0, -28.0, z), (0, -21.0, z), 16.0))                                       # lens opening
        cut(w, rod((0, -27.5, z), (0, -25.3, z), 17.2))                                       # flange seat
        for (x, zz) in lens_screw_pos(z):
            cut(w, rod((x, -27.6, zz), (x, -21.5, zz), 1.4))                                  # M2.5 clearance (bezel + panel -> flange)
    cut(w, _obb((0, -26.6, Z0 + 17.0), XV, YV, 54.0, 1.0, 1.4))                               # amber accent groove
    for sx in (-1, 1):
        for z in (42.5, 126.5):
            union(w, rod((sx * 25.5, -22.5, z), (sx * 25.5, -8.0, z), 2.6))                  # LED board standoffs now belong to the panel
    for tg in tongues(front_geom(), Z0, 165.5):
        union(w, tg)
    union(w, bx_(-29.2, 29.2, FRONT_END - 0.3, -3.7, Z0, FLOOR_TOP))                        # floor plate: fills the cut-out of the body floor
    for sx in (-1, 1):                                                                       # flanges under the body floor: the M3 from below go through them
        union(w, bx_(sx * TAB_X - 4.5, sx * TAB_X + 4.5, -3.9, 1.2, Z0, 2.7))
        cut(w, rod((sx * TAB_X, FSY, Z0 - 0.5), (sx * TAB_X, FSY, 2.9), 1.65))
        cut(w, rod((sx * TAB_X, FSY, Z0), (sx * TAB_X, FSY, Z0 + 1.25), 2.75, 1.65))
        cut(w, rod((sx * 24.0, -18.0, Z0 - 0.5), (sx * 24.0, -18.0, Z0 + 0.6), 4.7))     # glued rubber foot pocket (front feet moved in to x = +-24: on the panel's floor plate)
    for sx in (-1, 1):
        for z in (42.5, 126.5):
            cut(w, rod((sx * 25.5, -14.5, z), (sx * 25.5, -7.5, z), 0.8))                    # M2 tap (4.. 6.5 mm)
    return w


# ----------------------------------------------------------------------------- REAR COVER
def rear_cover9(r):
    w = filleted_shell(r)
    tm.booleanOperation(w, bx_(-45.0, 45.0, REAR_END, 27.5, Z0, 166.5), BOOL.IntersectionBooleanType)
    for x in (-8.0, 0.0, 8.0):
        cut(w, rrect_y(x, Z0 + 92.0, 3.0, 36.0, 1.2, 23.9, 27.1))                            # 3 vent slots
    for tg in tongues(rear_geom(), 100.0, 165.5):
        union(w, tg)
    for sx in (-1, 1):                                                                       # plug in the floor + flange under it
        union(w, bx_(sx * TAB_X - 3.5, sx * TAB_X + 3.5, 19.0, REAR_END + 0.3, Z0, FLOOR_TOP))
        union(w, bx_(sx * TAB_X - 4.0, sx * TAB_X + 4.0, 15.6, 19.2, Z0, 2.7))
        cut(w, rod((sx * TAB_X, RSY, Z0 - 0.5), (sx * TAB_X, RSY, 2.9), 1.65))
        cut(w, rod((sx * TAB_X, RSY, Z0), (sx * TAB_X, RSY, Z0 + 1.25), 2.75, 1.65))
    return w


def stage_all9(stage='all'):
    t0 = time.time()
    d = adsk.fusion.Design.cast(adsk.core.Application.get().activeProduct)
    r = d.rootComponent
    if stage in ('all', 'body'):
        for n in [b.name for b in r.bRepBodies]:
            if n == 'BODY' or n.startswith('SCREW_') or n.startswith('TMP_'):
                find_body(r, n).deleteMe()
        b = r.bRepBodies.add(native_body9(r))
        b.name = 'BODY'
        print('BODY9 faces', b.faces.count, 'vol cm3', round(b.physicalProperties.volume, 3), round(time.time() - t0, 1), 's')
    if stage in ('all', 'panels'):
        for n in [b.name for b in r.bRepBodies]:
            if n in ('FRONT_PANEL', 'REAR_COVER'):
                find_body(r, n).deleteMe()
        fp = r.bRepBodies.add(front_panel9(r))
        fp.name = 'FRONT_PANEL'
        thread(r, [f for f in cyl_faces(fp, 0.8) if f.area * 100.0 > 3.0], 'M2x0.4', True)
        rc = r.bRepBodies.add(rear_cover9(r))
        rc.name = 'REAR_COVER'
        print('FRONT_PANEL faces', fp.faces.count, '| REAR_COVER faces', rc.faces.count)
    if stage in ('all', 'threads'):
        BASE_NS['stage_threads'](r, t0)
    if stage in ('all', 'screws'):
        for x in [b.name for b in r.bRepBodies]:
            if x.startswith('SCREW_'):
                find_body(r, x).deleteMe()
        BASE_NS['stage_screws'](r, t0)
    if stage in ('all', 'handle'):
        stage_handle4(r, t0)
