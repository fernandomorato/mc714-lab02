"""
common.py
---------
Infraestrutura mínima compartilhada pelos 3 algoritmos do laboratório:
  - troca de mensagens entre nós via sockets TCP (sem bibliotecas externas)
  - logs coloridos por nó, fáceis de acompanhar no terminal / docker logs

Formato de mensagem: JSON + '\n' (um objeto por linha).

Formato da variável de ambiente PEERS: "id:host:port,id:host:port,..."
  Ex: PEERS="1:node1:5000,2:node2:5000,3:node3:5000"
"""

import json
import os
import socket
import threading
import time

# ---------------------------------------------------------------------------
# Logging colorido (sem biblioteca extra: apenas códigos ANSI)
# ---------------------------------------------------------------------------
_COLORS = [
    "\033[91m",  # vermelho
    "\033[92m",  # verde
    "\033[93m",  # amarelo
    "\033[94m",  # azul
    "\033[95m",  # magenta
    "\033[96m",  # ciano
    "\033[97m",  # branco
]
_RESET = "\033[0m"
_BOLD = "\033[1m"

_print_lock = threading.Lock()


def log(node_id, node_name, message, highlight=False):
    """Imprime uma linha de log com timestamp, cor por nó e prefixo do nó."""
    color = _COLORS[node_id % len(_COLORS)]
    now = time.time()
    ts = time.strftime("%H:%M:%S", time.localtime(now))
    ms = int((now % 1) * 1000)
    prefix = f"{_BOLD}{color}[{ts}.{ms:03d}] [{node_name:<8}]{_RESET}"
    style = _BOLD if highlight else ""
    with _print_lock:
        print(f"{prefix} {style}{color}{message}{_RESET}", flush=True)


# ---------------------------------------------------------------------------
# Comunicação: servidor TCP + envio de mensagens (implementação própria)
# ---------------------------------------------------------------------------
class MessageServer:
    """Servidor TCP simples: recebe mensagens JSON delimitadas por '\n'
    e chama on_message(dict) para cada mensagem recebida."""

    def __init__(self, host, port, on_message):
        self.host = host
        self.port = port
        self.on_message = on_message
        self._sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self._sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self._sock.bind((host, port))
        self._sock.listen(32)
        self._running = True

    def start(self):
        t = threading.Thread(target=self._accept_loop, daemon=True)
        t.start()
        return t

    def _accept_loop(self):
        while self._running:
            try:
                conn, _addr = self._sock.accept()
            except OSError:
                break
            threading.Thread(target=self._handle_conn, args=(conn,), daemon=True).start()

    def _handle_conn(self, conn):
        buffer = b""
        with conn:
            while True:
                try:
                    data = conn.recv(4096)
                except OSError:
                    break
                if not data:
                    break
                buffer += data
                while b"\n" in buffer:
                    line, buffer = buffer.split(b"\n", 1)
                    if line.strip():
                        try:
                            msg = json.loads(line.decode("utf-8"))
                        except json.JSONDecodeError:
                            continue
                        self.on_message(msg)

    def stop(self):
        self._running = False
        try:
            self._sock.close()
        except OSError:
            pass


def send_message(host, port, message, retries=15, delay=0.4, timeout=3):
    """Envia uma mensagem JSON de forma resiliente (retry simples)."""
    payload = (json.dumps(message) + "\n").encode("utf-8")
    for _ in range(retries):
        try:
            with socket.create_connection((host, port), timeout=timeout) as s:
                s.sendall(payload)
            return True
        except OSError:
            time.sleep(delay)
    return False


def is_reachable(host, port, timeout=1):
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except OSError:
        return False


# ---------------------------------------------------------------------------
# Configuração via variáveis de ambiente
# ---------------------------------------------------------------------------
def parse_peers(peers_env):
    """Converte 'id:host:port,...' em {id: (host, port)}"""
    peers = {}
    if not peers_env:
        return peers
    for entry in peers_env.split(","):
        entry = entry.strip()
        if not entry:
            continue
        pid, host, port = entry.split(":")
        peers[int(pid)] = (host, int(port))
    return peers


def wait_for_peers(peers, timeout=60):
    """Bloqueia até que todos os peers estejam aceitando conexões
    (ou até o timeout, para não travar o processo para sempre)."""
    deadline = time.time() + timeout
    pending = dict(peers)
    while pending and time.time() < deadline:
        for pid, (host, port) in list(pending.items()):
            if is_reachable(host, port, timeout=1):
                del pending[pid]
        if pending:
            time.sleep(0.3)
    return len(pending) == 0
