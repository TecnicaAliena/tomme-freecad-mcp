# Aggiornamento su una macchina con OpenCode gia installato

Pacchetto TommeCAD FreeCAD MCP 0.3.1 — 28 novembre 2026.
Catalogo completo: 232 strumenti. Questa consegna include i nuovi flussi di
fissaggi multiparte, trasmissioni, libreria/BOM, collisioni e tavole/FEM.
Non include ancora le tabelle dimensionali di catene ISO, guide, cinghie
RPP/AT, linguette e cave: vedere TRANSMISSIONS.md e VALIDAZIONE-20261029.md.

## 1. Preparazione e copia di sicurezza

Salvare i documenti e chiudere OpenCode e l'istanza FreeCAD dedicata al vecchio
bridge. Il bridge deve essere riavviato: aggiornare solo il server MCP lascia
in memoria i vecchi moduli CAD. Non terminare indiscriminatamente altri
processi FreeCAD.

Copiare l'intera vecchia cartella in una directory di backup separata, senza
rinominare o spostare l'installazione attiva. Conservare soprattutto:

- `opencode.local.json` e ogni configurazione OpenCode personalizzata;
- `config/addons.json`, `config/sheetmetal.json` e variabili di ambiente usate;
- documenti, librerie commerciali e dipendenze esterne dei Link.

La copia di `.venv` serve solo al ripristino nello stesso percorso originale:
gli ambienti virtuali non sono portabili tra cartelle o computer.

## 2. Estrazione

Lo ZIP contiene una cartella `tomme-freecad-mcp`. Copiarne **il contenuto**
nella precedente directory del pacchetto, confermando la sostituzione dei file.
Non creare per errore una cartella annidata `tomme-freecad-mcp/tomme-freecad-mcp`.
Nella directory finale devono trovarsi direttamente `Setup.cmd`,
`Start-FreeCAD.cmd`, `Start-OpenCode.cmd`, `src` e `addon`.

Lo ZIP non contiene `.venv`, `config/addons.json`, `config/sheetmetal.json`,
`opencode.local.json`, modelli o credenziali: l'estrazione non li sostituisce.
Se si sceglie una nuova directory, non copiarvi il vecchio `.venv`; eseguire
il setup e correggere tutti i percorsi assoluti dei collegamenti OpenCode.

## 3. Aggiornamento dell'ambiente host

Prerequisiti: Windows, Python **3.12**, FreeCAD **1.1.4** (versione collaudata),
OpenCode gia funzionante e connessione Internet per le dipendenze Python.
Non usare il Python incorporato in FreeCAD per questo setup.

Aprire un **Prompt dei comandi (cmd)** nella directory del pacchetto:

```bat
Setup.cmd
```

Il setup riusa `.venv` se presente, installa il pacchetto aggiornato e
**rigenera `opencode.local.json`** con percorsi della macchina corrente,
porta 9987 e catalogo `all`. Il backup del punto 1 conserva eventuali modifiche.
Non serve reinstallare OpenCode o cambiare la policy PowerShell.

Se il precedente `opencode.local.json` conteneva provider, modelli, altri MCP
o istruzioni personali, reinserire quelle sezioni nel file appena generato.
Non ripristinare alla cieca la vecchia voce `mcp.tomme-freecad`: mantenerne
il nuovo comando e `PYTHONPATH`. Se si usa una configurazione OpenCode esterna,
aggiornarne solo questa voce prendendola dal nuovo file generato; evitare
due connessioni contemporanee allo stesso server.

Una porta personalizzata va impostata sia nel launcher, sia nella voce
`environment.TOMME_FREECAD_PORT` del nuovo `opencode.local.json`.

## 4. Addon esterni

Gli addon non sono inclusi nello ZIP. Le installazioni locali gia presenti
possono essere riutilizzate: verificare che i percorsi in `config` puntino a
questa macchina, non al computer di origine. Versioni collaudate e licenze:
`upstream/optional-addons-20261028.json`.

- **Fasteners**: richiesto per bulloneria e controller multiparte.
- **Cables**: richiesto per i comandi harness.
- **SheetMetal**: richiesto per i comandi lamiera.
- **Gmsh e CalculiX**: richiesti per mesh e soluzione FEM; controllare la
  disponibilita con `engineering_capabilities`.

Se necessario registrare i percorsi effettivi, sostituendo gli esempi:

```bat
.venv\Scripts\python.exe configure_addons.py --fasteners "C:\percorso\Fasteners" --cables "C:\percorso\Cables"
```

Per SheetMetal conservare `config/sheetmetal.json` oppure, nello stesso
Prompt da cui si avvia FreeCAD:

```bat
set "TOMME_SHEETMETAL_PATH=C:\percorso\SheetMetal"
```

Riavviare il bridge dopo aver corretto percorsi o installato addon.

## 5. Avvio

Nel Prompt del pacchetto:

```bat
Start-FreeCAD.cmd
```

Se FreeCAD non viene trovato:

```bat
Start-FreeCAD.cmd --freecad "C:\percorso\FreeCAD 1.1\bin\FreeCAD.exe"
```

Attendere il caricamento della nuova istanza dedicata. Il launcher stampa il
percorso `ready_file`: il relativo JSON deve riportare `status: ready`.
Quindi avviare:

```bat
Start-OpenCode.cmd
```

Questo launcher seleziona `opencode.local.json`. Se la porta 9987 risulta
occupata, verificare che non sia rimasto attivo il vecchio bridge: non
riutilizzarlo per collaudare l'aggiornamento e non terminare processi a caso.

## 6. Controllo in OpenCode

Inviare questo prompt:

> Verifica la connessione tomme-freecad. Chiama tomme_capabilities ed
> engineering_capabilities, riporta il numero degli strumenti e gli addon
> disponibili. Controlla che esistano fasteners_mount_pattern,
> transmission_create_shaft, library_register_step, machine_bom,
> assembly_check_joint_sweep e fem_inspect_static_results. Poi crea un nuovo
> documento TestAggiornamento con un parallelepipedo 40 x 30 x 10 mm e
> verifica che il suo volume sia 12000 mm3. Non modificare documenti esistenti.

Attesi: **232 strumenti**, connessione funzionante e volume **12000 mm3**.
Un addon mancante non significa necessariamente mancata connessione MCP:
le funzioni che ne dipendono richiedono la sua installazione/configurazione.
L'effettiva riuscita del test sulla seconda macchina va verificata li;
i test eseguiti sulla macchina di sviluppo sono in VALIDAZIONE-20261029.md.

## 7. Ripristino

Chiudere OpenCode e il nuovo bridge dopo aver salvato i documenti. Spostare
l'installazione aggiornata in una cartella separata; ricopiare il backup
completo **nel percorso originale**, con configurazione e `.venv` originali.
Riavviare i vecchi launcher. Conservare separatamente i nuovi documenti:
il rollback del software non converte automaticamente i modelli.
