"""Valida duas sessões Web simultâneas contra um único mundo asyncio local."""
from __future__ import annotations

import json
import os
import re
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
        except (socket.timeout, TimeoutError):
            # Após receber a resposta de um comando, um intervalo ocioso
            # encerra a leitura. Antes disso, continuamos até o prazo para
            # acomodar o handshake e os frames periódicos do mundo.
            if chunks:
                break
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
    # O handshake cria a identidade, carrega o estado e emite o primeiro frame
    # OSC. Só então enviamos uma ação do mundo, inclusive em reconexões.
    output = read_available(client)
    client.sendall(b"olhar\n")
    return client, output + read_available(client)


def assert_corruption_visible(output: str, stage: str) -> None:
    required = ('"corrupted"', '"corruption"', '"amount":', '"source":"obsidiana_de_khar"', '"corruption_multiplier":')
    for expected in required:
        if expected not in output:
            raise AssertionError(f"A corrupção de Angra não chegou ao cliente em {stage}: faltou {expected!r}; saída={output!r}")


def assert_interzonal_craft_persisted(player_path: Path) -> None:
    """Confirma no estado vivo os campos que o frame AET_STATUS não expõe."""
    saved = json.loads(player_path.read_text(encoding="utf-8"))
    crafted_items = json.loads(saved["tags"].get("component.CraftedItems.items", "[]"))
    crafted = next((item for item in crafted_items if item.get("vnum") == "O010101020001"), None)
    if crafted is None:
        raise AssertionError(f"A fabricação interzonal não persistiu o kit de vigia: {crafted_items!r}")
    effects = crafted.get("effects", {})
    for key, minimum in (("hp_bonus", 2), ("armor_bonus", 1), ("heal_power", 0.1), ("water_resist", 0.1)):
        if float(effects.get(key, 0)) < minimum:
            raise AssertionError(f"Efeito composto ausente no item fabricado: {key} em {effects!r}")
    metadata = crafted.get("metadata", {})
    if metadata.get("recipe_vnum") != "E010101020001":
        raise AssertionError(f"O VNUM canônico da receita não foi persistido: {metadata!r}")
    if metadata.get("ingredient_policy", {}).get("scope") != "worldwide":
        raise AssertionError(f"A política interzonal não foi preservada: {metadata!r}")
    ingredients = metadata.get("ingredients", [])
    expected_vnums = {"A010101070001", "A010101070002", "A010101040002"}
    actual_vnums = {item.get("vnum") for item in ingredients}
    origin_zones = {item.get("origin", {}).get("zone") for item in ingredients}
    if actual_vnums != expected_vnums or origin_zones != {4, 7}:
        raise AssertionError(
            "A proveniência interzonal do item fabricado não foi persistida: "
            f"ingredientes={ingredients!r}"
        )


def assert_styled_longsword_persisted(player_path: Path) -> None:
    """Confirma a composição de arma e a escolha de estilo fora da telemetria."""
    saved = json.loads(player_path.read_text(encoding="utf-8"))
    crafted_items = json.loads(saved["tags"].get("component.CraftedItems.items", "[]"))
    sword = next((item for item in crafted_items if item.get("vnum") == "O010101020003"), None)
    if sword is None:
        raise AssertionError(f"A espada longa estilizada não persistiu: {crafted_items!r}")
    if sword.get("metadata", {}).get("recipe_vnum") != "E010101020002":
        raise AssertionError(f"O VNUM da receita de espada não persistiu: {sword!r}")
    if sword.get("metadata", {}).get("style_id") != "elfic_longblade":
        raise AssertionError(f"O estilo escolhido não persistiu na espada: {sword!r}")
    effects = sword.get("effects", {})
    if float(effects.get("accuracy", 0)) < 2 or float(effects.get("damage", 0)) <= 3:
        raise AssertionError(f"Os modificadores do estilo élfico não chegaram à espada: {effects!r}")


