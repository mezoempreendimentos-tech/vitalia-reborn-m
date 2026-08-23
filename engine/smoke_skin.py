"""Smoke E2E do comando `skin` (com a NOVA faca de esfolar) — valida TODOS os caminhos.

Mudanças:
  - Espectro agora exige `tool_required: "skin"` (não mais "knife").
  - Faca de esfolar (O010101010011) no Limbo com `tool: "skin"`.
  - skill_min do espectro = 0 (modo dev pra testarmos).
  - Bugfix: cmd_skin agora passa time.time() (não 0) pro current_tick.

Caminhos validados:
  T1. skin sem nada na sala → "Não há nada para esfolar aqui."
  T2. skin em mob vivo   → "Você precisa matar o mob antes de esfolar."
  T3. skin sem faca de esfolar (morto) → "Você precisa de uma ferramenta: skin."
  T4. skin COM faca de esfolar (morto) → yield couro (sucesso)
"""
import socket
import sys
import time
import re
import subprocess
import os
from pathlib import Path

PYTHON_BIN = r"C:\Users\mezoe\AppData\Local\Programs\Python\Python311\python.exe"
TELNET_HOST = "127.0.0.1"
TELNET_PORT = 4014


def start_engine():
    env = os.environ.copy()
    env["YGGDRASIL_DEV"] = "1"
    env["YGGDRASIL_TELNET_PORT"] = str(TELNET_PORT)
    log_path = Path(__file__).parent / "_smoke_skin.log"
    log_fh = open(log_path, "wb")
    return subprocess.Popen(
        [PYTHON_BIN, "main.py"],
        cwd=str(Path(__file__).parent),
        env=env,
        stdout=log_fh,
        stderr=subprocess.STDOUT,
    ), log_path


def connect(character_key, display_name):
    s = socket.create_connection((TELNET_HOST, TELNET_PORT), timeout=10)
    s.settimeout(2)
    s.sendall(
        f'@AETHERNUS_WEB {{"userId":1,"characterKey":"{character_key}",'
        f'"displayName":"{display_name}","heritage":"humano","vocation":"guerreiro"}}\n'.encode()
    )
    time.sleep(0.5)
    return s


def send(s, cmd):
    s.sendall(f"{cmd}\n".encode("utf-8"))


def recv_until(s, timeout=3.0):
    s.settimeout(timeout)
    buf = b""
    end = time.time() + timeout
    while time.time() < end:
        try:
            chunk = s.recv(4096)
            if not chunk: break
            buf += chunk
        except socket.timeout:
            break
    return buf


def clean(buf):
    text = buf.decode("utf-8", errors="replace")
    text = re.sub(r"\x1b\]9;AET_STATUS;.*?\x07", "", text, flags=re.DOTALL)
    text = re.sub(r"\x1b\[[0-9;]*[A-Za-z]", "", text)
    text = re.sub(r"\r", "", text)
    return text


def banner(s, timeout=2.0):
    return clean(recv_until(s, timeout=timeout))


