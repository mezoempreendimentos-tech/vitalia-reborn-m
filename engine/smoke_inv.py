"""Smoke E2E inventario + equipment — dispara WS pra spawnar Python, depois telnet 4010."""
import asyncio
import json
import socket
import sys
import time

import urllib.request

HOST = "127.0.0.1"
HTTP_PORT = 3000
TELNET_PORT = 4010


def trigger_ws():
    """Conecta no WebSocket bridge pra forçar o server a spawnar o engine Python."""
    try:
        urllib.request.urlopen(f"http://{HOST}:{HTTP_PORT}/jogar", timeout=2)
    except Exception:
        pass


def recv_until(s, markers, timeout=3.0, max_buf=3000):
    s.settimeout(timeout)
    buf = b""
    end = time.time() + timeout
    while time.time() < end:
        try:
            chunk = s.recv(4096)
        except socket.timeout:
            break
        if not chunk:
            break
        buf += chunk
        for m in markers:
            if m in buf:
                return buf
        if len(buf) > max_buf:
            break
    return buf


def send_and_recv(s, cmd, markers, wait=0.4, timeout=2.0, max_buf=2000):
    s.sendall((cmd + "\n").encode("utf-8"))
    time.sleep(wait)
    return recv_until(s, markers, timeout=timeout, max_buf=max_buf)


def main():
    # Garante que o Python está rodando
    print("=== triggering Python spawn via WS ===")
    trigger_ws()
    time.sleep(4)
    # Confirma que a porta 4010 está aberta
    try:
        s = socket.create_connection((HOST, TELNET_PORT), timeout=3)
    except Exception as e:
        print(f"ERRO: engine não subiu na 4010: {e}")
        sys.exit(1)
    print(f"OK: conectado em {HOST}:{TELNET_PORT}")
    time.sleep(0.4)
    banner = recv_until(s, [b">>"], timeout=2.0)
    print("\n=== BANNER ===")
    print(banner.decode("utf-8", errors="replace")[:300])

    # Login
    print("\n=== login ===")
    s.sendall(b"smoke_inv\n")
    time.sleep(0.5)
    s.sendall(b"s\n")
    time.sleep(0.6)
    resp = recv_until(s, [b">>"], timeout=2.0)
    print(resp.decode("utf-8", errors="replace")[:500])

    # Pega tudo
    print("\n=== pegar tudo ===")
    resp = send_and_recv(s, "pegar tudo", [b">>"], wait=1.2, timeout=2.0)
    print(resp.decode("utf-8", errors="replace")[:500])

    # Inventário ANTES
    print("\n=== inv (ANTES) ===")
    resp = send_and_recv(s, "inv", [b">>", b"Invent"], wait=0.4, timeout=1.5)
    print(resp.decode("utf-8", errors="replace")[:1500])

    # Equipa 3 items
    print("\n=== empunhar espada ===")
    resp = send_and_recv(s, "empunhar espada", [b">>"], wait=0.4)
    print(resp.decode("utf-8", errors="replace")[:400])

    print("\n=== equipar brinco ===")
    resp = send_and_recv(s, "equipar brinco", [b">>"], wait=0.4)
    print(resp.decode("utf-8", errors="replace")[:400])

    print("\n=== vestir capuz ===")
    resp = send_and_recv(s, "vestir capuz", [b">>"], wait=0.4)
    print(resp.decode("utf-8", errors="replace")[:400])

    # Inventário DEPOIS — deve ter MENOS items
    print("\n=== inv (DEPOIS de equipar 3) ===")
    resp = send_and_recv(s, "inv", [b">>", b"Invent"], wait=0.4, timeout=1.5)
    print(resp.decode("utf-8", errors="replace")[:1500])

    # Comando equipment novo
    print("\n=== equipment (cmd novo) ===")
    resp = send_and_recv(s, "equipment", [b">>", b"Equipamento"], wait=0.4, timeout=1.5)
    print(resp.decode("utf-8", errors="replace")[:1500])

    # Desequipa a espada
    print("\n=== desempunhar (unwield) ===")
    resp = send_and_recv(s, "desempunhar", [b">>"], wait=0.4)
    print(resp.decode("utf-8", errors="replace")[:400])

    # Inventário final — deve ter MAIS items (espada voltou)
    print("\n=== inv (DEPOIS de desequipar) ===")
    resp = send_and_recv(s, "inv", [b">>", b"Invent"], wait=0.4, timeout=1.5)
    print(resp.decode("utf-8", errors="replace")[:1500])

    s.close()
    print("\n=== DONE ===")


if __name__ == "__main__":
    main()
