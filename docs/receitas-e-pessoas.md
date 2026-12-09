# Receitas e pessoas

As rotas autenticadas `/receitas` e `/pessoas` usam as transações reais da Silver,
incluindo lançamentos ainda sem classificação na Gold. Estão disponíveis no menu.

## Comportamento

- **Receitas:** entradas de valor positivo, com total, quantidade, busca e filtro
  inclusivo de datas. Inclui transferências e devoluções: entrada não implica renda.
  Não exige nem exibe categorias de despesa.
- **Pessoas:** soma enviada, recebida e saldo (recebido menos enviado) por pessoa,
  com detalhamento expansível, ordenação, busca, datas e filtro de entrada/saída.
  Os totais de pessoas excluem lançamentos sem vínculo.
- **Identificação:** na aba “Sem pessoa identificada” ou na tabela de receitas,
  escolha “Identificar pessoa”, informe o nome e salve. O vínculo vale somente
  para aquele lançamento. Pode ser alterado ou removido sem apagar a transação.
  As sugestões de nomes vêm dos vínculos carregados do próprio usuário.
- Nomes iguais, ignorando caixa e espaços repetidos, reutilizam a mesma pessoa
  dentro da conta. Acentos e pontuação são preservados. Para homônimos, use nomes
  distintos, por exemplo `João (irmão)` e `João (colega)`. Não há dedução automática
  de pessoa física a partir de PIX ou da descrição; sem vínculo significa desconhecido.
- Dinheiro chega como string decimal e é somado em centavos inteiros (`bigint`).
  Importações sobrepostas não duplicam transações canônicas.

## API e banco

| Método | Rota | Resultado |
| --- | --- | --- |
| GET | `/transactions?offset=0&limit=200` | `items` e `next_offset`; limite máximo 500 |
| PUT | `/transactions/{id}/person` | Corpo `{"nome":"João"}`; retorna `pessoa_id`, `pessoa_nome` |
| DELETE | `/transactions/{id}/person` | Remove somente o vínculo; retorna 204 |

Todas as rotas exigem sessão. Leituras e escritas são limitadas ao usuário
autenticado; IDs de outro usuário retornam 404. A listagem usa linhas canônicas,
com ao menos uma importação processada, e não o histórico limitado a 100 importações.
O frontend percorre todas as páginas antes de mostrar totais; falha em uma página
mostra erro, sem apresentar totais parciais como completos.

Não há migração nova. São reutilizadas as tabelas `ops.person_counterparties`
e `ops.transaction_counterparties`, criadas em `e7f9a1b3c5d7` e simplificadas em
`c3d5e7f9a1b2`. Aplique `alembic upgrade head` em instalações desatualizadas.

## Verificação

```powershell
cd frontend
npm ci
npm test
npm run build
```

Os testes `tests/integration/test_person_transactions.py` usam a infraestrutura
descartável de integração do projeto (`TEST_ADMIN_URL`, `TEST_BACKEND_PASSWORD`,
`TEST_PIPELINE_PASSWORD` e configurações S3), cobrindo sessão, isolamento, valores,
paginação, deduplicação, associação, reatribuição e remoção persistidas.

A listagem paginada não é um snapshot entre requisições. Para grandes volumes ou
importações simultâneas, uma evolução é mover filtros e agregações para o servidor
com paginação por cursor. Não há classificação automática de pessoas nesta entrega.

## Questionário no perfil

O perfil financeiro reúne o resultado e o questionário em `/perfil`. Os botões
“Fazer primeiro questionário” (sem avaliação) e “Refazer questionário” abrem um
modal com as perguntas da API. Ao salvar, o modal fecha e o perfil/histórico são
atualizados com a avaliação retornada, sem navegação ou recarga da página.

O modal usa `dialog.showModal()` para foco contido, fundo inativo e Escape.
Alterações não salvas exigem escolher entre continuar ou descartar. Durante
o envio, o fechamento fica bloqueado. Falhas de carregamento podem ser tentadas
novamente dentro do modal; falhas ao salvar preservam as respostas. Uma falha
no histórico não bloqueia o carregamento das perguntas. Respostas anteriores
só são reutilizadas quando pertencem à mesma versão do questionário.

O item “Questionário de perfil” foi removido do menu. O endereço antigo
`/perfil/questionario` mantém somente um redirecionamento para
`/perfil?questionario=aberto`, para preservar favoritos existentes.
