"""Las operaciones completas: leer, instalar, restaurar. Siempre copia -> cambio -> verificación -> reinicio."""
import hashlib
import json
import os
import re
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

    def _exigir_consentimiento(self):
        if not self.consentimiento() and not self.pendiente.exists():  # reparar un fondo a medias nunca se bloquea
            raise ErrorEstuche("falta_aceptar")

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
        base = fondos.HUECOS[hueco]
        fin = base + fondos.TAM_HUECO
        # La copia de respaldo tras un corte guarda el hueco roto: se conserva la buena como referencia.
        self._escribir_verificado(flash, flash[:base] + origen[base:fin] + flash[fin:], hueco,
                                  nombre if self.pendiente.exists() else copia)

    def ejecutar(self, tipo, *args):
        """Corre una operación y deja el resultado en self.trabajo. Una a la vez."""
        self._exigir_consentimiento()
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

    def lanzar(self, tipo, *args):
        """Igual que ejecutar, en segundo plano."""
        self._exigir_consentimiento()
        if self._ocupado.locked():
            raise ErrorEstuche("ocupado")
        threading.Thread(target=self.ejecutar, args=(tipo, *args)).start()
