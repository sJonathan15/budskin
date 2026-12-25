# Formato de la memoria del Busd Pro21

Chip Jieli AC707N (BR35), flash SPI NOR de 4 MB, pantalla 320x172. USB `3654:4b55` en modo normal y `4c4a:2942` en modo descarga. Números en little-endian. CRC16 con polinomio `0x1021` e inicio 0 (`binascii.crc_hqx(datos, 0)`).

| Zona | Contenido | ¿Se escribe? |
| --- | --- | --- |
| `0x000000–0x0ecfff` | Programa, cifrado con la llave del chip. Su sha256 identifica el modelo | No |
| `0x0ed000–0x13ffff` | Datos del aparato y ajustes. Cambian solos | No |
| `0x140000–0x148fff` | `JL.sty`: disposición y colores de las pantallas. **Un cambio aquí impidió que arrancara** | No |
| `0x149000–0x3a3fff` | `JL.res` (imágenes), `JL.str` (textos) y fuentes | No desde la app |
| `0x3a4000–0x3e4fff` | Cinco fondos de `0xd000` bytes | Sí, uno por vez |
| `0x3e5000–0x3fffff` | Registros que guarda el estuche | No |

## Modo descarga

Orden SCSI de 16 bytes al disco `BR35 UDISK`: `FC 00` seguido de catorce `FF`. El estuche se desconecta y vuelve como `BR35 UBOOT1.00`.

## Un fondo

Los huecos empiezan en `0x3a4000`, `0x3b1000`, `0x3be000`, `0x3cb000` y `0x3d8000`. Cada uno es un directorio JLFS: una cabecera propia y luego una por archivo, de 32 bytes.

| Bytes | Campo |
| --- | --- |
| 0–1 | CRC de los bytes 2–31 |
| 2–3 | CRC del contenido |
| 4–7 | Posición, desde el inicio del hueco |
| 8–11 | Tamaño |
| 14–15 | Distinto de cero en el último archivo |
| 16–31 | Nombre |

`watchN.res` y `watchN.view` son recursos que empiezan con `RU52`. Dentro, cada imagen tiene una entrada de 20 bytes: CRC de los bytes 2–19, CRC de los datos, id, formato, ancho, alto, largo y posición desde `RU52`.

| Imagen | Archivo | Tamaño | Formato | Bytes |
| --- | --- | --- | --- | --- |
| Fondo | `.res` | 320x172 | `0x92`, ETC2 RGB | 27520 |
| Miniatura del menú | `.view` | 140x60 | `0x90`, ETC2 RGBA | 8400 |

`watchN.sty` dice dónde va cada elemento de la pantalla de bloqueo. El bloque de la hora mide 172x48 y viene en (80, 75). La app solo lee esa posición, para la vista previa.

Al cambiar una imagen se recalculan, en este orden: datos, entrada, archivo y directorio.

## Imágenes y textos de los menús

`experimental/imagenes.py` y `experimental/textos.py` leen y modifican `JL.res` y `JL.str` **en un archivo**. Sus notas describen el formato comprimido y las letras. La app no escribe esas zonas. Necesitan `numpy` aparte.
