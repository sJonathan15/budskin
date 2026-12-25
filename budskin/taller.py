"""Las operaciones completas: leer, instalar, restaurar. Siempre copia -> cambio -> verificación -> reinicio."""
import hashlib
import json
import os
import re
import shutil
import struct
import threading
from datetime import datetime
from pathlib import Path

from . import fondos
from .estuche import DATOS, ErrorEstuche, huella

AVISO = json.loads((Path(__file__).parent / "web" / "aviso.json").read_text())  # la app y la consola muestran el mismo texto
NOMBRE_COPIA = re.compile(r"\d{4}-\d{2}-\d{2}_\d{6}(_\d+)?\.bin")


def guardar(ruta, datos):
    """Escritura atómica: o queda el archivo entero o queda el anterior."""
    tmp = ruta.with_suffix(".tmp")
    with open(tmp, "wb") as f:
        f.write(datos)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, ruta)


class Taller:
    def __init__(self, estuche, datos=DATOS):
        self.estuche, self.datos = estuche, Path(datos)
        self.copias = self.datos / "copias"
        self.copias.mkdir(parents=True, exist_ok=True)
        self.datos.chmod(0o700)  # las copias tienen datos propios del aparato
        self.actual = self.datos / "actual.bin"        # lo último que se vio en el estuche
        self.pendiente = self.datos / "pendiente.json"  # existe solo mientras hay un fondo a medio escribir
        self.aceptado = self.datos / "consentimiento.json"
        self._sanas = {}  # nombre de copia -> si pasó la comprobación
        self._ocupado = threading.Lock()
        self.trabajo = None

    # ---- consultas ----
    def lista_copias(self):
        return sorted((p.name for p in self.copias.glob("*.bin") if NOMBRE_COPIA.fullmatch(p.name)), reverse=True)

    def copia(self, nombre):
        if not NOMBRE_COPIA.fullmatch(nombre) or not (self.copias / nombre).exists():
            raise ErrorEstuche("copia_no_existe")
        return (self.copias / nombre).read_bytes()

    def compatible(self):
        """None si todavía no se ha leído ningún estuche."""
        if not self.actual.exists():
            return None
        return self.estuche.modelos.get(huella(self.actual.read_bytes()), "")

    def reparacion(self):
        return json.loads(self.pendiente.read_text()) if self.pendiente.exists() else None

    # ---- consentimiento ----
    def consentimiento(self):
        """El registro de quien aceptó los riesgos, o None si falta o si el texto cambió desde entonces."""
        c = json.loads(self.aceptado.read_text()) if self.aceptado.exists() else None
        return c if c and c["version"] == AVISO["version"] else None

    def aceptar(self, version, idioma):
        if version != AVISO["version"] or idioma not in ("es", "en"):
            raise ValueError("el aviso cambió: hay que leerlo otra vez")
        texto = json.dumps(AVISO[idioma], ensure_ascii=False, sort_keys=True).encode()
        guardar(self.aceptado, json.dumps({"version": version, "idioma": idioma, "texto_sha256": hashlib.sha256(texto).hexdigest(),
                                           "fecha": datetime.now().astimezone().isoformat(timespec="seconds")}).encode())

    # ---- semáforo ----
    def _sana(self, nombre):
        if nombre not in self._sanas:
            d = self.copia(nombre)
            try:
                fondos.verificar(d)
                self._sanas[nombre] = huella(d) in self.estuche.modelos
            except (fondos.FlashInvalida, ValueError, IndexError, struct.error):
                self._sanas[nombre] = False
        return self._sanas[nombre]

    def semaforo(self):
        """luz -> (color, motivo). El rojo impide escribir. La luz del rescate la pone la persona, no el programa."""
        conexion, usb = self.estuche.conexion(), self.estuche.revisar_usb()
        if not any(self._sana(n) for n in self.lista_copias()):
            copia = ("rojo", "falta")
        elif shutil.disk_usage(self.datos).free < 100_000_000:
            copia = ("rojo", "espacio")
        else:
            copia = ("verde", "bien")
        return {"conexion": ("verde", "bien") if conexion in ("normal", "descarga") else ("rojo", "nada"),
                "usb": ({"bien": "verde", "fallas": "rojo"}.get(usb, "ambar"), usb), "copia": copia}

    def pide_semaforo(self, tipo):
        """Reparar nunca se bloquea: ni un fondo a medias, ni un estuche que solo despierta en modo descarga."""
        if tipo == "leer" or self.pendiente.exists():
            return False
        return tipo != "restaurar" or self.estuche.conexion() != "descarga"

    def _exigir(self, tipo, rescate):
        if not self.consentimiento() and not self.pendiente.exists():
            raise ErrorEstuche("falta_aceptar")
        if self.pide_semaforo(tipo):
            rojas = [luz for luz, (color, _) in self.semaforo().items() if color == "rojo"]
            if rojas:
                raise ErrorEstuche("semaforo", ", ".join(rojas))
            if not rescate:
                raise ErrorEstuche("falta_rescate")

    # ---- pasos ----
    def _paso(self, nombre):
        self.trabajo["paso"] = nombre

    def _guardar_copia(self, flash):
        nombre = base = datetime.now().strftime("%Y-%m-%d_%H%M%S")
        n = 1
        while (self.copias / f"{nombre}.bin").exists():
            n += 1
            nombre = f"{base}_{n}"
        guardar(self.copias / f"{nombre}.bin", flash)
        return f"{nombre}.bin"

    def _leer_y_copiar(self):
        self._paso("conectar")
        self.estuche.entrar_descarga()
        self._paso("copiar")
        flash = self.estuche.leer()
        nombre = self._guardar_copia(flash)
        guardar(self.actual, flash)
        return flash, nombre

    def _exigir_lectura_estable(self, flash):
        """En modo descarga nada cambia solo: si dos lecturas difieren, el cable o el puerto no es de fiar para escribir."""
        if not self.pendiente.exists() and self.estuche.leer() != flash:
            raise ErrorEstuche("lectura_inestable")

    def _exigir_modelo(self, flash):
        if huella(flash) not in self.estuche.modelos:
            raise ErrorEstuche("modelo_desconocido")

    def _escribir_verificado(self, antes, despues, hueco, copia):
        """Escribe un hueco y relee TODA la flash. Si no queda perfecta, devuelve el fondo anterior."""
        base = fondos.HUECOS[hueco]
        corte = slice(base, base + fondos.TAM_HUECO)
        guardar(self.pendiente, json.dumps({"hueco": hueco, "copia": copia}).encode())

        def intento(objetivo):
            try:
                self._paso("escribir")
                self.estuche.escribir_hueco(base, objetivo[corte])
                self._paso("verificar")
                return self.estuche.leer() == objetivo
            except ErrorEstuche as e:
                if e.codigo == "zona_prohibida":
                    raise
                return False

        if intento(despues) or intento(despues):
            guardar(self.actual, despues)
            self.pendiente.unlink()
            return
        if intento(antes) or intento(antes):
            self.pendiente.unlink()
            raise ErrorEstuche("no_verifico_restaurado")
        raise ErrorEstuche("a_medias")  # sigue en modo descarga: no reiniciar

    def _reiniciar(self):
        self._paso("reiniciar")
        if not self.estuche.reiniciar():
            self.trabajo["aviso"] = "no_volvio"

    # ---- operaciones ----
    def leer(self):
        self._leer_y_copiar()

    def instalar(self, hueco, img):
        if self.pendiente.exists():
            raise ErrorEstuche("falta_reparar")
        flash, copia = self._leer_y_copiar()
        self._paso("revisar")
        self._exigir_modelo(flash)
        self._exigir_lectura_estable(flash)
        nuevo = fondos.con_fondo(flash, hueco, img)
        self._escribir_verificado(flash, nuevo, hueco, copia)

    def restaurar(self, hueco, nombre):
        """Devuelve un hueco a como estaba en una copia. También repara una escritura cortada."""
        origen = self.copia(nombre)
        fondos.verificar(origen)
        self._exigir_modelo(origen)
        flash, copia = self._leer_y_copiar()
        self._paso("revisar")
        self._exigir_modelo(flash)
        self._exigir_lectura_estable(flash)
        base = fondos.HUECOS[hueco]
        fin = base + fondos.TAM_HUECO
        # La copia de respaldo tras un corte guarda el hueco roto: se conserva la buena como referencia.
        self._escribir_verificado(flash, flash[:base] + origen[base:fin] + flash[fin:], hueco,
                                  nombre if self.pendiente.exists() else copia)

    def ejecutar(self, tipo, *args, rescate=False):
        """Corre una operación y deja el resultado en self.trabajo. `rescate`: la persona confirmó que lo tiene listo."""
        self._exigir(tipo, rescate)
        return self._correr(tipo, *args)

    def _correr(self, tipo, *args):
        """Una operación a la vez."""
        if not self._ocupado.acquire(blocking=False):
            raise ErrorEstuche("ocupado")
        self.trabajo = {"tipo": tipo, "paso": "conectar", "estado": "corriendo", "error": "", "detalle": "", "aviso": ""}
        try:
            try:
                getattr(self, tipo)(*args)
            except (ErrorEstuche, fondos.FlashInvalida) as e:
                self.trabajo.update(error=getattr(e, "codigo", "estructura"), detalle=str(e))
            except Exception as e:  # nada debe dejar el trabajo «corriendo» para siempre
                self.trabajo.update(error="inesperado", detalle=f"{type(e).__name__}: {e}")
            # Con un fondo a medias el estuche se queda en modo descarga, donde todavía se puede reparar.
            if not self.pendiente.exists() and self.estuche.conexion() == "descarga":
                self._reiniciar()
        except ErrorEstuche as e:
            self.trabajo["aviso"] = "no_volvio"
            self.trabajo["detalle"] = self.trabajo["detalle"] or str(e)
        finally:
            self.trabajo["estado"] = "error" if self.trabajo["error"] else "listo"
            self._ocupado.release()
        return self.trabajo

    def lanzar(self, tipo, *args, rescate=False):
        """Igual que ejecutar, en segundo plano."""
        if self._ocupado.locked():
            raise ErrorEstuche("ocupado")
        self._exigir(tipo, rescate)
        threading.Thread(target=self._correr, args=(tipo, *args)).start()
