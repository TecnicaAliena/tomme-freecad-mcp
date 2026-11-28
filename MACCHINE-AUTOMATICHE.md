# Copertura MCP per progettazione meccanica di macchine automatiche

Valutazione del 28 ottobre 2026. L'inventario deriva dal codice locale;
registrazione, integrazione nel workbench e validazione di un caso reale
sono stati distinti. Nessuna esclusione di workbench dal catalogo per profilo.

## Funzioni disponibili prima di questa estensione

- Sketcher: geometrie, asole, raccordi, riferimenti esterni, vincoli geometrici
  e dimensionali, modifica dei vincoli e interrogazione del solver.
- PartDesign/Part: pad, tasche, fori anche filettati, rivoluzioni, sweep/loft,
  smussi/raccordi, ripetizioni, datum, booleane e controlli geometrici.
- Assembly: componenti App::Link, grounding e giunti fixed, revolute,
  cylindrical, slider e ball, solver/ispezione e interferenze statiche.
- SheetMetal: base piana, SMBendWall nativo, ispezione e SMUnfold ufficiale.
- Draft e TechDraw: elementi/array, pagine, proiezioni, sezioni, dettagli,
  quote, annotazioni, esportazione. Questi comandi esistono ma non equivalgono
  a una messa in tavola completa automaticamente validata.
- Documenti, dipendenze, spreadsheet/espressioni, import/export e API Python
  esterna che usa lo stesso bridge del MCP.

Le verifiche di release precedenti sono descritte in VALIDAZIONE.md; non
estenderne automaticamente gli esiti ai nuovi strumenti.

## Bulloneria: integrazione richiesta

