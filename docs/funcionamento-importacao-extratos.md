# Como funciona a importação de extratos

O importador do Andrômeda recebe extratos bancários ou faturas em **PDF, OFX ou CSV** e transforma os lançamentos reconhecidos em registros no MySQL. Cada transação guarda **data, destinatário ou descrição e valor**, além dos identificadores que a relacionam ao arquivo importado.

A leitura usa regras programadas para cada formato. Não há inteligência artificial, tradução de idiomas ou classificação automática de despesas nesta funcionalidade. A “tradução” do arquivo é uma conversão para campos e tipos de dados padronizados.

## Do envio até a gravação

1. O usuário seleciona o arquivo na tela e clica em **Importar para MySQL**.
2. O navegador envia o conteúdo à API FastAPI, em `POST /api/extratos/importar`.
3. A API verifica o tamanho e escolhe o leitor adequado ao formato.
4. O leitor identifica os lançamentos e converte seus campos para o modelo comum.
5. O sistema valida os dados e decide se pode gravar automaticamente ou se precisa de revisão.
6. O SQLAlchemy grava a importação e suas transações no MySQL, em uma única transação de banco de dados.
7. A tela apresenta os registros persistidos ou a informação de que o mesmo arquivo já foi importado.

```mermaid
flowchart TD
    A[Envio do arquivo] --> B[Verificar tamanho e formato]
    B --> C{Formato}
    C -->|OFX ou CSV| D[Ler campos estruturados e validar]
    C -->|PDF Nubank reconhecido| E[Ler posições e conferir totais]
    C -->|Outro PDF| F[Extrair formatos genéricos reconhecidos]
    D --> G[Gravar lote no MySQL]
    E --> G
    F --> H[Revisão e confirmação na tela]
    H --> G
    G --> I[Mostrar importação persistida]
```

O diagrama mostra os caminhos bem-sucedidos. Formatos não suportados, arquivos inválidos e divergências na conciliação do PDF Nubank interrompem a importação. O leitor genérico de PDF pode retornar uma extração parcial com avisos; por isso, exige revisão antes de salvar.

## Como o formato é identificado

O ponto de entrada dos leitores é `extract_file`, em [structured.py](../src/backend/app/modules/extratos/structured.py).

| Arquivo | Como é reconhecido | Como os campos são encontrados |
| --- | --- | --- |
| PDF | Assinatura `%PDF-` no conteúdo; a extensão `.pdf` também encaminha o arquivo para validação | Texto, tabelas e posições das palavras |
| OFX | Extensão `.ofx`, seguida da validação do conteúdo | Tags que identificam os campos de cada transação |
| CSV | Extensão `.csv`, seguida da validação do conteúdo | Cabeçalhos, separador e linhas de dados |

As extensões são comparadas sem diferenciar maiúsculas e minúsculas. Renomear um arquivo não o converte: o leitor ainda precisa conseguir interpretar seu conteúdo.

## Como o PDF é lido

PDF descreve a apresentação de uma página. A data, o nome e o valor podem estar em posições diferentes, e uma descrição pode continuar em outra linha ou página. O sistema usa `pdfplumber` para extrair o texto e suas coordenadas.

### Extrato de conta Nubank

O adaptador [nubank.py](../src/backend/app/modules/extratos/nubank.py) reconhece indicadores na primeira página, como o domínio Nubank, o título de movimentações e o total de entradas. Depois aplica as regras do layout de conta suportado:

- Identifica grupos como `04 DEZ 2026 Total de saídas - 89,90`.
- Usa a data do grupo para os lançamentos seguintes, até encontrar outra data.
- Separa operação, destinatário e valor pela posição horizontal das palavras.
- Junta descrições quebradas em linhas ou páginas.
- Retira os identificadores e detalhes bancários após o nome, quando seguem o padrão reconhecido.
- Usa o grupo de entradas ou saídas para determinar o sinal do valor.

Antes da gravação, faz a **conciliação**, que é a conferência entre os lançamentos extraídos e os números de controle do PDF:

