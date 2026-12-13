# gas-portale

Rete di distribuzione del gas in Italia: per ogni comune se è servito dalla rete, con quale gas (metano, metano da GNL, GPL o aria propanata in rete) e da quale distributore. Dove il comune li pubblica, anche i numeri civici non serviti.

## File

| File | Contenuto |
|---|---|
| `dati/localita_gas.csv` | Ogni località tariffaria ARERA per anno: distributore, tipo di gas, comune (codice Istat) |
| `dati/comuni_gas.csv` | Per ogni comune italiano, ultimo anno: `rete_gas` sì/no, `metano_in_rete`, tipi di gas, distributori, numero di località tariffarie |
| `dati/localita_non_abbinate.csv` | Località che non è stato possibile collegare a un comune Istat (da controllare) |
| `dati/distributori_gas_diversi.csv` | Distributori di GPL e aria propanata in rete, per regione (ARERA non li pubblica per comune) |
| `dati/civici_non_metanizzati/milano.csv` | Civici del Comune di Milano non raggiunti dalla rete, con coordinate |

Colonna `gas`: `metano`, `metano_gnl`, `gpl`, `aria_propanata`, `altro`. Una località tariffaria è un comune o una parte di comune servita da un distributore: un comune con rete può avere frazioni o case sparse non servite.

## Fonti

- ARERA, tabelle delle tariffe di riferimento per i servizi di distribuzione e misura del gas, valori di località (delibere elencate in `fonti.json`).
- Istat, elenco dei comuni italiani.
- Comune di Milano, aree non metanizzate (licenza CC BY 4.0).

## Aggiornamento

Ogni mese il giorno 9 il workflow `gas.yml` rilegge le fonti. Quando ARERA pubblica una nuova delibera sulle tariffe di riferimento si aggiunge la sua pagina in `fonti.json`: il resto è automatico. `esplora.yml` serve solo a studiare la struttura di nuove fonti.
