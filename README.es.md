# neo-precovery

[English](README.md) · **Español**

Busca imágenes antiguas de telescopios que pudieran haber captado un asteroide de riesgo **antes de que nadie supiera que existía**.

Cuando un asteroide solo se ha observado unos días, su órbita es incierta, y una probabilidad minúscula de chocar con la Tierra puede seguir en las listas durante años. Encontrarlo en una imagen anterior, lo que se llama *precovery*, alarga el periodo observado y puede resolver la duda. Este proyecto elige qué asteroides merece la pena buscar, calcula dónde estaban y comprueba qué imágenes públicas cubren ese punto.

![Periodos en que se podría buscar cada asteroide, antes y después de su descubrimiento](docs/windows.png)

*Los 15 asteroides mejor situados en la lista de riesgo que tienen alguna ventana de búsqueda. No se muestran las ventanas a más de 130 días del descubrimiento.*

## Cómo funciona

```mermaid
flowchart LR
    A["1 · Elegir candidatos<br/>JPL Sentry + SBDB"] --> B["2 · Calcular ventanas<br/>JPL Horizons"]
    B --> C["3 · Buscar en CADC<br/>CFHT, Gemini y otros"]
    B --> D["4 · Buscar en ZTF<br/>IRSA"]
    C --> E["Lista de imágenes<br/>por revisar"]
    D --> E
```

1. **Candidatos.** Toma la lista de la NASA de asteroides con probabilidad de impacto distinta de cero y añade cuánto tiempo se observó cada uno.
2. **Ventanas.** Se queda con los días en que el asteroide brillaba lo suficiente (V ≤ 23) y su posición prevista era lo bastante precisa para buscarlo.
3. **Imágenes de CADC.** Busca cada día imágenes cercanas al asteroide y comprueba cada una en el instante exacto de la exposición. Tiene en cuenta el movimiento, la incertidumbre de la órbita y el paralaje.
4. **Imágenes de ZTF.** Hace lo mismo con el Zwicky Transient Facility, usando las cuatro esquinas de cada detector.

## Resultados hasta ahora

En diciembre de 2026:

| Paso | Resultado |
|---|---|
| Asteroides en la lista de riesgo Sentry | 2.272 |
| Bastante grandes y observados 60 días o menos | 129 |
| Buscados, por mayor nivel de riesgo | 40 |
| Con alguna ventana de búsqueda | 32, con 61 ventanas |
| **Búsqueda en CADC** (53 ventanas con error de 10 minutos de arco o menos) | **Completa: ninguna imagen** |
| **Búsqueda en ZTF**, ventanas hasta 2025 (6) | **Completa: ninguna imagen** |
| **Búsqueda en ZTF**, ventanas de 2026 (4) | **Pendiente: las imágenes aún no son públicas** |

Todavía no se ha encontrado ninguna *precovery*. En la mayoría de las seis ventanas de ZTF, el asteroide estaba demasiado al sur o demasiado cerca del Sol para el telescopio.

**El siguiente: 2026 OD.** Estuvo bien situado para ZTF unas dos semanas antes de su descubrimiento, pero al comprobarlo el 22 de diciembre de 2026 las imágenes públicas de esa zona del cielo terminaban en marzo de 2026. Hay que repetir la búsqueda cuando se publiquen datos más recientes.

Para comprobar que un resultado vacío significa "no hay imágenes" y no "la búsqueda está rota", el mismo código se ejecuta con dos objetos conocidos:

| Control | Archivo | Imágenes que cubren la posición prevista |
|---|---|---|
| (20000) Varuna | CADC | 35 |
| 2020 OB | ZTF | 13 |

## Cómo empezar

Necesita Python 3.10 o posterior. No hacen falta claves de API.

```bash
git clone https://github.com/javieraparicio1991-lab/neo-precovery.git
cd neo-precovery
pip install -r requirements.txt

python scripts/01_sentry_candidatos.py data
python scripts/02_ventanas_precovery.py data 40
python scripts/03_imagenes_cadc.py data
python scripts/04_imagenes_ztf.py data
python scripts/05_grafico_ventanas.py data ventanas.png
```

Para ejecutar solo los controles:

```bash
python scripts/03_imagenes_cadc.py control/cadc
python scripts/04_imagenes_ztf.py control/ztf
```

Los archivos pueden responder despacio, así que los pasos 3 y 4 pueden tardar mucho.

## Limitaciones

- Una imagen de la lista **cubre la posición prevista**; eso no demuestra que el asteroide se vea en ella. Alguien tiene que revisarla.
- No descarga ni analiza las imágenes.
- El paso 4 no avisa si una ventana es demasiado reciente para tener imágenes públicas: solo da cero.
- Las ventanas pueden ser anteriores o posteriores al descubrimiento. Solo las anteriores son *precovery* en sentido estricto.
- Las posiciones se calculan desde el centro de la Tierra, con un margen por el paralaje.

## Fuentes de datos

[JPL Sentry](https://cneos.jpl.nasa.gov/sentry/), [SBDB](https://ssd.jpl.nasa.gov/tools/sbdb_query.html) y [Horizons](https://ssd.jpl.nasa.gov/horizons/) · [Canadian Astronomy Data Centre](https://www.cadc-ccda.hia-iha.nrc-cnrc.gc.ca/) · [NASA/IPAC Infrared Science Archive](https://irsa.ipac.caltech.edu/) y [ZTF](https://www.ztf.caltech.edu/)

Es un proyecto personal, sin relación con ninguno de ellos.

## Licencia

[MIT](LICENSE)
