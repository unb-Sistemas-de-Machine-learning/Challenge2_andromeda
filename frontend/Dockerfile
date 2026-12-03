# Imagem base do Node.js
FROM node:22-bookworm-slim

# Diretório de trabalho dentro do container
WORKDIR /app

# Copia o manifesto de dependências
COPY package.json ./

# Instala as dependências
RUN npm install

# Copia o restante do código
COPY . .

# Porta utilizada pelo Next.js
EXPOSE 3000

# Inicializa o servidor de desenvolvimento
CMD ["npm", "run", "dev"]