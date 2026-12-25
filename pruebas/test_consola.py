"""La consola pasa por el mismo semáforo que la app."""
import contextlib
import io
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from PIL import Image

from budskin import __main__ as consola
from budskin.simulado import EstucheSimulado
from budskin.taller import AVISO, Taller


class Consola(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.est = EstucheSimulado()
        self.taller = Taller(self.est, t.name)
        self.taller.aceptar(AVISO["version"], "es")
        self.foto = str(Path(t.name) / "foto.png")
        Image.new("RGB", (640, 344), "#e63946").save(self.foto)

    def instalar(self, respuesta=None):
        """Mensaje de salida, o None si terminó bien. Sin respuesta, no hay una persona en la terminal."""
        with mock.patch.object(consola, "Taller", return_value=self.taller), mock.patch("sys.argv", ["budskin", "instalar", "1", self.foto]), \
                mock.patch("sys.stdin.isatty", return_value=respuesta is not None), mock.patch("builtins.input", return_value=respuesta), \
                contextlib.redirect_stdout(io.StringIO()):
            try:
                return consola.main()
            except SystemExit as e:
                return e.code

    def test_no_escribe_sin_luces_ni_rescate(self):
        self.assertIn("luz en rojo", self.instalar("LISTO"))  # falta la copia
        self.taller.ejecutar("leer")
        with mock.patch.object(self.est, "revisar_usb", return_value="fallas"):
            self.assertIn("luz en rojo", self.instalar("LISTO"))
        self.assertIn("Falta confirmar", self.instalar())
        self.assertIn("Sin el rescate", self.instalar("no"))
        self.assertEqual(self.est.escrituras, [])
        self.assertIsNone(self.instalar("LISTO"))
        self.assertEqual(len(self.est.escrituras), 1)


if __name__ == "__main__":
    unittest.main()