1. A soma dos lançamentos de cada grupo deve corresponder ao total daquele grupo.
2. As entradas e saídas extraídas devem corresponder aos totais do período.
3. O saldo inicial mais as entradas menos as saídas deve corresponder ao saldo final.

Se alguma conferência falhar, o lote não é gravado. O adaptador foi validado para um layout de **extrato de conta Nubank**; isso não garante leitura de faturas de cartão Nubank ou de qualquer outro PDF.

### Outros layouts PDF

O leitor genérico em [parser.py](../src/backend/app/modules/extratos/parser.py) procura tabelas com bordas e cabeçalhos reconhecidos, ou linhas com uma data no início e um único valor monetário no final. Colunas de saldo e rótulos de resumo reconhecidos não viram transações.

Quando encontra lançamentos, apresenta os dados e os avisos para o usuário conferir. A tela permite corrigir campos, adicionar linhas e remover registros antes de confirmar. Essa revisão é necessária porque o leitor pode deixar de reconhecer partes do documento.

PDFs digitalizados como imagem não têm suporte a OCR, que seria o reconhecimento de texto em imagens. Arquivos protegidos por senha também precisam ser exportados desbloqueados.

## Como o OFX é lido

OFX já organiza os dados em campos identificados por tags. O sistema usa a biblioteca `ofxparse`, com validações adicionais em `BankOfxParser`, para ler formatos 1.x, em SGML, e 2.x, em XML.

| Campo OFX | Uso no sistema |
| --- | --- |
| `STMTTRN` | Delimita uma transação |
| `DTPOSTED` | Fornece a data do lançamento |
| `TRNAMT` | Fornece o valor, preservando o sinal informado |
| `NAME` | Fornece o destinatário ou nome do lançamento |
| `MEMO` | Fornece a descrição quando não há `NAME` |
| `FITID` | Identifica o lançamento no extrato e permite rejeitar repetições dentro da conta lida |
| `CURDEF` | Identifica a moeda, que deve ser BRL |

A data armazenada é o dia informado pelo banco, sem mudar de dia por uma conversão para UTC. Os saldos do OFX não são incluídos como transações.

O leitor aceita extratos de conta e cartão em reais. Rejeita campos obrigatórios ausentes, transações inválidas, arquivos truncados e formatos não suportados, como investimentos, correções de transações e conversões de moeda. O `FITID` é usado durante a leitura, mas não é persistido no banco nesta versão.

## Como o CSV é lido

O leitor identifica a codificação e o separador, mapeia os cabeçalhos para os campos internos e percorre as linhas. Aceita UTF-8 com ou sem BOM, Windows-1252 e UTF-16 com BOM. Os separadores podem ser vírgula, ponto e vírgula ou tabulação.

O cabeçalho deve estar na primeira linha não vazia. Também há suporte a uma primeira linha `sep=;`, `sep=,` ou `sep=` seguida de tabulação.

Exemplo fictício:

```csv
Data;Descrição;Valor
04/12/2026;Mercado Central;-89,90
05/12/2026;Pix recebido;200,00
```

O reconhecimento dos cabeçalhos desconsidera diferenças de acentuação, maiúsculas e espaços excedentes. Alguns exemplos de equivalência são:

| Campo interno | Exemplos de cabeçalhos aceitos |
| --- | --- |
| `data` | Data, Data da transação, date, transaction date |
| `destinatario` | Destinatário, Descrição, Histórico, Favorecido, title, description, payee |
| `valor` | Valor, Valor da transação, amount |

Como alternativa a `Valor`, o arquivo pode usar **Débito e Crédito em colunas separadas**. Nesse caso, o leitor calcula `crédito - débito`, exige magnitudes não negativas e rejeita linhas com valores diferentes de zero nas duas colunas. Uma coluna de saldo não substitui o valor da transação.

Valores como `-1.234,56`, `-1234.56`, `12,30 D`, `12.30 C` e `(12,30)` são reconhecidos. O marcador D indica débito, C indica crédito e parênteses indicam valor negativo. A coluna opcional `Tipo` também pode indicar débito ou crédito. Sem esses indicadores, o sinal informado é preservado: um valor positivo em uma fatura não é automaticamente transformado em despesa negativa.

