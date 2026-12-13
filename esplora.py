"""Esplora le fonti sulla rete gas: scarica i file e salva fogli, intestazioni e prime righe in esplora/.

Serve solo a capire la struttura dei file prima di scrivere l'elaborazione vera.
"""
import io
import re
import sys
import zipfile
from pathlib import Path
from urllib.parse import urljoin

import pandas as pd
import requests

OUT = Path("esplora")
OUT.mkdir(exist_ok=True)

UA = {"User-Agent": "Mozilla/5.0 (compatible; dati-aperti-gas/1.0)"}

# Pagine da cui prendere i file allegati (xlsx, xls, zip, csv)
PAGINE = {
    "arera_107_2026_tariffe_definitive_2025": "https://www.arera.it/atti-e-provvedimenti/dettaglio/26/107-26",
    "arera_143_2026_tariffe_provvisorie_2026": "https://www.arera.it/atti-e-provvedimenti/dettaglio/26/143-26",
    "arera_391_2026_rideterminazioni": "https://arera.it/atti-e-provvedimenti/dettaglio/26/391-26",
    "arera_574_2025_tariffe_obbligatorie_2026": "https://www.arera.it/atti-e-provvedimenti/dettaglio/25/574-25",
    "arera_ricerca_operatori": "https://www.arera.it/area-operatori/ricerca-operatori",
}

# File diretti
DIRETTI = {
    "milano_civici_non_metanizzati_api": "https://dati.comune.milano.it/api/3/action/package_show?id=ds924-aree-non-metanizzate",
}

report = ["# Esplorazione fonti gas", ""]


def log(riga=""):
    print(riga)
    report.append(riga)


def nome_sicuro(testo):
    return re.sub(r"[^A-Za-z0-9_.-]+", "_", testo)[:80]


def descrivi_excel(nome, contenuto):
    try:
        fogli = pd.read_excel(io.BytesIO(contenuto), sheet_name=None, header=None, nrows=25)
    except Exception as e:  # noqa: BLE001
        log(f"  - non leggibile come Excel: {e}")
        return
    for foglio, df in fogli.items():
        log(f"  - foglio `{foglio}`: {df.shape[1]} colonne (prime {len(df)} righe salvate)")
        df.to_csv(OUT / f"{nome_sicuro(nome)}__{nome_sicuro(str(foglio))}.csv", index=False, header=False)
    # numero di righe completo per foglio
    try:
        completi = pd.read_excel(io.BytesIO(contenuto), sheet_name=None, header=None)
        for foglio, df in completi.items():
            log(f"    righe totali `{foglio}`: {len(df)}")
    except Exception:  # noqa: BLE001
        pass


def descrivi_file(nome, url, contenuto):
    low = url.lower().split("?")[0]
    log(f"- **{nome}** ({len(contenuto)//1024} KB) {url}")
    if low.endswith((".xlsx", ".xls")):
        descrivi_excel(nome, contenuto)
    elif low.endswith(".zip"):
        try:
            z = zipfile.ZipFile(io.BytesIO(contenuto))
        except zipfile.BadZipFile:
            log("  - zip non valido")
            return
        for info in z.infolist():
            log(f"  - nello zip: {info.filename} ({info.file_size//1024} KB)")
            if info.filename.lower().endswith((".xlsx", ".xls")):
                descrivi_excel(f"{nome}__{info.filename}", z.read(info))
            elif info.filename.lower().endswith(".csv"):
                (OUT / nome_sicuro(f"{nome}__{info.filename}")).write_bytes(z.read(info)[:20000])
    elif low.endswith(".csv") or low.endswith(".geojson") or low.endswith(".json"):
        (OUT / nome_sicuro(f"{nome}__{Path(low).name}")).write_bytes(contenuto[:20000])
        log("  - primi 20 KB salvati")


def scarica(url):
    r = requests.get(url, headers=UA, timeout=120)
    r.raise_for_status()
    return r


for nome, pagina in PAGINE.items():
    log(f"## {nome}")
    try:
        html = scarica(pagina).text
    except Exception as e:  # noqa: BLE001
        log(f"- pagina non raggiungibile: {e}")
        continue
    link = sorted(set(re.findall(r'href="([^"]+\.(?:xlsx|xls|zip|csv)(?:\?[^"]*)?)"', html, flags=re.I)))
    if not link:
        log("- nessun allegato trovato")
    for i, href in enumerate(link):
        url = urljoin(pagina, href)
        try:
            descrivi_file(f"{nome}_{i}", url, scarica(url).content)
        except Exception as e:  # noqa: BLE001
            log(f"- {url}: errore {e}")
    log()

for nome, url in DIRETTI.items():
    log(f"## {nome}")
    try:
        dati = scarica(url).json()
        for risorsa in dati.get("result", {}).get("resources", []):
            rurl = risorsa.get("url", "")
            log(f"- risorsa: {risorsa.get('name')} {rurl}")
            if rurl.lower().endswith((".csv", ".geojson", ".json")):
                descrivi_file(f"{nome}_{nome_sicuro(risorsa.get('name', 'r'))}", rurl, scarica(rurl).content)
    except Exception as e:  # noqa: BLE001
        log(f"- errore: {e}")
    log()

(OUT / "README.md").write_text("\n".join(report) + "\n", encoding="utf-8")
sys.exit(0)
