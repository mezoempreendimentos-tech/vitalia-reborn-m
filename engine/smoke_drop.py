"""Smoke E2E: drop funciona e drop all dropa tudo.

Cenário:
1. Conecta como look_tester
2. Pega 2 items do chão
3. inv confirma 2 items
4. drop <item> — vai pro chão
5. look confirma que item aparece com lore verde
6. drop all — dropa tudo
7. drop <X-só-no-chão> — mensagem útil
"""
import socket
import sys
import time

HOST, PORT = "127.0.0.1", 4020


def recv_until(s, marker, timeout=3.0):
    s.settimeout(timeout)
    data = b""
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            c = s.recv(4096)
            if not c: break
            data += c
            if marker in data: return data
        except socket.timeout:
            break
    return data


def send(s, line):
    s.sendall((line + "\n").encode("utf-8"))


def main() -> int:
    s = socket.create_connection((HOST, PORT), timeout=5)
    s.sendall(b"\xff\xfd\x18\xff\xfb\x01\xff\xfb\x03\xff\xfd\x1f")
    try:
        time.sleep(0.3)
        recv_until(s, b":", 2.0)
        send(s, "look_tester")
        time.sleep(0.4)
        recv_until(s, b">", 2.0)

        # 1) Pega 2 específicos
        send(s, "get faca de cozinha")
        time.sleep(0.4)
        recv_until(s, b">", 2.0)
        send(s, "get escudo de carvalho")
        time.sleep(0.4)
        recv_until(s, b">", 2.0)

        # 2) Confirma inv
        send(s, "inventory")
        time.sleep(0.5)
        inv = recv_until(s, b">", 3.0).decode("utf-8", errors="replace")
        print("=== inv após get 2 ===")
        for ln in inv.splitlines():
            if ln.strip().startswith("-") or "Slots:" in ln or "Seu invent" in ln or "vazio" in ln.lower():
                print(f"  {ln}")

        # 3) Drop faca
        send(s, "drop faca de cozinha")
        time.sleep(0.4)
        drop_out = recv_until(s, b">", 2.0).decode("utf-8", errors="replace")
        print("\n=== drop faca de cozinha ===")
        for ln in drop_out.splitlines()[:3]:
            print(f"  {ln}")

        # 4) look — verifica que a faca voltou pro chão
        send(s, "look")
        time.sleep(0.5)
        look_out = recv_until(s, b">", 3.0).decode("utf-8", errors="replace")
        print("\n=== look (faca deve estar de volta, lore verde) ===")
        for ln in look_out.splitlines():
            if "faca" in ln.lower() and "\x1b[32m" in ln:
                print(f"  {ln[:120]}")

        # 5) drop all (só sobra escudo)
        send(s, "drop all")
        time.sleep(0.4)
        drop_all = recv_until(s, b">", 2.0).decode("utf-8", errors="replace")
        print("\n=== drop all ===")
        for ln in drop_all.splitlines()[:3]:
            print(f"  {ln}")

        # 6) inv vazio
        send(s, "inventory")
        time.sleep(0.4)
        inv2 = recv_until(s, b">", 2.0).decode("utf-8", errors="replace")
        print("\n=== inv final ===")
        for ln in inv2.splitlines()[:5]:
            if ln.strip():
                print(f"  {ln}")

        # 7) drop X que tá no chão — mensagem útil
        send(s, "drop tangerina")
        time.sleep(0.4)
        drop_tang = recv_until(s, b">", 2.0).decode("utf-8", errors="replace")
        print("\n=== drop tangerina (só no chão) ===")
        for ln in drop_tang.splitlines()[:3]:
            print(f"  {ln}")

        # 8) drop X que não existe
        send(s, "drop flor")
        time.sleep(0.4)
        drop_flor = recv_until(s, b">", 2.0).decode("utf-8", errors="replace")
        print("\n=== drop flor (não existe) ===")
        for ln in drop_flor.splitlines()[:3]:
            print(f"  {ln}")

        send(s, "quit")
    finally:
        s.close()

    # Validações
    problems = []
    if "larga" not in drop_all and "ignore" not in drop_all.lower():
        problems.append("drop all não retornou contagem")
    if "vazio" not in drop_all.lower() and "larga" not in drop_all:
        problems.append("drop all não deu feedback")
    if "pegar" not in drop_tang.lower() and "chão" not in drop_tang.lower():
        problems.append("drop tangerina não sugeriu pegar")
    if "escudo" not in inv.lower():
        problems.append("escudo não apareceu no inv após get")
    if "\x1b[32m" not in look_out or "faca" not in look_out.lower():
        problems.append("faca não voltou pro chão com lore verde")

    if problems:
        print("\n=== PROBLEMAS ===")
        for p in problems:
            print(f"  ! {p}")
        return 1
    print("\n=== PASS: drop funciona, lore verde, mensagens úteis ===")
    return 0


if __name__ == "__main__":
    sys.exit(main())
