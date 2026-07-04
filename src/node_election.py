#!/usr/bin/env python3
"""
node_election.py
------------------
Algoritmo de eleicao de lider Bully.

Regras:
  - Um no inicia uma eleicao mandando ELECTION para todos os nos com ID maior.
  - Se ninguem com ID maior responder OK dentro do timeout, o no se declara
    coordenador e avisa todo mundo (COORDINATOR).
  - Quem recebe ELECTION responde OK e tambem inicia sua propria eleicao
    (pois isso significa que ele tem prioridade sobre quem chamou).
  - Cada no monitora periodicamente se o coordenador atual ainda esta de pe;
    se nao estiver, inicia uma nova eleicao.

Variaveis de ambiente:
  NODE_ID, NODE_NAME, HOST, PORT, PEERS, START_DELAY
"""
import os
import sys
import threading
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import log, MessageServer, send_message, parse_peers, wait_for_peers, is_reachable


def send_fast(host, port, message):
    """Envio usado durante a eleicao: poucas tentativas e timeout curto, pois
    um peer que nao responde rapido deve ser tratado como fora do ar (e nao
    travar o algoritmo esperando uma entrega garantida)."""
    return send_message(host, port, message, retries=2, delay=0.2, timeout=1)

NODE_ID = int(os.environ["NODE_ID"])
NODE_NAME = os.environ.get("NODE_NAME", f"node{NODE_ID}")
HOST = os.environ.get("HOST", "0.0.0.0")
PORT = int(os.environ.get("PORT", "5000"))
PEERS = parse_peers(os.environ.get("PEERS", ""))
START_DELAY = float(os.environ.get("START_DELAY", "3"))
ALL_IDS = sorted(set(PEERS.keys()) | {NODE_ID})

_lock = threading.Lock()
_leader = None
_election_running = False
_ok_event = threading.Event()


def higher_peers():
    return {pid: addr for pid, addr in PEERS.items() if pid > NODE_ID}


def on_message(msg):
    global _leader
    mtype = msg["type"]
    sender = msg["from"]

    if mtype == "ELECTION":
        log(NODE_ID, NODE_NAME, f"RECEBE ELECTION de node{sender}")
        host, port = PEERS[sender]
        send_fast(host, port, {"type": "OK", "from": NODE_ID})
        log(NODE_ID, NODE_NAME, f"  -> envia OK para node{sender} (eu tenho prioridade maior)")
        threading.Thread(target=start_election, daemon=True).start()

    elif mtype == "OK":
        log(NODE_ID, NODE_NAME, f"RECEBE OK de node{sender}")
        _ok_event.set()

    elif mtype == "COORDINATOR":
        with _lock:
            _leader = sender
        log(NODE_ID, NODE_NAME, f"*** NOVO COORDENADOR ANUNCIADO: node{sender} ***", highlight=True)


def declare_leader():
    global _leader
    with _lock:
        _leader = NODE_ID
    log(NODE_ID, NODE_NAME, "Ninguem com ID maior respondeu -> EU SOU O NOVO COORDENADOR!", highlight=True)
    for pid, (host, port) in PEERS.items():
        send_fast(host, port, {"type": "COORDINATOR", "from": NODE_ID})


def start_election():
    global _election_running
    with _lock:
        if _election_running:
            return
        if _leader == NODE_ID:
            # ja sou o coordenador conhecido, nao preciso reeleger
            return
        _election_running = True
    log(NODE_ID, NODE_NAME, "Iniciando ELEICAO", highlight=True)
    higher = higher_peers()
    _ok_event.clear()

    if not higher:
        declare_leader()
        with _lock:
            _election_running = False
        return

    for pid, (host, port) in higher.items():
        send_fast(host, port, {"type": "ELECTION", "from": NODE_ID})

    got_ok = _ok_event.wait(timeout=5)
    if not got_ok:
        declare_leader()
    else:
        log(NODE_ID, NODE_NAME, "Recebi OK de um no com prioridade maior; aguardando coordenador...")

    with _lock:
        _election_running = False


def monitor_loop():
    """So o no de menor ID dispara a eleicao inicial (simula deteccao de
    ausencia de coordenador ao ligar o sistema). Depois disso, todos os nos
    monitoram periodicamente se o coordenador atual segue vivo."""
    time.sleep(START_DELAY)
    if NODE_ID == min(ALL_IDS):
        log(NODE_ID, NODE_NAME, "Nenhum coordenador conhecido na inicializacao. Disparando 1a eleicao.")
        start_election()

    while True:
        time.sleep(3)
        with _lock:
            leader = _leader
        if leader is not None and leader != NODE_ID:
            host, port = PEERS[leader]
            if not is_reachable(host, port, timeout=1.5):
                log(NODE_ID, NODE_NAME, f"Coordenador node{leader} parece OFFLINE. Iniciando nova eleicao.", highlight=True)
                with _lock:
                    _leader_reset()
                start_election()


def _leader_reset():
    global _leader
    _leader = None


def main():
    server = MessageServer(HOST, PORT, on_message)
    server.start()
    log(NODE_ID, NODE_NAME, f"Servidor TCP escutando em {HOST}:{PORT}")
    ok = wait_for_peers(PEERS)
    log(NODE_ID, NODE_NAME, "Todos os peers acessiveis." if ok else "AVISO: peers incompletos, prosseguindo.")
    monitor_loop()


if __name__ == "__main__":
    main()
