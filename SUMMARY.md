# SUMMARY — MC714 Lab 2: Algoritmos de Sistemas Distribuídos

Este projeto implementa em **Python 3**, rodando em **containers Docker**
conectados por uma rede virtual, os três algoritmos pedidos no enunciado:

1. Relógio Lógico de Lamport
2. Exclusão Mútua Distribuída (Ricart-Agrawala)
3. Eleição de Líder (Algoritmo Bully)

A comunicação entre os nós é feita com **sockets TCP puros** (biblioteca
padrão do Python, `socket`), trocando mensagens JSON delimitadas por `\n`.
Não é usado nenhum broker/middleware externo (MPI, MQTT etc.) — a troca de
mensagens é implementação própria, o que satisfaz o requisito de "troca de
mensagens" do enunciado.

## Estrutura do projeto

```
mc714-lab2/
├── src/
│   ├── common.py          # servidor TCP, envio de mensagens, logs coloridos
│   ├── node_lamport.py    # Cenario 1
│   ├── node_mutex.py      # Cenario 2
│   └── node_election.py   # Cenario 3
├── docker/
│   └── Dockerfile         # imagem única usada pelos 3 cenários
├── compose-lamport.yml    # orquestra 4 nós para o cenário 1
├── compose-mutex.yml      # orquestra 4 nós para o cenário 2
├── compose-election.yml   # orquestra 5 nós para o cenário 3
├── run_lamport.sh         # sobe/roda/derruba o cenário 1
├── run_mutex.sh           # sobe/roda/derruba o cenário 2
├── run_election.sh        # sobe/roda/derruba o cenário 3 (com falha simulada)
└── SUMMARY.md             # este arquivo
```

## Pré-requisitos

- Docker Engine com o plugin `docker compose` (comando `docker compose`, e
  não o antigo binário separado `docker-compose`). Caso sua instalação só
  tenha o binário antigo, substitua `docker compose` por `docker-compose`
  dentro dos três scripts `.sh`.
- Linux/macOS (ou WSL2 no Windows) com permissão para rodar `docker`.

## Como cada `.sh` funciona (visão geral)

Cada script é independente e faz o ciclo completo sozinho:

1. Remove containers antigos do cenário (`docker compose down`), se houver.
2. Constrói a imagem e sobe todos os nós (`docker compose up --build`).
3. Mostra os logs de todos os nós, coloridos por nó, em tempo real.
4. Ao final (ou após Ctrl+C), remove os containers (`docker compose down`).

Não é necessário rodar `docker compose` manualmente — basta executar o
`.sh` correspondente.

---

## Cenário 1 — Relógio Lógico de Lamport (`./run_lamport.sh`)

**O que sobe:** 4 containers (`node0` a `node3`) na rede `labnet`.

**O que cada nó faz:** a cada ciclo (intervalo aleatório de ~0,6 a 1,6s),
o nó decide aleatoriamente entre:
- enviar uma mensagem para um peer escolhido ao acaso, ou
- gerar um "evento interno" (sem comunicação).

Em ambos os casos o relógio lógico é incrementado segundo as regras de
Lamport:
- evento interno / envio → `clock = clock + 1`
- recebimento de mensagem com timestamp T → `clock = max(clock, T) + 1`

**O que observar no log:**
```
[19:41:35.325] [node0   ] RECEBE  <- 'ola de node3 #0' de node3 (clock da msg=1)  =>  clock local atualizado para 2
[19:41:35.725] [node0   ] ENVIA   -> 'ola de node0 #0' para node2  (clock=3)
[19:41:36.605] [node0   ] EVENTO INTERNO #1  (clock=4)
```
Cada linha mostra o horário real, o nó, o tipo de evento e o valor do
relógio lógico antes/depois. É possível comparar os relógios de nós
diferentes e verificar que, sempre que há uma relação de causalidade
(mensagem enviada → recebida), o relógio de quem recebe fica **maior** que
o de quem enviou — a propriedade fundamental de Lamport.

**Duração aproximada:** ~15 segundos (8 eventos por nó + tempo de espera
inicial para os containers ficarem prontos).

---

## Cenário 2 — Exclusão Mútua Distribuída (`./run_mutex.sh`)

**O que sobe:** 4 containers (`node0` a `node3`).

**Algoritmo:** Ricart-Agrawala. Cada nó, para entrar na seção crítica (SC):
1. Incrementa seu relógio de Lamport e envia `REQUEST(timestamp, id)` a
   todos os outros nós.
2. Só entra na SC depois de receber `REPLY` de **todos** os outros nós.
3. Ao receber um `REQUEST` de outro nó, decide se responde na hora ou
   **adia** a resposta, comparando prioridades `(timestamp, id)` — quem tem
   o par menor tem prioridade (desempate pelo id evita empates).
4. Ao sair da SC, responde a todos os pedidos que ficaram pendentes.

Cada nó executa 3 rodadas de disputa pela seção crítica (compartilhada
entre todos os 4 nós).

