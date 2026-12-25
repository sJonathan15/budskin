# Estudiar otro estuche

La app solo escribe en el modelo que está probado. Para los demás, este es el camino para averiguar si se puede, sin arriesgar el aparato. Hasta el paso 6 **no se escribe nada**.

## Con ayuda de una IA

Abre tu asistente de código en la carpeta de este proyecto y dile:

> Lee AGENTS.md y ayúdame a estudiar mi estuche en modo de solo lectura. Es un [marca y modelo]. Explícame cada paso antes de hacerlo.

## Los pasos

1. **Identifícalo.** Corre `lsusb` antes y después de conectarlo. Si no aparece nada nuevo, su puerto solo carga y este método no sirve.
2. **Busca su modo de descarga.** Si el chip es Jieli, empieza por la [documentación de kagaimiq](https://github.com/kagaimiq/jielie). No pruebes comandos al azar.
3. **Saca dos copias completas** y compáralas. Las diferencias suelen ser ajustes que el estuche guarda solo.
4. **Busca los fondos dentro de la copia.** `./budskin.sh analizar copia.bin` da las primeras pistas. El formato conocido está en [FORMATO.md](FORMATO.md).
5. **Cambia un fondo en el archivo**, no en el aparato. Comprueba que solo cambió esa zona.
6. **Prepara el rescate** antes de escribir por primera vez: [RESCATE.md](RESCATE.md).
7. **Comparte lo que encontraste** en un issue: identificadores USB, chip, direcciones y huellas. Nunca el archivo `.bin`.
