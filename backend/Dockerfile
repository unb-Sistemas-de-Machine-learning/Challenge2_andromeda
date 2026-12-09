# Imagem base: Python 3.12
FROM python:3.12-slim

# Evita arquivos .pyc e mantém logs no terminal
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

# Diretório de trabalho dentro do container
WORKDIR /app

# Copia as dependências
COPY backend/requirements.txt .
COPY shared/ /shared/

# Instala as dependências Python
RUN pip install --no-cache-dir -r requirements.txt /shared

# Copia o código da aplicação
COPY backend/app/ ./app/
COPY backend/alembic.ini ./
COPY backend/migrations/ ./migrations/

# Porta utilizada pela API
EXPOSE 8000

# Inicializa o servidor FastAPI
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
