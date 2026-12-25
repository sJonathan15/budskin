"""Estuche de mentira con una flash inventada: para la demo y las pruebas. Nunca toca un aparato."""
import struct
import time
from pathlib import Path

from PIL import Image, ImageOps

from . import fondos
from .estuche import ErrorEstuche, Estuche, huella

FONDOS = Path(__file__).parent / "demo"  # imágenes generadas para este proyecto, no son las del fabricante


def escena(n):
    return Image.open(FONDOS / f"{n + 1}.jpg").convert("RGB")


def _archivo(ancho, alto, formato, datos):
    """Recurso RU52 mínimo con una sola textura."""
    ent = struct.pack("<HHHHHHII", 0, fondos.crc16(datos), 1, formato, ancho, alto, len(datos), 0x60)
    ent = struct.pack("<H", fondos.crc16(ent[2:])) + ent[2:]
    return (b"RU52".ljust(0x40, b"\0") + ent).ljust(0x60, b"\0") + datos


def _cabecera(datos, off, tam, ultimo, nombre):
    c = struct.pack("<HHIIBBH", 0, fondos.crc16(datos), off, tam, 0, 0, ultimo) + nombre.encode().ljust(16, b"\0")
    return struct.pack("<H", fondos.crc16(c[2:])) + c[2:]


def flash_inventada(programa=b"\x5a"):
    d = bytearray(b"\xff" * fondos.TAM_FLASH)
    d[:0x1000] = (programa * 0x1000)[:0x1000]
    for n, base in enumerate(fondos.HUECOS):
        img = ImageOps.fit(escena(n), (fondos.ANCHO, fondos.ALTO), Image.LANCZOS)
        res = _archivo(320, 172, 0x92, fondos._codificar(img))
        view = _archivo(140, 60, 0x90, fondos._codificar_mini(img))
        cuerpo = (_cabecera(res, 0x60, len(res), 0, f"watch{n}.res")
                  + _cabecera(view, 0x60 + len(res), len(view), 1, f"watch{n}.view") + res + view)
        d[base:base + 0x20 + len(cuerpo)] = _cabecera(cuerpo, 0x20, 0x20 + len(cuerpo), 1, "res") + cuerpo
    return bytes(d)


class EstucheSimulado(Estuche):
    def __init__(self, pausa=0.0, conocido=True):
        self.flash = bytearray(flash_inventada())
        self.modelos = {huella(self.flash): "Busd Pro21 (demo)"} if conocido else {}
        self.modo, self.pausa, self.escrituras = "normal", pausa, []

    def conexion(self):
        return self.modo

    def revisar_usb(self):
        return "bien"

    def _exigir_descarga(self):
        time.sleep(self.pausa)
        if self.modo != "descarga":
            raise ErrorEstuche("desconectado")

    def entrar_descarga(self):
        time.sleep(self.pausa)
        self.modo = "descarga"

    def leer(self):
        self._exigir_descarga()
        return bytes(self.flash)

    def _escribir(self, base, datos):
        self._exigir_descarga()
        self.escrituras.append(base)
        self.flash[base:base + len(datos)] = datos

    def reiniciar(self):
        self._exigir_descarga()
        self.modo = "normal"
        return True

    def faltantes(self):
        return []
