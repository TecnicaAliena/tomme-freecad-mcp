"""Tomme FreeCAD bridge public API."""

__all__ = ["capabilities", "create_base", "add_wall", "inspect", "unfold",
           "create_path", "create_cable", "create_connector", "attach_path_end", "bom"]


def __getattr__(name):
    if name in ("capabilities", "create_base", "add_wall", "inspect", "unfold"):
        from tomme_freecad_bridge import sheetmetal_ops
        return getattr(sheetmetal_ops, name)
    if name in ("create_path", "create_cable", "create_connector", "attach_path_end", "bom"):
        from tomme_freecad_bridge import harness_ops
        return getattr(harness_ops, name)
    raise AttributeError(name)
