#!/usr/bin/env python3
"""Ecrit la cover et les zones (compressees) en secteurs bruts dans l'image DSK etendue produite par RASM.
   usage : mkdisk.py build/PAPICPC.dsk"""
import sys, os, json
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
path = sys.argv[1]
d = bytearray(open(path, 'rb').read())
ntr = d[0x30]; sizes = [d[0x34 + i] * 256 for i in range(ntr * d[0x31])]
def extend(n):
    """RASM ne formate que les pistes utilisees par le fichier : on ajoute des pistes (copie de la derniere : 9 secteurs de 512, remplis de #E5) jusqu'a la piste n incluse (42 pistes au plus)"""
    global sizes, off
    last = max(i for i, v in enumerate(sizes) if v)
    global ntr
    maxtrk = int(os.environ.get('PAPI_MAXTRK', '50'))          # (un lecteur CPC 3 pouces en lit 42 ; PAPI_MAXTRK=42 pour verifier la limite)
    assert n < max(maxtrk, ntr * d[0x31]), 'la disquette depasse %d pistes' % max(maxtrk, ntr * d[0x31])
    if n >= ntr * d[0x31]:
        sizes += [0] * (n + 1 - len(sizes)); ntr = n + 1; d[0x30] = ntr
    while last < n:
        last += 1
        blk = bytearray(d[off[last - 1]:off[last - 1] + sizes[last - 1]])
        blk[0x10] = last
        for k in range(9): blk[0x18 + 8 * k] = last          # C des identificateurs de secteur = numero de piste
        for k in range(9): blk[0x100 + k * 512:0x100 + (k + 1) * 512] = bytes([0xE5]) * 512
        d[0x34 + last] = sizes[last - 1] // 256
        sizes[last] = sizes[last - 1]
        d[off[last]:off[last]] = blk              # (les pistes suivantes sont vides : off[last] = fin du fichier)
        off = [0x100]
        for sz in sizes: off.append(off[-1] + sz)
off = [0x100]
for s in sizes: off.append(off[-1] + s)
def put(track, data, sec0=0):
    for i in range(0, len(data), 512):
        t, sec = track + (sec0 + i // 512) // 9, (sec0 + i // 512) % 9
        blk = off[t]; assert d[blk + 0x15] == 9
        base = blk + 0x100 + sec * 512
        d[base:base + 512] = data[i:i + 512].ljust(512, b'\0')
lay = json.load(open(os.path.join(ROOT, 'build', 'layout.json')))
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import convert as cv
B = lambda fn: os.path.join(ROOT, 'build', fn)
# banque 7 = code (RASM) + images des vehicules, au decalage TRUCK_OFF (convert.py)
code = open(B('boss_code.bin'), 'rb').read(); trucks = open(B('trucks.bin'), 'rb').read()
assert len(code) <= cv.VOICE_OFF
open(B('boss.bin'), 'wb').write(code.ljust(cv.TRUCK_OFF, b'\0') + trucks)
DEST = dict(menu=cv.MENU_LOAD, intro=cv.INTRO_LOAD, gover=0x5400, hof=0x4000, boss=0x4000)
for name, e in lay.items():
    data = open(B(name + '.bin'), 'rb').read()
    if name in DEST:                    # overlay : compresse, lu en #8000 - N x 512, decompresse sur place en DEST
        n = cv.OVL_N[name]; comp = cv.zx0_compress(data); pad = cv.inplace_offset(comp, len(data))
        assert len(comp) <= n * 512, "%s : %d octets compresses = %d secteurs : augmenter OVL_N['%s'] (convert.py), actuellement %d" % (name, len(comp), -(-len(comp) // 512), name, n)
        assert DEST[name] + pad <= 0x8000 - n * 512, '%s : %d octets, trop gros pour etre decompresse sur place' % (name, len(data))
        print('%-5s : %5d -> %4d octets (%d secteurs reserves)' % (name, len(data), len(comp), n))
        data = comp
    e['bytes'] = data; e['n'] = -(-len(data) // 512)
extend(max(e['track'] + (e['sector'] + max(e['n'], e['data'] // 512) - 1) // 9 for e in lay.values()))
for name, e in lay.items():
    put(e['track'], e['bytes'], e['sector'])
    print('disquette : %-6s piste %2d secteur %d, %2d secteurs' % (name, e['track'], e['sector'], e['n']))
print('disquette : donnees jusqu a la piste %d (un lecteur 3 pouces lit les pistes 0 a 41)' % max(e['track'] + (e['sector'] + e['n'] - 1) // 9 for e in lay.values()))
open(path, 'wb').write(d)
