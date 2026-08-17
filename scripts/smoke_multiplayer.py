"""Valida duas sessões Web simultâneas contra um único mundo asyncio local."""
from __future__ import annotations

import json
import os
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
PORT = 4021


def wait_for_port(process: subprocess.Popen[str]) -> None:
    deadline = time.time() + 10
    while time.time() < deadline:
        if process.poll() is not None:
            output = process.stdout.read() if process.stdout else ""
            raise RuntimeError(f"O núcleo encerrou durante o boot:\n{output}")
        try:
            with socket.create_connection(("127.0.0.1", PORT), timeout=0.3):
                return
        except OSError:
            time.sleep(0.1)
    raise TimeoutError("O núcleo não abriu a porta do smoke test.")


def read_available(client: socket.socket) -> str:
    chunks: list[bytes] = []
    deadline = time.monotonic() + 2.5
    client.settimeout(0.25)
    while time.monotonic() < deadline:
        try:
            chunk = client.recv(8192)
            if not chunk:
                break
            chunks.append(chunk)
        except TimeoutError:
            continue
    return b"".join(chunks).decode("utf-8", errors="replace")


def open_player(character_key: str, display_name: str, heritage: str, vocation: str) -> tuple[socket.socket, str]:
    client = socket.create_connection(("127.0.0.1", PORT), timeout=2)
    preamble = json.dumps({"characterKey": character_key, "displayName": display_name, "heritage": heritage, "vocation": vocation}, ensure_ascii=False)
    client.sendall(f"@AETHERNUS_WEB {preamble}\n".encode("utf-8"))
    client.sendall(b"olhar\n")
    return client, read_available(client)


def assert_corruption_visible(output: str, stage: str) -> None:
    required = ('"corrupted"', '"corruption"', '"amount":12', '"source":"veio_de_khar"')
    for expected in required:
        if expected not in output:
            raise AssertionError(f"A corrupção de Angra não chegou ao cliente em {stage}: faltou {expected!r}; saída={output!r}")


def main() -> None:
    with tempfile.TemporaryDirectory() as live_root:
        env = {**os.environ, "YGGDRASIL_TELNET_HOST": "127.0.0.1", "YGGDRASIL_TELNET_PORT": str(PORT), "YGGDRASIL_TICK_SECONDS": "0.4", "AETHERNUS_LIVE_ROOT": live_root}
        process = subprocess.Popen([sys.executable, "engine/main.py"], cwd=ROOT, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        clients: list[socket.socket] = []
        try:
            wait_for_port(process)
            first, first_output = open_player("PWEB0000000001", "Aurora", "ferrum", "vanguard")
            clients.append(first)
            second, second_output = open_player("PWEB0000000002", "Boreal", "silvano", "arcanist")
            clients.append(second)
            if "Porta Calcinada" not in first_output or "Porta Calcinada" not in second_output:
                raise AssertionError(f"As sessões não iniciaram na zona pública de entrada. primeira={first_output!r} segunda={second_output!r}")
            for expected, output in (("postura_firme", first_output), ("centelha", second_output)):
                if expected not in output or '"vocationTree"' not in output:
                    raise AssertionError(f"A árvore de vocação não foi enviada à sessão web: {output!r}")
            first.sendall(b"leste\nleste\nleste\nnorte\nolhar\n")
            time.sleep(0.25)
            moved_output = read_available(first)
            if "Mercado das Lanternas" not in moved_output:
                raise AssertionError(f"A conexão entre zonas não respondeu ao movimento multiplayer: {moved_output!r}")
            first.sendall("aceitar first_steps\njurar dawnwardens\ncarteira\nhora\nmutações\n".encode("utf-8"))
            systems_output = read_available(first)
            for expected in ("Destino aceito", "Juramento firmado", "Você carrega", "Kairós marca", "Mutação:", '"systems"', '"dawnwardens":10'):
                if expected not in systems_output:
                    raise AssertionError(f"O fluxo de sistemas não expôs {expected!r}: {systems_output!r}")

            # A travessia anterior já colocou Aurora na segunda zona. Cada trecho
            # seguinte percorre três salas a leste e a transição norte; de 2 a 20
            # há dezoito transições. O veio corrompido fica na segunda sala de Khar.
            route_to_khar = ("leste\nleste\nleste\nnorte\n" * 18) + "leste\ncoletar\nolhar\n"
            first.sendall(route_to_khar.encode("utf-8"))
            corruption_output = read_available(first)
            assert_corruption_visible(corruption_output, "após a coleta na Coroa de Khar")

            first.close()
            clients.remove(first)
            time.sleep(0.35)
            reconnected, reconnect_output = open_player("PWEB0000000001", "Aurora", "ferrum", "vanguard")
            clients.append(reconnected)
            assert_corruption_visible(reconnect_output, "após a reconexão")
            print("multiplayer smoke passed: two concurrent web identities share one asyncio world")
        finally:
            for client in clients:
                client.close()
            process.terminate()
            try:
                process.wait(timeout=4)
            except subprocess.TimeoutExpired:
                process.kill()


if __name__ == "__main__":
    main()
