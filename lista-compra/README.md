# Lista de la compra

Página web (un solo `index.html`, sin dependencias) con una lista fija de productos. Quien tiene el enlace
marca lo que falta, que sube arriba como pendiente, y lo desmarca al comprarlo. Solo el editor cambia los productos.

Se publica con GitHub Pages en https://ammdg.github.io/APPs/lista-compra/ (cuando está en la rama `main`).
Sin configurar, o sin el enlace completo, funciona en modo de prueba: los datos se quedan en ese dispositivo.

## Dónde se guardan los datos

| Fichero | Repositorio | Quién lo cambia |
|---|---|---|
| `lista-compra/productos.json` (nombres y categorías) | `ammdg/APPs`, **público** | Solo la clave de editor |
| `marcas.json` (qué falta, quién lo marcó y cuándo) | `ammdg/lista-compra-datos`, **privado** | La clave del enlace |

## Configuración (una sola vez)

La página tiene que estar ya en `main`.

1. Crea en GitHub un repositorio **privado** llamado `lista-compra-datos`. Puede estar vacío.
2. En GitHub: *Settings → Developer settings → Personal access tokens → Fine-grained tokens → Generate new token*.
   Crea dos claves, las dos con *Only select repositories* y *Repository permissions → Contents: Read and write*:
   - **Clave para compartir**: solo el repositorio `lista-compra-datos`.
   - **Clave de editor**: solo el repositorio `APPs`.
3. Abre la página, pulsa «Configurar y compartir», pega las dos claves y pulsa «Comprobar y guardar».
4. Copia el enlace que aparece y envíalo. Cada persona pone su nombre la primera vez; no necesita ninguna cuenta.

Para editar desde otro dispositivo, abre la página con `?editor` al final y pega allí las claves.

## Seguridad

- **El enlace es la llave**: quien lo tenga puede ver y cambiar las marcas. No lo publiques ni lo guardes en este repositorio.
- La clave de editor puede modificar todo el repositorio `APPs`. Se queda en el navegador donde la pegas y no va en el enlace.
- Si el enlace se filtra o la clave caduca, bórrala en GitHub, crea otra, repite el paso 3 y envía el enlace nuevo.

## Funcionamiento

- Las marcas se consultan cada 15 segundos y los productos cada minuto, mientras la página está a la vista.
- Si dos personas marcan a la vez, se vuelve a leer el fichero y se reintenta. Sin conexión, los cambios esperan en el dispositivo.
- Cada cambio es un commit, así que el historial de `lista-compra-datos` sirve de copia de seguridad.
