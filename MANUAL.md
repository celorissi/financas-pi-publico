# Manual de uso — Finanças Pi

Aplicação web self-hosted em Flask para controle financeiro pessoal. O serviço roda em um contêiner Docker na porta `5055` e mantém os dados em um banco SQLite (`./instance/financas.db`).

## 1. Clonar o repositório e preparar o ambiente

1. Acesse a pasta de laboratórios e clone o repositório. Ajuste a URL conforme o seu Git:

   ```bash
   mkdir -p ~/laboratorios
   cd ~/laboratorios
   git clone <URL_DO_SEU_REPOSITORIO> financas-pi
   cd financas-pi
   ```

2. Gere uma `SECRET_KEY` forte e salve-a no arquivo `.env`, que não deve ser versionado:

   ```bash
   echo "SECRET_KEY=$(python3 -c 'import secrets; print(secrets.token_hex(32))')" > .env
   ```

3. Garanta que o diretório `instance` exista:

   ```bash
   mkdir -p instance
   ```

   Se o contêiner criar arquivos em `instance/` como `root` e você precisar manipular o banco diretamente no host, pare o serviço e ajuste a propriedade do diretório:

   ```bash
   sudo chown -R "$USER:$USER" instance
   ```

4. **Opcional:** importe uma planilha inicial (`.xlsx`) usando o script de carga:

   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   python seed_excel.py
   deactivate
   ```

## 2. Iniciar e acessar a aplicação

1. Inicie o contêiner em segundo plano:

   ```bash
   cd ~/laboratorios/financas-pi
   docker compose up -d --build
   ```

2. Verifique o status e os logs do Gunicorn:

   ```bash
   docker compose ps
   docker compose logs --tail=30 financas-pi
   ```

3. Acesse a aplicação pelo navegador, na rede local ou via VPN/Tailscale:

   - **Dashboard:** `http://<IP_DO_SERVIDOR>:5055/`
   - **Healthcheck da API:** `http://<IP_DO_SERVIDOR>:5055/api/health`

## 3. Teste rápido (smoke test)

Antes de inserir seus dados reais, faça um teste rápido para validar a instalação:

1. Abra `http://<IP_DO_SERVIDOR>:5055/` e confirme que os indicadores, o gráfico mensal e a barra da Reserva de Emergência carregam sem erros.
2. Acesse **Lançamentos**, cadastre uma entrada ou despesa de teste, altere seu status e, em seguida, exclua o registro.
3. No Dashboard, clique em **Exportar JSON** e confirme que o arquivo de backup foi baixado.

## 4. Como usar cada módulo

### 4.1 Dashboard (`/`)

- **Filtro de ano e mês:** escolha o ano e o mês de referência — mês atual ou um mês específico, de 1 a 12 — e clique em **Aplicar**.
- **Parâmetros de saldo e reserva:** ajuste o saldo inicial, a reserva inicial, o multiplicador e a base (média de saídas ou média de despesas fixas) e clique em **Salvar Parâmetros**.
- **Acompanhamento:** visualize os totais do mês (entradas, saídas, aportes e saldo disponível), o gráfico mensal realizado, o progresso da Reserva de Emergência e a matriz anual consolidada.

### 4.2 Lançamentos (`/lancamentos`)

#### Entradas

- **Adicionar:** preencha descrição, origem, tipo de renda, data de recebimento e valor. Marque **Já recebido (Realizado)**, se aplicável, e clique em **Salvar Entrada**.
- **Alterar status:** clique no botão de status (**Sim** / **Não**) na linha do registro.
- **Excluir:** clique em **Excluir** na linha do registro e confirme.

#### Despesas variáveis e adicionais

- **Adicionar:** preencha descrição, categoria (variável ou adicional), forma de pagamento (Pix, débito, crédito ou dinheiro), data e valor. Clique em **Salvar Despesa**.
- **Alterar status:** alterne entre **Sim** e **Não**.
- **Excluir:** clique em **Excluir** e confirme.

#### Despesas fixas (12 meses)

- **Adicionar:** informe descrição, dia de vencimento (1 a 31), forma de pagamento e valor mensal base. Clique em **Criar Despesa Fixa**.
- **Alterar status:** alterne entre **Pago** e **Pendente**.
- **Excluir:** clique em **Excluir** e confirme.

### 4.3 Cartão de crédito (`/cartao`)

- **Conciliação:** acompanhe o valor lançado no crédito, o total de faturas registradas no mês e a diferença entre a fatura e os lançamentos.
- **Evitar duplicidade:** siga a regra de conciliação do aplicativo ao registrar compras no crédito e o pagamento da fatura correspondente, para não duplicar as saídas do mês.
- **Adicionar fatura:** informe descrição, destino/cartão, data de vencimento e valor da fatura. Marque **Fatura paga**, se já estiver quitada, e clique em **Salvar Fatura**.
- **Alterar status:** alterne entre **Paga** e **Pendente**.
- **Excluir:** clique em **Excluir** na linha da fatura e confirme.

### 4.4 Investimentos e reserva (`/investimentos`)

#### Aportes

- **Adicionar:** preencha descrição, ativo (Reserva, CDB, Tesouro Selic, FIIs, ações etc.), valor e data. Clique em **Registrar Aporte**.
- **Alterar status:** alterne entre **Sim** e **Não**.
- **Excluir:** clique em **Excluir** e confirme.

#### Resgates

- **Adicionar:** selecione o tipo (Reserva ou Outros) e informe valor, data e observação. Clique em **Registrar Resgate**.
- **Excluir:** clique em **Excluir** e confirme.

## 5. Backup e restauração (JSON)

