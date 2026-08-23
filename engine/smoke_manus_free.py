"""Smoke E2E: Manus-free TS server.

Conecta no WS do TS server (:3000/api/mud), valida que o bridge
aceita character_key direto (sem OAuth Manus), e faz look no Limbo.
"""
from __future__ import annotations
import json
import socket
import struct
import sys
import time


def recv_ws_frame(sock: socket.socket, timeout: float = 2.0) -> bytes | None:
    sock.settimeout(timeout)
    try:
        header = b""
        while len(header) < 2:
            chunk = sock.recv(2 - len(header))
            if not chunk:
                return None
            header += chunk
        opcode = header[0] & 0x0F
        plen = header[1] & 0x7F
        if plen == 126:
            sock.settimeout(timeout)
            ext = b""
            while len(ext) < 2:
                ext += sock.recv(2 - len(ext))
            plen = struct.unpack(">H", ext)[0]
        elif plen == 127:
            sock.settimeout(timeout)
            ext = b""
            while len(ext) < 8:
                ext += sock.recv(8 - len(ext))
            plen = struct.unpack(">Q", ext)[0]
        if plen > 1_000_000:
            return None
        payload = b""
        sock.settimeout(timeout)
        while len(payload) < plen:
            chunk = sock.recv(plen - len(payload))
            if not chunk:
                return None
            payload += chunk
        if opcode == 0x8 or opcode == 0x9:
            return b""
        return payload
    except socket.timeout:
        return None


def main() -> int:
    host, port = "127.0.0.1", 3000
    print(f"=== Conectando no TS server em {host}:{port}/api/mud ===")
    sock = socket.create_connection((host, port), timeout=5)
    key = "dGhlIHNhbXBsZSBub25jZQ=="
    handshake = (
        f"GET /api/mud HTTP/1.1\r\n"
        f"Host: {host}:{port}\r\n"
        f"Upgrade: websocket\r\n"
        f"Connection: Upgrade\r\n"
        f"Sec-WebSocket-Key: {key}\r\n"
        f"Sec-WebSocket-Version: 13\r\n"
        f"\r\n"
    )
    sock.sendall(handshake.encode())
    sock.settimeout(2)
    chunks = []
    try:
        while True:
            chunk = sock.recv(4096)
            if not chunk:
                break
            chunks.append(chunk)
            if b"\r\n\r\n" in b"".join(chunks):
                break
    except socket.timeout:
        pass
    response = b"".join(chunks).decode("utf-8", errors="replace")
    if "101" not in response:
        print("FAIL upgrade")
        return 1
    print("WS upgrade OK")
    # Drain frames for 4 seconds (autolook fires 150ms after @AETHERNUS_WEB)
    time.sleep(0.5)
    all_messages = []
    for _ in range(30):
        f = recv_ws_frame(sock, timeout=0.4)
        if f is None or f == b"":
            continue
        text = f.decode("utf-8", errors="replace")
        for line in text.split("\n"):
            if line.startswith("{"):
                try:
                    msg = json.loads(line)
                    all_messages.append(msg)
                except Exception:
                    pass
    sock.close()
    print(f"Got {len(all_messages)} JSON frames")
    # Check
    has_character = any(m.get("type") == "connection" and m.get("character", {}).get("characterKey") for m in all_messages)
    has_look = any(m.get("type") == "output" and "O Vazio" in (m.get("output") or "") for m in all_messages)
    has_lore = any(
        m.get("type") == "output" and any(
            k in (m.get("output") or "")
            for k in ["foi largada", "foi largado", "está encostada", "está encostado",
                      "jaz dobrada", "jaz dobrado", "brilha discretamente"]
        )
        for m in all_messages
    )
    print(f"Has characterKey frame: {has_character}")
    print(f"Has look (O Vazio) output: {has_look}")
    print(f"Has procedural lore (gender-aware verbs): {has_lore}")
    if has_character and has_look and has_lore:
        print("=== PASS: TS bridge Manus-free + lore procedural visivel ===")
        return 0
    return 1


if __name__ == "__main__":
    sys.exit(main())
