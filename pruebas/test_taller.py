"""python -m unittest discover pruebas  ·  todo corre contra un estuche simulado."""
import tempfile
import unittest
from unittest import mock

from PIL import Image, ImageChops, ImageStat

from budskin import fondos
from budskin.estuche import ErrorEstuche, Estuche, fallas_usb
from budskin.simulado import EstucheSimulado
from budskin.taller import AVISO, Taller


class Base(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.dir, self.est = t.name, EstucheSimulado()
        self.taller = Taller(self.est, self.dir)
        self.taller.aceptar(AVISO["version"], "es")
        self.taller.ejecutar("leer")
        self.foto = Image.new("RGB", (640, 344), "#e63946")


class Consentimiento(Base):
    def test_sin_aceptar_no_se_toca_el_estuche(self):
        self.taller.aceptado.unlink()
        for orden in (("leer",), ("instalar", 0, self.foto), ("restaurar", 0, "x")):
            for via in (self.taller.ejecutar, self.taller.lanzar):
                with self.assertRaises(ErrorEstuche):
                    via(*orden)
        self.assertEqual((self.est.escrituras, self.taller.trabajo["tipo"]), ([], "leer"))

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

    def test_hora_de_la_vista_previa(self):
        self.assertEqual(fondos.hora(self.est.flash, 0), fondos.HORA)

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


class Semaforo(Base):
    def frena(self, codigo, *orden, **k):
        for via in (self.taller.ejecutar, self.taller.lanzar):
            with self.assertRaises(ErrorEstuche) as e:
                via(*orden, **k)
            self.assertEqual(e.exception.codigo, codigo)
        self.assertEqual(self.est.escrituras, [])

    def test_sin_rescate_confirmado_no_se_escribe(self):
        self.frena("falta_rescate", "instalar", 0, self.foto)
        self.frena("falta_rescate", "restaurar", 0, self.taller.lista_copias()[0])

    def test_una_luz_roja_frena_aunque_haya_rescate(self):
        foto = ("instalar", 0, self.foto)
        with mock.patch.object(self.est, "revisar_usb", return_value="fallas"):
            self.frena("semaforo", *foto, rescate=True)
        self.est.modo = "nada"
        self.frena("semaforo", *foto, rescate=True)
        self.est.modo = "normal"
        nombre = self.taller.lista_copias()[0]
        (self.taller.copias / nombre).write_bytes(b"rota")
        self.taller = Taller(self.est, self.dir)
        self.frena("semaforo", *foto, rescate=True)

    def test_un_estuche_que_no_arranca_se_restaura_sin_semaforo(self):
        antes = bytes(self.est.flash)
        self.est.modo = "descarga"
        with mock.patch.object(self.est, "revisar_usb", return_value="fallas"):
            self.frena("semaforo", "instalar", 0, self.foto, rescate=True)
            self.assertEqual(self.taller.ejecutar("restaurar", 0, self.taller.lista_copias()[0])["error"], "")
        self.assertEqual(bytes(self.est.flash), antes)

    def test_dos_lecturas_distintas_no_se_escribe(self):
        real, veces = self.est.leer, []

        def baila():
            veces.append(1)
            d = bytearray(real())
            d[0x200000] ^= len(veces) % 2
            return bytes(d)
        self.est.leer = baila
        t = self.taller.ejecutar("instalar", 0, self.foto, rescate=True)
        self.assertEqual((t["error"], self.est.escrituras, self.est.modo), ("lectura_inestable", [], "normal"))

    def test_registro_usb(self):
        sale, falla, entra = "usb 8-1: USB disconnect, device number 9\n", "usb 8-1: device descriptor read/64, error -110\n", \
            "usb 8-1: New USB device found, idVendor=3654, idProduct=4b55\n"
        ajena = "usb 8-10: device descriptor read/64, error -71\nusb 1-1: reset high-speed USB device number 3\n"
        reinicio = "usb 8-1: reset full-speed USB device number 12 using xhci_hcd\n"
        for registro, espera in ((sale + falla * 2 + entra + ajena, (2, 0)), (falla + sale + entra, (0, 0)),
                                 (entra + reinicio, (0, 1)), (entra + reinicio + sale + entra, (0, 0)), (ajena, None)):
            self.assertEqual(fallas_usb(registro, "8-1"), espera)


class Operaciones(Base):
    def test_instalar(self):
        antes = bytes(self.est.flash)
        t = self.taller.ejecutar("instalar", 3, self.foto, rescate=True)
        self.assertEqual((t["estado"], t["error"], self.est.modo), ("listo", "", "normal"))
        self.assertEqual(self.est.escrituras, [fondos.HUECOS[3]])
        self.assertEqual(self.taller.copia(self.taller.lista_copias()[0]), antes)
        self.assertIsNone(self.taller.reparacion())
        self.taller.ejecutar("restaurar", 3, self.taller.lista_copias()[-1], rescate=True)
        self.assertEqual(bytes(self.est.flash), antes)

    def test_otro_modelo_solo_lectura(self):
        # Leído como compatible y cambiado por otro después: el semáforo pasa y lo frena la lectura nueva.
        self.taller.semaforo()
        self.est.modelos = {}
        t = self.taller.ejecutar("instalar", 0, self.foto, rescate=True)
        self.assertEqual((t["error"], self.est.escrituras, self.est.modo), ("modelo_desconocido", [], "normal"))
        self.assertEqual(len(self.taller.lista_copias()), 2)
        self.assertEqual(self.taller.compatible(), "")

    def test_escritura_mala_vuelve_al_fondo_anterior(self):
        antes, real, veces = bytes(self.est.flash), self.est._escribir, []

        def falla_dos_veces(base, datos):
            veces.append(base)
            real(base, datos if len(veces) > 2 else b"\0" * len(datos))
        self.est._escribir = falla_dos_veces
        t = self.taller.ejecutar("instalar", 1, self.foto, rescate=True)
        self.assertEqual(t["error"], "no_verifico_restaurado")
        self.assertEqual((bytes(self.est.flash), self.est.modo), (antes, "normal"))

    def test_corte_a_mitad_se_puede_reparar(self):
        antes, real = bytes(self.est.flash), self.est._escribir

        def corte(base, datos):
            real(base, datos[:9000] + b"\xff" * (len(datos) - 9000))
            self.est.modo = "nada"
        self.est._escribir = corte
        t = self.taller.ejecutar("instalar", 4, self.foto, rescate=True)
        self.assertEqual((t["error"], t["estado"]), ("a_medias", "error"))
        # La app se cierra, el usuario reconecta y vuelve a abrir.
        self.est._escribir, self.est.modo = real, "descarga"
        otro = Taller(self.est, self.dir)
        self.assertEqual(otro.ejecutar("instalar", 0, self.foto, rescate=True)["error"], "falta_reparar")
        self.assertEqual(self.est.modo, "descarga")  # sin reparar no se reinicia
        r = otro.reparacion()
        self.assertEqual(otro.ejecutar("restaurar", r["hueco"], r["copia"], rescate=True)["error"], "")
        self.assertEqual((bytes(self.est.flash), self.est.modo, otro.reparacion()), (antes, "normal", None))

    def test_nombre_de_copia_no_sale_de_la_carpeta(self):
        for malo in ("../actual.bin", "/etc/passwd", "x.bin"):
            with self.assertRaises(ErrorEstuche):
                self.taller.copia(malo)


if __name__ == "__main__":
    unittest.main()
