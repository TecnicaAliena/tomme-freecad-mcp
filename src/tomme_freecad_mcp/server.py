"""Tomme FreeCAD: structured core, SheetMetal, Fasteners and Cables operations.

No reverse-engineering algorithms or project-specific paths are imported here.
"""
import asyncio
import os
from typing import Annotated, Literal
from pydantic import Field
from freecad_mcp import server as core
from freecad_mcp.connection import FreeCADConnection

PositiveMM = Annotated[float, Field(strict=True, gt=0, allow_inf_nan=False,
                                  description='Positive length in millimetres.')]
PositiveArea = Annotated[float, Field(strict=True, gt=0, allow_inf_nan=False,
                                    description='Positive cross-sectional area in square millimetres.')]
_profile = None
_catalog = []


@core.mcp.tool()
def sheetmetal_capabilities() -> dict:
    """Check actual SheetMetal addon availability and supported bounded operations."""
    return core._call('tomme_freecad_bridge.sheetmetal_ops','capabilities')


@core.mcp.tool()
def sheetmetal_create_base(doc_name: str, width_mm: PositiveMM, depth_mm: PositiveMM,
                          thickness_mm: PositiveMM, name: str = 'SheetBase') -> dict:
    """Create a live constrained rectangular sketch and base Pad of explicit thickness.

    This is a flat starting wall, not evidence that an imported object is sheet metal.
    No material, K-factor or process parameters are inferred.
    """
    return core._call('tomme_freecad_bridge.sheetmetal_ops','create_base',doc_name=doc_name,
                     width_mm=width_mm,depth_mm=depth_mm,thickness_mm=thickness_mm,name=name)


@core.mcp.tool()
def sheetmetal_add_wall(doc_name: str, body_name: str, base_name: str, edge_name: str,
                       radius_mm: PositiveMM, length_mm: PositiveMM,
                       angle_deg: Annotated[float, Field(strict=True, gt=0, lt=180, allow_inf_nan=False,
                            description='Bend angle in degrees, strictly between 0 and 180.')] = 90.0,
                       name: str = 'Bend') -> dict:
    """Add a real SMBendWall to the current Body tip; validate geometry and rollback on failure.

    Explicit EdgeN selectors are current-state references: reselect after topology changes.
    This bounded operation is a bent wall, not stamping or arbitrary formed-sheet recognition.
    """
    return core._call('tomme_freecad_bridge.sheetmetal_ops','add_wall',doc_name=doc_name,
                     body_name=body_name,base_name=base_name,edge_name=edge_name,
                     radius_mm=radius_mm,length_mm=length_mm,angle_deg=angle_deg,name=name)


@core.mcp.tool()
def sheetmetal_inspect(doc_name: str, body_name: str) -> dict:
    """Read native SheetMetal proxies, dependencies, bend parameters and final-solid validity."""
    return core._call('tomme_freecad_bridge.sheetmetal_ops','inspect',doc_name=doc_name,body_name=body_name)


@core.mcp.tool()
def sheetmetal_unfold(doc_name: str, body_name: str, face_name: str,
                     k_factor: Annotated[float, Field(strict=True, gt=0, lt=1, allow_inf_nan=False,
                          description='Explicit dimensionless process K-factor, strictly between 0 and 1; never inferred.')],
                     k_factor_standard: Annotated[Literal['ansi','din'], Field(description='Convention of the explicit K-factor: ansi or din.')] = 'ansi',
                     name: str = 'Unfold') -> dict:
    """Create an official persistent SMUnfold linked to a planar face of the current sheet body.

    K-factor and convention are explicit process inputs, never inferred from STEP.
    A valid development is not a manufacturing certification.
    """
    return core._call('tomme_freecad_bridge.sheetmetal_ops','unfold',doc_name=doc_name,body_name=body_name,
                     face_name=face_name,k_factor=k_factor,k_factor_standard=k_factor_standard,name=name)


