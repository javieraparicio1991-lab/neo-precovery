"""Paso 3: imágenes de archivo que cubren la posición prevista (CADC CAOM2 TAP).

SSOIS no tiene API documentada, así que hacemos lo mismo a mano:
 1. Efeméride HORARIA geocéntrica (Horizons) en cada ventana del paso 2.
 2. Por día: TAP con círculo en la posición de mediodía y radio =
    movimiento diario/2 + error 3σ + paralaje (8.794"/delta) -> candidatas.
 3. Por candidata: posición interpolada al instante de la exposición y
    segundo TAP con radio = error 3σ + paralaje + 5" (solo ese plano).
Salida: data/imagenes_candidatas.csv con colección, instrumento, filtro,
fecha, V prevista, velocidad ("/min) y radio de búsqueda.

Uso: python 03_imagenes_cadc.py <carpeta_data> [err_max_arcsec]
"""
import csv
import io
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
import requests

UA = {"User-Agent": "neo-precovery-research/0.1"}
HZ = "https://ssd.jpl.nasa.gov/api/horizons.api"
TAP = "https://ws.cadc-ccda.hia-iha.nrc-cnrc.gc.ca/argus/sync"
MJD0 = pd.Timestamp("1858-11-17")
# Colecciones de campo enorme y poca profundidad (lím. < V~20): inútiles para
# NEOs de V 19-23 y además devuelven cientos de coincidencias por día.
SOMERAS = ",".join(f"'{c}'" for c in ["TESS", "NEOSSAT", "DSS", "IRIS", "BLAST",
                                       "OMM", "DAO", "DAOPLATES", "ALMA", "VLASS",
                                       "CGPS", "VGPS", "MOST", "CHIME"])


def http_get(url, params, timeout=180):
    for intento in range(4):
        try:
            r = requests.get(url, params=params, headers=UA, timeout=timeout)
            if r.status_code == 200:
                return r
        except requests.RequestException:
            pass
        time.sleep(10 * (intento + 1))
    raise RuntimeError(f"falló {url}")


def efem_horaria(des, t0, t1):
    p = {"format": "json", "COMMAND": f"'{des};'" if str(des).isdigit() else f"'DES={des};'", "OBJ_DATA": "NO",
         "MAKE_EPHEM": "YES", "EPHEM_TYPE": "OBSERVER", "CENTER": "'500@399'",
         "START_TIME": f"'{t0}'", "STOP_TIME": f"'{t1}'", "STEP_SIZE": "'1 h'",
         "QUANTITIES": "'1,3,9,20,36'", "CSV_FORMAT": "YES", "ANG_FORMAT": "DEG"}
    txt = http_get(HZ, p).json()["result"]
    pre, resto = txt.split("$$SOE", 1)
    cuerpo = resto.split("$$EOE", 1)[0].strip()
    cab = [l for l in pre.splitlines() if "Date__(UT)" in l][-1]
    cols = [c.strip() for c in cab.split(",")]
    filas = [[x.strip() for x in f] for f in csv.reader(io.StringIO(cuerpo))]
    df = pd.DataFrame([f[:len(cols)] for f in filas], columns=cols)
    out = pd.DataFrame({
        "t": pd.to_datetime(df["Date__(UT)__HR:MN"], format="%Y-%b-%d %H:%M"),
        "ra": pd.to_numeric(df["R.A._(ICRF)"], errors="coerce"),
        "dec": pd.to_numeric(df["DEC_(ICRF)"], errors="coerce"),
        "V": pd.to_numeric(df["APmag"], errors="coerce"),
        "delta": pd.to_numeric(df["delta"], errors="coerce"),
        "err": pd.concat([pd.to_numeric(df["RA_3sigma"], errors="coerce"),
                          pd.to_numeric(df["DEC_3sigma"], errors="coerce")],
                         axis=1).max(axis=1),
    })
    # velocidad aparente total en "/min (Horizons da "/h en dRA*cosD y dDEC)
    v = np.hypot(pd.to_numeric(df["dRA*cosD"], errors="coerce"),
                 pd.to_numeric(df["d(DEC)/dt"], errors="coerce"))
    out["vel"] = v / 60.0
    out["mjd"] = (out.t - MJD0).dt.total_seconds() / 86400
    return out


def tap(q):
    r = http_get(TAP, {"LANG": "ADQL", "QUERY": q, "FORMAT": "csv"}, timeout=300)
    return pd.read_csv(io.StringIO(r.text))


def interp(e, mjd):
    # RA por desenrollado para no romperse en 0/360
    ra = np.degrees(np.unwrap(np.radians(e.ra.values)))
    return (float(np.interp(mjd, e.mjd, ra)) % 360,
            float(np.interp(mjd, e.mjd, e.dec)),
            float(np.interp(mjd, e.mjd, e.V)),
            float(np.interp(mjd, e.mjd, e.err)),
            float(np.interp(mjd, e.mjd, e.delta)),
            float(np.interp(mjd, e.mjd, e.vel)))


