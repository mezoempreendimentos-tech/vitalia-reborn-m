"""Smoke E2E: inv usa short (sem artigo) em vez de name.

Valida que o comando `inv` renderiza cada item usando o campo `short`
do blueprint, sem o artigo inicial ("um"/"uma") que vinha do `name`.
"""
import socket
import sys
import time

HOST = "127.0.0.1"
PORT = 4020


def recv_until(sock, marker, timeout=4.0):
    sock.settimeout(timeout)
    data = b""
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            chunk = sock.recv(4096)
            if not chunk:
                break
            data += chunk
            if marker in data:
                return data
        except socket.timeout:
            break
    return data


def send_line(sock, line):
    sock.sendall((line + "\n").encode("utf-8"))


def main() -> int:
    s = socket.create_connection((HOST, PORT), timeout=5)
    s.sendall(b"\xff\xfd\x18\xff\xfb\x01\xff\xfb\x03\xff\xfd\x1f")
    try:
        # Welcome
        time.sleep(0.5)
        recv_until(s, b":", timeout=2.0)
        # Auth
        send_line(s, "look_tester")
        time.sleep(0.4)
        recv_until(s, b">", timeout=2.0)
        # 1) Olha o que tem na sala
        send_line(s, "look")
        time.sleep(0.6)
        look = recv_until(s, b">", timeout=4.0).decode("utf-8", errors="replace")
        # 2) Pega tudo
        send_line(s, "get all")
        time.sleep(0.6)
        getall = recv_until(s, b">", timeout=4.0).decode("utf-8", errors="replace")
        # 3) Inventário
        send_line(s, "inventory")
        time.sleep(0.6)
        inv = recv_until(s, b">", timeout=4.0).decode("utf-8", errors="replace")
    finally:
        try:
            send_line(s, "sair")
        except Exception:
            pass
        s.close()

    print("=== inv output ===")
    for ln in inv.splitlines():
        if ln.strip().startswith("-") or "Slots:" in ln or "Peso:" in ln or "Seu invent" in ln:
            print(f"  {ln}")
    print("\n=== get all output (pegar tudo) ===")
    for ln in getall.splitlines():
        if "pega" in ln.lower() or "ignor" in ln.lower() or "recolh" in ln.lower() or "caber" in ln.lower():
            print(f"  {ln}")
    print("\n=== look (sala) - tudo (truncado) ===")
    for ln in look.splitlines()[:25]:
        print(f"  {ln[:120]}")

    # Validações
    problems: list[str] = []
    inv_lines = inv.splitlines()
    item_lines = [ln for ln in inv_lines if ln.strip().startswith("-")]

    # 1) Nenhum item deve ter "1x um " / "1x uma " / "2x um " / "2x uma " (artigo no singular)
    for ln in item_lines:
        low = ln.lower()
        # artigo antes de nome (depois do "Nx ")
        if " 1x um " in low or " 2x um " in low or " 3x um " in low or " 4x um " in low:
            problems.append(f"! artigo masculino em singular: {ln.strip()}")
        if " 1x uma " in low or " 2x uma " in low or " 3x uma " in low or " 4x uma " in low:
            problems.append(f"! artigo feminino em singular: {ln.strip()}")
        # vnum aparecendo (debug-collector leak)
        if "O010101" in ln or "M010101" in ln:
            problems.append(f"! vnum visível: {ln.strip()}")
    # 2) Pelo menos 1 item tem short esperado
    expected_shorts = ["faca de cozinha", "faca de esfolar", "escudo de carvalho",
                        "couro", "lanterna", "tocha", "anel", "espada"]
    seen = []
    for ln in item_lines:
        for s_ in expected_shorts:
            if s_ in ln.lower():
                seen.append(s_)
                break
    print(f"\n=== shorts vistos ({len(set(seen))}/{len(expected_shorts)}) ===")
    for s_ in expected_shorts:
        mark = "OK" if s_ in seen else "MISS"
        print(f"  [{mark}] {s_}")

    if problems:
        print("\n=== PROBLEMAS ===")
        for p in problems:
            print(f"  {p}")
        return 1
    if not seen:
        print("\n! nenhum short esperado apareceu — inv está vazio?")
        return 1
    print("\n=== PASS: inv usa short, sem artigos, sem vnum ===")
    return 0


if __name__ == "__main__":
    sys.exit(main())
