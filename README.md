# TommeCAD FreeCAD MCP

Windows-first MCP for machine design in FreeCAD, with a portable OpenCode setup.
The native workflows include associative bolted joints across assembly links,
sheet metal, cable routing, sampled joint collision checks, revisioned component
reuse and BOM, TechDraw, and static FEM with result provenance.
See the [232-tool catalog](TOOL-CATALOG.md), the [comparison with other FreeCAD MCP servers](CONFRONTO-MCP-FREECAD.md),
and the [installation and upgrade guide](AGGIORNAMENTO-OPENCODE.md) (Italian).

On Windows with Python 3.12 and FreeCAD 1.1.4, extract the release ZIP and run
`Setup.cmd`, `Start-FreeCAD.cmd`, and `Start-OpenCode.cmd` in that order.
The release keeps optional FreeCAD workbenches as external dependencies.
Use the bridge with trusted local clients. The 0.3.1 transport checks local
Host and XML media type and rejects browser-origin requests. The loopback
bridge has no per-client authentication.

Pacchetto portabile per usare il catalogo strutturato completo di un server MCP locale con FreeCAD 1.1.4 in un processo GUI dedicato. La base MCP server e il bridge FreeCAD derivano dal progetto MIT JakobThiessen/FreeCad_MCP_Server, revisionato a `f1ca258fb1aa4cc60add294cf3b1090157073097`; attribuzione, licenza e README upstream sono in `upstream/`. Il namespace host è `tomme_freecad_mcp`; il bridge resta separato nel processo FreeCAD.

## Setup

Prerequisiti: Windows, Python 3.12, FreeCAD 1.1.4 e PowerShell. Dalla directory del pacchetto eseguire:

```powershell
.\Setup.cmd
```

Lo script crea l'unico ambiente virtuale host `.venv`, installa il pacchetto e MCP SDK 1.30.0 e genera `opencode.local.json` con percorsi assoluti locali e `TOMME_MCP_PROFILE=all`. Questa configurazione serve al client OpenCode locale. Per OpenCode online, installare il pacchetto sul computer che esegue FreeCAD e configurare lì un trasporto stdio locale accessibile al client; il pacchetto non espone un endpoint internet.

Per la sequenza completa usare `Setup.cmd`, `Start-FreeCAD.cmd` e `Start-OpenCode.cmd`: i launcher CMD evitano i profili e le restrizioni sugli script PowerShell, senza modificare le execution policy. Le varianti PowerShell restano disponibili. La procedura dettagliata è in [DEMO-OPENCODE.md](DEMO-OPENCODE.md).

Avviare il bridge dedicato con `Start-FreeCAD.ps1`. Per la postazione locale modificare il parametro `-FreeCAD` se il percorso differisce. Avvio nascosto usa macro e directory `Mod/FreeCADPythonIsolation` incluse: non attacca la GUI dell'utente. SheetMetal si configura con `TOMME_SHEETMETAL_PATH` oppure usando un'installazione locale compatibile del workbench. L'addon SheetMetal resta esterno perché ha licenza LGPL distinta. La porta RPC predefinita è 9987; può essere cambiata con `TOMME_FREECAD_PORT` prima dell'avvio. Il bridge vincola RPC a loopback. Il raw Python è disabilitato.

Il timeout in `opencode.local.json` riguarda la negoziazione/discovery MCP; non è un limite di completamento dei job CAD. La configurazione usa sempre il catalogo completo: **232 strumenti strutturati**, inclusi fissaggi multiparte, trasmissioni, libreria/BOM, collisioni campionate e FEM statico. I profili ridotti sono stati rimossi anche dal codice. Il catalogo completo non equivale alla validazione di ogni strumento o workbench.

Per bulloneria e cablaggi leggere [FASTENERS.md](FASTENERS.md) e [HARNESS.md](HARNESS.md).
Gli addon restano dipendenze esterne: percorsi configurabili con `configure_addons.py`,
versioni verificate nel manifest `upstream/optional-addons-20261028.json`.
La copertura per macchine automatiche e le lacune sono in
[MACCHINE-AUTOMATICHE.md](MACCHINE-AUTOMATICHE.md). Rondelle dentellate e sistemi
antisvitamento non ancora presenti nel catalogo sono distinti in
[RONDELLE-SICUREZZA.md](RONDELLE-SICUREZZA.md).

## Stato e limiti

È un prototipo d'integrazione, non una validazione completa del catalogo upstream. Assembly usa le funzioni upstream; Draft e TechDraw sono presenti. FEM include il flusso statico lineare documentato e verificato in ENGINEERING.md. SheetMetal include base con spessore governante, parete piegata nativa SMBendWall, ispezione e sviluppo parametrico ufficiale SMUnfold con K-factor esplicito. Restano da integrare le altre operazioni del workbench, fra cui fold, junction, relief e altre varianti: sono lacune di implementazione, non filtri del catalogo. Le operazioni disponibili non attestano validità produttiva. I risultati geometrici richiedono verifiche per documento e non sostituiscono BOPCheck o una valutazione d'intento.

Per la dimostrazione visibile usare `Start-FreeCAD.ps1 -ShowWindow`. La guida è in [DEMO-OPENCODE.md](DEMO-OPENCODE.md), lo stato verificato in [VALIDAZIONE.md](VALIDAZIONE.md). È disponibile anche `tomme_freecad_mcp.client.FreeCADClient`, API Python che usa gli stessi moduli e la stessa coda GUI del server MCP, senza caricare DLL CAD nel Python esterno.

I test upstream copiati in `tests/` assumono la struttura del pacchetto locale. Eseguire `python -m unittest discover -s tests` nell'ambiente host. Per creare uno ZIP estraibile senza venv, cache o output usare `python package_build.py`.

## Estensione progettazione macchina 0.3

Vedere [validazione](VALIDAZIONE-20261029.md), [fissaggi multiparte](FASTENERS-ASSEMBLY.md), [trasmissioni](TRANSMISSIONS.md), [libreria e collisioni](LIBRARY-MOTION.md) e [tavole/FEM](ENGINEERING.md). Gli esempi sintetici verificano i contratti implementati; non attestano copertura completa di tutti i casi industriali.

Per aggiornare una postazione con OpenCode gia installato seguire [AGGIORNAMENTO-OPENCODE.md](AGGIORNAMENTO-OPENCODE.md): backup, estrazione, setup, recupero delle personalizzazioni e verifica del collegamento.
