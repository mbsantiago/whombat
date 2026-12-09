FROM node:26-bookworm-slim

ENV CI=true
ENV PORT=3000

WORKDIR /code

RUN npm install --global pnpm@12

COPY package.json pnpm-lock.yaml pnpm-workspace.yaml ./
RUN pnpm install --frozen-lockfile

COPY . /code

CMD [ "pnpm", "run", "dev" ]