**O que observar no log:**
```
[node0] [rodada 1] QUER entrar na SECAO CRITICA (ts=1)
[node0] [rodada 1] >>> ENTROU NA SECAO CRITICA <<<
[node0] [rodada 1] <<< SAINDO DA SECAO CRITICA >>>
[node3] [rodada 1] QUER entrar na SECAO CRITICA (ts=4)
[node3] [rodada 1] >>> ENTROU NA SECAO CRITICA <<<
```
**Como verificar a exclusão mútua:** ordene as linhas `>>> ENTROU <<<` e
`<<< SAINDO >>>` de todos os nós por horário. Nunca deve aparecer um
`ENTROU` de um nó antes do `SAINDO` do nó anterior — ou seja, os intervalos
de posse da seção crítica nunca se sobrepõem. Isso foi validado durante o
desenvolvimento: rodando os 4 nós, os intervalos ficaram estritamente
sequenciais (ex.: nó A sai às 57.956 e o próximo nó só entra às 57.957).

**Duração aproximada:** ~25-30 segundos (3 rodadas por nó, com tempos
aleatórios de espera e de "trabalho" simulado dentro da SC).

---

## Cenário 3 — Eleição de Líder / Algoritmo Bully (`./run_election.sh`)

**O que sobe:** 5 containers (`node0` a `node4`), IDs de 0 (menor
prioridade) a 4 (maior prioridade).

**Algoritmo Bully:**
- Ao iniciar, o nó de **menor ID** (`node0`) dispara a primeira eleição
  (simula a detecção de que não há coordenador ainda).
- Quem inicia uma eleição manda `ELECTION` para todos os nós de **ID
  maior**. Se nenhum responder `OK` a tempo, o próprio nó se declara
  coordenador e avisa todos via `COORDINATOR`.
- Quem recebe `ELECTION` responde `OK` (pois tem prioridade maior) e
  também dispara sua própria eleição.
- Como o `node4` tem o maior ID, ele sempre vence a primeira eleição.
- Depois disso, todos os nós monitoram periodicamente (a cada 3s) se o
  coordenador atual continua acessível; se não estiver, uma nova eleição é
  disparada automaticamente.

**O script `run_election.sh` demonstra a tolerância a falhas:**
1. Sobe os 5 nós e mostra os logs por 15s — espera-se ver `node4` sendo
   eleito coordenador.
2. **Derruba o container `election_node4`** (`docker stop`), simulando a
   queda do coordenador.
3. Mostra os logs por mais 20s — espera-se que os nós restantes detectem a
   falha e reelegam **`node3`** (o maior ID entre os sobreviventes) como
   novo coordenador.

**O que observar no log:**
```
[node4] Ninguem com ID maior respondeu -> EU SOU O NOVO COORDENADOR!
[node0] *** NOVO COORDENADOR ANUNCIADO: node4 ***
...
(container do node4 é derrubado)
...
[node3] Coordenador node4 parece OFFLINE. Iniciando nova eleicao.
[node3] Ninguem com ID maior respondeu -> EU SOU O NOVO COORDENADOR!
[node0] *** NOVO COORDENADOR ANUNCIADO: node3 ***
```

**Duração aproximada:** ~40 segundos no total (15s + tempo do `docker stop`
+ 20s).

---

## Testes realizados durante o desenvolvimento

Antes de empacotar em containers, cada algoritmo foi validado localmente
(múltiplos processos Python se comunicando via `localhost` em portas
diferentes, simulando os nós distribuídos):

- **Lamport:** confirmado que o relógio de quem recebe uma mensagem sempre
  fica maior que o timestamp da mensagem recebida, e que o relógio cresce
  monotonicamente em cada nó.
- **Mutex:** confirmado, analisando os logs ordenados por horário, que os
  intervalos de posse da seção crítica de diferentes nós nunca se
  sobrepõem, mesmo com timings aleatórios e concorrência real entre 4
  processos.
- **Eleição:** confirmado que (a) o nó de maior ID sempre vence a eleição
  inicial e (b) ao derrubar o coordenador, o algoritmo reelege corretamente
  o nó de maior ID entre os sobreviventes, sem duplicar anúncios de
  coordenador.

## Fontes / referências utilizadas

- Algoritmo de Ricart-Agrawala para exclusão mútua distribuída — algoritmo
  clássico de sistemas distribuídos (Ricart, G.; Agrawala, A. K. "An
  optimal algorithm for mutual exclusion in computer networks", 1981),
  descrito também em Coulouris et al., *Distributed Systems: Concepts and
  Design*.
- Algoritmo Bully para eleição de líder (Garcia-Molina, H. "Elections in a
  Distributed Computing System", 1982), também descrito em Coulouris et
  al.
- Relógios lógicos de Lamport (Lamport, L. "Time, Clocks, and the Ordering
  of Events in a Distributed System", 1978).
- Toda a implementação (código Python, infraestrutura de comunicação via
  sockets, Dockerfiles, docker-compose e scripts `.sh`) foi escrita do
  zero para este trabalho, sem uso de bibliotecas externas de
  comunicação/consenso — apenas a biblioteca padrão do Python.
