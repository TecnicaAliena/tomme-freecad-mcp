# Validazione progettazione macchina - 29 ottobre 2026

Versione pacchetto: 0.3.0. Catalogo completo: 232 strumenti, senza profili ridotti.

## Risultati verificati

- Suite di regressione: 79 test superati in 76.627 s. Log: `../outputs/freecad-mcp-unit-verified-20261029.log`.
- Test completo su vero trasporto MCP stdio e processo FreeCAD GUI dedicato: 91 chiamate, esito positivo. Rapporto: `../outputs/freecad-mcp-phase2-verified-20261029/report.json`.
- Il rapporto registra PID dedicato, comandi, readiness, hash SHA256 dell'implementazione e risposte delle singole chiamate. Nessuna automazione della GUI dell'utente e nessun RPC Python libero.
- Runtime FreeCAD 1.1.4 isolato. Addon opzionali e provenienza: `upstream/optional-addons-20261028.json`. Dipendenze native non incluse nello ZIP.

## Fissaggi

Controller persistente per pacchi attraverso piu parti e occorrenze App::Link; pattern espliciti. Hardware reale del modulo Fasteners, misurazione delle campate cilindriche dei fori, verifica di lunghezza/interferenze e aggiornamento dopo variazione di spessore o posizione. Test con trasformazioni 3D, rilievo remoto estraneo alla lunghezza di serraggio, disallineamento, rifiuti e riapertura. Nel test MCP due stack M5 con dado DIN985 passano da pacco 10 a 12 mm e rimangono validi dopo riapertura.

Non si tratta di un calcolo di precarico o di accessibilita utensile. Il pattern viene indicato, non indovinato. I riferimenti ai fori devono essere associativi.

## Trasmissioni

Albero a gradini mediante sketch completamente vincolato e rivoluzione nativa; quote governanti e rigenerazione dopo riapertura. Inviluppi distinti di pulegge e pignoni, con diametro primitivo separato dall'esterno. Percorso aperto a due ruote composto da tangenti esterne e archi, con sweep parametrico vivo; variazione dell'interasse verificata. Catene rappresentate come inviluppo continuo dichiarato.

Restano dentature/gole reali, cave/linguette, dimensionamento e tensionamento. Non presentare gli inviluppi come modelli di fabbricazione di ingranaggi o pignoni.

## Gestione macchina

Catalogo persistente con STEP originale, modello FCStd, identita/revisione/configurazione, dati tecnici documentati e hash. Revisioni immutabili; geometrie non accettabili archiviate separatamente ma escluse dal riuso ordinario. Inserimento tramite Link in documento salvato. BOM per occorrenza e CSV, con rifiuto di dipendenze manomesse o non risolte. Il test usa un componente sintetico esplicitamente etichettato come tale, non un codice commerciale reale.

Collisioni campionate lungo variazioni del frame di un giunto nativo, con solver e ripristino dello stato. Il test rileva una collisione intermedia di 8 mm3 con estremi liberi. Il campionamento non certifica assenza continua di collisioni. Restano acquisizione automatica dai fornitori, verifica dei codici ordinabili e pacchetto portabile delle dipendenze esterne.

## Tavole

Tre viste native TechDraw, quote da riferimenti proiettati espliciti, annotazione BOM fornita dal chiamante, PDF/SVG e salvataggio FCStd. Corretto l'export da processo nascosto: inizializzazione della scena e ripristino della vista attiva. Per SVG sono ripristinate solo le dichiarazioni namespace effettivamente presenti nel template originale, senza cambiare geometria.

PDF renderizzato e controllato visivamente: viste, quota 100 mm e note leggibili nel foglio. Il cartiglio ISO dimostrativo conserva campi segnaposto e non costituisce una tavola di produzione approvata. Poppler segnala warning `No current point in closepath` su alcuni tracciati dell'export PDF nativo; il rendering e completo, ma la conformita PDF non e certificata. Restano validazione sistematica GD&T, rugosita, saldature, revisioni e tavole complesse.

## FEM

Flusso statico lineare isotropo: materiale esplicito, vincoli, forza direzionata, Gmsh e CalculiX 2.22, import risultati e salvataggio/riapertura. Provenienza persistente di geometria BRep, mesh, materiale, vincoli e carichi; risultati modificati o privi di provenienza non sono esposti come correnti.

Mensola sintetica 100 x 10 x 10 mm, E=210 GPa, nu=0.3, densita=7850 kg/m3, forza trasversale 10 N. Spostamento teorico Euler-Bernoulli 0.019047619 mm:

| Dimensione mesh | Nodi | Spostamento mm | Errore rispetto alla teoria |
| --- | ---: | ---: | ---: |
| 5 mm | 198 | 0.011289155 | 40.73% |
| 2 mm | 1743 | 0.016767268 | 11.97% |
| 1 mm | 10620 | 0.018491286 | 2.92% |

La differenza fra le ultime due mesh e 9.32%: evidenza limitata a questo benchmark, non convergenza generale o certificazione strutturale. Nel test MCP i risultati restano correnti dopo riapertura; il cambio 10 -> 20 N produce stato stale e valore corrente nullo; ripristinando 10 N tornano correnti. Netgen ha API disponibile ma non e collaudato. Contatti, nonlinearita, fatica e modale restano da implementare/validare.

## Errori trovati e conservati

I rapporti intermedi restano in `../outputs/freecad-mcp-phase2-20261029-*` e `../outputs/freecad-mcp-phase2-final-20261029`:
- metadato mancante nello schema MCP di un parametro: corretto;
- fixture con foro che diventava cieco dopo aumento dello spessore: rifiuto corretto del controller; resa associativa la posizione dello sketch;
- pagina PDF non inizializzata e annotazione tagliata: corretti e verificati visivamente;
- SVG nativo con namespace del template omesso: corretto preservando gli URI originali;
- test che pretendeva il fallback di salvataggio anche quando il salvataggio nativo riusciva: corretto;
- chiamata di test con nome parametro errato `properties` anziche `values`: corretta.

La suite FEM CLI conserva e registra l'eventuale fallback di copia ZIP validata in caso di errore Windows sul rename atomico. Nel test GUI MCP il salvataggio nativo e riuscito.

## Output da aprire

Cartella `../outputs/freecad-mcp-phase2-verified-20261029/`:
- `FastenerAssemblyDemo.FCStd`: pacco multiparte associativo;
- `TransmissionDemo.FCStd`: inviluppo e percorso parametrico;
- `LibraryMachine.FCStd`, `commercial-library/`, `machine-bom.csv`: mantenere la cartella completa per i Link;
- `MotionDemo.FCStd`: assieme del test collisioni;
- `EngineeringDemo.FCStd`, `cantilever.pdf`, `cantilever.svg`, `fem/`: tavola e analisi;
- `report.json`: evidenze strutturate.

Questi sono test sintetici con dimensioni note. Non sono un collaudo su una macchina industriale completa, ne un nuovo benchmark del riconoscimento STEP. Il collaudo MCP non usa un LLM e non misura l'abilita di uno specifico modello OpenCode.