def main() -> None:
    with tempfile.TemporaryDirectory() as live_root:
        players_dir = Path(live_root) / "players"
        players_dir.mkdir(parents=True, exist_ok=True)
        midas_dir = Path(live_root) / "midas"
        midas_dir.mkdir(parents=True, exist_ok=True)
        # O cenário percorre provisões, forja e botica. O saldo é explícito e
        # isolado no estado temporário do smoke, sem alterar a economia real.
        (midas_dir / "wallets.json").write_text(
            json.dumps({"PWEB0000000002": 100}), encoding="utf-8"
        )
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
        # A receita vem da zona 02; seus ingredientes vêm das zonas 07 e 04.
        (players_dir / "PWEB0000000002.json").write_text(json.dumps({
            "current_room": "R010101020001",
            "tags": {
                "component.Character.level": 5,
                "component.Character.xp": 0.0,
                "component.Skills.craft": 100,
                "component.Skills.xp_craft": 0.0,
                "component.Skills.forge": 100,
                "component.Skills.xp_forge": 0.0,
                "component.Skills.recipes_known": json.dumps(["E010101020001", "E010101020002"]),
                "component.Skills.craft_styles_known": json.dumps(["elfic_longblade"]),
                "component.Inventory.body_slots": 12,
                "component.Inventory.body_weight": 50.0,
                "component.Inventory.body_weight_current": 0.0,
                "component.Inventory.items": json.dumps([
                    {"vnum": "A010101070001", "qty": 1},
                    {"vnum": "A010101070002", "qty": 1},
                    {"vnum": "A010101040002", "qty": 1},
                    {"vnum": "A010101130001", "qty": 5},
                    {"vnum": "A010101070001", "qty": 1},
                    {"vnum": "A010101100001", "qty": 1},
                    {"vnum": "A010101190001", "qty": 1},
                ]),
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
        # O núcleo escreve telemetria de mundo a cada tick. Um PIPE sem leitor
        # enche durante o cenário E2E e bloqueia o loop assíncrono; DEVNULL
        # preserva o smoke como um teste de rede, não de captura de logs.
        process = subprocess.Popen(
            [sys.executable, "engine/main.py"],
            cwd=ROOT,
            env=env,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            text=True,
        )
        clients: list[socket.socket] = []
        try:
            wait_for_port(process)
            first, first_output = open_player("PWEB0000000001", "Aurora", "orc", "guerreiro")
            clients.append(first)
            second, second_output = open_player("PWEB0000000002", "Boreal", "elfo", "mago")
            clients.append(second)
            if "Cratera de Khar" not in first_output or "Portão do Dique" not in second_output:
                raise AssertionError(f"As sessões não iniciaram nas salas esperadas da cartografia reconstruída. primeira={first_output!r} segunda={second_output!r}")
            for expected in ('"zoneName":"Valedouro"', '"continentName":"Thariel"', '"regionName":"Marca de Sarn"', '"districtName":"Dique de Valedouro"'):
                if expected not in second_output:
                    raise AssertionError(f"O status inicial não enviou o contexto cartográfico {expected!r}: {second_output!r}")
            for expected, output in (("postura_firme", first_output), ("centelha", second_output)):
                if expected not in output or '"vocationTree"' not in output:
                    raise AssertionError(f"A árvore de vocação não foi enviada à sessão web: {output!r}")
            if '"citadel"' not in second_output or '"cityId":"omphalia"' not in second_output:
                raise AssertionError(f"A telemetria cívica de Valedouro não foi enviada à sessão web: {second_output!r}")

            city_output = send_commands(second, "cidade status", "cidade obras")
            for expected in ("Valedouro", "prefeita", "Segunda forja comunal"):
                if expected not in city_output:
                    raise AssertionError(f"O comando cidade não expôs o estado urbano esperado {expected!r}: {city_output!r}")

            systems_output = send_commands(first, "aceitar first_steps", "jurar dawnwardens")
            for expected in ("Destino aceito", "Juramento firmado", '"systems"', '"dawnwardens":10'):
                if expected not in systems_output:
                    raise AssertionError(f"O fluxo de sistemas não expôs {expected!r}: {systems_output!r}")

            corruption_output = send_commands(first, "coletar", "olhar")
            assert_corruption_visible(corruption_output, "após a coleta na Coroa de Khar")
            first.close()
            clients.remove(first)
            time.sleep(0.35)
            reconnected, reconnect_output = open_player("PWEB0000000001", "Aurora", "orc", "guerreiro")
            clients.append(reconnected)
            assert_corruption_visible(reconnect_output, "após a reconexão")

            merchant_output = send_commands(
                second,
                "leste",
                "falar mercador ambulante 1",
                "comprar pão do dique",
            )
            for expected in ("Carroça de provisões de Valedouro", "pão do dique", "Você compra"):
                if expected not in merchant_output:
                    raise AssertionError(
                        "O diálogo ou o comércio declarado do morador não respondeu "
                        f"como esperado ({expected!r}): {merchant_output!r}"
                    )

            moved_output = send_commands(second, "leste", "leste", "olhar")
            if "Rua dos Ofícios" not in moved_output:
                raise AssertionError(f"A conexão entre zonas não respondeu ao movimento multiplayer: {moved_output!r}")
            if '"zoneName":"Valedouro"' not in moved_output:
                raise AssertionError(f"O status não preservou o nome da zona após navegação: {moved_output!r}")

            # O percurso acima termina na Rua dos Ofícios. Beren só transfere
            # o broquel depois de fabricá-lo por Angra com reservas da cidade.
            forge_output = send_commands(second, "falar Beren 1", "comprar grampos de muralha")
            for expected in ("Forja de Beren", "grampos de muralha", "Você compra"):
                if expected not in forge_output:
                    raise AssertionError(
                        "O ferreiro não fabricou e transferiu sua oferta declarada "
                        f"como esperado ({expected!r}): {forge_output!r}"
                    )

            # Da Rua dos Ofícios, a botica fica depois da Estalagem e do Pouso
            # dos Recém-chegados. A compra cobre a produção real da poção por
            # Ilyon na própria bancada.
            apothecary_output = send_commands(second, "leste", "leste", "leste", "falar Ilyon 1", "comprar bálsamo da nascente")
            for expected in ("Botica da Nascente", "bálsamo da nascente", "Você compra"):
                if expected not in apothecary_output:
                    raise AssertionError(
                        "O boticário não preparou e transferiu sua oferta declarada "
                        f"como esperado ({expected!r}): {apothecary_output!r}"
                    )

            # A encomenda começa na forja, mas a espera vem após validar os
            # dois balcões independentes. Assim o cenário mede só a fila de
            # trabalho, não o estoque transitório de outro ofício.
            send_commands(second, "oeste", "oeste", "oeste", "falar Beren 1")
            order_output = send_commands(second, "encomendar grampos de muralha")
            if "Encomenda EC" not in order_output or "cobres ficam reservados" not in order_output:
                raise AssertionError(f"A forja não registrou a encomenda com pagamento reservado: {order_output!r}")
            order_id_match = re.search(r"Encomenda (EC\d+)", order_output)
            if not order_id_match:
                raise AssertionError(f"O identificador persistente da encomenda não foi exibido: {order_output!r}")
            order_id = order_id_match.group(1)
            # Duas passagens cívicas acionam a cadência declarada da oficina.
            # O tick do smoke é 0,4 s e a cidade avança a cada 12 ticks.
            time.sleep(11.0)
            order_status = send_commands(second, "encomendas")
            if f"{order_id} · ready" not in order_status:
                raise AssertionError(f"A encomenda não foi fabricada pelo ciclo urbano: {order_status!r}")
            claim_output = send_commands(second, f"retirar encomenda {order_id}")
            if "A autoria, qualidade e ingredientes" not in claim_output:
                raise AssertionError(f"A forja não transferiu a instância reservada da encomenda: {claim_output!r}")

            # O jogador retorna à Rua dos Ofícios para exercer também a
            # fabricação interzonal no mesmo smoke.
            # Já estamos na Rua dos Ofícios após retirar a encomenda.

            # O percurso acima termina na Rua dos Ofícios, que abriga a forja
            # comunal de Valedouro. Não retornamos ao portão antes de fabricar.
            craft_output = ""
            # A perícia tem uma rolagem legítima; falhas devolvem os materiais.
            # Cada receita é repetida de forma limitada para que o smoke cubra
            # o resultado persistido, sem alterar a probabilidade do jogo.
            kit_output = ""
            for _attempt in range(5):
                kit_output += send_commands(
                    second,
                    "craft E010101020001",
                    "1",  # madeira de Tior — wood, zona 07
                    "1",  # seiva de Tior — reagent, zona 07
                    "2",  # cera de abelha — reagent, zona 04
                    "sim",
                )
                if "kit de vigia" in kit_output and "Você forjou" in kit_output:
                    break
            craft_output += kit_output
            sword_output = ""
            for _attempt in range(5):
                sword_output += send_commands(
                    second,
                    "craft E010101020002",
                    "1",  # cinco barras de ferro rubro — metal, zona 13
                    "1",  # madeira de Tior — wood, zona 07
                    "1",  # pele de enguia — leather, zona 10
                    "1",  # pérola cinzenta — gem, zona 19
                    "elfic_longblade",  # estilo élfico, aprendido pelo personagem
                    "sim",
                )
                if "Espada Longa" in sword_output and "Você forjou" in sword_output:
                    break
            craft_output += sword_output + send_commands(second, "inventory")
            if "kit de vigia" not in craft_output or "Espada Longa" not in craft_output or "Você forjou" not in craft_output:
                raise AssertionError(f"A fabricação interzonal não chegou à sessão: {craft_output!r}")
            second.close()
            clients.remove(second)
            time.sleep(0.35)
            assert_interzonal_craft_persisted(players_dir / "PWEB0000000002.json")
            assert_styled_longsword_persisted(players_dir / "PWEB0000000002.json")
            print("multiplayer smoke passed: two concurrent web identities share one asyncio world")
        except Exception:
            process.terminate()
            try:
                process.wait(timeout=4)
            except subprocess.TimeoutExpired:
                process.kill()
            raise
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
