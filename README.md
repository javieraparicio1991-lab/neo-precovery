# neo-precovery

**English** · [Español](README.es.md)

Finds old telescope images that may have caught a risky asteroid **before anyone knew it was there**.

When an asteroid has only been observed for a few days, its orbit is uncertain, and a tiny chance of hitting Earth can stay on the books for years. Finding it in an older image, a *precovery*, stretches that observation arc and can settle the question. This pipeline picks the asteroids worth searching for, works out where they were, and checks which public archive images cover that spot.

![Periods when each asteroid could be searched for, before and after its discovery](docs/windows.png)

*The 15 highest-ranked asteroids with a search window. Windows more than 130 days from discovery are not shown.*

## How it works

```mermaid
flowchart LR
    A["1 · Pick candidates<br/>JPL Sentry + SBDB"] --> B["2 · Find search windows<br/>JPL Horizons"]
    B --> C["3 · Search CADC<br/>CFHT, Gemini and others"]
    B --> D["4 · Search ZTF<br/>IRSA"]
    C --> E["List of images<br/>to inspect"]
    D --> E
```

1. **Candidates.** Takes NASA's list of asteroids with a non-zero impact probability and adds how long each one was observed.
2. **Windows.** Keeps the days when the asteroid was bright enough (V ≤ 23) and its predicted position precise enough to search for.
3. **CADC images.** For each day, finds images near the asteroid, then checks each one at its exact exposure time. It accounts for motion, orbital uncertainty and parallax.
4. **ZTF images.** Does the same with the Zwicky Transient Facility, using the four corners of each detector.

## Results so far

As of December 2026:

| Step | Result |
|---|---|
| Asteroids on the Sentry risk list | 2,272 |
| Large enough and observed for 60 days or less | 129 |
| Searched, by highest risk rating | 40 |
| With at least one search window | 32, with 61 windows |
| **CADC search** (53 windows with an error of 10 arcminutes or less) | **Complete: no images found** |
| **ZTF search**, windows up to 2025 (6) | **Complete: no images found** |
| **ZTF search**, 2026 windows (4) | **Pending: images not public yet** |

No precovery has been found yet. In most of the six ZTF windows the asteroid was too far south or too close to the Sun for the telescope.

**Next up: 2026 OD.** It was well placed for ZTF for about two weeks before its discovery, but when checked on 22 December 2026 the public images of that part of the sky ended in March 2026. The search needs to be repeated once newer data is released.

To check that an empty result means "no images" and not "broken search", the same code runs on two known objects:

| Control | Archive | Images covering the predicted position |
|---|---|---|
| (20000) Varuna | CADC | 35 |
| 2020 OB | ZTF | 13 |

## Getting started

Requires Python 3.10 or later. No API keys are needed.

```bash
git clone https://github.com/javieraparicio1991-lab/neo-precovery.git
cd neo-precovery
pip install -r requirements.txt

python scripts/01_sentry_candidatos.py data
python scripts/02_ventanas_precovery.py data 40
python scripts/03_imagenes_cadc.py data
python scripts/04_imagenes_ztf.py data
python scripts/05_grafico_ventanas.py data windows.png
```

To run only the controls:

```bash
python scripts/03_imagenes_cadc.py control/cadc
python scripts/04_imagenes_ztf.py control/ztf
```

The archives can be slow, so steps 3 and 4 may take a long time. Code comments and column names are in Spanish.

## Limitations

- An image on the list **covers the predicted position**; it does not prove the asteroid is visible in it. Someone still has to inspect it.
- It does not download or analyze the images themselves.
- Step 4 does not warn when a window is too recent to have public images: it just reports zero.
- Windows can fall before or after the discovery. Only the earlier ones are precoveries in the strict sense.
- Positions are computed from the center of the Earth, with a margin for parallax.

## Data sources

[JPL Sentry](https://cneos.jpl.nasa.gov/sentry/), [SBDB](https://ssd.jpl.nasa.gov/tools/sbdb_query.html) and [Horizons](https://ssd.jpl.nasa.gov/horizons/) · [Canadian Astronomy Data Centre](https://www.cadc-ccda.hia-iha.nrc-cnrc.gc.ca/) · [NASA/IPAC Infrared Science Archive](https://irsa.ipac.caltech.edu/) and [ZTF](https://www.ztf.caltech.edu/)

This is a personal project, not affiliated with any of them.

## License

[MIT](LICENSE)
