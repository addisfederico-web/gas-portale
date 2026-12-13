"""Rete gas per località e comune, dalle tabelle ARERA delle tariffe di riferimento.

Uscite in dati/:
- localita_gas.csv: ogni località tariffaria con distributore, tipo di gas, anno e comune (codice Istat)
- comuni_gas.csv: per comune, ultimo anno disponibile: rete sì/no, tipi di gas, distributori
- localita_non_abbinate.csv: località che non è stato possibile collegare a un comune (da controllare)
- civici_non_metanizzati/milano.csv: civici di Milano senza rete gas (open data del Comune)
"""
import io
import json
import re
import unicodedata
from pathlib import Path
from urllib.parse import urljoin

import pandas as pd
import requests

DATI = Path("dati")
DATI.mkdir(exist_ok=True)
(DATI / "civici_non_metanizzati").mkdir(exist_ok=True)

UA = {"User-Agent": "Mozilla/5.0 (compatible; dati-aperti-gas/1.0)"}
FONTI = json.loads(Path("fonti.json").read_text(encoding="utf-8"))


def scarica(url, **kw):
    r = requests.get(url, headers=UA, timeout=180, **kw)
    r.raise_for_status()
    return r


def norm(testo):
    """Maiuscolo, senza accenti, apostrofi e spazi doppi: per abbinare i nomi dei comuni."""
    t = unicodedata.normalize("NFKD", str(testo)).encode("ascii", "ignore").decode()
    t = t.upper().replace("'", " ").replace("`", " ").replace("-", " ")
    return re.sub(r"\s+", " ", t).strip()


def tipo_gas(valore):
    v = norm(valore)
    if "ARIA PROPANATA" in v:
        return "aria_propanata"
    if "GPL" in v or "PROPANO" in v or "BUTANO" in v:
        return "gpl"
    if "GNL" in v or "LIQUEFATTO" in v:
        return "metano_gnl"
    if "NATURALE" in v or "METANO" in v:
        return "metano"
    return "altro"


# ---------- comuni Istat ----------
def comuni_istat():
    try:
        r = scarica(FONTI["istat_comuni"])
        df = pd.read_csv(io.BytesIO(r.content), sep=";", encoding="latin-1", dtype=str)
        cod = [c for c in df.columns if "alfanumerico" in c.lower()][0]
        nome = [c for c in df.columns if c.lower().startswith("denominazione in italiano")][0]
        sigla = [c for c in df.columns if "sigla automobilistica" in c.lower()][0]
        out = df[[cod, nome, sigla]].copy()
        out.columns = ["codice_istat", "comune", "sigla_provincia"]
    except Exception as e:  # noqa: BLE001
        print(f"Elenco Istat non disponibile ({e}), uso la copia di riserva")
        df = pd.read_csv(FONTI["istat_comuni_riserva"], dtype=str)
        out = df[["codice_istat", "comune", "sigla_provincia"]].copy()
    out["chiave"] = out["comune"].map(norm) + "|" + out["sigla_provincia"].str.upper()
    return out


# ---------- tabelle ARERA ----------
def leggi_tabella(contenuto, foglio):
    grezzo = pd.read_excel(io.BytesIO(contenuto), sheet_name=foglio, header=None, dtype=str)
    titolo = " ".join(str(x) for x in grezzo.iloc[:3, 0].dropna())
    riga_int = None
    for i in range(min(15, len(grezzo))):
        valori = [norm(x) for x in grezzo.iloc[i].dropna()]
        if any(v == "DISTRIBUTORE" for v in valori) and any(v == "LOCALITA" for v in valori):
            riga_int = i
            break
    if riga_int is None:
        return None, titolo
    df = grezzo.iloc[riga_int + 1:].copy()
    df.columns = [norm(c) for c in grezzo.iloc[riga_int]]
    mappa = {}
    for c in df.columns:
        if c.startswith("ID ARERA"):
            mappa[c] = "id_arera_distributore"
        elif c == "DISTRIBUTORE":
            mappa[c] = "distributore"
        elif c.startswith("ID LOCALITA"):
            mappa[c] = "id_localita"
        elif c == "LOCALITA":
            mappa[c] = "localita"
        elif c in ("GAS DISTRIBUITO", "NOME GAS", "TIPO GAS", "GAS"):
            mappa[c] = "gas_distribuito"
    df = df.rename(columns=mappa)
    if not {"distributore", "localita", "gas_distribuito"} <= set(df.columns):
        return None, titolo
    df = df[list(dict.fromkeys(mappa.values()))].dropna(subset=["localita"])
    return df, titolo


