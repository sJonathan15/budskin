#!/usr/bin/env python3
"""Imágenes de la interfaz (JL.res) del estuche — leer y escribir.
Formatos (campo fmt de la entrada RU52):
  0x90/0x290            ETC2 RGBA (bloques 4x4, 16 B)
  0x?1?/0x?2? + low 0|2 comprimido por RLE con tabla de trozos:
      tabla u32: off(22 bits, desde el inicio de la imagen) | len(9 bits)<<22 | crudo(1 bit)<<31
      0x_1_ = segmentos de 64 px por fila; 0x_2_ = cuadros 8x8 con filas en zigzag (impares al revés)
      low 0 = pixel 3 B (RGB565 LE + alfa), low 2 = 2 B (RGB565 LE, opaco)
      RLE: byte c; c&0x80 -> repetir (c&0x7f) veces el pixel siguiente; si no, c pixeles literales.
  0x6__                 con paleta (sin descifrar todavía)
"""
import struct, sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from budskin.fondos import crc16
import numpy as np
from PIL import Image
DIR, RESH = 0x140000, 0x140060
def res_info(d):
    _, _, off, size = struct.unpack('<HHII', d[RESH:RESH+12]); return DIR + off, size
def imagenes(d):
    r, L = res_info(d); out = []; o = r
    while o < r + L - 20:
        h, = struct.unpack('<H', d[o:o+2]); i, fmt, w, hh, ln, off = struct.unpack('<HHHHII', d[o+4:o+20])
        if 0 < w <= 400 and 0 < hh <= 400 and 0 < ln < L and off < L and crc16(d[o+2:o+20]) == h:
            out.append(dict(ent=o, fmt=fmt, w=w, h=hh, ln=ln, pos=r+off)); o += 20; continue
        o += 2
    return out
def es_rle(fmt): return fmt >> 8 in (0, 2) and (fmt & 0xf0) in (0x10, 0x20) and (fmt & 0xf) in (0, 2)
def es_etc2(fmt): return fmt in (0x90, 0x290)
def _tabla(b):
    n = (struct.unpack('<I', b[:4])[0] & 0x3fffff) // 4
    return [((e & 0x3fffff), (e >> 22) & 0x1ff, e >> 31) for e in (struct.unpack('<I', b[k*4:k*4+4])[0] for k in range(n))]
def _rle_dec(c, p, raw):
    if raw: return [c[k:k+p] for k in range(0, len(c), p)]
    out = []; k = 0
    while k < len(c):
        x = c[k]; k += 1
        if x & 0x80: out += [c[k:k+p]] * (x & 0x7f); k += p
        else: out += [c[k+j*p:k+j*p+p] for j in range(x)]; k += x*p
    return out
def _posiciones(fmt, w, h):
    """Lista de trozos; cada trozo = lista de (y, x) en el orden en que se guardan sus pixeles."""
    tr = []
    if fmt & 0xf0 == 0x10:
        for y in range(h):
            for s in range(0, w, 64): tr.append([(y, x) for x in range(s, min(s+64, w))])
    else:
        for ty in range((h+7)//8):
            for tx in range((w+7)//8):
                t = []
                for iy in range(8):
                    xs = range(8) if iy % 2 == 0 else range(7, -1, -1)
                    t += [(ty*8+iy, tx*8+ix) for ix in xs]
                tr.append(t)
    return tr
def decodificar(m, b):
    fmt, w, h = m['fmt'], m['w'], m['h']; p = 2 if fmt & 0xf == 2 else 3
    im = np.zeros((h, w, 4), np.uint8)
    for (a, l, raw), pos in zip(_tabla(b), _posiciones(fmt, w, h)):
        for (y, x), v in zip(pos, _rle_dec(b[a:a+l], p, raw)):
            if y < h and x < w:
                c = v[0] | v[1] << 8
                im[y, x] = (((c >> 11) & 31)*255//31, ((c >> 5) & 63)*255//63, (c & 31)*255//31, v[2] if p == 3 else 255)
    return Image.fromarray(im, 'RGBA')
def _px(r, g, b, a, p):
    c = (r >> 3) << 11 | (g >> 2) << 5 | (b >> 3)
    return bytes([c & 0xff, c >> 8]) + (bytes([a]) if p == 3 else b'')
def _rle_enc(px):
    out = bytearray(); i = 0; lit = []
    def flush():
        while lit:
            n = min(len(lit), 127); out.append(n); out.extend(b''.join(lit[:n])); del lit[:n]
    while i < len(px):
        j = i
        while j < len(px) and px[j] == px[i] and j - i < 127: j += 1
        if j - i >= 2: flush(); out.append(0x80 | (j - i)); out.extend(px[i]); i = j
        else: lit.append(px[i]); i += 1
    flush(); return bytes(out)
def codificar(m, im):
    fmt, w, h = m['fmt'], m['w'], m['h']; p = 2 if fmt & 0xf == 2 else 3
    a = np.asarray(im.convert('RGBA'))
    trozos = []
    for pos in _posiciones(fmt, w, h):
        px = []
        for y, x in pos:
            r, g, b, al = (a[y, x] if (y < h and x < w) else (0, 0, 0, 0))
            if al == 0: r = g = b = 0
            px.append(_px(int(r), int(g), int(b), int(al), p))
        rle = _rle_enc(px); crudo = b''.join(px)
        trozos.append((crudo, 1) if len(crudo) <= len(rle) else (rle, 0))
    tab = bytearray(); cuerpo = bytearray(); base = 4 * len(trozos)
    for c, raw in trozos:
        assert len(c) < 512
        tab += struct.pack('<I', (base + len(cuerpo)) | len(c) << 22 | raw << 31); cuerpo += c
    return bytes(tab + cuerpo)
def sellar(d):
    r, L = res_info(d)
    d[RESH+2:RESH+4] = struct.pack('<H', crc16(d[r:r+L])); d[RESH:RESH+2] = struct.pack('<H', crc16(d[RESH+2:RESH+32]))
    _, _, off, size = struct.unpack('<HHII', d[DIR:DIR+12])
    d[DIR+2:DIR+4] = struct.pack('<H', crc16(d[DIR+off:DIR+size])); d[DIR:DIR+2] = struct.pack('<H', crc16(d[DIR+2:DIR+32]))
def poner(d, m, data):
    """Escribe datos nuevos de una imagen en su mismo sitio (deben caber) y ajusta largo y CRC."""
    assert len(data) <= m['ln'], (hex(m['ent']), len(data), m['ln'])
    d[m['pos']:m['pos']+len(data)] = data; o = m['ent']
    d[o+16:o+20] = d[o+16:o+20]  # offset igual
    d[o+12:o+16] = struct.pack('<I', len(data))
    d[o+2:o+4] = struct.pack('<H', crc16(data)); d[o:o+2] = struct.pack('<H', crc16(d[o+2:o+20]))