Em CSV separado por vírgula, valores com vírgula decimal precisam estar entre aspas, por exemplo `"89,90"`. Campos entre aspas também podem conter separadores e quebras de linha.

Cabeçalhos ambíguos, valores inválidos, datas impossíveis e linhas com quantidade de campos diferente do cabeçalho interrompem todo o arquivo. Linhas vazias e resumos de saldo ou total reconhecidos são ignorados. Os valores são tratados como reais; uma coluna opcional `Moeda` ou `Currency`, quando preenchida, deve indicar BRL ou R$.

**OFX e CSV validam a estrutura e os campos, mas não fazem a mesma conciliação de saldo do PDF Nubank.**

## Como os dados são padronizados

Todos os leitores produzem objetos `TransacaoIn`, definidos em [schemas.py](../src/backend/app/modules/extratos/schemas.py). Assim, o restante da aplicação não precisa conhecer o formato original.

| Informação de origem | Representação padronizada |
| --- | --- |
| `04/12/2026` | Data `2026-12-04` |
| Saída de `1.234,56` no grupo Nubank | Decimal `-1234.56` |
| Nome quebrado em linhas | Texto com espaços normalizados |

Datas de PDF genérico e CSV aceitam `DD/MM/AAAA`, `AAAA-MM-DD` ou `DD/MM` com o ano informado pelo usuário. O ano informado vale para todas as datas incompletas do arquivo; o sistema não deduz uma virada de ano.

O modelo exige descrição não vazia, com até 255 caracteres, ano entre 1900 e 2100 e valor compatível com `DECIMAL(15,2)`. Valores monetários são tratados com `Decimal`, preservando os centavos sem usar `float`. No JSON, são enviados como texto decimal com ponto:

```json
{
  "data": "2026-12-04",
  "destinatario": "Mercado Central",
  "valor": "-1234.56"
}
```

O campo `destinatario` pode conter a contraparte ou a descrição disponível. Em uma entrada, por exemplo, o nome pode ser de quem enviou o dinheiro. O sistema não verifica a identidade dessa pessoa nem traduz o texto do lançamento.

## Como os registros chegam ao MySQL

O [serviço de gravação](../src/backend/app/modules/extratos/service.py) cria os objetos do SQLAlchemy, que gera os comandos SQL e envia os valores ao MySQL pelo driver PyMySQL. O sistema grava diretamente no banco; não produz um arquivo `.sql` para importação manual.

Os [modelos de banco](../src/backend/app/database/models/extrato.py) organizam os dados em duas tabelas:

| Tabela | Conteúdo |
| --- | --- |
| `importacoes_extrato` | `id`, hash SHA-256 único do arquivo e momento de criação |
| `transacoes` | `id`, `importacao_id`, `ordem`, `destinatario VARCHAR(255)`, `valor DECIMAL(15,2)` e `data DATE` |

Uma importação pode ter várias transações. `importacao_id` faz essa ligação, e `ordem` preserva a sequência dos lançamentos no lote.

A gravação usa um único `commit`. Se uma inserção falhar, o serviço executa `rollback`: desfaz as alterações daquele lote. As tabelas usam InnoDB, que oferece suporte a esse comportamento transacional, e `utf8mb4` para os textos.

Exemplo de consulta, sem alterar os registros:

```sql
SELECT data, destinatario, valor
FROM transacoes
WHERE importacao_id = 1
ORDER BY ordem;
```

## Importação automática e revisão

O leitor retorna as transações, os avisos e os indicadores que orientam a API:

| Leitura | `parser` | `importacao_automatica` | `conciliado` |
| --- | --- | --- | --- |
| PDF Nubank aprovado nas conferências | `nubank_conta` | `true` | `true` |
| PDF genérico | `generico` | `false` | `false` |
| OFX válido | `ofx` | `true` | `false` |
| CSV válido | `csv` | `true` | `false` |

