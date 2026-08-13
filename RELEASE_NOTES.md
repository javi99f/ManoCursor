# ManoCursor 0.1.1

Corrección de gestos y fluidez para ManoCursor en Windows.

## Qué incluye

- La palma abierta ya no pausa el control; usa el botón o `F8`.
- La pinza se reconoce con más tolerancia y permite ajustar su sensibilidad.
- Una oscilación de un fotograma ya no corta el clic.
- Una pinza breve con movimiento ya no se confunde inmediatamente con arrastrar.
- ManoCursor solicita a Camo 720p a 60 FPS.
- El seguimiento óptico completa los fotogramas entre reanclajes de MediaPipe:
  el control intenta aprovechar 60 FPS y la previsualización se muestra a 30 FPS.
- Se mantiene el procesamiento local: el vídeo no se graba ni se envía.

## Instalación

1. Descarga `ManoCursor-Windows-x64.zip`.
2. Extrae la carpeta completa; no ejecutes el programa dentro del ZIP.
3. Abre `ManoCursor\ManoCursor.exe`.
4. En Camo, selecciona el modo personalizado 720p a 60 FPS.
5. Inicia ManoCursor, selecciona la cámara correcta y realiza la calibración.

El ejecutable todavía no está firmado digitalmente, por lo que Windows puede
mostrar una advertencia de SmartScreen. Verifica el SHA-256 publicado antes de
ejecutarlo.

## Alcance de la validación

La cámara, el modelo, el seguimiento intermedio y el ejecutable se prueban
localmente, además de las pruebas automáticas. Alcanzar 60 FPS depende de Camo,
la cámara y la capacidad del ordenador. La sensibilidad final de la pinza debe
ajustarse con la mano y la iluminación reales del usuario.