@core.mcp.tool()
def fasteners_capabilities() -> dict:
    """Inspect installed Fasteners WB and supported native mounting operations."""
    return core._call('tomme_freecad_bridge.fasteners_ops', 'capabilities')


@core.mcp.tool()
def fasteners_catalog(family: Annotated[str | None, Field(description='Optional installed catalog family such as Screw, Nut or Washer.')] = None,
                      type_name: Annotated[str | None, Field(description='Optional exact installed standard/type identifier to inspect sizes and lengths.')] = None) -> dict:
    """Read native Fasteners standards/options and the mounting spec contract; never invent sizes."""
    return core._call('tomme_freecad_bridge.fasteners_ops', 'catalog', family=family, type_name=type_name)


@core.mcp.tool()
def fasteners_mount_stack(doc_name: str, body_name: str, hole_feature_name: str,
                          spec: Annotated[dict, Field(description='Explicit mounting parameters; query fasteners_catalog for schema, standards and examples.')], name: str = 'FastenerStack') -> dict:
    """Mount native screw/washer/washer/nut; read fasteners_catalog for explicit spec keys.

    Choose actual catalog nut/washer standards for locking/toothed variants.
    Geometry checks are not a preload or anti-loosening certification.
    """
    return core._call('tomme_freecad_bridge.fasteners_ops', 'mount_stack',
                     doc_name=doc_name, body_name=body_name,
                     hole_feature_name=hole_feature_name, spec=spec, name=name)


@core.mcp.tool()
def fasteners_mount_threaded_hole(doc_name: str, body_name: str, hole_feature_name: str,
                                 spec: Annotated[dict, Field(description='Explicit threaded-hole mounting parameters; query fasteners_catalog for schema and examples.')], name: str = 'ThreadedFastener') -> dict:
    """Mount native screw/washer in an explicitly specified threaded hole; catalog defines spec.

    Thread fit, useful engagement and bottom clearance require explicit measured data.
    """
    return core._call('tomme_freecad_bridge.fasteners_ops', 'mount_threaded_hole',
                     doc_name=doc_name, body_name=body_name,
                     hole_feature_name=hole_feature_name, spec=spec, name=name)


@core.mcp.tool()
def harness_capabilities() -> dict:
    """Read installed Cables WB capabilities and limitations; electrical validation is separate."""
    return core._call('tomme_freecad_bridge.harness_ops', 'capabilities')


@core.mcp.tool()
def harness_create_path(doc_name: str, points_mm: Annotated[list[list[float]], Field(description='Ordered XYZ points in document coordinates in millimetres; at least two distinct finite points.')],
                        name: str = 'CablePath', path_type: Annotated[str, Field(description='Native WireFlex path type supported by installed Cables WB.')] = 'Wire') -> dict:
    """Create a native WireFlex path from explicit millimetre points; no obstacle routing inferred."""
    return core._call('tomme_freecad_bridge.harness_ops', 'create_path',
                     doc_name=doc_name, points_mm=points_mm, name=name, path_type=path_type)


