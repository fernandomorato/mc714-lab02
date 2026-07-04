#!/bin/bash
# ============================================================================
# run_mutex.sh
# Sobe 4 nos em containers Docker que disputam uma secao critica usando o
# algoritmo de exclusao mutua de Ricart-Agrawala (baseado em relogios de
# Lamport para desempate de prioridade).
# ============================================================================
set -e
cd "$(dirname "$0")"

echo "=================================================================="
echo "  MC714 - Lab 2 | Cenario 2: Exclusao Mutua (Ricart-Agrawala)"
echo "=================================================================="
echo "Subindo 4 containers (node0..node3), cada um faz 3 rodadas de disputa"
echo "pela secao critica. Procure nos logs por:"
echo "  QUER entrar / >>> ENTROU <<< / <<< SAINDO >>>"
echo "Verifique que nunca ha dois nos com '>>> ENTROU <<<' sem um '<<< SAINDO >>>'"
echo "entre eles (isso comprova a exclusao mutua)."
echo "------------------------------------------------------------------"

docker compose -f compose-mutex.yml down --remove-orphans >/dev/null 2>&1 || true
docker compose -f compose-mutex.yml up --build --abort-on-container-exit
docker compose -f compose-mutex.yml down --remove-orphans

echo "------------------------------------------------------------------"
echo "Execucao finalizada. Containers removidos."
