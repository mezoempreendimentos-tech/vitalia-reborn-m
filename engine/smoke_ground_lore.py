"""Smoke E2E: ground items no look da sala aparecem como lore procedural.

Conecta no engine via telnet, autentica como look_tester, faz look no Limbo
(R010101010001), verifica que:
  1. Cada item no chão é uma linha narrativa (não "No chão: 1× {name}.")
  2. A linha usa short (1-3 palavras) + verbo procedural concordando em gênero
  3. A linha vem em verde (c_item_ground ANSI escape)
  4. Vnum NÃO aparece na linha
"""
from __future__ import annotations
import re
import socket
import sys
import time


ANSI_GREEN = "\x1b[32m"
ANSI_RESET = "\x1b[0m"

# Categorias → verbos procedurais (PT) que devem aparecer no output.
# Gênero femenino (f) vs masculino (m) é decidido pela primeira palavra.
EXPECTED_VERBS_BY_CATEGORY = {
    "tool": {
        "f": ["foi largada por aqui"],
        "m": ["foi largado por aqui"],
    },
    "weapon": {
        "f": ["está encostada na parede"],
        "m": ["está encostado na parede"],
    },
    "armor": {
        # Binding input 2026-08-23: armaduras dobráveis (gibão, capuz)
        # continuam "jaz dobrado". Escudo é sub-kind=shield — não se dobra.
        # O look.py checa `kind` ANTES da categoria.
        "f": ["jaz dobrada no chão", "pendurada num gancho aqui"],
        "m": ["jaz dobrado no chão", "pendurado num gancho aqui"],
    },
    "trinket": {
        "f": ["brilha discretamente aqui"],
        "m": ["brilha discretamente aqui"],
    },
    "recipe": {
        "f": ["espera ser lida por alguém"],
        "m": ["espera ser lido por alguém"],
    },
}

# Lista esperada dos items do Limbo (do zone.json + objects.json do Limbo).
EXPECTED_ITEMS_PT = [
    ("faca de cozinha",       "tool"),
    ("pergaminho de receita", "recipe"),
    ("espada curta",          "weapon"),
    ("gibão de couro",        "armor"),
    ("anel de cobre",         "trinket"),
    ("escudo de carvalho",    "armor"),
    ("capuz de lã",           "armor"),
    ("brinco de prata",       "trinket"),
    ("pulseira de couro",     "trinket"),
    ("tocha de piche",        "tool"),
    ("lanterna ígnea",        "trinket"),
    ("faca de esfolar",       "tool"),
]


def recv_all(sock: socket.socket, timeout: float = 2.0) -> str:
    sock.settimeout(timeout)
    chunks: list[bytes] = []
    try:
        while True:
            chunk = sock.recv(4096)
            if not chunk:
                break
            chunks.append(chunk)
    except socket.timeout:
        pass
    return b"".join(chunks).decode("utf-8", errors="replace")


def auth_and_look(host: str, port: int) -> str:
    s = socket.create_connection((host, port), timeout=5)
    s.settimeout(2.0)
    recv_all(s, 1.0)  # welcome
    s.sendall(b"look_tester\n")
    time.sleep(0.4)
    recv_all(s, 1.0)
    s.sendall(b"look\n")
    time.sleep(0.5)
    out = recv_all(s, 1.5)
    s.sendall(b"quit\n")
    s.close()
    return out


def main() -> int:
    host, port = "127.0.0.1", 4020
    print(f"=== Connecting to {host}:{port} as look_tester ===")
    out = auth_and_look(host, port)
    print("=== Raw look output (len={}) ===".format(len(out)))

    # Filtra apenas as linhas que começam com "  " (lore procedural) ou
    # tenham ANSI verde (items do chão). Ignora header/saídas/clima.
    lines = out.splitlines()
    # Filtra linhas de ground: ANSI verde + "Uma/Um" no começo + ponto final.
    ground_lines = [
        ln for ln in lines
        if ANSI_GREEN in ln and (ln.lstrip().startswith(("\x1b[32mUma", "\x1b[32mUm"))
                                  or (ANSI_GREEN in ln and ln.rstrip().endswith(".")))
    ]
    print(f"=== Found {len(ground_lines)} ground lore lines ===")
    for ln in ground_lines:
        # Limpa ANSI pra inspecionar texto
        clean = re.sub(r"\x1b\[[0-9;]*m", "", ln)
        print(f"  {clean.strip()}")

    fails: list[str] = []

    # T1: nenhum vnum vaza
    vnum_re = re.compile(r"O0\d+", re.IGNORECASE)
    for ln in ground_lines:
        if vnum_re.search(ln):
            fails.append(f"Vnum vazou na linha: {ln!r}")

    # T2: nenhuma linha no formato antigo "No chão: 1× {name}."
    for ln in ground_lines:
        clean = re.sub(r"\x1b\[[0-9;]*m", "", ln)
        if "No chão:" in clean:
            fails.append(f"Formato antigo 'No chão:' apareceu: {clean!r}")

    # T3: cada item esperado aparece COM a categoria certa e verbo concordando
    missing = []
    for name, cat in EXPECTED_ITEMS_PT:
        gender = "f" if name.split(" ")[0].endswith("a") or name.split(" ")[0] in {
            "faca", "espada", "lanterna", "pulseira", "tocha"
        } else "m"
        expected_verbs = EXPECTED_VERBS_BY_CATEGORY[cat][gender]
        # Encontra linha que contém o nome do item E um dos verbos esperados
        matched = False
        for ln in ground_lines:
            clean = re.sub(r"\x1b\[[0-9;]*m", "", ln)
            if name in clean and any(v in clean for v in expected_verbs):
                matched = True
                break
        if not matched:
            missing.append((name, cat, gender, expected_verbs))
    if missing:
        for m in missing:
            fails.append(f"Item {m[0]!r} (cat={m[1]}, gender={m[2]}) não apareceu com verb {m[3]}")

    # T4: cor verde aplicada em todas as linhas
    for ln in ground_lines:
        if ANSI_GREEN not in ln or ANSI_RESET not in ln:
            fails.append(f"Cor verde não aplicada na linha: {ln!r}")

    if fails:
        print("\n=== FALHAS ===")
        for f in fails:
            print(f"  X {f}")
        return 1
    print("\n=== PASS: lore procedural verde + genero correto, sem vnum ===")
    return 0


if __name__ == "__main__":
    sys.exit(main())