@core.mcp.tool()
def harness_create_cable(doc_name: str, path_name: str, conductor_gauge_mm2: PositiveArea,
                         name: str = 'Cable',
                         insulation_thickness_mm: Annotated[float | None, Field(gt=0, allow_inf_nan=False, description='Explicit insulation thickness in millimetres; null uses disclosed workbench default.')] = None,
                         outer_diameter_mm: Annotated[float | None, Field(gt=0, allow_inf_nan=False, description='Explicit outer cable diameter in millimetres, from the selected cable specification.')] = None,
                         bend_radius_mm: Annotated[float | None, Field(gt=0, allow_inf_nan=False, description='Explicit modeled base-path fillet radius in millimetres; null uses the disclosed workbench default.')] = None,
                         stripped_wire_length_mm: Annotated[float | None, Field(ge=0, allow_inf_nan=False, description='Explicit stripped length at each end in millimetres; zero requests a mechanical envelope without stripped ends. Null uses disclosed workbench default.')] = None,
                         minimum_bend_radius_mm: Annotated[float | None, Field(gt=0, allow_inf_nan=False, description='Required minimum bend radius in millimetres; inspection may return unresolved for unassessed curves.')] = None) -> dict:
    """Create a native Cables cable with explicit conductor cross-section in square millimetres.

    Workbench defaults must be inspected; they are not a selected commercial cable specification.
    """
    return core._call('tomme_freecad_bridge.harness_ops', 'create_cable', doc_name=doc_name,
                     path_name=path_name, conductor_gauge_mm2=conductor_gauge_mm2, name=name,
                     insulation_thickness_mm=insulation_thickness_mm, outer_diameter_mm=outer_diameter_mm,
                     bend_radius_mm=bend_radius_mm,
                     stripped_wire_length_mm=stripped_wire_length_mm,
                     minimum_bend_radius_mm=minimum_bend_radius_mm)


@core.mcp.tool()
def harness_create_connector(doc_name: str, holes: Annotated[int, Field(strict=True, ge=1, description='Positive number of connector holes.')], hole_area_mm2: PositiveArea,
                             thickness_mm: PositiveMM, height_mm: PositiveMM,
                             name: str = 'CableConnector') -> dict:
    """Create a native custom connector envelope; not an identified commercial connector."""
    return core._call('tomme_freecad_bridge.harness_ops', 'create_connector', doc_name=doc_name,
                     holes=holes, hole_area_mm2=hole_area_mm2, thickness_mm=thickness_mm,
                     height_mm=height_mm, name=name)


@core.mcp.tool()
def harness_create_terminal(doc_name: str, name: str = 'CableTerminal') -> dict:
    """Create a native Cables CableTerminal at origin; place explicitly before attaching endpoints."""
    return core._call('tomme_freecad_bridge.harness_ops', 'create_terminal', doc_name=doc_name, name=name)


@core.mcp.tool()
def harness_attach_path_end(doc_name: str, path_name: str, terminal_name: str,
                            side: Annotated[Literal['start', 'end'], Field(description='WireFlex endpoint to connect.')],
                            terminal_vertex: Annotated[str | None, Field(description='Optional exact VertexN on the native terminal.')] = None) -> dict:
    """Attach a WireFlex endpoint to a native terminal using the Cables persistent connection API."""
    return core._call('tomme_freecad_bridge.harness_ops', 'attach_path_end', doc_name=doc_name,
                     path_name=path_name, terminal_name=terminal_name, side=side, terminal_vertex=terminal_vertex)


@core.mcp.tool()
def harness_inspect(doc_name: str, object_name: str) -> dict:
    """Measure native cable/path/connector properties and disclose assumptions and limits."""
    return core._call('tomme_freecad_bridge.harness_ops', 'inspect',
                     doc_name=doc_name, object_name=object_name)


@core.mcp.tool()
def harness_bom(doc_name: str) -> dict:
    """List native cable and connector quantities/lengths; no invented ordering codes."""
    return core._call('tomme_freecad_bridge.harness_ops', 'bom', doc_name=doc_name)


@core.mcp.tool()
def machine_check_geometry(doc_name: str, object_name: str,
                           run_bop: Annotated[bool, Field(description='Run OCC shape.check(True), separately from isValid; can take time on complex geometry.')] = True) -> dict:
    """Read-only validity, solids, volume and BOPCheck; does not assess mechanical suitability."""
    return core._call('tomme_freecad_bridge.quality_ops', 'check_shape',
                     doc_name=doc_name, object_name=object_name, run_bop=run_bop)


