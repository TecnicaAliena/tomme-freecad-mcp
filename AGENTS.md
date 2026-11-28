# Local rules for the TommeCAD FreeCAD MCP package

- Keep CAD geometry execution and reverse-engineering/reporting as separate operations and modules. Every geometric claim must derive from measured FreeCAD data.
- Use only a dedicated FreeCAD GUI process and its local RPC endpoint. Never attach to or automate the user's shared GUI session.
- Keep the host MCP server in the external Python 3.12 virtual environment. Never load FreeCAD DLLs or OCC libraries into that environment; FreeCAD code runs only inside the isolated FreeCAD process.
- Run unit tests before packaging changes. Run FreeCAD integration checks only with the dedicated launcher and test documents.
- Raw Python RPC stays disabled. Structured module allowlists are required.