def tabelle_arera():
    righe = []
    for delibera, pagina in FONTI["arera_delibere_tariffe"].items():
        try:
            html = scarica(pagina).text
        except Exception as e:  # noqa: BLE001
            print(f"{delibera}: pagina non raggiungibile ({e})")
            continue
        for href in sorted(set(re.findall(r'href="([^"]+\.xlsx)"', html, flags=re.I))):
            url = urljoin(pagina, href)
            contenuto = scarica(url).content
            for foglio in pd.ExcelFile(io.BytesIO(contenuto)).sheet_names:
                df, titolo = leggi_tabella(contenuto, foglio)
                if df is None:
                    continue
                anno = re.search(r"anno (\d{4})", titolo, flags=re.I)
                df["anno"] = anno.group(1) if anno else ""
                df["valori"] = "provvisori" if "provvisori" in titolo.lower() else "definitivi"
                df["delibera"] = delibera
                df["tabella"] = foglio.strip()
                righe.append(df)
                print(f"{delibera} {foglio.strip()}: {len(df)} località, anno {df['anno'].iloc[0]}")
    return pd.concat(righe, ignore_index=True) if righe else pd.DataFrame()


def main():
    comuni = comuni_istat()
    loc = tabelle_arera()
    if loc.empty:
        raise SystemExit("Nessuna tabella ARERA letta")

    loc["gas"] = loc["gas_distribuito"].map(tipo_gas)
    parti = loc["localita"].str.extract(r"^(.*?)\s*\(([A-Za-z]{2})\)\s*$")
    loc["nome_localita"] = parti[0].fillna(loc["localita"]).str.strip()
    loc["sigla_provincia"] = parti[1].str.upper()
    loc["chiave"] = loc["nome_localita"].map(norm) + "|" + loc["sigla_provincia"].fillna("")
    loc = loc.merge(comuni[["chiave", "codice_istat", "comune"]], on="chiave", how="left")

    # a parità di anno e località si tiene il dato della delibera più recente (definitivi prima dei provvisori)
    loc["ordine"] = (loc["valori"] == "definitivi").astype(int)
    loc = loc.sort_values(["anno", "id_localita", "ordine", "delibera"]).drop_duplicates(
        subset=["anno", "id_localita", "id_arera_distributore", "gas"], keep="last"
    )
    colonne = ["anno", "valori", "delibera", "tabella", "id_arera_distributore", "distributore",
               "id_localita", "localita", "sigla_provincia", "codice_istat", "comune", "gas_distribuito", "gas"]
    loc = loc[colonne].sort_values(["anno", "sigla_provincia", "localita"])
    loc.to_csv(DATI / "localita_gas.csv", index=False)

    non_abb = loc[loc["codice_istat"].isna()][["localita", "sigla_provincia", "distributore", "anno"]].drop_duplicates(
        subset=["localita", "sigla_provincia"]
    )
    non_abb.to_csv(DATI / "localita_non_abbinate.csv", index=False)

    # riepilogo per comune sull'ultimo anno disponibile
    ultimo = loc["anno"].max()
    att = loc[(loc["anno"] == ultimo) & loc["codice_istat"].notna()]
    riep = att.groupby("codice_istat").agg(
        tipi_gas=("gas", lambda s: ";".join(sorted(set(s)))),
        distributori=("distributore", lambda s: ";".join(sorted(set(s)))),
        localita_tariffarie=("id_localita", "nunique"),
    ).reset_index()
    tutti = comuni[["codice_istat", "comune", "sigla_provincia"]].merge(riep, on="codice_istat", how="left")
    tutti["rete_gas"] = tutti["tipi_gas"].notna().map({True: "si", False: "no"})
    tutti["metano_in_rete"] = tutti["tipi_gas"].fillna("").str.contains("metano").map({True: "si", False: "no"})
    tutti["anno"] = ultimo
    tutti.to_csv(DATI / "comuni_gas.csv", index=False)

    print(f"Località: {len(loc)} righe, non abbinate: {len(non_abb)}")
    print(f"Comuni {ultimo}: con rete {int((tutti['rete_gas'] == 'si').sum())} su {len(tutti)}")
    print(loc["gas_distribuito"].value_counts().to_string())

    # civici non metanizzati del Comune di Milano
    try:
        r = scarica(FONTI["milano_civici_non_metanizzati"])
        mi = pd.read_csv(io.BytesIO(r.content), sep=";", dtype=str)
        mi = mi.rename(columns={"tipo_via": "via", "LONG_WGS84": "lon", "LAT_WGS84": "lat"})
        mi["codice_istat"] = "015146"
        mi[["codice_istat", "via", "civico", "CAP", "lat", "lon"]].rename(columns={"CAP": "cap"}).to_csv(
            DATI / "civici_non_metanizzati" / "milano.csv", index=False
        )
        print(f"Milano: {len(mi)} civici non metanizzati")
    except Exception as e:  # noqa: BLE001
        print(f"Milano non disponibile: {e}")


if __name__ == "__main__":
    main()