@core.mcp.tool()
def library_register_step(library_root: Annotated[str, Field(description='Explicit directory of the persistent commercial component library.')],
                          source_path: Annotated[str, Field(description='Existing STEP/STP file; original is copied and SHA-256 verified without mutation.')],
                          component_id: Annotated[str, Field(description='Portable internal component identifier, unique with revision.')],
                          revision: Annotated[str, Field(description='Immutable revision identifier; existing revision cannot be overwritten.')],
                          manufacturer: Annotated[str, Field(description='Verified manufacturer identity supplied by caller, never inferred from geometry.')],
                          part_number: Annotated[str, Field(description='Exact orderable part number/configuration identity.')],
                          category: Annotated[str, Field(description='Component family used for library searches.')],
                          technical_data: Annotated[dict, Field(description='Named records with value, unit, origin (manufacturer/geometry/user/hypothesis), and source required for manufacturer data.')],
                          source_url: Annotated[str, Field(description='Provenance URL of the acquired CAD, when available.')] = '',
                          configuration: Annotated[str, Field(description='Exact commercial variant/configuration.')] = '') -> dict:
    """Archive STEP, native FCStd and metadata after BOP and save/reopen gates; no technical specifications inferred."""
    return core._call('tomme_freecad_bridge.library_ops', 'register_step',
                     library_root=library_root, source_path=source_path, component_id=component_id,
                     revision=revision, manufacturer=manufacturer, part_number=part_number,
                     category=category, technical_data=technical_data, source_url=source_url,
                     configuration=configuration)


@core.mcp.tool()
def library_search(library_root: Annotated[str, Field(description='Persistent library root directory.')],
                   query: Annotated[str, Field(description='Case-insensitive text matched against stored component metadata.')] = '',
                   category: Annotated[str | None, Field(description='Optional exact component family.')] = None,
                   manufacturer: Annotated[str | None, Field(description='Optional exact manufacturer.')] = None) -> dict:
    """Search locally stored component revisions; presence is not functional suitability."""
    return core._call('tomme_freecad_bridge.library_ops', 'search', library_root=library_root,
                     query=query, category=category, manufacturer=manufacturer)


@core.mcp.tool()
def library_inspect(library_root: Annotated[str, Field(description='Persistent library root directory.')],
                    component_id: Annotated[str, Field(description='Exact internal component identifier.')],
                    revision: Annotated[str, Field(description='Exact immutable revision identifier.')]) -> dict:
    """Verify original STEP and FCStd hashes and return stored provenance and technical data."""
    return core._call('tomme_freecad_bridge.library_ops', 'inspect_component',
                     library_root=library_root, component_id=component_id, revision=revision)


@core.mcp.tool()
def library_insert_component(doc_name: str,
                             library_root: Annotated[str, Field(description='Persistent library root directory.')],
                             component_id: Annotated[str, Field(description='Exact commercial component identifier.')],
                             revision: Annotated[str, Field(description='Pinned revision; hashes checked before insertion.')],
                             assembly_name: str | None = None, name: str = 'CommercialInstance',
                             position_mm: Annotated[list[float] | None, Field(description='XYZ position in owner/container coordinates, millimetres.')] = None,
                             rotation_deg: Annotated[list[float] | None, Field(description='XYZ rotation in degrees, same convention as Assembly tools.')] = None) -> dict:
    """Insert a live external App::Link from the library; target document must already be saved."""
    return core._call('tomme_freecad_bridge.library_ops', 'insert_component', doc_name=doc_name,
                     library_root=library_root, component_id=component_id, revision=revision,
                     assembly_name=assembly_name, name=name, position_mm=position_mm, rotation_deg=rotation_deg)


@core.mcp.tool()
def machine_bom(doc_name: str, root_name: str,
                output_path: Annotated[str | None, Field(description='Optional new CSV path; existing files are not overwritten; unresolved occurrences block export.')] = None) -> dict:
    """Count actual assembly occurrences, not Body history; aggregate commercial revisions and native fasteners."""
    return core._call('tomme_freecad_bridge.library_ops', 'bom', doc_name=doc_name,
                     root_name=root_name, output_path=output_path)


