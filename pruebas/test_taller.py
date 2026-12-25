"""python -m unittest discover pruebas  ·  todo corre contra un estuche simulado."""
import tempfile
import unittest
from unittest import mock

from PIL import Image, ImageChops, ImageStat

from budskin import fondos
from budskin.estuche import ErrorEstuche, Estuche
from budskin.simulado import EstucheSimulado
from budskin.taller import AVISO, Taller


class Base(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.dir, self.est = t.name, EstucheSimulado()
        self.taller = Taller(self.est, self.dir)
        self.taller.aceptar(AVISO["version"], "es")
        self.foto = Image.new("RGB", (640, 344), "#e63946")


class Consentimiento(Base):
    def test_sin_aceptar_no_se_toca_el_estuche(self):
        self.taller.aceptado.unlink()
        for orden in (("leer",), ("instalar", 0, self.foto), ("restaurar", 0, "x")):
            for via in (self.taller.ejecutar, self.taller.lanzar):
                with self.assertRaises(ErrorEstuche):
                    via(*orden)
        self.assertEqual((self.est.escrituras, self.taller.trabajo), ([], None))

    def test_si_cambia_el_texto_se_pide_otra_vez(self):
        with mock.patch.dict(AVISO, version="otra"):
            self.assertIsNone(self.taller.consentimiento())
        with self.assertRaises(ValueError):
            self.taller.aceptar("vieja", "es")


class Formato(Base):
    def test_pone_la_foto_y_no_toca_lo_demas(self):
        antes = bytes(self.est.flash)
        for n, base in enumerate(fondos.HUECOS):
            d = fondos.con_fondo(antes, n, self.foto)
            fuera = d[:base] + d[base + fondos.TAM_HUECO:]
            self.assertEqual(fuera, antes[:base] + antes[base + fondos.TAM_HUECO:])
            dif = ImageStat.Stat(ImageChops.difference(fondos.leer_fondo(d, n), Image.new("RGB", (320, 172), "#e63946")))
            self.assertLess(max(dif.mean), 6)

    def test_rechaza_copias_danadas(self):
        d = bytearray(self.est.flash)
        d[fondos.HUECOS[2] + 5000] ^= 1
        for mala in (d, d[:-1]):
            with self.assertRaises(fondos.FlashInvalida):
                fondos.verificar(mala)


class Candado(Base):
    def test_solo_acepta_un_hueco_exacto(self):
        bien = b"\0" * fondos.TAM_HUECO
        for est in (self.est, Estuche()):
            with mock.patch.object(type(est), "_escribir") as escribir:
                for base, datos in ((0, bien), (0x140000, bien), (0xEE000, bien), (fondos.HUECOS[0] + 0x1000, bien),
                                    (fondos.HUECOS[0], bien + b"\0"), (fondos.HUECOS[0], b"")):
                    with self.assertRaises(ErrorEstuche):
                        est.escribir_hueco(base, datos)
                escribir.assert_not_called()


class Operaciones(Base):
    def test_instalar(self):
        antes = bytes(self.est.flash)
        t = self.taller.ejecutar("instalar", 3, self.foto)
        self.assertEqual((t["estado"], t["error"], self.est.modo), ("listo", "", "normal"))
        self.assertEqual(self.est.escrituras, [fondos.HUECOS[3]])
        self.assertEqual(self.taller.copia(self.taller.lista_copias()[0]), antes)
        self.assertIsNone(self.taller.reparacion())
        self.taller.ejecutar("restaurar", 3, self.taller.lista_copias()[-1])
        self.assertEqual(bytes(self.est.flash), antes)

    def test_otro_modelo_solo_lectura(self):
        self.est.modelos = {}
        t = self.taller.ejecutar("instalar", 0, self.foto)
        self.assertEqual((t["error"], self.est.escrituras, self.est.modo), ("modelo_desconocido", [], "normal"))
        self.assertEqual(len(self.taller.lista_copias()), 1)
        self.assertEqual(self.taller.compatible(), "")

    def test_escritura_mala_vuelve_al_fondo_anterior(self):
        antes, real, veces = bytes(self.est.flash), self.est._escribir, []

        def falla_dos_veces(base, datos):
            veces.append(base)
            real(base, datos if len(veces) > 2 else b"\0" * len(datos))
        self.est._escribir = falla_dos_veces
        t = self.taller.ejecutar("instalar", 1, self.foto)
        self.assertEqual(t["error"], "no_verifico_restaurado")
        self.assertEqual((bytes(self.est.flash), self.est.modo), (antes, "normal"))

    def test_corte_a_mitad_se_puede_reparar(self):
        antes, real = bytes(self.est.flash), self.est._escribir

        def corte(base, datos):
            real(base, datos[:9000] + b"\xff" * (len(datos) - 9000))
            self.est.modo = "nada"
        self.est._escribir = corte
        t = self.taller.ejecutar("instalar", 4, self.foto)
        self.assertEqual((t["error"], t["estado"]), ("a_medias", "error"))
        # La app se cierra, el usuario reconecta y vuelve a abrir.
        self.est._escribir, self.est.modo = real, "descarga"
        otro = Taller(self.est, self.dir)
        self.assertEqual(otro.ejecutar("instalar", 0, self.foto)["error"], "falta_reparar")
        self.assertEqual(self.est.modo, "descarga")  # sin reparar no se reinicia
        r = otro.reparacion()
        self.assertEqual(otro.ejecutar("restaurar", r["hueco"], r["copia"])["error"], "")
        self.assertEqual((bytes(self.est.flash), self.est.modo, otro.reparacion()), (antes, "normal", None))

    def test_nombre_de_copia_no_sale_de_la_carpeta(self):
        for malo in ("../actual.bin", "/etc/passwd", "x.bin"):
            with self.assertRaises(ErrorEstuche):
                self.taller.copia(malo)


if __name__ == "__main__":
    unittest.main()
