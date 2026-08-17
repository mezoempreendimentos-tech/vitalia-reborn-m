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


def send_commands(client: socket.socket, *commands: str) -> str:
    """Envia ações uma a uma para não depender do agrupamento de pacotes TCP."""
    output: list[str] = []
    for command in commands:
        client.sendall(f"{command}\n".encode("utf-8"))
        output.append(read_available(client))
    return "".join(output)


def open_player(character_key: str, display_name: str, heritage: str, vocation: str) -> tuple[socket.socket, str]:
    client = socket.create_connection(("127.0.0.1", PORT), timeout=2)
    preamble = json.dumps({"characterKey": character_key, "displayName": display_name, "heritage": heritage, "vocation": vocation}, ensure_ascii=False)
    client.sendall(f"@AETHERNUS_WEB {preamble}\n".encode("utf-8"))
    client.sendall(b"olhar\n")
    return client, read_available(client)


def assert_corruption_visible(output: str, stage: str) -> None:
    required = ('"corrupted"', '"corruption"', '"amount":12', '"source":"obsidiana_de_khar"')
    for expected in required:
        if expected not in output:
            raise AssertionError(f"A corrupção de Angra não chegou ao cliente em {stage}: faltou {expected!r}; saída={output!r}")


def main() -> None:
    with tempfile.TemporaryDirectory() as live_root:
        players_dir = Path(live_root) / "players"
        players_dir.mkdir(parents=True, exist_ok=True)
        (players_dir / "PWEB0000000001.json").write_text(json.dumps({
            "current_room": "R010101210003",
            "tags": {
                "component.Character.level": 20,
                "component.Character.xp": 0.0,
                "component.Skills.gather": 100,
                "component.Skills.xp_gather": 0.0,
                "component.Skills.recipes_known": "",
                "component.Inventory.body_slots": 10,
                "component.Inventory.body_weight": 50.0,
                "component.Inventory.body_weight_current": 0.0,
                "component.Inventory.items": "",
                "component.Inventory.containers": "",
                "component.CraftedItems.items": "",
                "component.Health.hp": 100,
                "component.Health.max_hp": 100,
                "component.Health.regen": 0,
                "component.Mana.mp": 100,
                "component.Mana.max_mp": 100,
                "component.Mana.regen": 0,
                "component.Stamina.stamina": 100,
                "component.Stamina.max_stamina": 100,
                "component.Stamina.regen": 1,
            },
        }), encoding="utf-8")
        env = {**os.environ, "YGGDRASIL_TELNET_HOST": "127.0.0.1", "YGGDRASIL_TELNET_PORT": str(PORT), "YGGDRASIL_TICK_SECONDS": "0.4", "AETHERNUS_LIVE_ROOT": live_root}
        process = subprocess.Popen([sys.executable, "engine/main.py"], cwd=ROOT, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        clients: list[socket.socket] = []
        try:
            wait_for_port(process)
            first, first_output = open_player("PWEB0000000001", "Aurora", "ferrum", "vanguard")
            clients.append(first)
            second, second_output = open_player("PWEB0000000002", "Boreal", "silvano", "arcanist")
            clients.append(second)
            if "Cratera de Khar" not in first_output or "Portão de Brasa" not in second_output:
                raise AssertionError(f"As sessões não iniciaram nas salas esperadas da cartografia reconstruída. primeira={first_output!r} segunda={second_output!r}")
            for expected, output in (("postura_firme", first_output), ("centelha", second_output)):
                if expected not in output or '"vocationTree"' not in output:
                    raise AssertionError(f"A árvore de vocação não foi enviada à sessão web: {output!r}")
            moved_output = send_commands(second, "leste", "leste", "norte", "norte", "olhar")
            if "Bairro dos Caldeireiros" not in moved_output:
                raise AssertionError(f"A conexão entre zonas não respondeu ao movimento multiplayer: {moved_output!r}")
            systems_output = send_commands(first, "aceitar first_steps", "jurar dawnwardens", "carteira", "hora", "mutações")
            for expected in ("Destino aceito", "Juramento firmado", "Você carrega", "Kairós marca", "Mutação:", '"systems"', '"dawnwardens":10'):
                if expected not in systems_output:
                    raise AssertionError(f"O fluxo de sistemas não expôs {expected!r}: {systems_output!r}")

            corruption_output = send_commands(first, "coletar", "olhar")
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
