# Auditoria autônoma — estado e hipóteses verificadas

Data local: 29/11/2026. Branch inicial `teste-de-categoria`. `git status`: `README.md` modificado e `.gitignore`, `config/`, `data/`, `examples/`, `reports/`, `requirements.txt`, `scripts/`, `src/`, `tests/` não rastreados; `git ls-files` lista somente `README.md`. Essas alterações preexistentes foram preservadas. Não houve commit, limpeza ou leitura de banco privado. Ambiente: Windows, Python 3.11.7, NumPy disponível; `sklearn`, `scipy`, `torch`, `sentence_transformers`, `transformers` e `rapidfuzz` ausentes. `.gitignore` exclui `data/private`, dados processados e `models`.

## Reprodução antes das mudanças do híbrido

O avaliador da Etapa 5 recebeu `--output-prefix` para gravar reprodução em arquivos **novos**, sem sobrescrever `stage5_results.json` ou `stage5_hybrid_evaluation.md`. Comando: `.venv\Scripts\python.exe scripts\evaluate_stage5_hybrid.py --output-prefix reports\autonomous_stage5_reproduction`. Macro-F1 sintético reproduzido: baseline 0,230; regras 0,400; recuperação 0,667; híbrido antes 0,470; após correções 0,863. A suíte inicial tinha 34 testes e passou. O artefato v1 foi carregado de `models/bank_transactions_v1`; seus pesos SHA-256 eram `aeca70bd39569657fec16801a5a7a34fde07b344dc250fe951df545632550a5b`. API vigente retorna as quatro chaves documentadas e revisão obrigatória. Nenhum teste brasileiro independente existe.

## Achados priorizados

| Prioridade | Evidência e impacto | Ação |
|---|---|---|
| Alta | `CorrectionStore._check` da Etapa 5 aceitou descrições fictícias contendo cartão espaçado `4111 1111 1111 1111` e telefone `11 91234-5678`; o filtro só pegava longas sequências contínuas. Nomes próprios sem estrutura também passam. Pode persistir identificadores na base SQLite. | Criar armazenamento experimental mais restritivo e testes; documentar que nenhuma regex garante anonimização. |
| Alta | `HybridExpenseClassifier` escolhe correção exata > regra > recuperação > baseline mesmo com discordância, apenas muda `motivo_revisao`. Uma correção de `UBER TRIP` para classe diferente da regra ainda gera categoria; o baseline estrangeiro pode fornecer sugestão isolada. | Variante conservadora: abster em conflito entre fontes locais e não usar baseline sozinho para sugestão. |
| Média | `LocalRetriever` da Etapa 5 reconstrói índice TF-IDF e lê todas as correções SQLite a cada previsão. Custo cresce com histórico; não há cache/invalidação. | Cache com contador de versão local e reconstrução após add/update/delete; benchmark de 0/10/100 correções. |
| Média | Falhas de arquivo SQLite ausente, corrompido/bloqueado e modelo ausente chegam como exceções técnicas. Mensagens podem incluir caminho local. | Variante com fallback seguro e códigos de motivo sem expor caminho/texto; testes de falha. |
| Média | Alias exato de regra é intencionalmente limitado; coincidência textual com transação de finalidade diferente continua possível. Regra de `CLINICA AZUL FICTICIA` foi criada para fixture sintética. | Auditar aliases genéricos/conflitantes; nunca promover regra a classificação automática. |
| Baixa | O benchmark sintético contém famílias disjuntas, mas compartilha padrões de categoria e aliases de regras com avaliação por construção. | Manter o resultado como teste funcional; acrescentar casos adversariais e reportar limites, sem otimizar pelo teste histórico. |

As verificações locais seguintes foram executadas em testes e experimentos separados: fallback de banco/modelo, correções concorrentes, exclusão/edição, custo do cache, saída sem eco de entrada sensível e gateway desativado por padrão. Resultados estão em `experiment_log.md`, `autonomous_benchmark.md` e `autonomous_security_review.md`. Verificação com aplicação consumidora e transações brasileiras reais permanece externa ao repositório.
