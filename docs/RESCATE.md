# Rescate

*English summary below.*

Ve en orden y para cuando funcione.

Esta guía también está en 3D y paso a paso dentro de la app: abre `./budskin.sh` y pulsa **Guía 3D**, junto a la luz del rescate. Funciona sin el estuche.

![Montaje del rescate: PC, cable cortado, protoboard, ESP32 y estuche](guia-rescate.jpg)

## 1. El estuche enciende, pero algo falla

Desconéctalo, espera 10 segundos y vuelve a conectarlo. Dale 90 segundos: es normal que tarde entre 30 y 66 en aparecer. Un táctil congelado se recuperó así.

## 2. El fondo quedó mal

Abre Budskin. Si dice **Hay un fondo a medio escribir**, pulsa **Reparar ahora**. Si no, usa **Restaurar** en la lista de copias. Desde la terminal:

```bash
ls ~/.local/share/budskin/copias
./budskin.sh restaurar 3 NOMBRE_DE_LA_COPIA.bin
```

## 3. No arranca y no aparece por USB

El chip conserva una entrada de emergencia en su memoria fija. Para llegar a ella hay que enviarle una llave (`0x16EF`) por los cables de datos mientras se reinicia. Un ESP32 puede hacerlo. Así se recuperó un estuche real que se reiniciaba sin parar.

**Necesitas:** un ESP32, un cable USB-C que puedas abrir y un multímetro.

1. Carga `rescate/rescate/rescate.ino` en el ESP32 con el IDE de Arduino.
2. Corta el cable por la mitad, pela las puntas e identifica cada cable con el multímetro. **No te guíes por los colores**: cambian de un cable a otro.
3. Vuelve a unir cada cable con su otra mitad, para que el estuche siga conectado al PC. A esas uniones agrega en paralelo:

   | ESP32 | Cable USB |
   | --- | --- |
   | GPIO 25 | D+ |
   | GPIO 26 | D− |
   | GND | GND |

   Si cruzas D+ y D−, el programa prueba también el orden contrario. No conectes al ESP32 los 5 V del cable del estuche.
4. Deja esta orden esperando en el PC, con tu copia buena y el número del fondo que cambiaste:

   ```bash
   until ./budskin.sh restaurar 3 NOMBRE_DE_LA_COPIA.bin; do sleep 1; done
   ```
5. Enciende el ESP32 y conecta el estuche. Cuando el chip acepta la llave aparece como `4c4a:2942` y la orden devuelve el fondo.

El método del ESP32 está probado en un estuche real, con otra herramienta para escribir. La combinación con la orden del paso 4 todavía no.

Si la causa fue un cambio hecho con otra herramienta fuera de los fondos, Budskin no lo arregla: hay que devolver esa zona desde tu copia con `jl-uboot-tool`.

## English summary

The app includes this guide in 3D, step by step and in English: run `./budskin.sh` and press **3D guide**. It works without the case.

1. **It turns on but misbehaves:** unplug, wait 10 seconds, plug back in, allow 90 seconds.
2. **Bad wallpaper:** press *Repair now* or *Restore* in the app, or run `./budskin.sh restaurar N COPY.bin`.
3. **No boot and no USB:** flash `rescate/rescate/rescate.ino` to an ESP32. Wire GPIO 25 to D+, GPIO 26 to D− and GND to GND, in parallel with the cable to the PC. Find the wires with a multimeter, and leave the case's 5 V unconnected. Keep the `until` command above running while the case restarts. The ESP32 method worked on a real case; its combination with that command is untested.