@core.mcp.tool()
def assembly_check_joint_sweep(doc_name: str, assembly_name: str, joint_name: str,
                               start_position_mm: Annotated[list[float], Field(description='Initial native joint Offset1 XYZ position, millimetres.')],
                               end_position_mm: Annotated[list[float], Field(description='Final native joint Offset1 XYZ position, millimetres.')],
                               start_rotation_deg: Annotated[list[float] | None, Field(description='Initial Offset1 XYZ Euler angles, degrees; null uses current joint orientation.')] = None,
                               end_rotation_deg: Annotated[list[float] | None, Field(description='Final Offset1 XYZ Euler angles, degrees; null keeps initial orientation.')] = None,
                               samples: Annotated[int, Field(strict=True, ge=2, description='Number of solver/collision samples including both endpoints.')] = 21,
                               contact_tolerance_mm: Annotated[float, Field(ge=0, allow_inf_nan=False, description='Contact distance tolerance in millimetres.')] = .001,
                               volume_tolerance_mm3: Annotated[float, Field(ge=0, allow_inf_nan=False, description='Interference volume threshold in cubic millimetres.')] = 1e-6,
                               expected_contact_pairs: Annotated[list[list[str]] | None, Field(description='Explicit component pairs whose measured overlaps remain visible but are classified expected.')] = None) -> dict:
    """Solve a native joint-frame sweep, measure collisions and restore state; finite sampling is not continuous certification."""
    return core._call('tomme_freecad_bridge.motion_ops', 'check_joint_sweep', doc_name=doc_name,
                     assembly_name=assembly_name, joint_name=joint_name, start_position_mm=start_position_mm,
                     end_position_mm=end_position_mm, start_rotation_deg=start_rotation_deg,
                     end_rotation_deg=end_rotation_deg, samples=samples, contact_tolerance_mm=contact_tolerance_mm,
                     volume_tolerance_mm3=volume_tolerance_mm3, expected_contact_pairs=expected_contact_pairs)


@core.mcp.tool()
def transmission_create_shaft(doc_name: str, name: str,
                               steps: Annotated[list[dict], Field(description='Ordered axial steps, each with explicit positive length_mm and diameter_mm.')]) -> dict:
    """Create a native stepped-shaft sketch and revolution; no strength/material assumptions."""
    return core._call('tomme_freecad_bridge.transmission_ops', 'create_shaft', doc_name=doc_name, name=name, steps=steps)


@core.mcp.tool()
def transmission_create_pulley(doc_name: str, name: str, outer_diameter_mm: PositiveMM,
                               face_width_mm: PositiveMM,
                               bore_diameter_mm: Annotated[float, Field(ge=0, allow_inf_nan=False, description='Explicit bore diameter in millimetres; zero for solid nominal envelope.')],
                               section_name: str,
                               source: Annotated[str, Field(description='Catalog/document source of the dimensions, or explicit nominal-design provenance.')] = '',
                               pitch_diameter_mm: Annotated[float | None, Field(gt=0, allow_inf_nan=False, description='Optional pitch diameter distinct from outer diameter, in millimetres.')] = None) -> dict:
    """Create a declared nominal pulley envelope from explicit dimensions; no unverified groove or tooth geometry."""
    return core._call('tomme_freecad_bridge.transmission_ops', 'create_pulley', doc_name=doc_name,
                     name=name, outer_diameter_mm=outer_diameter_mm, face_width_mm=face_width_mm,
                     bore_diameter_mm=bore_diameter_mm, section_name=section_name, source=source,
                     pitch_diameter_mm=pitch_diameter_mm)


