"""Smoke E2E: couro skinado aparece com lore verde no chão.

Cenário:
1. Conecta
2. Pega faca de esfolar
3. Ataca espectro até matar
4. Skin o espectro → couro no chão
5. Look — verifica que couro aparece com lore verde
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

        # 1) Pega faca de esfolar
        send(s, "get faca de esfolar")
        time.sleep(0.4)
        out = recv_until(s, b">", 2.0).decode("utf-8", errors="replace")
        print("=== get faca de esfolar ===")
        for ln in out.splitlines()[:3]:
            print(f"  {ln}")

        # 2) Equipa faca de esfolar (skin requer equip)
        send(s, "wield faca de esfolar")
        time.sleep(0.4)
        out = recv_until(s, b">", 2.0).decode("utf-8", errors="replace")
        print("\n=== wield faca de esfolar ===")
        for ln in out.splitlines()[:3]:
            print(f"  {ln}")

        # 3) Ataca espectro até morrer (5x tentativas)
        for i in range(8):
            send(s, "atacar espectro")
            time.sleep(0.7)
            out = recv_until(s, b">", 2.0).decode("utf-8", errors="replace")
            text = " ".join(out.split())
            print(f"  ataque {i+1}: {text[:140]}")
            if "morreu" in text.lower() or "morto" in text.lower() or "mata" in text.lower() or "venceu" in text.lower():
                break

        # 4) Tenta skin
        send(s, "skin espectro")
        time.sleep(0.7)
        out = recv_until(s, b">", 2.0).decode("utf-8", errors="replace")
        print("\n=== skin espectro ===")
        for ln in out.splitlines()[:5]:
            print(f"  {ln}")

        # 5) Look — verifica que couro apareceu
        send(s, "look")
        time.sleep(0.5)
        look = recv_until(s, b">", 3.0).decode("utf-8", errors="replace")
        print("\n=== look (couro deve ter lore verde) ===")
        couro_lines = [ln for ln in look.splitlines() if "couro" in ln.lower()]
        for ln in couro_lines:
            print(f"  {ln[:140]}")

        # 6) Drop couro
        send(s, "drop couro")
        time.sleep(0.4)
        out = recv_until(s, b">", 2.0).decode("utf-8", errors="replace")
        print("\n=== drop couro ===")
        for ln in out.splitlines()[:3]:
            print(f"  {ln}")

        # 7) Look final
        send(s, "look")
        time.sleep(0.5)
        look2 = recv_until(s, b">", 3.0).decode("utf-8", errors="replace")
        print("\n=== look final (couro no chão) ===")
        for ln in look2.splitlines():
            if "couro" in ln.lower() and "\x1b[" in ln:
                print(f"  {ln[:140]}")

        send(s, "quit")
    finally:
        s.close()

    # Valida
    problems = []
    if not any("couro" in ln.lower() and "\x1b[32m" in ln for ln in look.splitlines() + look2.splitlines()):
        problems.append("couro não apareceu com cor verde no look")

    if problems:
        print("\n=== PROBLEMAS ===")
        for p in problems:
            print(f"  ! {p}")
        return 1
    print("\n=== PASS: couro com lore verde no chão ===")
    return 0


if __name__ == "__main__":
    sys.exit(main())
