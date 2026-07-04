#!/bin/bash
# ============================================================================
# run_lamport.sh
# Sobe 4 nos em containers Docker que trocam mensagens e/ou geram eventos
# internos, atualizando um Relogio Logico de Lamport.
# ============================================================================
set -e
cd "$(dirname "$0")"

echo "=================================================================="
echo "  MC714 - Lab 2 | Cenario 1: Relogio Logico de Lamport"
echo "=================================================================="
echo "Subindo 4 containers (node0..node3). Cada linha de log mostra:"
echo "  [horario] [nome-do-no] EVENTO/ENVIA/RECEBE ... (clock=valor)"
echo "Cores diferentes = nos diferentes. Ctrl+C interrompe a qualquer momento."
echo "------------------------------------------------------------------"

docker compose -f compose-lamport.yml down --remove-orphans >/dev/null 2>&1 || true
docker compose -f compose-lamport.yml up --build --abort-on-container-exit
docker compose -f compose-lamport.yml down --remove-orphans

echo "------------------------------------------------------------------"
echo "Execucao finalizada. Containers removidos."
