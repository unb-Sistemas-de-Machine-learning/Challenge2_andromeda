# Revisão de segurança e privacidade — componente experimental

Escopo: `adaptive_expense.py` e fixtures exclusivamente fictícias. Nenhum extrato real, correção pessoal, chave ou SQLite privado foi lido/enviado. `git check-ignore` deve incluir `data/private/` e `models/`; o teste final verifica paths e status. O armazenamento padrão da v2 fica em `data/private/adaptive_corrections_v2.sqlite`; não é aberto por nenhum benchmark, que usa SQLite temporário.

## Problemas comprovados e correções

| Risco | Verificação | Mitigação atual |
|---|---|
| Cartão/telefone formatado persistido pela Etapa 5 | `CorrectionStore.add` aceitou exemplos fictícios com dígitos espaçados. | `SafeCorrectionStore` recusa cartão, telefone, CPF/CNPJ, email, números longos, conta/agência numérica e chave Pix em padrões conhecidos; `risk_reason` abstém antes de inferência. Testes incluem positivos e `CONTA LUZ` para limitar falso bloqueio. |
| Sugestão sem evidência local | A Etapa 5 podia usar baseline estrangeiro sozinho. | V2 não sugere classe com baseline isolado. Baseline serve de evidência auxiliar e divergência é indicada. |
| Evidências locais contraditórias | A Etapa 5 escolhia por precedência e só mudava o motivo. | V2 abstém quando correção, regra e recuperação discordam. Store v2 rejeita nova correção/alias de outra categoria para texto idêntico. Dados antigos contraditórios continuam produzindo abstenção. |
| Índice desatualizado | Etapa 5 lia/reconstruía sempre; não tinha política explícita de invalidação. | Triggers SQLite incrementam revisão em add/update/delete. Cache compara revisão e reconstrói após mudança, inclusive escrita por outro cliente que use a mesma tabela. Testes cobrem edição e exclusão imediata. |
| Correções simultâneas incompatíveis | Checagem prévia e gravação separadas permitiriam corrida. | V2 usa `BEGIN IMMEDIATE` e checa conflitos dentro da transação; teste com duas confirmações paralelas gravou uma e rejeitou a outra. |
| Banco ausente, corrompido ou bloqueado | Testes com remoção, bytes inválidos e `BEGIN EXCLUSIVE`. | `StoreUnavailable` sem caminho/descrição; predição usa regras específicas se disponíveis, sempre com revisão. Conexão v2 falha após ~250 ms de espera. Modelo v1 ausente também não impede regras locais. |
| Vazamento por saída/erros | Teste com número fictício de cartão confirma que a resposta não ecoa texto. | Evidências retornam apenas componente, classe e ID de regra; não há logging de descrição no módulo. Exceções do store são convertidas em código seguro. |

## Riscos abertos

- Regex não detecta nomes de pessoas, identificadores incomuns ou dados escondidos em descrições livres. Normalização/HMAC não são anonimização. Consentimento, revisão humana e minimização da Etapa 4 continuam obrigatórios.
- SQLite armazena descrição original em claro. `PRAGMA secure_delete=ON` reduz remanescência após exclusão de linhas, mas não cifra disco, snapshots, backups nem arquivos temporários do sistema. A aplicação consumidora precisa definir controle de acesso, criptografia de volume, retenção e exclusão de backups. Não foi testada recuperação forense.
- Escritores que contornem `SafeCorrectionStore` podem gravar correções contraditórias diretamente na tabela; a inferência abstém nesse caso. A aplicação consumidora deve limitar escritas ao store v2 e testar concorrência entre processos antes de integrar.
- A família pode ser declarada incorretamente pelo usuário e a recuperação pode confundir atividades com finalidade; duas famílias não garantem independência real. Similaridade não é probabilidade. Saúde segue não validada para aceitação automática.
- Regras contêm aliases experimentais, inclusive fictícios. Correspondência exata ainda pode ser ambígua; regra não autoriza automação. A auditoria estática verifica metadados e conflitos, não correção comercial no mundo real.
- O fallback em falha do banco ainda pode sugerir uma regra, com revisão obrigatória; se a aplicação precisar suprimir toda sugestão quando o banco estiver indisponível, esse requisito deve ser decidido na integração.
