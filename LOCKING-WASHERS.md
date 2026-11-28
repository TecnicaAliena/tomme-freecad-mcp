# Toothed washers and locking systems

This 28 October 2026 review documents washer catalog coverage and supplier data for the FreeCAD bridge. Catalog dimensions describe specific products. Joint compatibility and application qualification require separate engineering checks.

## Native Fasteners coverage

Fasteners Workbench 0.5.67 at commit `fddd07af422b7d3a69098b32333711c5eeae184c` did not register DIN 6797, DIN 6798 or DIN 127. `FastenersCmd.py` provides `FSWasherObject`, derived from `FSScrewObject`, for registered types. `ScrewMaker.py` registers plain washers and families such as DIN 6319 and DIN 6340. The local test verifies that the toothed washer list is empty and rejects DIN 6797 as unsupported. The inspected local addon checkouts did not contain another native proxy for these families. [Fasteners catalogue documentation](https://github.com/FreeCAD/FreeCAD-documentation/blob/main/wiki/Fasteners_Workbench.md) · [Fasteners upstream](https://github.com/shaise/FreeCAD_FastenersWB) · [Tested dependency manifest](upstream/optional-addons-20261028.json)

## Verified Würth article data

All dimensions are in millimetres. The figures are transcribed from supplier product pages. No STEP file was downloaded, inspected for geometry, or checked for redistribution rights during the review.

| Type | Würth article and material | Published dimensions | Use in the bridge |
| --- | --- | --- | --- |
| DIN 6797 Form A external tooth washer, M5 | 04235, A2K zinc-plated steel | d1 5.3, d2 10, height 1.2, thickness 0.6 | Legacy geometry or documentation. [Article 04235](https://eshop.wuerth.de/Zahnscheibe-aussengezahnt-Form-A-DIN-6797-Stahl-verzinkt-blau-passiviert-A2K-SHB-ZA-DIN6797-A-A2K-D53/04235.sku/de/DE/EUR/) |
| DIN 6798 Form A external tooth washer, M5 | 0432253, A4 stainless steel | d1 5.3, d2 10, height 1.8, thickness 0.6 | Legacy geometry or documentation. [Article 0432253](https://eshop.wuerth.de/Faecherscheibe-aussengezahnt-Form-A-DIN-6798-Edelstahl-A4-Aussengezahnt-SHB-FAECH-DIN6798-A4-A-D53/0432253.sku/de/DE/EUR/) |
| DIN 127 Form A split spring washer, M5 | 044705, A2 stainless steel | d1 5.1, d2 9.2, height 2.7, thickness 1.2, width 1.8 | Legacy geometry or documentation. [Article 044705](https://eshop.wuerth.de/Federring-mit-rechteckigem-Querschnitt-Form-A-DIN-127-Edelstahl-A2-blank-RG-FED-DIN127-A-A2-D51/044705.sku/de/DE/EUR/) |
| Nord-Lock NLss wedge-locking pair, M5 | 463982925, A4 stainless steel | d1 5.4, d2 9, h1 2.2 for the pair | Model the two discs as a matched assembly with cams facing each other. [Article 463982925](https://eshop.wuerth.de/Keilsicherungsscheibe-schmale-Form-NLss-Nord-Lock-SHB-KEILSI-NLSS-A4-5/463982925.sku/de/DE/EUR/) |

Würth lists DIN 6797 and DIN 6798 as withdrawn and reports that their toothed washers provide no locking effect for fastener property classes of 8.8 or above. Its product catalogue separately describes axial spring action. DIN Media lists DIN 127:1987-10 as withdrawn. NASA-STD-5020A appendix B.6 reports minimal, if any, locking from split spring washers and excludes them as a secondary locking method. That finding concerns split spring washers specifically. [Würth engineering guidance](https://www.wuerth-industrie.com/web/en/wuerthindustrie/technikportal/technische_informationen___tools/schraubensicherung_3/unwirksame-schraubensicherungen.php) · [DIN Media](https://www.dinmedia.de/de/norm/din-127/3074328) · [NASA-STD-5020A](https://www.nasa.gov/sites/default/files/atoms/files/nasa-std-5020a_w-chg_1_nasa_fastener_standards.pdf)

Nord-Lock describes a pair of washers with internal cams facing each other and radial teeth facing the mating surfaces. The cam angle relative to the thread helix angle provides the manufacturer's wedge-locking action. Preload, surfaces, materials and fitness for a specific joint still need verification. The checked Fasteners revision has no native Nord-Lock proxy. [Original Washers](https://www.nord-lock.com/nord-lock/products/washers/) · [User manual](https://cn.nord-lock.com/globalassets/mediavalet/web-assets/downloads/user-manual/nord-lock-original-washers--user-manual-en2.pdf)

## Integration approach

- Keep DIN 6797, DIN 6798, DIN 127 and manufacturer-specific wedge-locking pairs distinct from ISO 7089 and from each other.
- For a supplier CAD import, record the manufacturer, exact SKU, variant, material, source URL and retrieval date. Check units, bounding box, B-rep validity and orientation, including the orientation of both discs in a locking pair. Represent the result as imported geometry.
- A native parametric proxy requires an authorised, verifiable source for the exact variant, including tooth profile and count, radii, angles and nominal dimensions. Validate persistence and regeneration. The outside diameter, bore, height and thickness alone do not define a toothed profile.
- Verify the file format and exact SKU when fetching CAD. Würth offers neutral STEP and other formats via its CAD database and lets users search by article number. Nord-Lock requests contact information for CAD downloads. Supplier availability can change. [Würth CAD database](https://www.wuerth.de/web/de/awkg/engineering/digitale_planung/cad_datenbank.php) · [Nord-Lock CAD library](https://www.nord-lock.com/nord-lock/cad/)
