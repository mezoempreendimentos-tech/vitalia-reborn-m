"""Smoke test E2E para o novo protocolo de auth da bridge.

Cenários:
  1. auth_required chega ao conectar
  2. auth_check de nome NOVO → "new"
  3. auth_create do mesmo nome → "ok" + characterKey
  4. auth_check de mesmo nome → "exists"
  5. auth_login com senha errada → "error" wrong_password
  6. auth_login com senha certa → "ok"
  7. connect → connection.connected + output do mundo
  8. auth_create com nome duplicado → "error" name_taken

Roda contra a stack local (TS :3000, engine :4020). Dependência: websockets.
"""

from __future__ import annotations

import asyncio
import json
import os
import sys
import time
from pathlib import Path

# Adiciona o path para o módulo do engine
ENGINE_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(ENGINE_DIR))

try:
    import websockets
except ImportError:
    print("FAIL: módulo 'websockets' não está instalado. pip install websockets")
    sys.exit(2)

WS_URL = os.environ.get("AETHERNUS_WS_URL", "ws://127.0.0.1:3000/api/mud")


class AuthState:
    def __init__(self) -> None:
        self.messages: list[dict] = []
        self.got = {
            "auth_required": False,
            "auth_state_exists": False,
            "auth_state_new": False,
            "auth_result_ok": False,
            "auth_result_ok_with_user": False,
            "auth_result_error": False,
            "connection_connected": False,
            "world_output": False,
        }
        self.last_error: str | None = None
        self.user: dict | None = None
        self.world_lines: list[str] = []


async def collect_until(ws, predicate, timeout: float = 5.0) -> list[dict]:
    """Consome mensagens até predicate(state) ser True ou timeout."""
    auth = ws.auth  # type: ignore[attr-defined]
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            remaining = max(0.05, deadline - time.monotonic())
            msg = await asyncio.wait_for(ws.recv(), timeout=remaining)
        except asyncio.TimeoutError:
            break
        except websockets.ConnectionClosed:
            break
        try:
            data = json.loads(msg)
        except json.JSONDecodeError:
            continue
        auth.messages.append(data)
        _classify(auth, data)
        if predicate(auth):
            break
    return auth.messages


def _classify(state: AuthState, msg: dict) -> None:
    t = msg.get("type")
    if t == "auth_required":
        state.got["auth_required"] = True
    elif t == "auth_state":
        if msg.get("state") == "exists":
            state.got["auth_state_exists"] = True
        elif msg.get("state") == "new":
            state.got["auth_state_new"] = True
    elif t == "auth_result":
        if msg.get("state") == "ok":
            state.got["auth_result_ok"] = True
            if msg.get("user"):
                state.got["auth_result_ok_with_user"] = True
                state.user = msg["user"]
        elif msg.get("state") == "error":
            state.got["auth_result_error"] = True
            err = msg.get("error") or {}
            state.last_error = err.get("message") if isinstance(err, dict) else None
    elif t == "connection":
        if msg.get("state") == "connected":
            state.got["connection_connected"] = True
    elif t == "output":
        text = msg.get("output") or ""
        if text.strip():
            state.got["world_output"] = True
            for line in text.splitlines():
                if line.strip():
                    state.world_lines.append(line)


def assert_eq(label: str, got, want) -> None:
    if got == want:
        print(f"  ok    {label}")
    else:
        print(f"  FAIL  {label}: got {got!r}, want {want!r}")
        raise AssertionError(label)


def assert_true(label: str, cond: bool, extra: str = "") -> None:
    if cond:
        print(f"  ok    {label}")
    else:
        print(f"  FAIL  {label}{(' — ' + extra) if extra else ''}")
        raise AssertionError(label)


