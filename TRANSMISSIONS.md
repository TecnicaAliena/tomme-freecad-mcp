# Trasmissioni: geometria nominale

Il bridge espone `create_shaft`, `create_pulley`, `create_sprocket_envelope`,
`create_transmission_envelope` e `create_open_belt` in
`tomme_freecad_bridge.transmission_ops`.
Le lunghezze e i diametri sono millimetri.

- `create_shaft(doc_name, name, steps)` prende una sequenza di dizionari
  `{length_mm, diameter_mm}` e crea in un Body Part Design un profilo di sketch
  rivoluzionato, con contorno chiuso vincolato orizzontale/verticale e
  coincidente. Le quote `StepLengthN` e `StepDiameterN` governano i vincoli
  assiali e radiali; lo sketch è ancorato all'origine, con l'asse dell'albero
  sull'asse di rivoluzione. Gradini consecutivi dello stesso diametro vengono
  fusi. Non assegna materiali, tolleranze, sedi o verifiche di resistenza.
- `create_pulley(doc_name, name, outer_diameter_mm, face_width_mm,
  bore_diameter_mm, section_name, source="", pitch_diameter_mm=None)` crea
  un cilindro anulare d'ingombro. Il diametro esterno è distinto dal primitivo;
  non vengono modellate gole, flange o denti. Il nome sezione e `source`
  registrano dati dichiarati dall'operatore, non ne certificano l'origine.
- `create_sprocket_envelope(doc_name, name, outer_diameter_mm,
  pitch_diameter_mm, face_width_mm, bore_diameter_mm, tooth_count,
  chain_standard, source)` crea un inviluppo cilindrico privo di dentatura.
  Le proprietà rendono espliciti standard, denti, diametri e larghezza; non è
  un pignone funzionante e non dimostra l'ingranamento con la catena.
- `create_transmission_envelope(doc_name, name, path_points,
  section_width_mm, section_height_mm, source, representation=...)` usa una
  spezzata 3D fornita dall'operatore e una sezione rettangolare costante. La
  lunghezza restituita è la somma dei segmenti rettilinei: gli spigoli non
  sono raccordati o tangenti a pulegge/pignoni. Quindi è solo un inviluppo
  nominale da layout, senza denti, maglie, flessione o cinematica.
- `create_open_belt(doc_name, name, center_distance_mm, pitch_radius1_mm,
  pitch_radius2_mm, section_width_mm, section_height_mm, source,
  transmission_kind="belt")` calcola le due tangenti esterne e gli archi circolari
  esatti sui raggi primitivi, per assi paralleli in XY con centri fissati a
  `(0,0,0)` e `(center_distance_mm,0,0)`. La sezione ha larghezza assiale lungo
  Z e altezza radiale nel piano XY. Percorso e sweep reagiscono a modifiche di
  distanza, raggi e sezione; la lunghezza geometrica viene confrontata con
  `2*sqrt(C²-(r1-r2)²) + r2*2θ + r1*(2π-2θ)`, dove `θ=acos((r1-r2)/C)`.
  Per `transmission_kind="chain"` il percorso è una semplificazione continua
  sui primitivi: non rappresenta poligono dei rulli, maglie o ingranamento.

Le feature hanno dipendenze sketch/pad o sweep e conservano parametri nominali.
I riferimenti di catalogo immessi nei campi `source` non vengono verificati in
rete. Se la provenienza catalogo non è stata verificata, dichiarare tale limite
nella scheda del componente. I controlli geometrici restituiscono validità,
numero solidi, volume e risultato BOP; non dimensionano né certificano il
componente. Il pignone non viene costruito dall'addon gears: ruote dentate a
evolvente non equivalgono a pignoni per catena.

Test FreeCAD: `python -m unittest freecad-mcp.tests.test_transmission_native`
esegue il documento temporaneo con il Python FreeCAD isolato, salva/riapre il
file e prova modifiche e rifiuti degli input non validi, inclusa la feature
open-belt con confronto tra lunghezza analitica e lunghezza del wire.
