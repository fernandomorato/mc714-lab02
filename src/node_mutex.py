#!/usr/bin/env python3
"""
node_mutex.py
--------------
Exclusao mutua distribuida usando o algoritmo de Ricart-Agrawala, que se
apoia em relogios logicos de Lamport para ordenar os pedidos.

Protocolo:
  - Para entrar na secao critica (SC), o no manda REQUEST(ts, id) para todos
    os outros e so entra depois de receber REPLY de todos.
  - Ao receber um REQUEST de outro no:
      * se eu estou em HELD (na SC), adio a resposta.
      * se eu tambem quero entrar (WANTED) e meu pedido tem prioridade
        (meu (ts,id) < (ts,id) dele), adio a resposta.
      * caso contrario, respondo (REPLY) imediatamente.
  - Ao sair da SC, respondo a todos os pedidos que ficaram pendentes.

Variaveis de ambiente:
  NODE_ID, NODE_NAME, HOST, PORT, PEERS, NUM_ROUNDS
"""
import os
import random
import sys
import threading
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import log, MessageServer, send_message, parse_peers, wait_for_peers

NODE_ID = int(os.environ["NODE_ID"])
NODE_NAME = os.environ.get("NODE_NAME", f"node{NODE_ID}")
HOST = os.environ.get("HOST", "0.0.0.0")
PORT = int(os.environ.get("PORT", "5000"))
PEERS = parse_peers(os.environ.get("PEERS", ""))
NUM_ROUNDS = int(os.environ.get("NUM_ROUNDS", "3"))

_lock = threading.Lock()
_clock = 0
_state = "RELEASED"        # RELEASED -> WANTED -> HELD -> RELEASED
_request_ts = None
_deferred = []              # ids cujas respostas foram adiadas
_reply_count = 0
_reply_event = threading.Event()


def tick(received_ts=None):
    global _clock
    if received_ts is not None:
        _clock = max(_clock, received_ts) + 1
    else:
        _clock += 1
    return _clock


def _send_reply(target_id):
    host, port = PEERS[target_id]
    with _lock:
        ts = tick()
    send_message(host, port, {"type": "REPLY", "from": NODE_ID, "clock": ts})
    log(NODE_ID, NODE_NAME, f"ENVIA REPLY (adiado) para node{target_id}")


def on_message(msg):
    global _state, _reply_count, _deferred
    mtype = msg["type"]
    sender = msg["from"]
    with _lock:
        tick(received_ts=msg["clock"])
        if mtype == "REQUEST":
            their_ts = msg["req_ts"]
            log(NODE_ID, NODE_NAME, f"RECEBE REQUEST de node{sender} (ts={their_ts})  [meu estado={_state}]")
            must_defer = False
            if _state == "HELD":
                must_defer = True
            elif _state == "WANTED":
                if (_request_ts, NODE_ID) < (their_ts, sender):
                    must_defer = True
            if must_defer:
                _deferred.append(sender)
                log(NODE_ID, NODE_NAME, f"  -> adia resposta para node{sender} (minha prioridade e maior)")
            else:
                threading.Thread(target=_send_reply, args=(sender,), daemon=True).start()
        elif mtype == "REPLY":
            _reply_count += 1
            log(NODE_ID, NODE_NAME, f"RECEBE REPLY de node{sender}  ({_reply_count}/{len(PEERS)})")
            if _reply_count >= len(PEERS):
                _reply_event.set()


def request_cs(round_no):
    global _state, _request_ts, _reply_count
    with _lock:
        _state = "WANTED"
        _request_ts = tick()
        _reply_count = 0
        _reply_event.clear()
        my_ts = _request_ts
    log(NODE_ID, NODE_NAME, f"[rodada {round_no}] QUER entrar na SECAO CRITICA (ts={my_ts})", highlight=True)
    for pid, (host, port) in PEERS.items():
        send_message(host, port, {"type": "REQUEST", "from": NODE_ID, "req_ts": my_ts, "clock": my_ts})
    _reply_event.wait(timeout=30)
    with _lock:
        _state = "HELD"
    log(NODE_ID, NODE_NAME, f"[rodada {round_no}] >>> ENTROU NA SECAO CRITICA <<<", highlight=True)


def release_cs(round_no):
    global _state, _deferred
    log(NODE_ID, NODE_NAME, f"[rodada {round_no}] <<< SAINDO DA SECAO CRITICA >>>", highlight=True)
    with _lock:
        _state = "RELEASED"
        pending = _deferred
        _deferred = []
    for pid in pending:
        _send_reply(pid)


def main():
    server = MessageServer(HOST, PORT, on_message)
    server.start()
    log(NODE_ID, NODE_NAME, f"Servidor TCP escutando em {HOST}:{PORT}")
    ok = wait_for_peers(PEERS)
    log(NODE_ID, NODE_NAME, "Todos os peers acessiveis." if ok else "AVISO: peers incompletos, prosseguindo.")
    time.sleep(2 + NODE_ID * 0.3)

    for i in range(1, NUM_ROUNDS + 1):
        time.sleep(random.uniform(1.0, 3.0))
        request_cs(i)
        time.sleep(random.uniform(1.0, 2.0))  # simula trabalho dentro da secao critica
        release_cs(i)

    log(NODE_ID, NODE_NAME, "Todas as rodadas concluidas.", highlight=True)
    time.sleep(6)


if __name__ == "__main__":
    main()
