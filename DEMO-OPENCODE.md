# Demo su un altro PC Windows con Internet

Questo pacchetto si estrae in una cartella indipendente da TommeCAD2.
Il riconoscitore STEP e i modelli aziendali non sono inclusi.
Richiede FreeCAD 1.1.x (verificato 1.1.4), Python 3.12, OpenCode e, per la
lamiera, il workbench ufficiale SheetMetal compatibile installato in FreeCAD.

## Preparazione da CMD (percorso consigliato)

1. Estrarre `tomme-freecad-mcp.zip` in una cartella scelta sul PC.
2. Aprire **Prompt dei comandi** (CMD) nella cartella estratta ed eseguire:

```bat
Setup.cmd
```

Lo script usa `%LOCALAPPDATA%\Programs\Python\Python312\python.exe` oppure
`py -3.12`, crea `.venv`, installa il pacchetto e scrive
`opencode.local.json`. Se vuoi controllare il piano senza modifiche:
`Setup.cmd --dry-run`. In caso di errore, il codice di uscita viene restituito
al prompt.

3. Se SheetMetal è installato in una cartella non rilevata automaticamente,
impostare il percorso nella stessa finestra CMD prima di avviare FreeCAD:

```bat
set TOMME_SHEETMETAL_PATH=C:\percorso\Mod\SheetMetal
```

In alternativa, impostare `config\sheetmetal.json` con il percorso assoluto, per
esempio `{"path":"C:/percorso/Mod/SheetMetal"}`. Non occorre copiare il runtime
Python di FreeCAD né modificare il PATH globale.

## Avvio e collegamento da CMD

Nella stessa finestra CMD:

```bat
Start-FreeCAD.cmd
Start-OpenCode.cmd
```

FreeCAD si avvia in una nuova finestra visibile, dedicata a questo bridge, con
profilo e file di configurazione separati. Per un'installazione non standard:

```bat
Start-FreeCAD.cmd --freecad "D:\Apps\FreeCAD 1.1\bin\freecad.exe"
```

`Start-FreeCAD.cmd --dry-run` mostra il comando senza avviare FreeCAD. La porta
predefinita è 9987. Se è occupata, il launcher mostra un errore e non avvia né
termina processi. Ogni avvio crea una directory distinta sotto
`profile\interactive-*`; il file `ready.json` in quella directory riporta
esito, versione, PID e porta del bridge. Verificare il file dopo che FreeCAD ha
completato l'avvio.

La configurazione generata abilita **l'intero catalogo CAD strutturato**. Non
sceglie il modello OpenCode e non contiene credenziali: usare il modello già
configurato sulla postazione. `Start-OpenCode.cmd` seleziona il file locale
`opencode.local.json` solo per il processo avviato dal launcher. Il setup non
cambia la policy di esecuzione PowerShell.

### Alternativa PowerShell

Se la policy locale consente l'esecuzione degli script, è possibile usare i
launcher PowerShell già inclusi:

```powershell
.\Setup.ps1
$env:TOMME_SHEETMETAL_PATH = 'C:\percorso\Mod\SheetMetal'
.\Start-FreeCAD.ps1 -ShowWindow
.\Start-OpenCode.cmd
```

Se PowerShell blocca gli script, usare la sequenza CMD precedente; non è
necessario modificare la policy.

## Esempi di richieste per l'agente

- «Controlla le capacità FreeCAD e SheetMetal. Crea un documento nuovo,
  uno sketch rettangolare 50×30 mm con vincoli geometrici e quote governanti,
  un Pad da 5 mm. Misura volume e stato del solver. Modifica la larghezza
  a 60 mm e verifica la variazione; prova undo e redo.»
- «Crea una base lamiera 50×40×2 mm. Cerca sul solido il bordo rettilineo da
  50 mm, crea una parete piegata a 90°, raggio interno 2 mm, lunghezza 15 mm.
  Verifica che sia SMBendWall. Crea lo sviluppo con K-factor 0,4 ANSI, scelto
  solo per questa dimostrazione. Salva e riapri, controlla proxy e solidi.»
- «Crea tre componenti in un documento nuovo. Inseriscili in Assembly nativo,
  fissa il primo e applica due giunti Fixed agli altri. Sposta deliberatamente
  un componente, risolvi e verifica il ripristino. Controlla interferenze,
  salva e riapri, ripeti la risoluzione.»

L'agente deve usare i nomi restituiti dai tool e riferimenti geometrici
aggiornati. Non deve inventare indici EdgeN/FaceN o usare Block come
sostituto dei vincoli richiesti. I valori produttivi delle demo non sono
prescrizioni per pezzi reali.

## Utilizzo senza MCP, da Python

```python
from tomme_freecad_mcp.client import FreeCADClient

cad = FreeCADClient(port=9987)
cad.operation('core', 'create_document', name='PythonDemo')
base = cad.create_sheet_base('PythonDemo', 50, 40, 2)
print(base)
```

Questa API usa le funzioni del bridge, i cui nomi possono differire dagli
alias MCP. Non esegue FreeCAD nel processo Python esterno.

## Confini della consegna

La connessione, i contratti, i file CAD e i test deterministici sono
riproducibili; non è stato misurato qui il tasso di successo di uno specifico
LLM su richieste libere. Non si installa un nuovo addon nella GUI personale,
non si espone RPC in rete e non si crea un repository pubblico.
