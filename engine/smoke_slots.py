"""Smoke test dos 22 slots via telnet direto (sem bridge)."""
import socket
import time
import sys

HOST = "127.0.0.1"
PORT = 4000


def recv_until(s, markers, timeout=3.0, max_buf=3000):
    """Recebe até um dos markers aparecer ou timeout/max_buf."""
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


def main():
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.settimeout(3)
    s.connect((HOST, PORT))
    time.sleep(0.4)
    banner = recv_until(s, [b">>"], timeout=2.0)
    print("=== BANNER ===")
    print(banner.decode("utf-8", errors="replace")[:400])

    print("\n=== login (test_smoke) ===")
    s.sendall(b"test_smoke\n")
    time.sleep(0.4)
    s.sendall(b"s\n")
    time.sleep(0.6)
    resp = recv_until(s, [b">>"], timeout=2.0)
    print(resp.decode("utf-8", errors="replace")[:1500])

    print("\n=== pegar tudo ===")
    s.sendall(b"pegar tudo\n")
    time.sleep(1.0)
    resp = recv_until(s, [b"Equipamento", b">>"], timeout=2.0, max_buf=2500)
    print(resp.decode("utf-8", errors="replace")[:1500])

    print("\n=== empunhar espada (main_hand) ===")
    s.sendall(b"empunhar espada\n")
    time.sleep(0.4)
    resp = recv_until(s, [b">>"], timeout=1.5)
    print(resp.decode("utf-8", errors="replace")[:600])

    print("\n=== escudo escudo (off_hand via cmd_shield) ===")
    s.sendall(b"escudo escudo\n")
    time.sleep(0.4)
    resp = recv_until(s, [b">>"], timeout=1.5)
    print(resp.decode("utf-8", errors="replace")[:600])

    print("\n=== vestir giba (body) ===")
    s.sendall(b"vestir giba\n")
    time.sleep(0.4)
    resp = recv_until(s, [b">>"], timeout=1.5)
    print(resp.decode("utf-8", errors="replace")[:600])

    print("\n=== equipar anel (finger_l) ===")
    s.sendall(b"equipar anel\n")
    time.sleep(0.4)
    resp = recv_until(s, [b">>"], timeout=1.5)
    print(resp.decode("utf-8", errors="replace")[:600])

    print("\n=== equipar brinco (ear_l) ===")
    s.sendall(b"equipar brinco\n")
    time.sleep(0.4)
    resp = recv_until(s, [b">>"], timeout=1.5)
    print(resp.decode("utf-8", errors="replace")[:600])

    print("\n=== equipar pulseira (wrist_l) ===")
    s.sendall(b"equipar pulseira\n")
    time.sleep(0.4)
    resp = recv_until(s, [b">>"], timeout=1.5)
    print(resp.decode("utf-8", errors="replace")[:600])

    print("\n=== vestir capuz (head) ===")
    s.sendall(b"vestir capuz\n")
    time.sleep(0.4)
    resp = recv_until(s, [b">>"], timeout=1.5)
    print(resp.decode("utf-8", errors="replace")[:600])

    print("\n=== segurar tocha (off_hand, will REPLACE shield) ===")
    s.sendall(b"segurar tocha\n")
    time.sleep(0.4)
    resp = recv_until(s, [b">>"], timeout=1.5)
    print(resp.decode("utf-8", errors="replace")[:600])

    print("\n=== luz lanterna (light slot - nao consome off_hand) ===")
    s.sendall(b"luz lanterna\n")
    time.sleep(0.4)
    resp = recv_until(s, [b">>"], timeout=1.5)
    print(resp.decode("utf-8", errors="replace")[:600])

    print("\n=== olhar (ver equipamento no look) ===")
    s.sendall(b"olhar\n")
    time.sleep(0.5)
    resp = recv_until(s, [b">>", b"Equipamento:"], timeout=2.0, max_buf=4000)
    print(resp.decode("utf-8", errors="replace")[:3000])

    s.close()


if __name__ == "__main__":
    main()
