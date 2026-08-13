# ManoCursor

ManoCursor convierte una cámara —incluida la cámara virtual de Camo— en un
control del cursor para Windows. El seguimiento de la mano se ejecuta de forma
local: los fotogramas no salen del ordenador.

## Descargar para Windows

La versión preparada para usar se publica en
[GitHub Releases](https://github.com/javi99f/ManoCursor/releases/latest).
Descarga `ManoCursor-Windows-x64.zip`, extrae la carpeta completa y abre
`ManoCursor.exe`. El ejecutable no está firmado digitalmente y Windows puede
mostrar una advertencia de SmartScreen.

## Gestos

| Gesto | Acción |
| --- | --- |
| Mover el índice | Mover el cursor |
| Una pinza breve | Clic izquierdo |
| Dos pinzas breves | Doble clic izquierdo |
| Mantener la pinza sin mover | Clic derecho |
| Mantener la pinza y mover | Arrastrar |
| Tecla `F8` o botón de pausa | Pausar o reanudar |

## Uso

1. Abre Camo y conecta el teléfono en horizontal.
2. Inicia ManoCursor y selecciona el número de cámara que corresponda a Camo.
3. Pulsa **Iniciar cámara**.
4. Pulsa **Calibrar**, coloca el índice en los dos extremos solicitados y usa
   la barra espaciadora para guardar cada punto.
5. Reanuda el control con `F8` o con el botón de la aplicación.

ManoCursor empieza pausado para impedir movimientos accidentales. Si se pierde
la mano durante un arrastre, la aplicación suelta automáticamente el botón.
La palma abierta no pausa el control. Si la pinza te cuesta, mueve el ajuste
**Sensibilidad de la pinza** hacia la derecha.

ManoCursor solicita a Camo vídeo 720p a 60 FPS. MediaPipe reancla la mano de
forma periódica y el seguimiento óptico completa los fotogramas intermedios.
El control intenta aprovechar los 60 FPS y la previsualización se actualiza a
30 FPS para reservar capacidad al cursor. La frecuencia efectiva depende de
que Camo, la cámara y el ordenador mantengan esa modalidad.

## Privacidad

El vídeo se procesa en memoria y no se graba ni se transmite. La única conexión
de red de la aplicación consulta la última versión publicada en GitHub. Puede
desactivarse desde la interfaz. Consulta [PRIVACY.md](PRIVACY.md).

## Desarrollo

Requisitos: Windows 10/11 y Python 3.13 x64.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pip install -e . --no-deps
.\.venv\Scripts\python.exe -m pytest
.\.venv\Scripts\python.exe -m manocursor
```

El modelo oficial de MediaPipe debe estar en
`assets/hand_landmarker.task`. El script `scripts/download_model.ps1` lo
descarga y verifica.

## Compilación para Windows

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\build.ps1
```

La salida queda en `dist/ManoCursor/ManoCursor.exe`. El paquete distribuible es
`dist/ManoCursor-Windows-x64.zip`, acompañado por su suma SHA-256 y el
manifiesto de versión. Los tags `v*.*.*` ejecutan el mismo proceso en GitHub
Actions y publican los archivos en GitHub Releases.

## Estado de validación

Las pruebas automatizadas cubren el mapeo de coordenadas, la máquina de estados
de gestos, la configuración y la comparación de versiones. Una compilación
correcta no sustituye la prueba manual con el teléfono, Camo, la iluminación y
la distancia reales de cada persona.
