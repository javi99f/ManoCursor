# ManoCursor 0.1.0

Primera versión experimental de ManoCursor para Windows.

## Qué incluye

- Movimiento del cursor siguiendo la punta del índice.
- Una pinza breve para clic izquierdo y dos pinzas para doble clic.
- Pinza mantenida sin mover para clic derecho.
- Pinza mantenida con movimiento para arrastrar.
- Pausa mediante palma abierta, botón o tecla global `F8`.
- Calibración del área cómoda de movimiento.
- Selección de cámara compatible con la cámara virtual de Camo.
- Procesamiento local: ManoCursor no graba ni envía el vídeo.
- Comprobación opcional de nuevas versiones mediante GitHub Releases.

## Instalación

1. Descarga `ManoCursor-Windows-x64.zip`.
2. Extrae la carpeta completa; no ejecutes el programa dentro del ZIP.
3. Abre `ManoCursor\ManoCursor.exe`.
4. Inicia Camo, selecciona la cámara correcta y realiza la calibración.

El ejecutable todavía no está firmado digitalmente, por lo que Windows puede
mostrar una advertencia de SmartScreen. Verifica el SHA-256 publicado antes de
ejecutarlo.

## Alcance de la validación

La cámara y el modelo se probaron localmente, además de las pruebas automáticas
y la prueba interna del ejecutable. La comodidad, iluminación, distancia y
precisión de cada gesto deben ajustarse en una prueba física con la mano del
usuario.
