# Inventário local — 29/11/2026

Inspeção recursiva do projeto antes de qualquer instalação. Não havia `config.json`, tokenizer, vocabulário, modelo scikit-learn serializado ou cache de Hugging Face no projeto. Os caminhos abaixo são absolutos e os pesos originais foram preservados. Cabeçalhos safetensors foram lidos sem carregar tensores nem acessar rede.

| Recurso | Caminho local | Arquivos/arquitetura | Tamanho | Status offline | Dependências e licença |
|---|---|---|---:|---|---|
| Finipher Transaction Classifier | `C:\Users\dvmrn\Repositórios\Challenge2_andromeda\model.safetensors` | 105 tensores; `BertForSequenceClassification`, MiniLM L6, vocabulário 30.522 × 384, cabeça 17 classes | 90.891.060 B | Pesos íntegros; inferência **indisponível** | Faltam `config.json` e tokenizer/vocabulário; Transformers/PyTorch não instalados. Licença no cartão: `other`, verificar termos antes de uso comercial. |
| fahadkamraan/transaction-categorizer | `C:\Users\dvmrn\Repositórios\Challenge2_andromeda\model (1).safetensors` | 104 tensores; DistilBERT L6, vocabulário 30.522 × 768, cabeça 17 classes | 267.878.708 B | Pesos íntegros; inferência **indisponível** | Faltam `config.json` e tokenizer/vocabulário; Transformers/PyTorch não instalados. Cartão: MIT. |
| paraphrase-multilingual-MiniLM-L12-v2 | `C:\Users\dvmrn\Repositórios\Challenge2_andromeda\model (2).safetensors.opdownload` | 200 tensores declarados, BERT L12, vocabulário 250.037 × 384; download interrompido | 409.389.160 B presentes; 470.619.136 B de payload declarados | **Incompleto**: faltam 61.252.440 B do payload, além de configuração/tokenizer | Sentence Transformers/PyTorch não instalados. Cartão: Apache 2.0. |
| PiggyBank | nenhum arquivo local identificado | — | — | Indisponível; aprovação pendente | Não acessado. |

As identidades dos três arquivos foram confirmadas pelo usuário. Sem os arquivos auxiliares, os pesos completos não formam um diretório carregável por `from_pretrained(..., local_files_only=True)`. Não houve tentativa de download de modelos. As 17 categorias dos dois classificadores são: Education, Entertainment, Fees, Groceries, Healthcare, Income, Insurance, Mortgage, Personal Care, Rent, Restaurants, Shopping, Subscription, Transfer, Transportation, Travel e Utilities. Esses rótulos vêm dos cartões publicados, não de `config.json` local.

Fontes dos metadados e das licenças declaradas: [Finipher](https://huggingface.co/finipher/finipher-transaction-classifier), [transaction-categorizer](https://huggingface.co/fahadkamraan/transaction-categorizer), [MiniLM multilíngue](https://huggingface.co/sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2). Os termos de `License: other` do Finipher precisam ser conferidos no repositório antes da distribuição.