@core.mcp.tool()
def transmission_create_sprocket_envelope(doc_name: str, name: str, outer_diameter_mm: PositiveMM,
                                          pitch_diameter_mm: PositiveMM, face_width_mm: PositiveMM,
                                          bore_diameter_mm: Annotated[float, Field(ge=0, allow_inf_nan=False, description='Explicit bore diameter in millimetres.')],
                                          tooth_count: Annotated[int, Field(strict=True, ge=1, description='Catalog sprocket tooth count, stored as metadata; teeth are not generated.')],
                                          chain_standard: Annotated[str, Field(description='Explicit chain designation/standard from selected catalog.')],
                                          source: Annotated[str, Field(description='Provenance of the actual catalog dimensions.')]) -> dict:
    """Create a sprocket clearance envelope, explicitly without chain-tooth geometry or engagement certification."""
    return core._call('tomme_freecad_bridge.transmission_ops', 'create_sprocket_envelope',
                     doc_name=doc_name, name=name, outer_diameter_mm=outer_diameter_mm,
                     pitch_diameter_mm=pitch_diameter_mm, face_width_mm=face_width_mm,
                     bore_diameter_mm=bore_diameter_mm, tooth_count=tooth_count,
                     chain_standard=chain_standard, source=source)


@core.mcp.tool()
def transmission_create_envelope(doc_name: str, name: str,
                                  path_points: Annotated[list[list[float]], Field(description='Explicit XYZ polyline path in millimetres; use open_belt for tangent circular-pulley routing.')],
                                  section_width_mm: PositiveMM, section_height_mm: PositiveMM,
                                  source: Annotated[str, Field(description='Catalog/source record of the envelope section.')],
                                  representation: Annotated[str, Field(description='Declared representation accepted by backend, belt or chain.')]) -> dict:
    """Create an editable layout envelope; polyline corners do not assert pulley tangency or chain articulation."""
    return core._call('tomme_freecad_bridge.transmission_ops', 'create_transmission_envelope',
                     doc_name=doc_name, name=name, path_points=path_points,
                     section_width_mm=section_width_mm, section_height_mm=section_height_mm,
                     source=source, representation=representation)


@core.mcp.tool()
def transmission_create_open_belt(doc_name: str, name: str, center_distance_mm: PositiveMM,
                                  pitch_radius1_mm: PositiveMM, pitch_radius2_mm: PositiveMM,
                                  section_width_mm: PositiveMM, section_height_mm: PositiveMM,
                                  source: Annotated[str, Field(description='Catalog or declared fixture source of the section and primitive-radius assumptions.')],
                                  transmission_kind: Annotated[Literal['belt', 'chain'], Field(description='Belt or continuous chain envelope, without discrete links/chordal motion.')] = 'belt') -> dict:
    """Create two external tangents and circular primitive arcs with a live section and measured/analytic length."""
    return core._call('tomme_freecad_bridge.transmission_ops', 'create_open_belt', doc_name=doc_name,
                     name=name, center_distance_mm=center_distance_mm, pitch_radius1_mm=pitch_radius1_mm,
                     pitch_radius2_mm=pitch_radius2_mm, section_width_mm=section_width_mm,
                     section_height_mm=section_height_mm, source=source, transmission_kind=transmission_kind)


@core.mcp.tool()
def fasteners_inspect_joint(doc_name: str,
                            parts: Annotated[list[dict], Field(description='Explicit hole datums: object_name, hole_feature_name, edge_name. For App::Link both object names identify the occurrence.')],
                            alignment_tolerance_mm: Annotated[float, Field(gt=0, allow_inf_nan=False, description='Maximum measured radial mismatch in millimetres.')] = .05) -> dict:
    """Measure a coaxial clamped stack across actual component occurrences, in world coordinates."""
    return core._call('tomme_freecad_bridge.fastener_assembly_ops', 'inspect_joint',
                     doc_name=doc_name, parts=parts, alignment_tolerance_mm=alignment_tolerance_mm)


