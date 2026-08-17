"""Entry point do projeto. Delega para yggdrasil.server.main().

Adiciona src/ ao sys.path para que o pacote yggdrasil seja
importável sem precisar de `pip install -e .` na v0.1.
"""
from __future__ import annotations

import sys
from pathlib import Path

# Garante que src/ está no path para o pacote yggdrasil ser encontrado.
_SRC = Path(__file__).resolve().parent / "src"
if str(_SRC) not in sys.path:
    sys.path.insert(0, str(_SRC))

from yggdrasil.server import main  # noqa: E402

if __name__ == "__main__":
    main()
