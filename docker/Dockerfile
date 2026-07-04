FROM python:3.11-slim

WORKDIR /app
COPY src/ /app/src/

ENV PYTHONUNBUFFERED=1

# O comando real (qual algoritmo rodar) é definido pelo "command:" de cada
# serviço nos arquivos docker-compose (um por algoritmo).
CMD ["python3", "src/node_lamport.py"]
