"""Aplicar los controles de D sin alterar el original ni usar el manifiesto obsoleto."""
from pathlib import Path
import runpy
import sys

base = Path("docs/evidencia-migracion")
scripts = base / "validacion-controlador/f44f98e"
sys.path.insert(0, str(scripts.resolve()))
import piloto
piloto.SCHEDULE = base / "controlador-confirmacion-plazos"

if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Se requieren aserciones")
    name = sys.argv.pop(1)
    if name == "piloto":
        piloto.main()
    else:
        assert name in ("identidad", "simulador", "techos")
        sys.argv[0] = str(scripts / (name + ".py"))
        runpy.run_path(sys.argv[0], run_name="__main__")