async def main() -> int:
    name = f"Fumaca_{int(time.time())}"
    pwd = "senha-boa-123"

    print(f"Conectando em {WS_URL} ...")
    async with websockets.connect(WS_URL) as ws:
        ws.auth = AuthState()  # type: ignore[attr-defined]
        print(f"  estado WS apos connect: {ws.state.name if hasattr(ws.state, 'name') else ws.state}")

        # 1) auth_required
        print("\n[1] auth_required ao abrir")
        await collect_until(ws, lambda s: s.got["auth_required"], timeout=3.0)
        assert_true("recebe auth_required", ws.auth.got["auth_required"])  # type: ignore[attr-defined]

        # 2) auth_check de nome NOVO
        print("\n[2] auth_check → novo")
        print(f"  estado antes de send: {ws.state.name}")
        await ws.send(json.dumps({"type": "auth_check", "name": name}))
        print(f"  estado depois de send: {ws.state.name}")
        await collect_until(ws, lambda s: s.got["auth_state_new"], timeout=3.0)
        assert_true("auth_state 'new'", ws.auth.got["auth_state_new"])  # type: ignore[attr-defined]

        # 3) auth_create
        print("\n[3] auth_create → ok + characterKey")
        await ws.send(json.dumps({
            "type": "auth_create", "name": name, "password": pwd,
            "heritage": "humano", "vocation": "guerreiro",
        }))
        await collect_until(ws, lambda s: s.got["auth_result_ok"] and s.got["auth_state_new"], timeout=8.0)
        assert_true("auth_result.ok", ws.auth.got["auth_result_ok"])  # type: ignore[attr-defined]
        assert_true("auth_result.ok com user", ws.auth.got["auth_result_ok_with_user"])  # type: ignore[attr-defined]
        assert_true("user tem characterKey PWEB", bool(ws.auth.user and ws.auth.user.get("characterKey", "").startswith("PWEB")))  # type: ignore[attr-defined]
        user = ws.auth.user  # type: ignore[attr-defined]
        print(f"  user.characterKey = {user.get('characterKey') if user else '?'}")
        print(f"  user.heritage = {user.get('heritage') if user else '?'}")
        print(f"  user.vocation = {user.get('vocation') if user else '?'}")

        # 4) auth_check do mesmo nome → exists
        print("\n[4] auth_check → existe")
        await ws.send(json.dumps({"type": "auth_check", "name": name}))
        await collect_until(ws, lambda s: s.got["auth_state_exists"], timeout=3.0)
        assert_true("auth_state 'exists'", ws.auth.got["auth_state_exists"])  # type: ignore[attr-defined]

        # 5) auth_login com senha errada
        print("\n[5] auth_login → senha errada")
        ws.auth.got["auth_result_error"] = False  # type: ignore[attr-defined]
        await ws.send(json.dumps({"type": "auth_login", "name": name, "password": "errada-123"}))
        await collect_until(ws, lambda s: s.got["auth_result_error"], timeout=3.0)
        assert_true("auth_result.error (senha errada)", ws.auth.got["auth_result_error"])  # type: ignore[attr-defined]
        assert_true("mensagem de erro menciona senha", bool(ws.auth.last_error and "senha" in ws.auth.last_error.lower()), extra=ws.auth.last_error or "")  # type: ignore[attr-defined]

        # 6) auth_login com senha certa → ok + connect + world output
        print("\n[6] auth_login → ok + connect + mundo")
        # A bridge já envia connect automaticamente após auth_result.ok, mas isso
        # foi na criação (3). Aqui no login manual precisamos enviar connect nós mesmos
        # (o cliente React envia). A bridge não deve auto-connect no login.
        await ws.send(json.dumps({"type": "auth_login", "name": name, "password": pwd}))
        await collect_until(ws, lambda s: s.got["auth_result_ok"], timeout=5.0)
        assert_true("auth_result.ok (login)", ws.auth.got["auth_result_ok"])  # type: ignore[attr-defined]

        # Enviar connect e esperar mundo
        await ws.send(json.dumps({"type": "connect"}))
        await collect_until(ws, lambda s: s.got["connection_connected"] and s.got["world_output"], timeout=15.0)
        assert_true("connection.connected", ws.auth.got["connection_connected"])  # type: ignore[attr-defined]
        assert_true("output do mundo (auto-look 'olhar')", ws.auth.got["world_output"])  # type: ignore[attr-defined]
        if ws.auth.world_lines:  # type: ignore[attr-defined]
            first = ws.auth.world_lines[0][:80]  # type: ignore[attr-defined]
            print(f"  1ª linha do mundo: {first}")

        # 7) auth_create duplicado
        print("\n[7] auth_create duplicado → name_taken")
        ws.auth.got["auth_result_error"] = False  # type: ignore[attr-defined]
        # força um novo nome duplicado tentando criar de novo o mesmo
        await ws.send(json.dumps({
            "type": "auth_create", "name": name, "password": "outra-123",
            "heritage": "elfo", "vocation": "mago",
        }))
        await collect_until(ws, lambda s: s.got["auth_result_error"], timeout=3.0)
        assert_true("auth_result.error (duplicado)", ws.auth.got["auth_result_error"])  # type: ignore[attr-defined]
        assert_true("mensagem de erro name_taken", bool(ws.auth.last_error and "invocad" in ws.auth.last_error.lower()), extra=ws.auth.last_error or "")  # type: ignore[attr-defined]

    print("\n[OK] todos os cenários passaram.")
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