O backup em JSON permite recuperar os dados caso o contêiner precise ser recriado, o banco apresente problemas ou você queira migrar os dados.

### Exportar backup

1. No Dashboard, clique em **Exportar JSON**.
2. Será baixado um arquivo no formato `financas-pi-backup-AAAAMMDD-HHMMSS.json`, contendo as configurações e os registros.
3. Guarde o arquivo em um local seguro, fora do repositório Git público.

### Importar ou restaurar backup

1. Inicie a aplicação e acesse o Dashboard.
2. Na área de importação, selecione o arquivo `.json` salvo anteriormente.
3. Marque **Substituir tudo** para apagar os dados atuais antes da restauração. Deixe a opção desmarcada para adicionar os registros ao banco atual.
4. Clique em **Importar** e confirme a operação.

> **Backup físico:** além do backup JSON pela interface, faça cópias periódicas de `instance/financas.db`. Pare a aplicação antes de copiar o arquivo ou use um método que garanta uma cópia consistente do SQLite.

## 6. Atualizar o código e o Docker Compose

Sempre que alterar arquivos do projeto (código Python, templates, `Dockerfile` ou `docker-compose.yml`):

1. Salve e envie as alterações para o Git, se estiver usando o script de sincronização:

   ```bash
   cd ~/laboratorios/financas-pi
   ./git-sync.sh "feat: descricao da atualizacao"
   ```

2. Reconstrua a imagem e recrie o contêiner. O volume `./instance` será mantido:

   ```bash
   cd ~/laboratorios/financas-pi
   docker compose up -d --build
   ```

Se você alterou apenas o `docker-compose.yml` (por exemplo, portas, variáveis de ambiente ou volumes), sem mudar o `Dockerfile` ou o código, aplique as mudanças com:

```bash
docker compose up -d
```

Confira os logs para confirmar que os workers do Gunicorn iniciaram sem erros:

```bash
docker compose logs --tail=30 financas-pi
```

## 7. Recomendações importantes

- **Segurança de rede:** mantenha a porta `5055` acessível apenas na rede local ou via VPN/Tailscale. Evite expor a aplicação diretamente à internet sem autenticação e HTTPS.
- **Arquivos sensíveis no Git:** confirme que `.env`, `instance/*.db` e planilhas `.xlsx` estão no `.gitignore`.
- **Edição de registros:** o fluxo atual permite criar, alterar o status e excluir. Se precisar editar um registro já salvo, será necessário excluí-lo e criá-lo novamente; a edição pode ser considerada para uma melhoria futura.
- **Testes com dados reais:** faça primeiro um ciclo de teste de um mês — entradas, despesas fixas e variáveis, cartão, aportes/resgates e exportação/importação JSON — para validar os resultados com sua forma de controlar o orçamento.

## Migração para Outros Servidores Linux (Ubuntu, Oracle e Rocky)

O **Finanças Pi** pode ser executado em outros servidores Linux além do Raspberry Pi — como **Ubuntu Server**, **Oracle Linux** e **Rocky Linux** — mantendo o mesmo fluxo baseado em **Docker e Docker Compose**, código versionado via Git e dados persistidos fora do código.

### Diferenças práticas por distribuição

- **Ubuntu Server:** utiliza `apt` para pacotes e o Docker Engine/Compose. O firewall costuma ser gerenciado pelo `ufw` (quando ativo).
- **Oracle Linux e Rocky Linux:** pertencem à família RHEL, utilizam `dnf` e costumam ter o **SELinux** habilitado por padrão (`enforcing`), além do `firewalld` para controle de portas.

### Passo a passo para subir no novo servidor

1. Instale o **Docker Engine** e o plugin **Docker Compose** no servidor alvo.

2. Clone o repositório e acesse o diretório do projeto:

   ```bash
   git clone <URL_DO_REPOSITORIO> financas-pi
   cd financas-pi
   ```

3. Crie o arquivo `.env` com uma `SECRET_KEY` forte e garanta a existência do diretório `instance/`:

   ```bash
   echo "SECRET_KEY=$(python3 -c 'import secrets; print(secrets.token_hex(32))')" > .env
   mkdir -p instance
   ```

4. Suba o serviço na porta `5055`:

   ```bash
   docker compose up -d --build
   ```

5. Acesse `http://<IP_DO_SERVIDOR>:5055/` e verifique os logs caso necessário:

   ```bash
   docker compose ps
   docker compose logs --tail=30 financas-pi
   ```

### Pontos de atenção na migração

- **SELinux (Rocky Linux e Oracle Linux):** se o contêiner não conseguir escrever no diretório `instance/` por conta do SELinux, ajuste o mapeamento de volume no `docker-compose.yml` adicionando `:Z` (exemplo: `./instance:/app/instance:Z`) ou configure o contexto SELinux apropriado no diretório.
- **Firewall e rede:** libere a porta `5055` apenas na rede local ou VPN (`ufw allow 5055/tcp` no Ubuntu ou `firewall-cmd --add-port=5055/tcp --permanent && firewall-cmd --reload` no Rocky/Oracle), além de regras de rede ou security list em ambientes de nuvem.
- **Transferência dos dados:** como o repositório não versiona dados pessoais, exporte o backup JSON no Dashboard do ambiente atual e importe no novo servidor — ou pare o contêiner e copie o arquivo `instance/financas.db` com segurança.
- **Arquitetura da CPU:** o build local via `docker compose up -d --build` adapta a imagem à arquitetura do host (`x86_64` ou `ARM64`), desde que todas as dependências do `requirements.txt` sejam compatíveis com a arquitetura do servidor.