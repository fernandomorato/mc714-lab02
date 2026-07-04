#!/usr/bin/env python3
"""
node_lamport.py
----------------
Cada nó mantém um relógio lógico de Lamport e, periodicamente, ou envia uma
mensagem para um peer aleatório ou gera um evento interno.

Regras de Lamport implementadas:
  - evento interno / envio: clock = clock + 1
  - recebimento de mensagem com timestamp T: clock = max(clock, T) + 1

Variáveis de ambiente:
  NODE_ID, NODE_NAME, HOST, PORT, PEERS, NUM_EVENTS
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
NUM_EVENTS = int(os.environ.get("NUM_EVENTS", "8"))

_clock_lock = threading.Lock()
_clock = 0


def tick(received_ts=None):
    """Aplica as regras do relógio de Lamport de forma thread-safe."""
    global _clock
    with _clock_lock:
        if received_ts is not None:
            _clock = max(_clock, received_ts) + 1
        else:
            _clock += 1
        return _clock


def on_message(msg):
    new_ts = tick(received_ts=msg["clock"])
    log(
        NODE_ID,
        NODE_NAME,
        f"RECEBE  <- '{msg['text']}' de {msg['from']} "
        f"(clock da msg={msg['clock']})  =>  clock local atualizado para {new_ts}",
    )


def main():
    server = MessageServer(HOST, PORT, on_message)
    server.start()
    log(NODE_ID, NODE_NAME, f"Servidor TCP escutando em {HOST}:{PORT}")

    log(NODE_ID, NODE_NAME, f"Aguardando {len(PEERS)} peer(s) ficarem disponiveis...")
    ok = wait_for_peers(PEERS)
    if ok:
        log(NODE_ID, NODE_NAME, "Todos os peers estao acessiveis. Iniciando eventos.")
    else:
        log(NODE_ID, NODE_NAME, "AVISO: nem todos os peers responderam a tempo. Prosseguindo.")
    time.sleep(2)

    peer_ids = list(PEERS.keys())
    for i in range(NUM_EVENTS):
        time.sleep(random.uniform(0.6, 1.6))
        if peer_ids and random.random() < 0.6:
            target = random.choice(peer_ids)
            ts = tick()
            host, port = PEERS[target]
            text = f"ola de {NODE_NAME} #{i}"
            log(NODE_ID, NODE_NAME, f"ENVIA   -> '{text}' para node{target}  (clock={ts})", highlight=True)
            send_message(host, port, {"from": NODE_NAME, "text": text, "clock": ts})
        else:
            ts = tick()
            log(NODE_ID, NODE_NAME, f"EVENTO INTERNO #{i}  (clock={ts})")

    log(NODE_ID, NODE_NAME, f"Concluido. Clock logico final = {_clock}", highlight=True)
    # tempo extra para garantir que mensagens em transito ainda sejam processadas/logadas
    time.sleep(6)


if __name__ == "__main__":
    main()
