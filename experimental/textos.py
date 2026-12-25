#!/usr/bin/env python3
"""Textos del estuche (JL.str): cada texto es una lista de letras ya dibujadas.
Entrada 0x800: datos = u16 n + n x u16 id de letra; letra id k = entrada k-1 de la tabla 0x87
(letra: cuadros 16x16, 4 bits por pixel, nibble bajo primero, cuadros por filas).
  textos.py tiktok <flash.bin> <salida.bin>   # cambia «Douyin» por «TikTok» (copia las letras del texto inglés)"""
import struct, sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from budskin.fondos import crc16
DIR, STRH = 0x140000, 0x140080
def tabla(d):
    _, _, off, size = struct.unpack('<HHII', d[STRH:STRH+12]); r = DIR + off
    o = r + 0x20; S = []
    while o < r + 0x40000:
        h, = struct.unpack('<H', d[o:o+2])
        if crc16(d[o+2:o+20]) == h and d[o:o+20] != b'\0'*20:
            e = struct.unpack('<HHHHHHII', d[o:o+20])
            if e[3] == 0x800: S.append((o, e))
            elif e[3] == 135: break
            o += 20; continue
        o += 2
    return r, size, S
def letras(d, r, e):
    b = d[r+e[7]:r+e[7]+e[6]]; n = b[0] | b[1] << 8 if len(b) >= 2 else 0
    return [b[2+2*i] | b[3+2*i] << 8 for i in range(min(n, (len(b)-2)//2))]
def sellar(d, r, size):
    d[STRH+2:STRH+4] = struct.pack('<H', crc16(d[r:r+size])); d[STRH:STRH+2] = struct.pack('<H', crc16(d[STRH+2:STRH+32]))
    _, _, off, sz = struct.unpack('<HHII', d[DIR:DIR+12])
    d[DIR+2:DIR+4] = struct.pack('<H', crc16(d[DIR+off:DIR+sz])); d[DIR:DIR+2] = struct.pack('<H', crc16(d[DIR+2:DIR+32]))
def reemplazar(d, de, a):
    r, size, S = tabla(d)
    modelo = [e for o, e in S if letras(d, r, e) == a][0]
    k = 0
    for o, e in S:
        if letras(d, r, e) != de or len(a) != len(de): continue
        datos = struct.pack('<H', len(a)) + b''.join(struct.pack('<H', x) for x in a)
        d[r+e[7]:r+e[7]+len(datos)] = datos
        d[o+8:o+10] = struct.pack('<H', modelo[4])                       # ancho de la caja de texto
        d[o+2:o+4] = struct.pack('<H', crc16(datos)); d[o:o+2] = struct.pack('<H', crc16(d[o+2:o+20])); k += 1
    sellar(d, r, size); return k
# ---------- letras: leer / dibujar con otra fuente ----------
import numpy as np
from PIL import Image, ImageDraw, ImageFont
def tabla_letras(d):
    r, size, S = tabla(d)
    o = S[-1][0] + 20; G = []
    while True:
        e = struct.unpack('<HHHHHHII', d[o:o+20])
        if e[3] not in (135, 0): break
        G.append((o, e)); o += 20
    return r, size, G
def leer_letra(d, r, e):
    w, h, ln = e[4], e[5], e[6]
    if not ln: return np.zeros((max(h, 1), max(w, 1)), np.uint8)
    a = np.frombuffer(d[r+e[7]:r+e[7]+ln], np.uint8); px = np.stack([a & 15, a >> 4], 1).ravel()
    tw = (w + 15)//16; th = len(px)//256//tw; out = np.zeros((th*16, tw*16), np.uint8)
    for t in range(tw*th):
        ty, tx = divmod(t, tw); out[ty*16:ty*16+16, tx*16:tx*16+16] = px[t*256:(t+1)*256].reshape(16, 16)
    return out[:h, :w]
def escribir_letra(d, r, o, e, alfa):
    """alfa: matriz h x w con valores 0..15."""
    w, h, ln = e[4], e[5], e[6]; tw = (w + 15)//16; th = ln*2//256//tw
    full = np.zeros((th*16, tw*16), np.uint8); full[:h, :w] = alfa
    px = np.concatenate([full[ty*16:ty*16+16, tx*16:tx*16+16].ravel() for ty in range(th) for tx in range(tw)])
    datos = bytes((px[0::2] | (px[1::2] << 4)).astype(np.uint8)); assert len(datos) == ln
    d[r+e[7]:r+e[7]+ln] = datos
    d[o+2:o+4] = struct.pack('<H', crc16(datos)); d[o:o+2] = struct.pack('<H', crc16(d[o+2:o+20]))
def caja_tinta(a, umbral=4):
    ys, xs = np.where(a >= umbral)
    return (xs.min(), ys.min(), xs.max()+1, ys.max()+1) if len(ys) else None
def dibujar_con_fuente(orig, ch, fuente, peso=500):
    """Dibuja ch con la fuente nueva ocupando el mismo alto de tinta y la misma línea base que la letra original."""
    h, w = orig.shape; caja = caja_tinta(orig)
    if caja is None: return orig
    x0, y0, x1, y1 = caja; alto = y1 - y0
    S = 4
    def render(tam):
        f = ImageFont.truetype(fuente, tam)
        try: f.set_variation_by_axes([peso])
        except Exception: pass
        im = Image.new('L', (tam*3, tam*3), 0); ImageDraw.Draw(im).text((tam, tam), ch, font=f, fill=255)
        return im
    tam = alto*S
    for _ in range(3):                                   # ajustar tamaño para igualar el alto de tinta
        im = render(tam); bb = im.getbbox()
        if not bb: return orig
        tam = max(4, round(tam * alto*S / (bb[3]-bb[1])))
    im = render(tam); bb = im.getbbox(); glifo = im.crop(bb)
    gw = glifo.width / S
    if gw > w - 1:                                       # demasiado ancho: encoger para que quepa
        glifo = glifo.resize((max(1, int((w-1)*S)), max(1, int(glifo.height*(w-1)/gw))), Image.LANCZOS); gw = w - 1
    lienzo = Image.new('L', (w*S, h*S), 0)
    cx = (x0 + x1)/2*S
    lienzo.paste(glifo, (round(cx - glifo.width/2), round(y1*S - glifo.height)))
    a = np.asarray(lienzo.resize((w, h), Image.LANCZOS), float)
    return np.clip(np.round(a/17), 0, 15).astype(np.uint8)
def cambiar_fuente(d, mapa, fuente, peso=500):
    r, size, G = tabla_letras(d); n = 0
    for k, ch in mapa.items():
        o, e = G[int(k)-1]
        if ch.strip() == '' or not e[6]: continue
        nuevo = dibujar_con_fuente(leer_letra(d, r, e), ch, fuente, peso)
        escribir_letra(d, r, o, e, nuevo); n += 1
    sellar(d, r, size); return n

if __name__ == '__main__':
    d = bytearray(open(sys.argv[2], 'rb').read())
    if sys.argv[1] == 'tiktok':
        n = reemplazar(d, [930, 735, 723, 931, 725, 736], [732, 725, 741, 732, 735, 741])
        open(sys.argv[3], 'wb').write(d); print(n, 'textos «Douyin» -> «TikTok»')
    elif sys.argv[1] == 'fuente':     # textos.py fuente <flash> <salida> <mapa.json> <fuente.ttf> [peso]
        import json
        n = cambiar_fuente(d, json.load(open(sys.argv[4])), sys.argv[5], int(sys.argv[6]) if len(sys.argv) > 6 else 500)
        open(sys.argv[3], 'wb').write(d); print(n, 'letras redibujadas con', os.path.basename(sys.argv[5]))
