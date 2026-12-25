import argparse
import os
import sys
import tempfile
from pathlib import Path

from PIL import Image, ImageOps

from . import fondos
from .app import PUERTO, abrir
from .estuche import MODELOS, ErrorEstuche, Estuche, huella
from .simulado import EstucheSimulado
from .taller import AVISO, Taller


def analizar(ruta):
    """Informe de una copia, sin tocar ningún aparato."""
    d = Path(ruta).read_bytes()
    print(f"tamaño    {len(d):#x}")
    print(f"huella    {huella(d)}")
    print(f"modelo    {MODELOS.get(huella(d), 'desconocido: solo lectura')}")
    try:
        fondos.verificar(d)
        print("fondos    5 huecos en las posiciones conocidas, CRC correctos")
    except (fondos.FlashInvalida, ValueError, IndexError) as e:
        print(f"fondos    no coinciden con el formato conocido ({e})")
    pos = [i for i in range(0, len(d) - 4, 4) if d[i:i + 4] == b"RU52"]
    print(f"RU52      {len(pos)} archivos de recursos: {' '.join(hex(p) for p in pos[:12])}")


def consentir(taller):
    """Muestra los riesgos y espera la palabra escrita. Solo una persona en una terminal puede aceptar."""
    idioma = "es" if os.environ.get("LANG", "").startswith("es") else "en"
    a = AVISO[idioma]
    print(f"\n{a['titulo'].upper()}\n\n{a['intro']}\n")
    for titulo, texto in a["puntos"]:
        print(f"- {titulo}. {texto}")
    print(f"\n{a['responsabilidad']}\n")
    for n, c in enumerate(a["casillas"], 1):
        print(f"{n}. {c}")
    if not sys.stdin.isatty():
        sys.exit("\nFalta aceptar los riesgos. Corre en una terminal: ./budskin.sh aceptar")
    if input(f"\n{a['registro']}\n{a['consola']}").strip().upper() != a["palabra"]:
        sys.exit("Sin aceptar no se toca el estuche.")
    taller.aceptar(AVISO["version"], idioma)


LUCES = {
    "conexion": ("Conexión", {"nada": "el estuche no está conectado o todavía está arrancando"}),
    "usb": ("Cable USB", {"al_aparecer": "dio errores al aparecer; en este estuche es habitual",
                          "sin_dato": "no pude leer el registro del sistema; se comprueba leyendo dos veces antes de escribir",
                          "fallas": "da errores estando conectado; cambia de cable o de puerto"}),
    "copia": ("Copia", {"falta": "no hay una copia buena; corre primero: ./budskin.sh leer", "espacio": "queda muy poco espacio en el disco"}),
}


def mostrar_semaforo(taller):
    luces = taller.semaforo()
    for luz, (color, motivo) in luces.items():
        nombre, textos = LUCES[luz]
        print(f"  {color:6} {nombre}{': ' + textos[motivo] if motivo in textos else ''}")
    return all(color != "rojo" for color, _ in luces.values())


def confirmar_rescate(taller):
    """El semáforo antes de escribir. Solo una persona puede decir que tiene el rescate a mano."""
    print("\nAntes de escribir:")
    if not mostrar_semaforo(taller):
        sys.exit("Hay una luz en rojo. No se escribe nada.")
    if not sys.stdin.isatty():
        sys.exit("Falta confirmar el rescate. Corre esta orden en una terminal.")
    if input("\n¿Tienes listo el ESP32 de rescate (docs/RESCATE.md)? Escribe LISTO: ").strip().upper() != "LISTO":
        sys.exit("Sin el rescate listo no se escribe nada.")


def main():
    p = argparse.ArgumentParser(prog="budskin", description="Pon tu foto en la pantalla del estuche de tus audífonos.")
    p.add_argument("--demo", action="store_true", help="usa un estuche simulado")
    s = p.add_subparsers(dest="orden")
    a = s.add_parser("app", help="abre la interfaz (por defecto)")
    a.add_argument("--sin-navegador", action="store_true")
    a.add_argument("--puerto", type=int, default=PUERTO)
    s.add_parser("estado", help="dice qué estuche hay conectado, sin tocarlo")
    s.add_parser("leer", help="saca una copia completa (no escribe)")
    i = s.add_parser("instalar", help="pone una imagen en un hueco")
    i.add_argument("hueco", type=int, choices=range(1, 6))
    i.add_argument("imagen")
    r = s.add_parser("restaurar", help="devuelve un hueco a como estaba en una copia")
    r.add_argument("hueco", type=int, choices=range(1, 6))
    r.add_argument("copia")
    s.add_parser("aceptar", help="muestra los riesgos y pide tu consentimiento (se hace una vez)")
    n = s.add_parser("analizar", help="informe de un archivo .bin, sin estuche")
    n.add_argument("archivo")
    o = p.parse_args()

    if o.orden == "analizar":
        return analizar(o.archivo)
    if o.demo:
        tmp = tempfile.TemporaryDirectory()  # las copias de la demo no se mezclan con las reales
        taller = Taller(EstucheSimulado(pausa=1.2), tmp.name)
    else:
        taller = Taller(Estuche())
    if o.orden in (None, "app"):
        return abrir(taller, o.demo, not getattr(o, "sin_navegador", False), getattr(o, "puerto", PUERTO))
    if o.orden == "estado":
        print("conexión ", taller.estuche.conexion())
        print("faltan   ", ", ".join(taller.estuche.faltantes()) or "nada")
        print("copias   ", len(taller.lista_copias()))
        print("reparar  ", taller.reparacion() or "nada")
        print("riesgos  ", f"aceptados el {c['fecha'][:10]}" if (c := taller.consentimiento()) else "sin aceptar")
        print("semáforo")
        mostrar_semaforo(taller)
        return
    if o.orden == "aceptar" or not (taller.consentimiento() or taller.reparacion()):
        consentir(taller)
    if o.orden == "aceptar":
        return
    if taller.estuche.faltantes():
        sys.exit("Falta instalar: " + ", ".join(taller.estuche.faltantes()) + ". Corre ./instalar.sh")
    if taller.pide_semaforo(o.orden):
        confirmar_rescate(taller)
    if o.orden == "leer":
        t = taller.ejecutar("leer")
    elif o.orden == "instalar":
        img = ImageOps.exif_transpose(Image.open(o.imagen)).convert("RGB")
        t = taller.ejecutar("instalar", o.hueco - 1, img, rescate=True)
    else:
        t = taller.ejecutar("restaurar", o.hueco - 1, o.copia, rescate=True)
    if t["aviso"]:
        print("aviso:", t["aviso"])
    if t["error"]:
        sys.exit(f"error: {t['detalle'] or t['error']}")
    print("listo. Última copia:", taller.lista_copias()[0])


if __name__ == "__main__":
    try:
        main()
    except (ErrorEstuche, OSError) as e:
        sys.exit(f"error: {e}")