def main(data: Path, err_max: float):
    v = pd.read_csv(data / "ventanas_precovery.csv")
    v = v[v.err3s_min_arcsec <= err_max]
    print(f"{len(v)} ventanas en {v.des.nunique()} objetos (err3s_min <= {err_max}\")")
    salida = data / "imagenes_candidatas.csv"
    hechos = set()
    filas = []
    if salida.exists():
        prev = pd.read_csv(salida)
        filas = prev.to_dict("records")
        hechos = set(zip(prev.des, prev.ventana))

    for _, w in v.iterrows():
        clave = f"{w.desde}..{w.hasta}"
        if (w.des, clave) in hechos:
            continue
        t1 = (pd.Timestamp(w.hasta) + pd.Timedelta(days=1)).date()
        e = efem_horaria(w.des, w.desde, t1)
        n_obj = 0
        for d in pd.date_range(w.desde, w.hasta, freq="D"):
            dia = e[(e.t >= d) & (e.t < d + pd.Timedelta(days=1))]
            if dia.empty or dia.err.min() > err_max:
                continue
            m = dia.iloc[len(dia) // 2]
            mov = np.degrees(np.arccos(np.clip(
                np.sin(np.radians(dia.dec.iloc[0])) * np.sin(np.radians(dia.dec.iloc[-1]))
                + np.cos(np.radians(dia.dec.iloc[0])) * np.cos(np.radians(dia.dec.iloc[-1]))
                * np.cos(np.radians(dia.ra.iloc[-1] - dia.ra.iloc[0])), -1, 1)))
            par = 8.794 / dia.delta.min() / 3600
            r = min(mov / 2 + dia.err.max() / 3600 + par + 0.01, 10.0)
            mjd0 = (d - MJD0).total_seconds() / 86400
            q = f"""SELECT o.collection, o.instrument_name, o.observationID,
              p.planeID, p.time_bounds_lower, p.time_bounds_upper,
              p.energy_bandpassName, p.calibrationLevel
              FROM caom2.Observation o JOIN caom2.Plane p ON o.obsID=p.obsID
              WHERE INTERSECTS(CIRCLE('ICRS',{m.ra},{m.dec},{r}), p.position_bounds)=1
              AND p.time_bounds_lower >= {mjd0} AND p.time_bounds_lower < {mjd0 + 1}
              AND p.calibrationLevel >= 1
              AND o.collection NOT IN ({SOMERAS})"""
            cand = tap(q)
            if cand.empty:
                continue
            for _, c in cand.drop_duplicates("planeID").iterrows():
                tm = (c.time_bounds_lower + c.time_bounds_upper) / 2
                ra, dec, V, err, delta, vel = interp(e, tm)
                rr = (err + 8.794 / delta + 5) / 3600
                q2 = f"""SELECT p.planeID FROM caom2.Plane p
                  WHERE p.planeID='{c.planeID}' AND
                  INTERSECTS(CIRCLE('ICRS',{ra},{dec},{rr}), p.position_bounds)=1"""
                if tap(q2).empty:
                    continue
                n_obj += 1
                filas.append({
                    "des": w.des, "ventana": clave, "collection": c.collection,
                    "instrument": c.instrument_name, "observationID": c.observationID,
                    "planeID": c.planeID, "filtro": c.energy_bandpassName,
                    "mjd_mid": round(tm, 5),
                    "fecha_utc": (MJD0 + pd.Timedelta(days=tm)).strftime("%Y-%m-%d %H:%M:%S"),
                    "exp_s": round((c.time_bounds_upper - c.time_bounds_lower) * 86400, 1),
                    "ra_pred": round(ra, 5), "dec_pred": round(dec, 5),
                    "V_pred": round(V, 2), "err3s_arcsec": round(err, 1),
                    "paralaje_arcsec": round(8.794 / delta, 1),
                    "vel_arcsec_min": round(vel, 2),
                })
        print(f"{w.des} [{clave}]: {n_obj} imágenes")
        if filas:
            pd.DataFrame(filas).to_csv(salida, index=False)

    r = pd.DataFrame(filas)
    if r.empty:
        print("Sin imágenes")
        return
    print("\nResumen por objeto y colección:")
    print(r.groupby(["des", "collection", "instrument"]).agg(
        n=("planeID", "count"), V=("V_pred", "min"),
        err=("err3s_arcsec", "min"), vel=("vel_arcsec_min", "median"))
        .round(2).to_string())


if __name__ == "__main__":
    main(Path(sys.argv[1]), float(sys.argv[2]) if len(sys.argv) > 2 else 600)
