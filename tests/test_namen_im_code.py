import ast, builtins
from pathlib import Path
import pytest

DATEIEN = [p for o in ("betrieb", "modell") for p in sorted(Path(o).glob("*.py"))] + [Path("lauf.py")]


@pytest.mark.parametrize("datei", DATEIEN, ids=str)
def test_jeder_benutzte_name_ist_irgendwo_definiert(datei):
    """Fängt entfernte Importe und Konstanten in Zweigen ab, die kein anderer Test durchläuft."""
    b, da = ast.parse(datei.read_text(encoding="utf-8")), set(dir(builtins)) | {"__file__"}
    for n in ast.walk(b):
        if isinstance(n, (ast.Import, ast.ImportFrom)): da |= {(a.asname or a.name).split(".")[0] for a in n.names}
        elif isinstance(n, (ast.FunctionDef, ast.ClassDef)): da.add(n.name)
        elif isinstance(n, ast.arg): da.add(n.arg)
        elif isinstance(n, ast.ExceptHandler) and n.name: da.add(n.name)
        elif isinstance(n, ast.Name) and not isinstance(n.ctx, ast.Load): da.add(n.id)
    fehlt = {n.id for n in ast.walk(b) if isinstance(n, ast.Name)} - da
    assert not fehlt
