# Montaggi con Fasteners Workbench

Il backend è l'addon esterno Fasteners 0.5.67, commit e provenienza in
`upstream/optional-addons-20261028.json`. Non è incluso nello ZIP. Configurarlo
con `configure_addons.py` come descritto in MACCHINE-AUTOMATICHE.md.

## Comandi MCP

1. `fasteners_capabilities`: disponibilità effettiva, tipi e opzioni speciali.
2. `fasteners_catalog(family, type_name)`: standard, diametri e lunghezze
   disponibili, esempi di specifica. I filtri sono facoltativi; evitare di
   scaricare tutto il catalogo quando si vuole ispezionare un solo standard.
3. `fasteners_mount_stack`: vite, rondella, rondella e dado come oggetti
   Fasteners nativi distinti, collegati al bordo di riferimento del pezzo.
4. `fasteners_mount_threaded_hole`: vite e rondella in un foro dichiarato
   filettato, con diametro/passo espliciti e controllo del fondo.

Esempio di specifica di uno stack di test, non scelta aziendale obbligatoria:

```json
{
  "nominal_diameter_mm": 5,
  "diameter": "M5",
  "screw_type": "ISO4017",
  "washer_type": "ISO7089",
  "nut_type": "DIN985",
  "screw_length_mm": 20,
  "grip_length_mm": 8,
  "edge_name": "EdgeN"
}
```

`EdgeN` deve essere sostituito da un bordo circolare effettivamente interrogato
con `list_subelements`; non è un identificatore valido nell'esempio. Passare
anche `doc_name`, `body_name` e `hole_feature_name` esatti. La feature deve
appartenere al Body indicato e rappresentare la geometria corrente supportata.
Il diametro del foro viene misurato e distinto dal nominale della vite.

Per il foro filettato usare `thread_designation` e `thread_pitch_mm` espliciti,
oltre a vite, rondella, diametro e lunghezza. Il caso nativo verificato è un
foro cieco a fondo piano con foro liscio di nocciolo. Il modello della vite
ha filetto semplificato: la compenetrazione nel diametro di nocciolo resta
`unresolved_thread_geometry_disabled`, non viene dichiarata assenza di
interferenza né correttezza di accoppiamento delle eliche.

## Controlli e limiti

- Gli offset ordinari derivano da profondità del foro e spessori misurati
  delle rondelle e del dado creati dall'addon. Non si richiedono all'LLM
  coordinate inventate per ciascun pezzo dello stack.
- Verificare lunghezza disponibile, contatti e attraversamento reale dello
  stelo nel foro. Il comando rifiuta specifiche incoerenti/non supportate,
  viti troppo corte e transazioni già aperte; rollback e undo/redo sono testati.
- Il primo montaggio supporta un singolo Body e un foro cilindrico misurabile.
  La ricostruzione automatica del pacco composto da più parti/App::Link in
  assieme, sedi coniche e stack arbitrari non è ancora implementata.
- Il link Fasteners al bordo è vivo; gli offset di stack sono calcolati al
  montaggio. Dopo modifiche dello spessore, del tipo o della lunghezza occorre
  rivalutare il montaggio: non esiste ancora un controller che ricostruisca
  automaticamente l'intero pacco. I riferimenti EdgeN possono cambiare con
  modifiche topologiche e vanno riselezionati/verificati.
- DIN985 è verificato nel test come dado autobloccante reale. Per altre
  varianti interrogare il catalogo e validare il caso. Rondelle piane con
  factory `makeWasher` sono supportate; le sferiche richiedono un algoritmo
  di appoggio diverso e vengono rifiutate, non appiattite.
- DIN6797/6798 e DIN127 mancano nel catalogo di questo checkout. Non sono alias
  di ISO7089. Le opzioni commerciali e la distinzione fra dentellate e sistemi
  a cuneo sono documentate in RONDELLE-SICUREZZA.md; la loro integrazione resta
  da realizzare con geometrie e dati del produttore verificati.
- `machine_check_geometry` esegue separatamente validità e BOPCheck sul
  componente. Questi esiti non attestano precarico, resistenza o sicurezza
  antisvitamento del collegamento.
