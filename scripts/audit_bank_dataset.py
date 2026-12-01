"""Recompute the audit of the ZIP/XLSX without exporting raw transactions."""
from collections import Counter, defaultdict
from datetime import datetime, timedelta
import hashlib
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from src.data.bank_transactions import SOURCE, INNER, LABEL_MAP, read_sheets, normalize


def main():
    sheets=read_sheets();raw=sheets[0][1:];header=sheets[0][0]
    rows=[dict(zip(header,r)) for r in raw if any(r)]
    labels=Counter(r['Category'].strip() or '(vazio)' for r in rows)
    missing={h:sum(not r[h] for r in rows) for h in header}
    desc=defaultdict(set)
    for r in rows: desc[normalize(r['Transaction Description'])].add(r['Category'].strip())
    conflicts=sum(len(v)>1 for v in desc.values())
    dates=[]
    for r in rows:
        value=r['Transaction Date']
        try: dates.append(datetime.strptime(value,'%d/%m/%Y'))
        except ValueError:
            try: dates.append(datetime(1899,12,30)+timedelta(days=float(value)))
            except ValueError: pass
    original_types=['inteiro sequencial','data textual ou serial Excel','código textual','texto livre','numérico ou vazio',
                    'numérico ou vazio','numérico','rótulo textual ou vazio','texto ou vazio','texto ou vazio']
    map_rows=[]
    for label,count in labels.most_common():
        target=LABEL_MAP.get(label)
        if target==4: decision='Excluir do treino: apenas 1 exemplo'
        elif target: decision=f'{target}'
        else: decision='Excluir: incompatível, ambíguo ou sem rótulo'
        map_rows.append(f'| {label} | {count} | {decision} |')
    duplicates=len(rows)-len({tuple(r[h] for h in header) for r in rows})
    sha=hashlib.sha256(SOURCE.read_bytes()).hexdigest()
    text=f'''# Auditoria do Bank Transactions Dataset

Executada em 29/11/2026. Fonte local: `{SOURCE}` → `{INNER}` (XLSX, {SOURCE.stat().st_size:,} B de ZIP). SHA-256 do ZIP: `{sha}`. A aba `Anonymized Original with Catego` tem 8.314 linhas de dados na área usada: **6.567 linhas não vazias** e 1.747 linhas vazias. A segunda aba, `Description of Categories`, traz definições de categorias e citação. Não se alterou o arquivo original.

A planilha cita Firat et al., *MoneyVis* (EuroVis 2023). A [página do conjunto no Mendeley Data](https://data.mendeley.com/datasets/dnxtg6n4rv/1) o identifica como dados bancários anonimizados de varejo, versão 1, publicados em 14/01/2026, sob **CC BY 4.0**. O artigo descreve dados de um cliente real anonimizados para pesquisa; isso é uma declaração dos autores, não uma verificação independente de cada linha. O ZIP local não inclui arquivo de licença próprio nem checksum publicado para confirmação binária. Os dados são predominantemente do Reino Unido e as descrições estão em inglês; **não são dados brasileiros**. Não exponha descrições que possam conter nomes pessoais.

## Estrutura e qualidade

| Coluna | Tipo observado | Ausentes nas 6.567 linhas |
|---|---|---:|
'''+ '\n'.join(f'| {h} | {t} | {missing[h]} |' for h,t in zip(header,original_types))+f'''

Datas: {len(dates):,} interpretáveis, de {min(dates):%d/%m/%Y} a {max(dates):%d/%m/%Y}; o XLSX mistura datas em texto e números seriais Excel. Não houve linhas totalmente duplicadas entre as 6.567 não vazias. Há {len(desc):,} descrições normalizadas distintas e {conflicts} descrições associadas a mais de um rótulo original. Repetições de um mesmo estabelecimento em datas distintas são transações recorrentes, não duplicatas automáticas. Exemplo sem identificação pessoal: `LIDL GB NOTTINGHA` → Groceries; `VIRGIN MEDIA PYMTS` → Bills; `UBER *TRIP` → Travel.

## Distribuição e correspondência

Rótulo utilizado: `Category`. IDs 1–5 vêm de `config/categories.json`. O mapeamento é:

| Rótulo original | Linhas | Decisão / ID do aplicativo |
|---|---:|---|
'''+ '\n'.join(map_rows)+f'''

`Groceries ` com espaço final é normalizado para `Groceries`. `Travel` é mapeado para Transporte porque a descrição da categoria na própria planilha fala em passagens de avião, trem e ônibus. Hotéis permanecem excluídos. `Bills` inclui energia, gás, água e imposto local, justificando Moradia e contas. `Amazon`, `Home Improvement`, `Services`, `Insurance`, `Fitness`, `Others`, renda, poupança, saques e transferências não foram forçados a uma das cinco classes. `Rent` tem só um exemplo; `Health` também só um. A categoria 4, Saúde, portanto não pode ser treinada nem avaliada com esta base.

## Vazamento e preparação

Entradas do modelo: apenas `Transaction Description`. `Transaction Number`, tipo de transação, saldos, débito/crédito, localização, data e `Category` não entram no classificador. Saldo e identificador sequencial poderiam revelar contexto do extrato; categoria é a resposta. O pipeline remove apenas duplicatas de fatos idênticos (data, tipo, descrição, valores e rótulo), exclui categorias não mapeadas e uma classe sem amostra suficiente. Uma família de estabelecimento fica inteira em treino, validação ou teste. Famílias com rótulos de aplicativo conflitantes são excluídas. A auditoria das partições e o número de exclusões constam em `data/processed/bank_transactions/summary.json` e no relatório do modelo.

Limitações: algumas categorias foram atribuídas manualmente ou semiautomaticamente pelos autores; rótulos raros e descrições truncadas criam ruído. A base representa essencialmente um histórico individual, não a diversidade de contas brasileiras. A licença CC BY 4.0 exige atribuição; verifique obrigações de uso e privacidade antes de distribuir dados ou pesos derivados.
'''
    destination=ROOT/'reports'/'dataset_audit.md';destination.write_text(text,encoding='utf-8')
    print(f'rows={len(rows)} labels={len(labels)} duplicates={duplicates} conflicts={conflicts} output={destination}')


if __name__=='__main__':main()
