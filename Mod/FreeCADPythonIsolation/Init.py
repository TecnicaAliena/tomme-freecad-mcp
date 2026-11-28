import sys, os, FreeCAD
bundled = os.path.join(FreeCAD.getHomePath(), 'bin', 'Lib', 'site-packages')
sys.path[:] = [p for p in sys.path if 'roaming\\python\\python311\\site-packages' not in p.lower()]
sys.path.insert(0, bundled)
FreeCAD.Console.PrintMessage('[MCP test] Bundled Python packages take precedence\n')
