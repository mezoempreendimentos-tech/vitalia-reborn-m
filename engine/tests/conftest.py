"""Conftest compartilhado para a suíte Aethernus.

Garante que ``src/`` esteja em ``sys.path`` e que o diretório de
persistência live_state aponte para um diretório temporário por sessão
de testes. Sem isso, módulos de motor e de comandos não são
importáveis e os testes colidem com o estado vivo real do jogo.
"""
from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

# Localiza ``src/`` relativo a este arquivo: tests/ -> engine/ -> src/
ENGINE_ROOT = Path(__file__).resolve().parents[1]
SRC_ROOT = ENGINE_ROOT / "src"
if str(SRC_ROOT) not in sys.path:
    sys.path.insert(0, str(SRC_ROOT))

# Garante diretório de estado vivo isolado para os testes. O
# ``LIVE_STATE_DIR`` é a única peça mutável que precisa de cuidado;
# engines e comandos leem caminhos relativos a ele.
_LIVE_DIR = tempfile.TemporaryDirectory(prefix="aethernus-tests-")
os.environ.setdefault("AETHERNUS_LIVE_ROOT", _LIVE_DIR.name)
