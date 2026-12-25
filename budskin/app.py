"""Servidor local de la interfaz. Solo escucha en 127.0.0.1 y solo atiende a su propia página."""
import io
import json
import mimetypes
import secrets
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from PIL import Image

from . import __version__, fondos
from .estuche import ErrorEstuche

WEB = Path(__file__).parent / "web"
PUERTO = 8172
MAX_FOTO = 2_000_000  # la página manda un PNG ya recortado a 320x172


def crear_servidor(taller, puerto=PUERTO, demo=False):
    llave = secrets.token_urlsafe(24)

    class Peticion(BaseHTTPRequestHandler):
        def log_message(self, *_):
            pass

        def _responder(self, cuerpo, tipo="application/json", codigo=200):
            if not isinstance(cuerpo, bytes):
                cuerpo = json.dumps(cuerpo).encode()
            self.send_response(codigo)
            self.send_header("Content-Type", tipo)
            self.send_header("Content-Length", str(len(cuerpo)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Content-Security-Policy",
                             "default-src 'self'; img-src 'self' blob: data:; frame-ancestors 'none'")
            self.end_headers()
            self.wfile.write(cuerpo)

        def _propia(self):
            """Corta páginas ajenas que intenten llegar por DNS rebinding."""
            return self.headers.get("Host") in {f"127.0.0.1:{self.server.server_port}", f"localhost:{self.server.server_port}"}

        def _png(self, flash, hueco):
            b = io.BytesIO()
            fondos.leer_fondo(flash, int(hueco)).save(b, "PNG")
            self._responder(b.getvalue(), "image/png")

        def _atender(self, funcion):
            try:
                if not self._propia():
                    return self._responder({"error": "origen"}, codigo=403)
                funcion(urlparse(self.path))
            except (ErrorEstuche, fondos.FlashInvalida) as e:
                self._responder({"error": getattr(e, "codigo", "estructura"), "detalle": str(e)}, codigo=409)
            except (ValueError, IndexError, KeyError, OSError) as e:
                self._responder({"error": "peticion", "detalle": str(e)}, codigo=400)

        def do_GET(self):
            self._atender(self._get)

        def _get(self, url):
            partes = url.path.strip("/").split("/")
            if url.path == "/":
                pagina = (WEB / "index.html").read_text().replace("%LLAVE%", llave)
                return self._responder(pagina.encode(), "text/html; charset=utf-8")
            if url.path == "/api/estado":
                corriendo = taller.trabajo and taller.trabajo["estado"] == "corriendo"
                return self._responder({
                    "semaforo": None if corriendo else taller.semaforo(),
                    "conexion": taller.estuche.conexion(), "faltan": taller.estuche.faltantes(),
                    "compatible": taller.compatible(), "copias": taller.lista_copias(),
                    "reparacion": taller.reparacion(), "consentimiento": taller.consentimiento(), "trabajo": taller.trabajo,
                    "marca": taller.actual.stat().st_mtime_ns if taller.actual.exists() else 0,
                    "demo": demo, "version": __version__})
            if url.path == "/api/hora":
                flash = taller.actual.read_bytes()
                return self._responder([fondos.hora(flash, n) for n in range(len(fondos.HUECOS))])
            if partes[:2] == ["api", "fondo"]:
                return self._png(taller.actual.read_bytes(), partes[2])
            if partes[:2] == ["api", "copia"]:
                return self._png(taller.copia(partes[2]), partes[3])
            archivo = (WEB / url.path.lstrip("/")).resolve()
            if archivo.is_relative_to(WEB) and archivo.is_file():
                return self._responder(archivo.read_bytes(), mimetypes.guess_type(archivo.name)[0] or "application/octet-stream")
            self._responder({"error": "no_existe"}, codigo=404)

        def do_POST(self):
            self._atender(self._post)

        def _post(self, url):
            if not secrets.compare_digest(self.headers.get("X-Budskin", ""), llave):
                return self._responder({"error": "origen"}, codigo=403)
            q = {k: v[0] for k, v in parse_qs(url.query).items()}
            largo = int(self.headers.get("Content-Length", 0))
            if largo > MAX_FOTO:
                raise ValueError("imagen demasiado grande")
            cuerpo = self.rfile.read(largo)
            if url.path == "/api/aceptar":
                taller.aceptar(q["version"], q["idioma"])
            elif url.path == "/api/leer":
                taller.lanzar("leer")
            elif url.path in ("/api/instalar", "/api/restaurar"):
                hueco = int(q["hueco"])
                if hueco not in range(len(fondos.HUECOS)):
                    raise ValueError("hueco")
                rescate = q.get("rescate") == "1"
                if url.path == "/api/instalar":
                    img = Image.open(io.BytesIO(cuerpo), formats=["PNG"])
                    if img.size != (fondos.ANCHO, fondos.ALTO):
                        raise ValueError("la imagen debe medir 320x172")
                    taller.lanzar("instalar", hueco, img.convert("RGB"), rescate=rescate)
                else:
                    taller.lanzar("restaurar", hueco, q["copia"], rescate=rescate)
            else:
                return self._responder({"error": "no_existe"}, codigo=404)
            self._responder({"ok": True})

    return ThreadingHTTPServer(("127.0.0.1", puerto), Peticion)


def abrir(taller, demo=False, navegador=True, puerto=PUERTO):
    try:
        srv = crear_servidor(taller, puerto, demo)
    except OSError:
        srv = crear_servidor(taller, 0, demo)  # puerto ocupado: cualquiera libre
    url = f"http://127.0.0.1:{srv.server_port}/"
    print(f"Budskin en {url}  (Ctrl+C para cerrar)", flush=True)
    if navegador:
        webbrowser.open(url)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        # Cerrar a mitad de una escritura dejaría un fondo roto: se espera a que termine.
        if taller._ocupado.locked():
            print("Terminando el trabajo en curso, no desconectes el estuche…", flush=True)
