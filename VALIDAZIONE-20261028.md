# Validazione estensione bulloneria e harness — 28 ottobre 2026

Ambiente: Windows, FreeCAD 1.1.4, Python del bundle per i test CAD e ambiente
Python 3.12 separato per il server MCP. Processi GUI di test dedicati,
senza collegamento alla GUI FreeCAD dell'utente. Nessuna chiamata LLM nei
test deterministici, nessun uso di execute_python attraverso il gateway.

## Provenienza e comandi

Dipendenze esterne, non incorporate nel pacchetto:

- Fasteners 0.5.67: `fddd07af422b7d3a69098b32333711c5eeae184c`.
- Cables 0.4.1: `9d682762bfb0e8b1e0d636fa5367a583e3e627fd`.
- Commit, repository, licenze e hash dei package.xml in
  `upstream/optional-addons-20261028.json`.

Comandi dalla directory freecad-mcp, usando il suo ambiente host:

```text
.venv\Scripts\python.exe -m unittest discover -s tests
.venv\Scripts\python.exe tests\test_mcp_integration.py ..\outputs\freecad-mcp-release-validation-20261028
.venv\Scripts\python.exe tests\test_machine_mcp_integration.py ..\outputs\freecad-mcp-machine-validation-20261028-e
```

## Esiti verificati

- Suite completa: **70 test passati**, nessun test saltato nell'ambiente
  locale configurato. Il test nativo richiede i rispettivi addon esterni;
  la mancanza di un addon su un altro PC non equivale a un test superato.
- Regressione reale precedente: **64 chiamate MCP passate**. Questa prova
  è stata eseguita durante l'integrazione con catalogo di 211 tool, prima
  dell'aggiunta del controllo BOP dedicato.
- Estensione reale: **29 chiamate MCP passate**, catalogo finale **212 tool**.
  Il rapporto salva schemi dei tool, argomenti, risposte, processo dedicato e
  hash SHA-256 dei sorgenti host/bridge usati. Il catalogo completo non
  dimostra validazione di ogni possibile opzione dei 212 tool.

### Fasteners

- Oggetti nativi FSScrewObject con BaseObject collegato al bordo del pezzo;
  montaggio passante vite/rondella/rondella/dado e montaggio vite/rondella
  su foro cieco dichiarato filettato.
- Misura del foro, profondità e spessori delle feature Fasteners; verifica
  dei contatti, stelo realmente presente nel foro, lunghezza, interferenze
  indesiderate e nominali coerenti. Tolleranze geometriche del montaggio:
  distanza di contatto 0,1 mm, volume comune indesiderato 1e-6 mm³; non sono
  tolleranze produttive prescritte.
- Prova nativa con dado autobloccante DIN985; prova MCP con ISO4032.
  Tutti e quattro i componenti dello stack MCP superano BOPCheck.
- Rifiuti: bordo inesistente, diametri/filettature incoerenti, vite troppo
  corta, washer non supportata, chiavi sconosciute e transazione già aperta.
  Verificati rollback, undo/redo, link in movimento, edit e riapertura.
- Nel test di foro di nocciolo liscio, la vite semplificata compenetra il
  diametro di nocciolo: l'esito è esplicitamente
  `unresolved_thread_geometry_disabled`. Non viene dichiarato un accoppiamento
  elicoidale validato. Presa nominale e gioco sul fondo sono controlli distinti.

### Cables/harness

- WireFlex, ArchCable, ArchCableConnector e CableTerminal sono proxy reali
  del workbench. Collegamento dell'estremità del percorso al terminale tramite
  API upstream, distinta geometrica, edit e salvataggio/riapertura verificati.
- Diametro esterno e isolamento coerenti per la sezione a singolo conduttore;
  il diametro richiesto governa il parametro geometrico effettivo, non un
  campo descrittivo. Dati incompatibili vengono rifiutati.
- Inviluppo meccanico con raggio esplicito di 10 mm e spelatura esplicita
  zero: un solido, validità e **BOPCheck passato anche dopo riapertura** nella
  prova MCP. Il test nativo verifica anche diametro 6 mm, modifica della
  dimensione governante e variazione del volume.
- Raggio minimo: confronto parziale con gli archi misurati; spline e
  transizioni non valutate non ricevono una certificazione di curvatura.
- Verificati rifiuti di punti/sezioni/raggi incoerenti e rollback delle
  proprietà sorgente modificate dalla factory.

## Fallimenti conservati e limiti aperti

I tentativi `freecad-mcp-machine-validation-20261028-a`, `-b`, `-c`, `-d`
restano negli output. Hanno individuato rispettivamente gestione degli errori
del test, transazioni GUI upstream lasciate aperte, BOP del cavo e lettura
di curve non definibili. Gli errori di codice/contratto sono stati corretti.

Il limite geometrico del cavo con spelature **rimane aperto**: il modello con
default upstream di 8 mm contiene tre solidi singolarmente validi/BOP-validi,
ma il compound fallisce BOPCheck con SelfIntersect. I common pairwise hanno
volume zero e topologia irrisolta: non è provato che si tratti soltanto di
un contatto innocuo. Il test nativo conserva anche questo caso negativo;
la riuscita dell'inviluppo senza spelature non lo risolve.

Restano da integrare rondelle seghettate e sistemi antisvitamento non
catalogati; montaggi automatici attraverso più parti/App::Link; aggiornamento
automatico dell'intero pacco dopo variazioni di spessore; fondi conici e sedi
speciali; fasci/ramificazioni e cablaggio multiconduttore, liste pin e routing
con ostacoli/movimento. La distinta harness iniziale non sostituisce la
distinta elettrica o macchina. La copertura generale è in MACCHINE-AUTOMATICHE.md.

## Output da verificare

Percorsi relativi alla radice TommeCAD2:

- `outputs/freecad-mcp-machine-validation-20261028-e/MachineExtensions.FCStd`:
  fixture parametrica, stack passante e harness senza spelature.
- `outputs/freecad-mcp-machine-validation-20261028-e/report.json`:
  prova reale MCP, gate e hash dei sorgenti.
- `outputs/freecad-mcp-fasteners-20261028/native-fasteners-test.json`:
  test nativo dei due montaggi, con variante DIN985 e risultati separati.
- `outputs/freecad-mcp-harness/harness-roundtrip.FCStd` e
  `outputs/freecad-mcp-harness/native-harness-test.json`: casi harness positivi
  e diagnostico con spelature fallito. Non tutti gli oggetti di questo
  documento diagnostico sono candidati accettati.

Aprire con gli addon/versioni configurati, come registrato nel manifest.
La presenza del file o una cache visualizzata non sostituiscono i gate.
