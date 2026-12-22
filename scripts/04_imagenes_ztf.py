"""Paso 4: imágenes ZTF (IRSA IBE) que cubren la posición prevista.

ZTF: desde 2018-03, límite ~20.5 en 30 s. Ventanas del paso 2 con V_min <= VMAX.
 1. Efeméride horaria (reutiliza efem_horaria del paso 3).
 2. Por día: IBE sci con POS en la posición de mediodía, SIZE = movimiento
    diario + 2*error3σ + paralaje, INTERSECT=OVERLAPS -> candidatas.
 3. Por candidata: posición interpolada a obsjd y test punto-en-cuadrilátero
    con las 4 esquinas del cuadrante (holgura = err3σ + paralaje).
Salida: <data>/imagenes_ztf.csv

Uso: python 04_imagenes_ztf.py <carpeta_data> [vmax] [err_max_arcsec]
"""
import importlib.util
import io
import sys
from pathlib import Path

import numpy as np
import pandas as pd

aqui = Path(__file__).parent
spec = importlib.util.spec_from_file_location("p3", aqui / "03_imagenes_cadc.py")
p3 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(p3)

IBE = "https://irsa.ipac.caltech.edu/ibe/search/ztf/products/sci"
ZTF_INI = pd.Timestamp("2018-03-17")
JD_MJD = 2400000.5


def dentro(ra, dec, fila, holgura_deg):
    """Punto en el cuadrilátero de esquinas (proyección tangente local)."""
    ras = np.array([fila[f"ra{i}"] for i in range(1, 5)])
    des = np.array([fila[f"dec{i}"] for i in range(1, 5)])
    c = np.cos(np.radians(dec))
    x = ((ras - ra + 180) % 360 - 180) * c
    y = des - dec
    # orden angular alrededor del centro y ampliación por la holgura
    cx, cy = x.mean(), y.mean()
    ang = np.arctan2(y - cy, x - cx)
    o = np.argsort(ang)
    x, y = x[o], y[o]
    r = np.hypot(x - cx, y - cy)
    x = cx + (x - cx) * (r + holgura_deg) / r
    y = cy + (y - cy) * (r + holgura_deg) / r
    # el punto es (0,0): signo del producto vectorial en cada lado
    s = []
    for i in range(4):
        x1, y1, x2, y2 = x[i], y[i], x[(i + 1) % 4], y[(i + 1) % 4]
        s.append((x2 - x1) * (0 - y1) - (y2 - y1) * (0 - x1))
    s = np.array(s)
    return bool((s >= 0).all() or (s <= 0).all())


def main(data: Path, vmax: float, err_max: float):
    v = pd.read_csv(data / "ventanas_precovery.csv")
    v["desde"] = pd.to_datetime(v.desde)
    v["hasta"] = pd.to_datetime(v.hasta)
    v = v[(v.hasta >= ZTF_INI) & (v.err3s_min_arcsec <= err_max)]
    if "V_min" in v:
        v = v[v.V_min <= vmax]
    print(f"{len(v)} ventanas en {v.des.nunique()} objetos para ZTF")
    salida = data / "imagenes_ztf.csv"
    filas = []
    for _, w in v.iterrows():
        d0 = max(w.desde, ZTF_INI)
        e = p3.efem_horaria(w.des, d0.date(), (w.hasta + pd.Timedelta(days=1)).date())
        n_obj = 0
        for d in pd.date_range(d0, w.hasta, freq="D"):
            dia = e[(e.t >= d) & (e.t < d + pd.Timedelta(days=1))]
            if dia.empty or dia.err.min() > err_max or dia.V.min() > vmax:
                continue
            m = dia.iloc[len(dia) // 2]
            mov = np.hypot(((dia.ra.max() - dia.ra.min() + 180) % 360 - 180)
                           * np.cos(np.radians(m.dec)), dia.dec.max() - dia.dec.min())
            par = 8.794 / dia.delta.min() / 3600
            size = min(mov + 2 * dia.err.max() / 3600 + 2 * par + 0.02, 15.0)
            jd0 = (d - p3.MJD0).total_seconds() / 86400 + JD_MJD
            r = p3.http_get(IBE, {
                "POS": f"{m.ra},{m.dec}", "SIZE": f"{size}", "INTERSECT": "OVERLAPS",
                "ct": "csv", "WHERE": f"obsjd>={jd0} AND obsjd<{jd0 + 1}",
                "columns": "obsjd,filtercode,field,ccdid,qid,exptime,maglimit,"
                           "ra1,dec1,ra2,dec2,ra3,dec3,ra4,dec4,infobits,filefracday"})
            if not r.text.strip():
                continue
            c = pd.read_csv(io.StringIO(r.text))
            for _, f in c.iterrows():
                mjd = f.obsjd - JD_MJD
                ra, dec, V, err, delta, vel = p3.interp(e, mjd)
                if V > vmax:
                    continue
                if not dentro(ra, dec, f, (err + 8.794 / delta) / 3600):
                    continue
                n_obj += 1
                filas.append({
                    "des": w.des, "fecha_utc": (p3.MJD0 + pd.Timedelta(days=mjd))
                    .strftime("%Y-%m-%d %H:%M:%S"), "obsjd": f.obsjd,
                    "filtro": f.filtercode, "field": f.field, "ccdid": f.ccdid,
                    "qid": f.qid, "filefracday": f.filefracday, "exptime": f.exptime,
                    "maglimit": f.maglimit, "infobits": f.infobits,
                    "ra_pred": round(ra, 5), "dec_pred": round(dec, 5),
                    "V_pred": round(V, 2), "err3s_arcsec": round(err, 1),
                    "paralaje_arcsec": round(8.794 / delta, 1),
                    "vel_arcsec_min": round(vel, 2),
                    "trazo_arcsec": round(vel * f.exptime / 60, 1),
                    "margen_mag": round(f.maglimit - V, 2),
                })
        print(f"{w.des} [{w.desde.date()}..{w.hasta.date()}]: {n_obj} imágenes")
        if filas:
            pd.DataFrame(filas).to_csv(salida, index=False)

    r = pd.DataFrame(filas)
    if r.empty:
        print("Sin imágenes")
        return
    print("\nResumen:")
    print(r.groupby("des").agg(n=("obsjd", "count"), V=("V_pred", "min"),
                               err=("err3s_arcsec", "min"),
                               margen=("margen_mag", "max"),
                               trazo=("trazo_arcsec", "median")).round(2).to_string())


if __name__ == "__main__":
    main(Path(sys.argv[1]),
         float(sys.argv[2]) if len(sys.argv) > 2 else 21.0,
         float(sys.argv[3]) if len(sys.argv) > 3 else 600)