`conciliado` indica a conferência dos totais do PDF Nubank. `importacao_automatica` autoriza o caminho automático no servidor. Esses indicadores são calculados pelo leitor; não são uma autorização recebida do navegador. Para OFX e CSV, `paginas` é zero.

| Rota | Função |
| --- | --- |
| `POST /api/extratos/importar` | Recebe o arquivo e grava automaticamente quando permitido; caso contrário, retorna `revisao_necessaria` |
| `POST /api/extratos/preview` | Extrai e valida, sem gravar |
| `POST /api/extratos` | Grava o JSON revisado, que deve incluir `revisado: true` |
| `GET /api/extratos/{id}` | Consulta o lote persistido |
| `GET /api/status` | Verifica conexão e existência das tabelas |

Na importação automática, `201` com `importado` indica gravação; `200` com `ja_importado` indica que o arquivo já existe; `200` com `revisao_necessaria` ainda não gravou o lote. Erros de tamanho retornam `413`, entradas inválidas retornam `422` e problemas de banco retornam `503`. A confirmação manual de um hash já existente retorna `409`.

## Como arquivos duplicados são tratados

O sistema calcula SHA-256 sobre os bytes originais do arquivo e guarda esse hash em uma coluna com restrição de unicidade. A restrição também protege contra duas requisições concorrentes que tentem gravar o mesmo arquivo.

Reenviar os mesmos bytes, mesmo com outro nome, não cria outro lote. Alterar o conteúdo, exportar novamente ou enviar o mesmo extrato em PDF e CSV pode produzir hashes diferentes e duplicar transações. A versão atual não deduplica lançamentos entre arquivos nem elimina compras legítimas com data e valor iguais.

Na confirmação manual, o hash vem do cliente e identifica o lote. Ele não funciona como assinatura nem prova de que os registros revisados correspondem ao arquivo original.

## Limites e armazenamento local

Por padrão, cada arquivo pode ter até 10 MiB e cada PDF até 50 páginas. Esses limites são configuráveis; o limite de 5.000 transações por importação é definido no código.

O arquivo original e seu nome não são arquivados pela aplicação. O framework pode usar armazenamento temporário durante o upload. Os registros persistidos contêm descrições e valores financeiros, portanto o banco também precisa ser tratado como dado privado. Na configuração local, `.env` e `data/private/` ficam fora do Git.

O protótipo não implementa autenticação ou separação dos dados por usuário. A execução prevista é local, em `127.0.0.1`. Também não inclui OCR, conversão de moedas, classificação por categoria ou interpretação universal de layouts bancários.

## Onde alterar e como verificar

| Componente | Arquivo |
| --- | --- |
| Interface e envio do arquivo | [app.js](../src/backend/app/static/app.js) |
| Contrato HTTP | [router.py](../src/backend/app/modules/extratos/router.py) |
| Seleção de formato e leitura OFX/CSV | [structured.py](../src/backend/app/modules/extratos/structured.py) |
| Extração genérica de PDF | [parser.py](../src/backend/app/modules/extratos/parser.py) |
| Leitura e conciliação Nubank | [nubank.py](../src/backend/app/modules/extratos/nubank.py) |
| Validação dos campos | [schemas.py](../src/backend/app/modules/extratos/schemas.py) |
| Gravação e consulta | [service.py](../src/backend/app/modules/extratos/service.py) |
| Estrutura das tabelas | [extrato.py](../src/backend/app/database/models/extrato.py) |
| Testes de leitores, API e MySQL | [tests/pdf_import](../tests/pdf_import/) |

Para suportar outro layout PDF, é necessário estudar uma amostra, definir como localizar data, descrição e valor, e testar as quebras de linha, páginas e totais. A gravação automática só deve ser habilitada quando as regras de validação do adaptador justificarem isso. Os testes versionados devem usar dados fictícios.

Execute `uv run pytest -q` para verificar a suíte. Os testes de MySQL exigem `TEST_MYSQL_URL` apontando para um banco vazio e descartável com prefixo `andromeda_test_`; sem essa configuração, ficam marcados como não executados. A configuração de execução, as credenciais locais e os comandos de integração estão no [README](../README.md).
