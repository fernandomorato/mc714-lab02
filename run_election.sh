#!/bin/bash
# ============================================================================
# run_election.sh
# Sobe 5 nos em containers Docker que executam o algoritmo de eleicao de
# lider Bully. Depois de um tempo, o script DERRUBA o container do
# coordenador eleito (node4) para demonstrar a re-eleicao automatica.
# ============================================================================
set -e
cd "$(dirname "$0")"

echo "=================================================================="
echo "  MC714 - Lab 2 | Cenario 3: Eleicao de Lider (Algoritmo Bully)"
echo "=================================================================="
echo "Subindo 5 containers (node0..node4)."
echo "Esperado: node4 (maior ID) vence a 1a eleicao e vira coordenador."
echo "------------------------------------------------------------------"

docker compose -f compose-election.yml down --remove-orphans >/dev/null 2>&1 || true
docker compose -f compose-election.yml up --build -d

echo ""
echo ">>> Acompanhando logs por 15s para ver a eleicao inicial..."
timeout 15 docker compose -f compose-election.yml logs -f || true

echo ""
echo "=================================================================="
echo ">>> Simulando falha do coordenador: derrubando 'election_node4'..."
echo "=================================================================="
docker stop election_node4 >/dev/null

echo ""
echo ">>> Acompanhando logs por mais 20s para ver a nova eleicao..."
echo ">>> Esperado: node3 detecta a falha e vira o novo coordenador."
timeout 20 docker compose -f compose-election.yml logs -f || true

echo ""
echo "------------------------------------------------------------------"
echo "Encerrando e removendo containers..."
docker compose -f compose-election.yml down --remove-orphans
echo "Execucao finalizada."