Backend scelto: [Fasteners Workbench](https://github.com/shaise/FreeCAD_FastenersWB).
L'addon crea oggetti parametrici e può collegarne posizione e orientamento a
un bordo circolare, con offset e inversione. Non sostituire tali oggetti con
solidi di vite disegnati a mano.

Comandi dedicati registrati nel gateway:

- `fasteners_capabilities`: disponibilità reale del workbench.
- `fasteners_catalog`: standard e opzioni del workbench, contratto del montaggio.
- `fasteners_mount_stack`: vite, rondella lato testa, rondella lato dado e dado.
- `fasteners_mount_threaded_hole`: vite e rondella su foro filettato.

Selezionare i tipi effettivamente supportati dal catalogo, compresi dadi
autobloccanti e rondelle dentellate/di sicurezza ove disponibili. Un tipo
non presente va dichiarato non disponibile; non sostituirlo silenziosamente.
Nel checkout Fasteners 0.5.67 verificato, i dadi autobloccanti includono
DIN985 e varie serie ISO; DIN6797, DIN6798 e DIN127 non sono registrati.
Le rondelle seghettate e i sistemi a cuneo richiedono quindi un'integrazione
ulteriore con dati/modelli del produttore, non sono già implementati.
Una rondella rappresentata nel CAD non certifica l'efficacia antisvitamento.
Le specifiche di resistenza, precarico/coppia, riuso del dado e compatibilità
di superficie richiedono dati del componente e del collegamento.

Verificare riferimenti, nominale, lunghezza, pacco serrato, presa utile del
filetto e fondo del foro. Tenere separati interferenze geometriche, contatti
previsti, filetti semplificati e verifica del giunto. Nessuna scelta di
diametro/filettatura basata soltanto su somiglianza visiva.

## Harness elettrico

Backend scelto: [Cables](https://github.com/sargo-devel/Cables), che supporta
percorsi WireFlex, cavi parametrici e connettori/terminali. L'upstream dichiara
lo stato alpha: versioni e roundtrip devono essere verificati, non presunti.
Licenza del codice LGPLv3; librerie di modelli upstream CC BY 4.0.

Il dominio `harness` è destinato al cablaggio fisico: percorso, ingombro,
lunghezza, attacchi e distinta. Non costituisce un CAD elettrico completo.
Non determina automaticamente sezioni elettriche, protezioni, EMC, pinout,
separazioni normative o conformità della macchina.

Primo livello: creazione/ispezione di percorsi e cavi nativi, connettori
geometrici personalizzati, distinta. Devono essere espliciti sezione del
conduttore, diametro reale del cavo, raggi minimi, estremità e sovralunghezze
quando richiesti. Esporre e correggere eventuali default del workbench;
non presentarli come specifica del produttore.

## Lacune per un flusso completo di macchina

| Area | Copertura attuale | Da completare e validare |
|---|---|---|
| Bulloneria | Stack multiparte su occorrenze, pattern espliciti, aggiornamento associativo e BOM | Riconoscimento automatico pattern, precarico e accesso utensile |
| Harness | Estensione Cables di questa revisione | Connessioni persistenti pin-to-pin, fasci ramificati, fermacavi, canaline, catene portacavi, instradamento attorno a ostacoli, raggi minimi e movimenti dell'assieme, liste fili e taglio |
| Carpenteria saldata | Geometria ottenibile con Part/PartDesign | Comandi dedicati profili/tubolari, taglio/giunzioni, cordoni e simboli, distinta di taglio e lavorazioni dopo saldatura |
| SheetMetal | Base, pareti piegate e sviluppo | Piegatura su linea, junction, relief, orli e varianti del workbench; gestione multispessore per componenti distinti; DXF di produzione e parametri officina |
| Assembly/cinematica | Giunti nativi, collisioni statiche e campionamento del moto con ripristino | Relazioni di trasmissione, camme, sequenze/corse, collisioni continue e inviluppi completi, configurazioni e analisi di singolarità |
| Trasmissioni | Alberi a gradini parametrici, inviluppi pulegge/pignoni, percorso a tangenti di cinghie/catene | Cave/linguette, cuscinetti dedicati, dentatura/gole effettive e dimensionamento/tensionamento |
| Libreria commerciale | Catalogo persistente STEP/FCStd con revisione, metadati, hash e riuso tramite Link | Acquisizione automatica fornitori, verifica codici ordinabili e consegna portabile dipendenze |
| Distinte | BOM macchina per occorrenza, commerciali e fissaggi raggruppati, CSV con gate di integrita | Classificazione produttiva completa e consegna dipendenze |
| Disegni | Tre viste native, quote esplicite, annotazione BOM, export PDF/SVG verificati | Flusso verificato per tolleranze geometriche, accoppiamenti, rugosità, saldature, forature/filetti e cartigli/revisioni; evitare quote automatiche prive di funzione |
| Verifica meccanica | Misure, BOP/volume/interferenze disponibili | Calcoli tracciati di giunti, alberi, guide e trasmissioni; masse/inerzie con materiali documentati; tolleranze accumulate |
| FEM | Statico lineare isotropo, Gmsh/CalculiX, controllo provenienza risultati | Contatti, non linearita, fatica e modale |
| Affidabilità trasversale | Queue GUI, allowlist RPC, rollback di varie operazioni | Provenienza/versioni di tutti gli addon, undo/redo multioggetto, dipendenze esterne portabili, test d'errore e riapertura per ogni nuova funzione |

Queste sono lacune di implementazione o validazione, non funzionalità
deliberatamente nascoste. La revisione 0.3 affronta fissaggi, trasmissioni,
gestione macchina e tavole/FEM; i limiti residui sono indicati in tabella.

## Installazione degli addon nel processo isolato

Gli addon esterni non vengono inglobati nello ZIP né installati silenziosamente
nel profilo FreeCAD dell'utente. Installarli tramite Addon Manager oppure
predisporre checkout locali delle versioni verificate. Configurare il pacchetto:

```text
python configure_addons.py --fasteners "C:\percorso\Fasteners" --cables "C:\percorso\Cables"
```

Il file locale `config/addons.json` registra i percorsi; non viene distribuito.
Sono alternativamente disponibili `TOMME_FASTENERS_PATH` e `TOMME_CABLES_PATH`.
Il bootstrap cerca anche le installazioni convenzionali in AppData/FreeCAD/Mod.
Riavviare soltanto l'istanza dedicata del bridge dopo la configurazione.
Le dipendenze Python/CAD rimangono nell'ambiente FreeCAD isolato.

L'esito effettivo dei test di questa estensione va riportato nel rapporto
di validazione insieme ai commit degli addon e ai file dimostrativi.