def main():
    print("Iniciando engine na porta 4014...")
    proc, log_path = start_engine()
    try:
        for _ in range(40):
            try:
                t = socket.create_connection((TELNET_HOST, TELNET_PORT), timeout=1.0)
                t.close(); break
            except (ConnectionRefusedError, OSError):
                time.sleep(0.3)
        else:
            print("FAIL: engine nao subiu")
            return 1
        time.sleep(0.4)

        s = connect("skin_v2_test", "Skin Tester V2")
        b = banner(s, 1.5)
        print(f"=== BANNER ===\n{b[-300:]}\n")

        results = []

        # ── T1: skin sem nada na sala (Limbo R010101010001, vazia de mob morto) ──
        print("=== T1: skin sem mob morto na sala ===")
        send(s, "skin")
        time.sleep(0.4)
        text = clean(recv_until(s, 1.5))
        if "Não há nada para esfolar aqui" in text:
            print(">>> T1 OK: 'Não há nada para esfolar aqui.'")
            results.append(True)
        else:
            print(f">>> T1 FAIL: esperado 'Não há nada para esfolar aqui.' | got: {text[-300:]}")
            results.append(False)

        # ── T2: skin em mob VIVO (espectro na arena) ──
        print("\n=== T2: skin em mob VIVO ===")
        send(s, "norte"); time.sleep(0.3)  # R010101010002
        send(s, "leste"); time.sleep(0.3)  # R010101010003 (arena)
        recv_until(s, 0.3)
        send(s, "skin espectro")
        time.sleep(0.4)
        text = clean(recv_until(s, 1.5))
        if "Você precisa matar o mob antes de esfolar" in text:
            print(">>> T2 OK: 'Você precisa matar o mob antes de esfolar.'")
            results.append(True)
        else:
            print(f">>> T2 FAIL: got: {text[-300:]}")
            results.append(False)

        # ── T3: matar espectro, skin SEM faca de esfolar → "ferramenta: skin" ──
        print("\n=== T3: matar espectro, skin SEM faca de esfolar ===")
        # Voltar, pegar espada, ir pra arena
        send(s, "oeste"); time.sleep(0.3)
        send(s, "sul"); time.sleep(0.3)
        send(s, "pegar espada"); time.sleep(0.3)
        send(s, "equipar espada"); time.sleep(0.3)
        recv_until(s, 0.3)
        send(s, "norte"); time.sleep(0.3)
        send(s, "leste"); time.sleep(0.3)
        recv_until(s, 0.3)

        # Atacar até o mob morrer (HP=30, 1d6+1)
        print("Atacando espectro até matar...")
        died = False
        for i in range(15):
            send(s, "atacar espectro")
            time.sleep(4.0)
            text = clean(recv_until(s, 0.5))
            if "morre" in text.lower() or "colapsa" in text.lower():
                print(f"  Hit {i+1}: mob morto.")
                died = True
                break
        if not died:
            print("  Mob não morreu em 15 hits!")
        time.sleep(2.0)
        recv_until(s, 0.5)

        # Tenta skin SEM ter pego a faca de esfolar (tem só a faca de cozinha
        # que tem tool: "knife" — não serve mais)
        send(s, "skin espectro")
        time.sleep(0.5)
        text = clean(recv_until(s, 1.5))
        print(f"OUTPUT T3: {text[-300:]}")
        if "ferramenta" in text and "skin" in text.lower():
            print(">>> T3 OK: 'Você precisa de uma ferramenta: skin.'")
            results.append(True)
        else:
            print(f">>> T3 FAIL: esperado erro de tool skin, got: {text[-300:]}")
            results.append(False)

        # ── T4: pegar faca de esfolar, voltar, matar espectro (que respawnou), skin ──
        print("\n=== T4: skin COM faca de esfolar ===")
        send(s, "oeste"); time.sleep(0.3)
        send(s, "sul"); time.sleep(0.3)
        send(s, "pegar faca de esfolar"); time.sleep(0.4)
        recv_until(s, 0.3)
        # Verificar inventario
        send(s, "inventario"); time.sleep(0.3)
        text = clean(recv_until(s, 0.8))
        if "faca de esfolar" in text.lower() or "skinning" in text.lower():
            print("  Faca de esfolar no inventário.")
        else:
            print(f"  AVISO: faca não aparece no inv. Tail: {text[-300:]}")
        # Voltar pra arena (espectro pode ter respawnado)
        send(s, "norte"); time.sleep(0.3)
        send(s, "leste"); time.sleep(0.3)
        recv_until(s, 0.3)

        # Re-matar o espectro (ele respawna a cada ~60 ticks = 3 min)
        # Primeiro checa se está vivo
        send(s, "olhar")
        time.sleep(0.4)
        look_text = clean(recv_until(s, 0.8))
        if "espectro de sombra" in look_text.lower() and "HP:" in look_text:
            print("  Espectro vivo, re-matando...")
            for i in range(15):
                send(s, "atacar espectro")
                time.sleep(4.0)
                text = clean(recv_until(s, 0.5))
                if "morre" in text.lower() or "colapsa" in text.lower():
                    print(f"  Hit {i+1}: re-morto.")
                    break
            time.sleep(2.0)
            recv_until(s, 0.5)
        else:
            print("  Espectro já morto, ok.")

        # Skin com a faca de esfolar
        send(s, "skin espectro")
        time.sleep(0.5)
        text = clean(recv_until(s, 1.5))
        print(f"OUTPUT T4: {text[-400:]}")
        if "conseg" in text.lower() and "couro" in text.lower():
            print(">>> T4 OK: 'Você consegue 1x couro.'")
            results.append(True)
        elif "ferramenta" in text.lower():
            print(">>> T4 FAIL: ainda pedindo ferramenta.")
            results.append(False)
        elif "esfolar" in text.lower() or "matar" in text.lower():
            print(f">>> T4 FAIL: erro inesperado — {text[-300:]}")
            results.append(False)
        else:
            print(f">>> T4 FAIL: got: {text[-300:]}")
            results.append(False)

        # ── Resumo ──
        print("\n=== RESUMO ===")
        passed = sum(results)
        total = len(results)
        for i, ok in enumerate(results, 1):
            print(f"  T{i}: {'PASS' if ok else 'FAIL'}")
        print(f"  {passed}/{total} passaram")
        s.close()
        return 0 if passed == total else 1
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait()
        try:
            log = log_path.read_text(encoding="utf-8", errors="replace")
        except Exception:
            log = ""
        if "Traceback" in log or "handler 'skin'" in log:
            print("\n=== ENGINE TRACEBACK ===")
            tail = log[-3000:]
            idx = tail.rfind("Traceback")
            if idx > 0:
                tail = tail[idx:]
            print(tail)


if __name__ == "__main__":
    sys.exit(main())
