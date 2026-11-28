# Libreria, distinta e verifiche di movimento

## Libreria commerciale persistente

`library_register_step` acquisisce un file STEP identificato da produttore,
codice, configurazione, ID interno e revisione. Conserva una copia originale,
hash SHA-256, metadati tecnici con origine dichiarata e un documento FreeCAD
con struttura importata. Esegue validità/BOP, salvataggio e riapertura prima
di accettare una revisione per il riuso geometrico. Se un solido/compound
fallisce i gate, viene comunque archiviato con stato `archived_geometry_needs_review`
e `accepted=false`; il normale inserimento in assieme lo rifiuta. In particolare
un assieme commerciale con interferenze/contatti tra solidi può richiedere
revisione: un BOP fallito sul compound non viene trasformato in un esito passato
perché i solidi singoli sono validi. Non ricostruisce la storia del componente
commerciale: il solido importato è intenzionale per questa applicazione.

Ogni revisione contiene `originali/source.step` (oppure `.stp`), `model.FCStd`
e `component.json`. Una revisione già presente non viene sovrascritta.
`library_search` ricerca i metadati locali, `library_inspect` controlla gli
hash. Le specifiche assenti dal catalogo non vengono ricavate dalla sola
forma: ogni dato fornito deve avere `value`, `unit`, `origin`; i dati dichiarati
del produttore richiedono anche `source`. Le misure dell'importazione sono
conservate separatamente. Le unità originali dell'header STEP non sono ancora
interpretate esplicitamente; le misure restituite sono quelle normalizzate
in millimetri da FreeCAD.

`library_insert_component` usa App::Link dalla revisione esatta. Il documento
destinatario va prima salvato: FreeCAD richiede un proprietario persistente
per i link esterni. Gli hash dei file e la geometria/metadati del master
aperto vengono controllati prima dell'inserimento. Una modifica in memoria
al master non viene accettata come se appartenesse alla revisione originale.

La libreria non scarica ancora autonomamente dai configuratori dei fornitori,
non deduce codici ordinabili e non dispone ancora di anteprime o di un
gestore di allegati/datasheet: le fonti possono essere registrate nei dati.
L'acquisizione via web resta un passaggio distinto. Per spostare il progetto
occorre conservare anche le dipendenze FCStd della libreria; non è ancora
implementato un esportatore automatico di bundle che riscriva tutti i link.

## Distinta unificata per occorrenze

`machine_bom(doc_name, root_name, output_path=None)` percorre il sottoassieme
selezionato. Conta ogni occorrenza dei Link, non le feature storiche del Body.
Un componente commerciale marcato `MachineBOMAtomic` è una voce anche se il
suo STEP contiene più solidi. I componenti acquistati sono raggruppati per
ID/revisione/configurazione; i Fasteners per standard, nominale, lunghezza e
attributi materiali/finitura/classe quando presenti. Gli altri particolari
sono identificati dal documento e oggetto sorgente; classificazioni mancanti
restano esplicite. I dati mancanti non vengono sostituiti con quelli di un
fornitore preferito.

Un Link irrisolto o un componente fisico privo di geometria viene riportato
come `unresolved`; blocca l'esportazione CSV di una distinta completa.
La distinta non equivale a un ordine di acquisto verificato né a una distinta
di saldatura/taglio. I documenti sorgente degli oggetti interni non salvati
hanno un'identità provvisoria da stabilizzare prima della consegna.

## Collisioni lungo un movimento

`assembly_check_joint_sweep` varia Offset1 di un giunto nativo, risolve
l'assieme a ciascun campione e misura distanze/intersezioni dei componenti
in coordinate globali, inclusi assiemi annidati e ruotati. Campiona entrambi
gli estremi e restituisce tutti i casi intermedi, passo di traslazione e
passi angolari. Le coppie dichiarate attese restano nel rapporto anche quando
non vengono classificate come interferenze inattese.

Il controllo ripristina giunto e posizioni dei componenti e confronta gli
hash BRep delle geometrie sorgente. Un errore di solver o di ripristino
invalida il risultato. Le interpolazioni di posizione e angoli Euler sono
esplicite; non si tratta di integrazione dinamica di motori/attuatori e non
certifica assenza di collisioni tra i campioni. L'offset del riferimento
del giunto è il parametro pilotato; non va confuso con la corsa di un motore
cinematico o con la simulazione fisica di un grado di libertà libero.

Il test nativo usa un assieme ruotato/traslato: gli estremi del percorso sono
liberi, mentre il campione centrale interseca l'ostacolo per 8 mm³. Verifica
anche una corsa libera, rifiuti e ripristino dello stato.
