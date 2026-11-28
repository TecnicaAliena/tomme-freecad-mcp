# Qualifica della prima integrazione — 20 ottobre 2026

## Provenienza e ambito

Base: JakobThiessen/FreeCad_MCP_Server, commit
`f1ca258fb1aa4cc60add294cf3b1090157073097`, MIT. Core host e bridge copiati
con licenza e attribuzioni in `upstream/`; componenti di integrazione Tomme
separati. Nessuna fusione di dodici server o copia di implementazioni prive
di licenza accertata. Confronto completo degli snapshot:
`../research/FREECAD-MCP-CONFRONTO-20261020.md`.

Il catalogo espone 199 tool strutturati: 193 del core (l'esecutore libero
Python del core non è esposto), cinque SheetMetal e un catalogo Tomme.
Non ci sono filtri per domini, profili ridotti o esclusioni di strumenti
CAD già implementati. Il conteggio non dimostra completezza di ogni API
FreeCAD o collaudo di ogni combinazione di parametri.

SheetMetal crea vere feature SMBendWall e SMUnfold. Una base piana usa
Sketcher + Pad nativi; lo spessore è governato da una proprietà dello sketch
e da un'espressione sul Pad. Questo evita il ciclo di dipendenza che nasce
collegando il Pad a una proprietà del suo Body contenitore.

## Evidenze attuali

- Setup.ps1 eseguito: ambiente locale, MCP SDK 1.30.0, installazione del
  package host e generazione di opencode.local.json. Lo script ora controlla
  gli exit code dei comandi nativi e non dichiara successo dopo un pip fallito.
- 59 test automatici passati nella suite finale: contratti/bridge/core,
  selezione integrale del catalogo e client Python; la suite include anche
  un test reale SheetMetal in subprocess FreeCAD isolato.
- Test nativo SheetMetal: base completamente vincolata, SMBendWall, proxy e
  solidi, proprietà governanti vive, cambio/ripristino di spessore e lunghezza,
  salvataggio/riapertura, sviluppo SMUnfold che si aggiorna dopo modifica del
  corpo, rifiuti per parametri, facce e riferimenti incompatibili, rollback
  di un errore iniettato dopo la creazione del proxy con ripristino del Tip.
- Test end-to-end: MCP stdio reale → XML-RPC su porta separata → coda GUI →
  FreeCAD 1.1.4. Catalogo integrale, documenti nuovi, sketch DoF=0 senza Block,
  volume analitico, modifica di una quota, undo/redo, tre componenti e due
  giunti Fixed più Grounded, DoF=0, solver che ripristina una posizione
  perturbata, assenza di interferenze nelle tre coppie, base/piega/sviluppo
  lamiera, rifiuti senza mutazioni, esportazione STEP, FCStd riaperto con
  proxy vivi e nuova risoluzione dell'assieme.
- Il CLI OpenCode reale ha mostrato `tomme-freecad connected`. Non è stato
  chiamato alcun modello OpenCode remoto per tale controllo.

Report finali nel repository ospitante (non inclusi nello ZIP portabile):

- `outputs/freecad-mcp-tests-release-20261020.log`
- `outputs/freecad-mcp-sheetmetal-20261020/native-sheetmetal-test.json`
- `outputs/freecad-mcp-release-validation-20261020/report.json`

I rapporti MCP contengono schemi esposti, argomenti, risposte, tempi,
gates, identificazione del processo dedicato e hash dei moduli usati.
I processi di prova vengono chiusi solo tramite il PID creato dal test;
la GUI e i documenti dell'utente non vengono utilizzati.

## Correzioni e limiti ancora aperti

Sono stati corretti nella qualifica: root della macro bootstrap, inclusione
del core nel package Python installabile, quota di spessore inizialmente
indipendente/ciclica, ripristino del Tip dopo rollback, schema della
convenzione K-factor e descrizioni/unità mancanti in due parametri MCP.
I log dei tentativi falliti rimangono nei rispettivi output di prova.

Non è completato il collaudo di ogni variante dei 199 tool. Le funzioni
SheetMetal aggiuntive (fold, relief, junction e altre) restano da integrare;
non sono oscurate da un profilo. Draft e TechDraw sono nel catalogo del core,
ma non hanno ancora una nuova prova end-to-end estesa in questo progetto.
FEM è una fase futura a bassa priorità, come richiesto. Non sono stati
validati deployment su macchina blindata, versioni diverse o rollback di
operazioni di file; il timeout client non garantisce cancellazione di una
operazione CAD già in corso. Loopback non è autenticazione né sandbox.

Un pacchetto portabile non prova l'installazione su un secondo PC: occorre
eseguire i test di accettazione anche sulla macchina della dimostrazione.
Il flusso agenziale libero dipende dall'LLM configurato e non viene
equiparato ai test deterministici registrati qui.
# Estensione macchine automatiche, 28 ottobre 2026

Il catalogo corrente comprende 212 tool strutturati: ai 199 precedenti sono
aggiunti quattro comandi Fasteners, otto comandi harness e un controllo
geometrico con BOPCheck separato. Questo numero descrive la registrazione,
non una garanzia di copertura completa dei workbench.

Le dipendenze esterne e le versioni sono tracciate in
`upstream/optional-addons-20261028.json`. Funzioni e limiti sono descritti in
`MACCHINE-AUTOMATICHE.md`, `FASTENERS.md`, `HARNESS.md` e `RONDELLE-SICUREZZA.md`.
I risultati storici precedenti rimangono relativi alla release precedente.
Gli esiti finali dell'estensione sono nel rapporto `VALIDAZIONE-20261028.md`.
