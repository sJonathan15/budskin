"""Hablar con el estuche por USB. `escribir_hueco` es el ÚNICO lugar del proyecto que escribe en él."""
import hashlib
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from .fondos import HUECOS, TAM_FLASH, TAM_HUECO

DATOS = Path.home() / ".local/share/budskin"
JLUBOOT = DATOS / "jl-uboot-tool/jluboottool.py"
USB = {("3654", "4b55"): "normal", ("4c4a", "2942"): "descarga"}

# sha256 del programa (0x0-0xecfff) de los modelos donde escribir está probado.
# Agregar uno exige seguir AGENTS.md, no solo copiar el hash.
FIN_PROGRAMA = 0xED000
MODELOS = {"2176b349813e63ae8ad1018a614cacfb1a136aba14433fe922243eb24717f7f3": "Busd Pro21"}


class ErrorEstuche(Exception):
    def __init__(self, codigo, detalle=""):
        super().__init__(f"{codigo}: {detalle}" if detalle else codigo)
        self.codigo, self.detalle = codigo, detalle


def huella(flash):
    return hashlib.sha256(flash[:FIN_PROGRAMA]).hexdigest()


def _leer(ruta):
    try:
        return ruta.read_text().strip()
    except OSError:
        return ""


class Estuche:
    modelos = MODELOS

    def _sg(self, producto):
        """/dev/sgN del aparato BR35 cuyo modelo contiene `producto`."""
        for d in sorted(Path("/sys/class/scsi_generic").glob("sg*")):
            if _leer(d / "device/vendor") == "BR35" and producto in _leer(d / "device/model"):
                return Path("/dev") / d.name
        return None

    def conexion(self):
        """nada | iniciando | sin_permiso | normal | descarga"""
        for modo, producto in (("normal", "UDISK"), ("descarga", "UBOOT")):
            sg = self._sg(producto)
            if sg:
                try:
                    open(sg, "rb+", buffering=0).close()
                except OSError:
                    return "sin_permiso"
                return modo
        for d in Path("/sys/bus/usb/devices").glob("*"):
            if (_leer(d / "idVendor"), _leer(d / "idProduct")) in USB:
                # Sin el módulo `sg` no hay /dev/sgN: falta el paso de permisos.
                return "iniciando" if Path("/sys/module/sg").exists() else "sin_permiso"
        return "nada"

    def esperar(self, modo, segundos):
        limite = time.monotonic() + segundos
        while time.monotonic() < limite:
            if self.conexion() == modo:
                return True
            time.sleep(0.5)
        return False

    def entrar_descarga(self):
        estado = self.conexion()
        if estado == "descarga":
            return
        if estado != "normal":
            raise ErrorEstuche("sin_permiso" if estado == "sin_permiso" else "sin_estuche")
        # El estuche se desconecta al recibir la orden: el error de transporte es normal.
        subprocess.run(["sg_raw", "-r", "16", str(self._sg("UDISK")), "FC", "00"] + ["FF"] * 14,
                       capture_output=True, timeout=30)
        if not self.esperar("descarga", 40):
            raise ErrorEstuche("no_entra_descarga")

    def _jl(self, *ordenes, segundos=120):
        sg = self._sg("UBOOT")
        if not sg:
            raise ErrorEstuche("desconectado")
        try:
            r = subprocess.run([sys.executable, str(JLUBOOT), "--device", str(sg), *ordenes],
                               cwd=JLUBOOT.parent, stdin=subprocess.DEVNULL,
                               capture_output=True, text=True, timeout=segundos)
        except subprocess.TimeoutExpired:
            raise ErrorEstuche("no_responde") from None
        return r.stdout + r.stderr  # su código de salida no es fiable: se valida por lo leído

    def leer(self):
        """Flash completa, leída del estuche."""
        with tempfile.TemporaryDirectory() as t:
            archivo = Path(t) / "flash.bin"
            salida = self._jl(f"read 0x0 {TAM_FLASH:#x} {archivo}")
            datos = archivo.read_bytes() if archivo.exists() else b""
        if len(datos) != TAM_FLASH:
            raise ErrorEstuche("lectura_incompleta", salida[-400:])
        return datos

    def escribir_hueco(self, base, datos):
        """Escribe UN fondo. Cualquier otra dirección o tamaño se rechaza."""
        if base not in HUECOS or len(datos) != TAM_HUECO:
            raise ErrorEstuche("zona_prohibida", f"{base:#x}+{len(datos):#x}")
        self._escribir(base, datos)

    def _escribir(self, base, datos):
        with tempfile.TemporaryDirectory() as t:
            archivo = Path(t) / "hueco.bin"
            archivo.write_bytes(datos)
            self._jl(f"write {base:#x} {archivo}")

    def reiniciar(self):
        self._jl("reset", segundos=30)
        return self.esperar("normal", 120)  # medido en un estuche real: de 32 a 66 s

    def faltantes(self):
        falta = [] if shutil.which("sg_raw") else ["sg_raw"]
        return falta + ([] if JLUBOOT.exists() else ["jl-uboot-tool"])
