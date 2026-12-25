"""Formato de los fondos del estuche Busd Pro21 (Jieli AC707N / BR35). Solo trabaja en memoria.

Cada fondo es un directorio JLFS con una textura ETC2 RGB de 320x172 (watchN.res) y una
miniatura ETC2 RGBA de 140x60 (watchN.view). Todo va sellado con CRC16 (poly 0x1021, init 0).
Detalle: docs/FORMATO.md
"""
import re
import struct
from binascii import crc_hqx

import etcpak
import texture2ddecoder
from PIL import Image, ImageOps

TAM_FLASH = 0x400000
TAM_HUECO = 0xD000
HUECOS = (0x3A4000, 0x3B1000, 0x3BE000, 0x3CB000, 0x3D8000)
ANCHO, ALTO, TAM_IMAGEN = 320, 172, 27520
MINI_ANCHO, MINI_ALTO, TAM_MINI = 140, 60, 8400
HORA = (80, 75)  # esquina del bloque de la hora, de 172x48, tal como viene de fábrica


class FlashInvalida(Exception):
    """La copia no tiene la estructura esperada."""


def crc16(datos):
    return crc_hqx(bytes(datos), 0)


def entradas(d, base):
    """(pos_cabecera, nombre, pos_absoluta, tamaño) de cada archivo del directorio."""
    pos, salida = base + 0x20, []
    while pos + 32 <= base + TAM_HUECO:
        _, _, off, tam, _, _, ultimo = struct.unpack("<HHIIBBH", d[pos:pos + 16])
        if off + tam > TAM_HUECO:
            break
        salida.append((pos, d[pos + 16:pos + 32].split(b"\0")[0].decode("ascii", "replace"), base + off, tam))
        if ultimo:
            return salida
        pos += 32
    raise FlashInvalida(f"directorio de fondo ilegible en {base:#x}")


def _textura(d, hueco, extension, ancho, alto, largo, formato):
    """(pos_entrada, pos_datos, archivo) de la textura pedida dentro del hueco."""
    base = HUECOS[hueco]
    archivo = next((e for e in entradas(d, base) if e[1].endswith(extension)), None)
    if archivo is None or d[archivo[2]:archivo[2] + 4] != b"RU52":
        raise FlashInvalida(f"fondo {hueco}: falta el archivo {extension}")
    inicio = archivo[2]
    for o in range(inicio + 0x20, inicio + 0x800, 2):
        _, fmt, w, h, n, off = struct.unpack("<HHHHII", d[o + 4:o + 20])
        if (w, h, n, fmt & 0xFF) == (ancho, alto, largo, formato):
            dentro = inicio + off + largo <= base + TAM_HUECO
            if dentro and crc16(d[o + 2:o + 20]) == struct.unpack("<H", d[o:o + 2])[0]:
                return o, inicio + off, archivo
    raise FlashInvalida(f"fondo {hueco}: no está la imagen de {ancho}x{alto}")


def _principal(d, hueco):
    return _textura(d, hueco, ".res", ANCHO, ALTO, TAM_IMAGEN, 0x92)


def _miniatura(d, hueco):
    return _textura(d, hueco, ".view", MINI_ANCHO, MINI_ALTO, TAM_MINI, 0x90)


def verificar(d):
    """Lanza FlashInvalida si algún CRC de los cinco fondos no cuadra."""
    if len(d) != TAM_FLASH:
        raise FlashInvalida(f"la copia mide {len(d)} bytes, se esperaban {TAM_FLASH}")
    for n, base in enumerate(HUECOS):
        cab, dat, off, tam = struct.unpack("<HHII", d[base:base + 12])
        if tam > TAM_HUECO or crc16(d[base + 2:base + 32]) != cab or crc16(d[base + off:base + tam]) != dat:
            raise FlashInvalida(f"fondo {n}: CRC del directorio incorrecto")
        for pos, nombre, inicio, largo in entradas(d, base):
            cab, dat = struct.unpack("<HH", d[pos:pos + 4])
            if crc16(d[pos + 2:pos + 32]) != cab or crc16(d[inicio:inicio + largo]) != dat:
                raise FlashInvalida(f"fondo {n}: CRC de {nombre} incorrecto")
        for buscar, largo in ((_principal, TAM_IMAGEN), (_miniatura, TAM_MINI)):
            ent, pos, _ = buscar(d, n)
            if crc16(d[pos:pos + largo]) != struct.unpack("<H", d[ent + 2:ent + 4])[0]:
                raise FlashInvalida(f"fondo {n}: CRC de la imagen incorrecto")


def leer_fondo(d, hueco):
    _, pos, _ = _principal(d, hueco)
    crudo = texture2ddecoder.decode_etc2(bytes(d[pos:pos + TAM_IMAGEN]), ANCHO, ALTO)
    return Image.frombytes("RGBA", (ANCHO, ALTO), crudo, "raw", "BGRA").convert("RGB")


def hora(d, hueco):
    """Dónde pone este fondo la hora en la pantalla de bloqueo. Solo sirve para la vista previa."""
    sty = next((e for e in entradas(d, HUECOS[hueco]) if e[1].endswith(".sty")), None)
    # Elemento: 1 byte de capa, opacidad 0x64, color, x, y, ancho 172, alto 48.
    m = sty and re.search(rb"\x64..(....)\xac\0\x30\0", d[sty[2]:sty[2] + sty[3]], re.S)
    x, y = struct.unpack("<hh", m[1]) if m else HORA
    return (x, y) if 0 <= x <= ANCHO - 172 and 0 <= y <= ALTO - 48 else HORA


def _codificar(img):
    return etcpak.compress_etc2_rgb(img.convert("RGBA").tobytes(), ANCHO, ALTO)


def _codificar_mini(img):
    mini = ImageOps.fit(img, (MINI_ANCHO, MINI_ALTO), Image.LANCZOS).convert("RGBA")
    return etcpak.compress_etc2_rgba(mini.tobytes(), MINI_ANCHO, MINI_ALTO)


def _sellar(d, pos):
    d[pos:pos + 2] = struct.pack("<H", crc16(d[pos + 2:pos + 32]))


def _reemplazar(d, lugar, datos):
    ent, pos, (cab, _, inicio, largo) = lugar
    d[pos:pos + len(datos)] = datos
    d[ent + 2:ent + 4] = struct.pack("<H", crc16(datos))
    d[ent:ent + 2] = struct.pack("<H", crc16(d[ent + 2:ent + 20]))
    d[cab + 2:cab + 4] = struct.pack("<H", crc16(d[inicio:inicio + largo]))
    _sellar(d, cab)


def con_fondo(flash, hueco, img):
    """Copia de `flash` con la imagen puesta en `hueco`. El resto queda byte a byte igual."""
    verificar(flash)
    d = bytearray(flash)
    img = ImageOps.fit(img.convert("RGB"), (ANCHO, ALTO), Image.LANCZOS)
    _reemplazar(d, _principal(d, hueco), _codificar(img))
    _reemplazar(d, _miniatura(d, hueco), _codificar_mini(img))
    base = HUECOS[hueco]
    off, tam = struct.unpack("<II", d[base + 4:base + 12])
    d[base + 2:base + 4] = struct.pack("<H", crc16(d[base + off:base + tam]))
    _sellar(d, base)
    verificar(d)
    fin = base + TAM_HUECO
    if d[:base] != flash[:base] or d[fin:] != flash[fin:]:
        raise FlashInvalida("el cambio se salió del hueco elegido")
    return bytes(d)
