"""El servidor local solo obedece a su propia página."""
import http.client
import io
import json
import tempfile
import threading
import unittest

from PIL import Image

from budskin.app import crear_servidor
from budskin.simulado import EstucheSimulado
from budskin.taller import AVISO, Taller


class Servidor(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.est = EstucheSimulado()
        self.taller = Taller(self.est, t.name)
        self.srv = crear_servidor(self.taller, 0)
        threading.Thread(target=self.srv.serve_forever).start()
        self.addCleanup(self.srv.server_close)
        self.addCleanup(self.srv.shutdown)
        self.llave = self.pedir("GET", "/")[1].decode().split('name="llave" content="')[1].split('"')[0]

    def pedir(self, metodo, ruta, cuerpo=None, **cab):
        c = http.client.HTTPConnection("127.0.0.1", self.srv.server_port)
        c.request(metodo, ruta, cuerpo, {k.replace("_", "-"): v for k, v in cab.items()})
        r = c.getresponse()
        datos = r.read()
        c.close()
        return r.status, datos

    def test_rechaza_paginas_ajenas(self):
        self.assertEqual(self.pedir("GET", "/api/estado", Host="malo.example")[0], 403)
        self.assertEqual(self.pedir("POST", "/api/leer")[0], 403)
        self.assertEqual(self.pedir("POST", "/api/leer", X_Budskin="otra")[0], 403)
        self.assertIsNone(self.taller.trabajo)

    def test_pide_consentimiento(self):
        def pedir(ruta):
            return self.pedir("POST", ruta, X_Budskin=self.llave)[0]
        self.assertEqual(pedir("/api/leer"), 409)
        self.assertEqual(pedir("/api/aceptar?version=vieja&idioma=es"), 400)
        self.assertEqual(pedir(f"/api/aceptar?version={AVISO['version']}&idioma=es"), 200)
        self.assertEqual(self.taller.consentimiento()["idioma"], "es")

    def test_el_semaforo_tambien_vale_en_el_servidor(self):
        self.taller.aceptar(AVISO["version"], "es")
        self.taller.ejecutar("leer")
        png = io.BytesIO()
        Image.new("RGB", (320, 172)).save(png, "PNG")
        for final in ("", "&rescate=0", "&rescate=si"):
            estado, datos = self.pedir("POST", f"/api/instalar?hueco=0{final}", png.getvalue(), X_Budskin=self.llave)
            self.assertEqual((estado, json.loads(datos)["error"]), (409, "falta_rescate"))
        self.assertEqual(self.est.escrituras, [])
        self.assertEqual(json.loads(self.pedir("GET", "/api/hora")[1]), [[80, 75]] * 5)

    def test_rechaza_peticiones_malas(self):
        self.taller.aceptar(AVISO["version"], "es")
        png = io.BytesIO()
        Image.new("RGB", (320, 172)).save(png, "PNG")
        chica = io.BytesIO()
        Image.new("RGB", (10, 10)).save(chica, "PNG")
        for ruta, cuerpo in (("hueco=5", png), ("hueco=-1", png),
                             ("hueco=0", chica), ("hueco=0", io.BytesIO(b"no es imagen"))):
            self.assertIn(self.pedir("POST", f"/api/instalar?rescate=1&{ruta}", cuerpo.getvalue(), X_Budskin=self.llave)[0], (400, 409))
        self.assertEqual(self.est.escrituras, [])

    def test_no_sirve_archivos_de_fuera(self):
        for ruta in ("/../app.py", "/..%2fapp.py", "/api/copia/..%2factual.bin/0"):
            self.assertNotEqual(self.pedir("GET", ruta)[0], 200)


if __name__ == "__main__":
    unittest.main()
