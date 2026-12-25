![Budskin: tu foto en la pantalla de tus audífonos](docs/portada.jpg)

# Budskin

Pon tu propia foto en la pantalla del estuche de tus audífonos, desde Linux y por USB.

[English](README.en.md) · [Instrucciones para una IA](AGENTS.md) · [Otros modelos](docs/OTROS-MODELOS.md) · [Rescate](docs/RESCATE.md)

Conectas el estuche, eliges una foto, la acomodas y la instalas. Budskin guarda una copia completa antes de cada cambio y, al terminar, relee toda la memoria para comprobar que solo cambió ese fondo.

![Demostración: se elige una foto, se edita y se instala](docs/demo.gif)

- Ves tu foto en un estuche 3D que puedes girar, y el color de la app cambia con ella.
- La editas ahí mismo: encuadre, filtros, marcos y texto. También puedes ver qué parte tapa la hora.
- Un semáforo revisa el estuche, el cable, la copia y tu rescate. Con una luz en rojo no se instala nada.
- Trae una guía 3D para armar el rescate con un ESP32.
- Todo ocurre en tu computadora: no hay cuentas ni se envía nada.
- Está en español e inglés, y hay una demostración para probarla sin estuche.

## ¿Funciona con mis audífonos?

| Estuche | Qué puedes hacer |
| --- | --- |
| **Busd Pro21** (chip Jieli AC707N, pantalla 320x172) | Cambiar los 5 fondos y restaurarlos |
| Otro estuche con el mismo chip | Sacar una copia. La app no escribe en él |
| Cualquier otro | Seguir la [guía para estudiarlo](docs/OTROS-MODELOS.md), tú o tu IA |

La app reconoce el modelo por la huella de su programa interno, no por el nombre. Si tu Busd Pro21 tiene otra versión, se queda en solo lectura.

## Probarla sin estuche

```bash
git clone https://github.com/sJonathan15/budskin && cd budskin
./instalar.sh
./budskin.sh --demo
```

Necesitas Python 3.10 o superior, `git` y `sg_raw` (paquete `sg3_utils` en Arch y Fedora, `sg3-utils` en Debian y Ubuntu).

## Usarla con tu estuche

1. Lee la [guía de rescate](docs/RESCATE.md) y ten armado el ESP32. Es lo que te salva si algo sale mal, y la app te lo pregunta antes de cada cambio.
2. Da el permiso USB, una sola vez: `./instalar.sh --permisos`. Después desconecta y vuelve a conectar el estuche.
3. Abre la app: `./budskin.sh`.

El estuche puede tardar más de un minuto en aparecer. Mientras se copia o se escribe, su pantalla está apagada: no lo desconectes.

También funciona sin ventana: `./budskin.sh instalar 3 foto.jpg`. Todas las órdenes: `./budskin.sh --help`.

## Riesgos

Cambiar la memoria de un aparato puede dejarlo inservible para siempre y seguramente anula su garantía. La primera vez, la app te muestra los riesgos y no toca el estuche hasta que los aceptas. Texto completo: [aviso legal y riesgos](AVISO-LEGAL.md).

Lo que hace Budskin para evitarlo:

- Solo puede escribir en las cinco zonas de fondos. El programa, los menús y los ajustes están fuera de su alcance.
- Solo escribe si reconoce el modelo exacto.
- Lee el estuche dos veces antes de escribir. Si las lecturas no son iguales, el cable no es de fiar y no escribe.
- Guarda una copia completa antes de cada cambio, en `~/.local/share/budskin/copias`.
- Compara toda la memoria después de escribir. Si no coincide, devuelve el fondo anterior.
- Si se corta a la mitad, lo recuerda y ofrece repararlo.

**Estado de las pruebas (0.2.0):** el formato y el método de escritura se usaron en estuches reales con las herramientas de las que nació este proyecto. La app ya leyó un estuche real. Instalar y restaurar desde ella solo se ha probado con el estuche simulado.

No compartas tus copias: contienen el programa del fabricante y datos de tu aparato.

## Créditos

- [jl-uboot-tool](https://github.com/kagaimiq/jl-uboot-tool) de kagaimiq, en la [versión de HeikkiRadu](https://github.com/HeikkiRadu/jl-uboot-tool) que agrega este chip (MIT): habla con el estuche. El instalador la descarga de su autor.
- [jieli-ble-badge-research](https://github.com/ElectronicCats/jieli-ble-badge-research) de Electronic Cats (MIT): investigación sobre el mismo chip.
- [Documentación de chips Jieli](https://github.com/kagaimiq/jielie) de kagaimiq.
- Fuente [Rubik](https://github.com/googlefonts/rubik), licencia OFL.

Código bajo licencia [MIT](LICENSE). Las ilustraciones (`docs/portada*.jpg`, `docs/demo.gif`, `budskin/web/escenario.jpg` y `budskin/demo/`) se generaron con Qwen-Image-2.1 y quedan fuera de esa licencia: solo para uso no comercial. El nombre y el logo de MIRAI tampoco entran en ella. Proyecto independiente, sin relación con Busd ni con Jieli.