@core.mcp.tool()
def fasteners_mount_pattern(doc_name: str,
                            joints: Annotated[list[list[dict]], Field(description='Explicit pattern: list of joints, each a list of measured component-hole datums.')],
                            spec: Annotated[dict, Field(description='Fasteners spec: nominal_diameter_mm, diameter, screw_length_mm; optional screw_type, washer_type, nut_type.')],
                            name: str = 'FastenerPattern') -> dict:
    """Create native multi-part fastener stacks and a persistent controller; failed edits become unresolved, not valid cached geometry."""
    return core._call('tomme_freecad_bridge.fastener_assembly_ops', 'mount_pattern',
                     doc_name=doc_name, joints=joints, spec=spec, name=name)


@core.mcp.tool()
def fasteners_inspect_controller(doc_name: str, controller_name: str) -> dict:
    """Recompute a mounted pattern and read live status, errors, member placements and measured stack dimensions."""
    return core._call('tomme_freecad_bridge.fastener_assembly_ops', 'inspect_controller',
                     doc_name=doc_name, controller_name=controller_name)


@core.mcp.tool()
def engineering_capabilities() -> dict:
    """Read installed native TechDraw/FEM toolchains; API detection and qualified solver runs are distinct."""
    return core._call('tomme_freecad_bridge.engineering_ops', 'capabilities')


@core.mcp.tool()
def engineering_create_drawing(doc_name: str, source_name: str,
                                template: Annotated[str, Field(description='Native TechDraw SVG template from techdraw_list_templates or an explicit trusted absolute SVG path.')],
                                dimensions: Annotated[list[dict], Field(description='Explicit projected edge dimension records; an empty list prepares views for a second-stage geometry query and dimension placement.')],
                                bom_rows: Annotated[list[str] | None, Field(description='Optional explicit BOM text rows, preferably derived from machine_bom.')] = None,
                                title: Annotated[str | None, Field(description='Explicit drawing title; placed in editable template field or annotation.')] = None,
                                name: str = 'MechanicalPage') -> dict:
    """Prepare a native mechanical sheet; query projected geometry before adding dimensions, then export via TechDraw tools."""
    return core._call('tomme_freecad_bridge.engineering_ops', 'create_mechanical_drawing',
                     doc_name=doc_name, source_name=source_name, template=template,
                     dimensions=dimensions, bom_rows=bom_rows, title=title, name=name)


@core.mcp.tool()
def fem_create_static_analysis(doc_name: str, source_name: str,
                                fixed_references: Annotated[list[list[str]], Field(description='Exact [source_object_name, FaceN/EdgeN/VertexN] support references.')],
                                load_references: Annotated[list[list[str]], Field(description='Exact [source_object_name, FaceN/EdgeN/VertexN] loaded-region references.')],
                                force_direction: Annotated[list[float], Field(min_length=3, max_length=3, description='Nonzero dimensionless XYZ force direction; magnitude provided separately in N.')],
                                force_n: Annotated[float, Field(strict=True, gt=0, allow_inf_nan=False, description='Applied force magnitude in newtons.')],
                                youngs_modulus_pa: Annotated[float, Field(strict=True, gt=0, allow_inf_nan=False, description='Explicit isotropic Young modulus in pascals, converted to native N/mm^2.')],
                                poisson_ratio: Annotated[float, Field(strict=True, gt=-1, lt=.5, allow_inf_nan=False, description='Explicit dimensionless isotropic Poisson ratio.')],
                                density_kg_m3: Annotated[float, Field(strict=True, gt=0, allow_inf_nan=False, description='Explicit material density in kg per cubic metre.')],
                                mesh_size_mm: PositiveMM,
                                mesher: Annotated[Literal['gmsh', 'netgen'], Field(description='Native FEM mesher; installed API does not establish runtime qualification.')] = 'gmsh',
                                analysis_name: str = 'Analysis') -> dict:
    """Create native material, constraints, mesh and CalculiX analysis; setup is separate from meshing/solving."""
    return core._call('tomme_freecad_bridge.engineering_ops', 'create_static_analysis',
                     doc_name=doc_name, source_name=source_name, fixed_references=fixed_references,
                     load_references=load_references, force_direction=force_direction, force_n=force_n,
                     youngs_modulus_pa=youngs_modulus_pa, poisson_ratio=poisson_ratio,
                     density_kg_m3=density_kg_m3, mesh_size_mm=mesh_size_mm,
                     mesher=mesher, analysis_name=analysis_name)


