# gas-portale

Rete di distribuzione del gas in Italia: per ogni comune se è servito dalla rete, con quale gas (metano, GPL o aria propanata in rete) e da quale distributore; frazioni e aree non metanizzate dove disponibili.

## Fonti previste

| Livello | Fonte |
|---|---|
| Comune e località | ARERA, tabelle delle tariffe di riferimento per località (distribuzione e misura del gas) |
| Frazioni non metanizzate | Elenchi ufficiali delle aree non metanizzate (agevolazioni GPL e gasolio) |
| Numero civico | Open data comunali, dove pubblicati (per esempio Milano, licenza CC BY 4.0) |

## Stato

In costruzione. Il workflow `esplora.yml` scarica le fonti e salva in `esplora/` la struttura dei file, per scrivere poi l'elaborazione definitiva.
