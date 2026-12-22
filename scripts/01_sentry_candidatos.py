"""Paso 1: lista de riesgo de JPL Sentry + arco de observación (SBDB).

Saca los objetos con probabilidad de impacto no nula y les añade el arco
(días), el nº de observaciones, primera/última observación y el código de
incertidumbre orbital (U). Los de arco corto son los candidatos a precovery.

Uso: python 01_sentry_candidatos.py <carpeta_data>
"""
import json
import sys
import time
from pathlib import Path

import pandas as pd
import requests

UA = {"User-Agent": "neo-precovery-research/0.1"}
SENTRY = "https://ssd-api.jpl.nasa.gov/sentry.api"
SBDB_Q = "https://ssd-api.jpl.nasa.gov/sbdb_query.api"


def get(url, params=None):
    for intento in range(3):
        r = requests.get(url, params=params, headers=UA, timeout=120)
        if r.status_code == 200:
            return r.json()
        time.sleep(5 * (intento + 1))
    r.raise_for_status()


def main(out: Path):
    out.mkdir(parents=True, exist_ok=True)

    sentry = get(SENTRY)
    (out / "sentry_raw.json").write_text(json.dumps(sentry), encoding="utf-8")
    s = pd.DataFrame(sentry["data"])
    print(f"Sentry: {len(s)} objetos")

    # Arco de todos los NEOs en una sola consulta (no 1 llamada por objeto)
    campos = "pdes,full_name,data_arc,n_obs_used,first_obs,last_obs,condition_code,H"
    q = get(SBDB_Q, {"fields": campos, "sb-group": "neo"})
    (out / "sbdb_neo_raw.json").write_text(json.dumps(q), encoding="utf-8")
    a = pd.DataFrame(q["data"], columns=q["fields"])
    a = a.drop(columns=["last_obs"]).rename(columns={"H": "H_sbdb"})
    print(f"SBDB NEOs: {len(a)}")

    df = s.merge(a, left_on="des", right_on="pdes", how="left")
    for c in ["ip", "ps_cum", "ps_max", "h", "diameter", "n_imp",
              "data_arc", "n_obs_used", "condition_code"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")

    sin_arco = df["data_arc"].isna().sum()
    if sin_arco:
        print(f"AVISO: {sin_arco} objetos de Sentry con data_arc vacío en SBDB "
              "(arco < 1 día o no informado)")

    df = df.sort_values(["data_arc", "ip"], ascending=[True, False])
    cols = ["des", "fullname", "ip", "ps_cum", "ps_max", "n_imp", "range",
            "h", "diameter", "data_arc", "n_obs_used", "first_obs",
            "last_obs", "condition_code"]
    df[cols].to_csv(out / "sentry_con_arco.csv", index=False)

    print("\nDistribución del arco (días):")
    print(df["data_arc"].describe().round(1).to_string())
    print("\nObjetos con arco <= 10 días:", (df["data_arc"] <= 10).sum())
    print("Objetos con arco <= 30 días:", (df["data_arc"] <= 30).sum())
    print("\nTop 25 por arco más corto:")
    print(df[cols].head(25).to_string(index=False))


if __name__ == "__main__":
    main(Path(sys.argv[1]))