@core.mcp.tool()
def fem_generate_mesh(doc_name: str, mesh_name: str,
                       mesher: Annotated[Literal['gmsh', 'netgen'], Field(description='Mesher associated with the native mesh object.')] = 'gmsh',
                       working_dir: Annotated[str | None, Field(description='Existing absolute writable directory for native mesher files.')] = None) -> dict:
    """Run the actual native mesher and require nonempty nodes/elements; this does not run the solver."""
    return core._call('tomme_freecad_bridge.engineering_ops', 'generate_mesh', doc_name=doc_name,
                     mesh_name=mesh_name, mesher=mesher, working_dir=working_dir)


@core.mcp.tool()
def fem_solve_static(doc_name: str, analysis_name: str,
                      working_dir: Annotated[str | None, Field(description='Existing absolute solver working directory; retains input, logs and result files.')] = None) -> dict:
    """Write CalculiX input, execute solver and import native results; require explicit convergence/engineering assessment separately."""
    return core._call('tomme_freecad_bridge.engineering_ops', 'solve_static',
                     doc_name=doc_name, analysis_name=analysis_name, working_dir=working_dir)


@core.mcp.tool()
def fem_inspect_static_results(doc_name: str, analysis_name: str) -> dict:
    """Check saved FEM provenance against current geometry, mesh, material and loads; suppress stale values."""
    return core._call('tomme_freecad_bridge.engineering_ops', 'inspect_static_results',
                     doc_name=doc_name, analysis_name=analysis_name)


@core.mcp.tool()
def tomme_capabilities() -> dict:
    """Read active tool profile and available tool names; distinguish registered from validated.

    Automatic STEP reconstruction remains a separate consumer of this CAD API.
    """
    return {'package':'tomme-freecad-mcp','profile':_profile,'available_tool_names':_catalog,
            'sheetmetal':sheetmetal_capabilities(),
            'fasteners':fasteners_capabilities(),
            'harness':harness_capabilities(),
            'scope':'Registered tools are not a claim of full runtime validation of every option.',
            'reverse_engineering':'separate consumer of this API; not bundled',
            'fem':'native static workflow; query engineering_capabilities and run/validate the chosen case',
            'machine_design':'library, occurrence BOM, joint sweep, multipart fasteners and transmission primitives',
            'raw_python':'not exposed by this gateway'}


def selected_tools(names, profile):
    """Expose the full structured CAD catalog; reduced profiles are not supported."""
    if profile!='all':raise ValueError('Only the complete all catalog is supported')
    return set(names)-{'execute_python'}


def configure(profile=None):
    global _profile,_catalog
    if _profile is not None:raise RuntimeError('Tool profile is fixed for the lifetime of this MCP process')
    _profile=profile or os.environ.get('TOMME_MCP_PROFILE','all')
    port=int(os.environ.get('TOMME_FREECAD_PORT','9987'))
    if not 1024<=port<=65535:raise ValueError('Port must be between 1024 and 65535')
    timeout=float(os.environ.get('TOMME_RPC_TIMEOUT','120'))
    if not 0<timeout<=1800:raise ValueError('RPC timeout must be in (0,1800] seconds')
    core._conn=FreeCADConnection(host='127.0.0.1',port=port,timeout=timeout)
    tools=asyncio.run(core.mcp.list_tools())
    keep=selected_tools([t.name for t in tools],_profile)
    _catalog=sorted(keep)
    for tool in tools:
        if tool.name not in keep:core.mcp.remove_tool(tool.name)
    return core.mcp


def main():
    configure().run()


if __name__=='__main__':main()
