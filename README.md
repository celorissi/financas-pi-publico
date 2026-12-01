# Finanças Pi

Aplicação web de controle financeiro pessoal **self-hosted**, construída com **Flask**, **SQLite**, **SQLAlchemy**, **Tailwind CSS**, **Chart.js** e servida com **Gunicorn** via **Docker**.

## Preview do Dashboard

![Dashboard Finanças Pi](docs/dashboard.png)

## Principais funcionalidades

- **Dashboard:** visão consolidada de receitas, despesas, saldo, reserva e **Gastos por Categoria** (gráfico de rosca e detalhamento).
- **Lançamentos, Cartão e Investimentos:** gestão de movimentações mensais, compras/parcelas e acompanhamento de aportes/resgates.
- **Gavetas laterais rápidas:**
  - **Anotações:** rascunho rápido persistido no banco (`Ctrl+S` para salvar).
  - **Calculadora:** suporte a teclado e clique, histórico da sessão, atalhos (`Enter`, `Backspace`, `Esc`) e cópia formatada em `R$`.
- **Backup e restauração JSON:** exportação e importação dos dados em formato JSON.

## Como executar com Docker

1. Clone o repositório:

   ```bash
   git clone https://github.com/celorissi/financas-pi-publico.git
   cd financas-pi-publico
   ```

2. Crie o arquivo de ambiente a partir do exemplo:

   ```bash
   cp .env.example .env
   ```

   Edite o `.env` e defina uma `SECRET_KEY` forte antes de subir em produção.

3. Suba a aplicação:

   ```bash
   docker compose up -d --build
   ```

## Começando do zero / JSON modelo

O banco SQLite é inicializado automaticamente na primeira execução. Caso queira testar a importação com um arquivo limpo, sem dados reais, você pode manter um modelo zerado em `examples/modelo-zerado.json`.

## Estrutura do projeto

```text
├── app/
│   ├── routes/
│   ├── services/
│   ├── static/
│   └── templates/
├── examples/
├── Dockerfile
├── docker-compose.yml
└── requirements.txt
```

