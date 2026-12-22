"""Paso 2: ventanas de precovery por objeto (JPL Horizons).

Para cada candidato pide la efeméride geocéntrica diaria con magnitud V y la
elipse de error 3-sigma en RA/DEC. Una "ventana" = días seguidos en que:
  V <= VMAX   (alcanzable por PS1/DECam/CFHT en archivo)
  error 3σ (mayor de RA, DEC) <= ERRMAX arcsec (buscable en un campo)
Excluye los días a menos de ±EXCL días del arco ya observado (eso no es
precovery, ya está en el MPC).

Uso: python 02_ventanas_precovery.py <carpeta_data> [n_objetos]
"""
import csv
import io
import sys
import time
from datetime import date
from pathlib import Path

import pandas as pd
import requests

UA = {"User-Agent": "neo-precovery-research/0.1"}
HZ = "https://ssd.jpl.nasa.gov/api/horizons.api"
START, STOP = "2003-01-01", date.today().isoformat()
VMAX = 23.0
ERRMAX = 3600.0      # 1 grado: SSOIS/campos de 1-3 deg aún cubren eso
EXCL = 3


def efemeride(des):
    p = {
        "format": "json", "COMMAND": f"'DES={des};'", "OBJ_DATA": "NO",
        "MAKE_EPHEM": "YES", "EPHEM_TYPE": "OBSERVER", "CENTER": "'500@399'",
        "START_TIME": f"'{START}'", "STOP_TIME": f"'{STOP}'",
        "STEP_SIZE": "'1 d'", "QUANTITIES": "'1,9,20,36'",
        "CSV_FORMAT": "YES", "ANG_FORMAT": "DEG",
    }
    for intento in range(3):
        r = requests.get(HZ, params=p, headers=UA, timeout=180)
        if r.status_code == 200:
            return r.json().get("result", "")
        time.sleep(10 * (intento + 1))
    r.raise_for_status()


def parsea(txt):
    if "$$SOE" not in txt:
        return None
    pre, resto = txt.split("$$SOE", 1)
    cuerpo = resto.split("$$EOE", 1)[0].strip()
    # la cabecera CSV es la última línea no vacía antes del separador ****
    cab = [l for l in pre.splitlines() if "Date__(UT)" in l][-1]
    cols = [c.strip() for c in cab.split(",")]
    filas = list(csv.reader(io.StringIO(cuerpo)))
    df = pd.DataFrame([[x.strip() for x in f[:len(cols)]] for f in filas],
                      columns=cols[:len(filas[0])])
    return df


def main(data: Path, n: int):
    cand = pd.read_csv(data / "sentry_con_arco.csv")
    cand = cand[(cand.h <= 24.5) & (cand.data_arc <= 60)]
    cand = cand.sort_values("ps_cum", ascending=False).head(n)
    efe_dir = data / "efemerides"
    efe_dir.mkdir(exist_ok=True)

    resumen = []
    for _, o in cand.iterrows():
        des = o.des
        f = efe_dir / f"{des.replace(' ', '_')}.txt"
        if not f.exists():
            f.write_text(efemeride(des), encoding="utf-8")
            time.sleep(1)
        df = parsea(f.read_text(encoding="utf-8"))
        if df is None:
            print(f"{des}: sin efeméride")
            continue
        df["fecha"] = pd.to_datetime(df["Date__(UT)__HR:MN"], format="%Y-%b-%d %H:%M")
        df["V"] = pd.to_numeric(df["APmag"], errors="coerce")
        e_ra = pd.to_numeric(df["RA_3sigma"], errors="coerce")
        e_de = pd.to_numeric(df["DEC_3sigma"], errors="coerce")
        df["err3s"] = pd.concat([e_ra, e_de], axis=1).max(axis=1)
        obs0 = pd.Timestamp(o.first_obs) - pd.Timedelta(days=EXCL)
        obs1 = pd.Timestamp(o.last_obs) + pd.Timedelta(days=EXCL)
        ok = (df.V <= VMAX) & (df.err3s <= ERRMAX) & ~df.fecha.between(obs0, obs1)
        df["ok"] = ok
        # agrupar días seguidos en ventanas
        g = (ok != ok.shift()).cumsum()
        for _, b in df[ok].groupby(g[ok]):
            resumen.append({
                "des": des, "h": o.h, "ps_cum": o.ps_cum,
                "arco_obs": f"{o.first_obs}..{o.last_obs}",
                "desde": b.fecha.min().date(), "hasta": b.fecha.max().date(),
                "dias": len(b), "V_min": b.V.min(),
                "err3s_min_arcsec": round(b.err3s.min(), 1),
                "err3s_max_arcsec": round(b.err3s.max(), 1),
                "dec_media": round(pd.to_numeric(b["DEC_(ICRF)"], errors="coerce").mean(), 1),
            })
        print(f"{des}: {int(ok.sum())} días buscables")

    r = pd.DataFrame(resumen)
    r.to_csv(data / "ventanas_precovery.csv", index=False)
    if len(r):
        print("\nVentanas encontradas:", len(r), "en", r.des.nunique(), "objetos")
        print(r.sort_values(["ps_cum", "err3s_min_arcsec"], ascending=[False, True])
              .to_string(index=False))


if __name__ == "__main__":
    main(Path(sys.argv[1]), int(sys.argv[2]) if len(sys.argv) > 2 else 40)
