"""Smoke test do equipment system via telnet direto no engine."""
import socket
import sys
import time


def main():
    host = "127.0.0.1"
    port = 4010
    s = socket.create_connection((host, port), timeout=10)
    s.settimeout(2)

    def recv_all(timeout=2.0):
        s.settimeout(timeout)
        buf = b""
        try:
            while True:
                chunk = s.recv(4096)
                if not chunk:
                    break
                buf += chunk
        except socket.timeout:
            pass
        return buf.decode("utf-8", errors="replace")

    def send(cmd):
        s.sendall((cmd + "\n").encode("utf-8"))
        time.sleep(0.5)
        return recv_all(1.0)

    # Banner inicial
    print("=" * 60)
    print("BANNER:")
    print(recv_all(2.0))
    print("=" * 60)

    # Login mock: personagem web
    print("\n[HAND] @AETHERNUS_WEB test")
    s.sendall(b"@AETHERNUS_WEB {\"userId\": 1, \"characterKey\": \"PWEB0000000001\", \"displayName\": \"Smoke\", \"heritage\": \"humano\", \"vocation\": \"guerreiro\"}\n")
    time.sleep(0.3)
    print(recv_all(1.5))

    # Comandos a testar
    commands = [
        "olhar",
        "pegar tudo",
        "inventario",
        "wield espada",
        "vestir gibão",  # nome exato
        "vestir gibao",  # sem til
        "equipar anel",
        "olhar",
        "unwield",
        "olhar",
    ]

    for cmd in commands:
        print(f"\n>>> {cmd}")
        resp = send(cmd)
        # Limpa ANSI pra output legível
        import re
        clean = re.sub(r"\x1b\[[0-9;]*[A-Za-z]", "", resp)
        clean = re.sub(r"\r", "", clean)
        # Filtra frames JSON de status
        clean = re.sub(r"\x1b\]9;AET_STATUS;.*?\x07", "[STATUS_FRAME]", clean, flags=re.S)
        print(clean.strip()[-1500:] if len(clean.strip()) > 1500 else clean.strip())

    s.close()


if __name__ == "__main__":
    main()
