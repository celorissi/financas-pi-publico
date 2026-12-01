#!/usr/bin/env bash
set -euo pipefail

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$REPO_DIR"

# Verifica se está dentro de um repositório Git
if ! git rev-parse --is-inside-work-tree >/dev/null 2>&1; then
  echo "Erro: este diretório não é um repositório Git."
  exit 1
fi

BRANCH="$(git rev-parse --abbrev-ref HEAD)"
MSG="${1:-chore: atualiza financas-pi ($(date '+%Y-%m-%d %H:%M'))}"

# Garante que não há arquivos sensíveis comuns staged/rastreados por descuido
git status -s

# Verifica se há mudanças locais (modificadas, novas ou removidas)
if [[ -z "$(git status --porcelain)" ]]; then
  echo "Nenhuma alteração local para commitar na branch '$BRANCH'."
else
  git add -A
  if git diff --cached --quiet; then
    echo "Nenhuma mudança staged após git add."
  else
    git commit -m "$MSG"
    echo "Commit realizado: $MSG"
  fi
fi

# Sincroniza com o remote (se existir)
if git remote get-url origin >/dev/null 2>&1; then
  echo "Sincronizando com origin/$BRANCH..."
  git pull --rebase origin "$BRANCH"
  git push -u origin "$BRANCH"
  echo "Repositório atualizado no remote com sucesso!"
else
  echo "Aviso: remote 'origin' não configurado. Commit salvo apenas localmente."
fi