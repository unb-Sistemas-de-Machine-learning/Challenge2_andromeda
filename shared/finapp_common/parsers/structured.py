"""Strict readers for structured bank exports. Invalid rows abort the whole import."""

import csv
import hashlib
import re
from datetime import datetime
from decimal import Decimal
from io import BytesIO, StringIO
from pathlib import Path

from ofxparse import OfxParser
from ofxparse.ofxparse import AccountType

from .parser import HEADERS, ExtractionError, extract_pdf, is_summary, normalized, parse_date
from .schemas import PreviewOut, TransacaoIn

CSV_HEADERS = {
    "data": HEADERS["data"] | {"date", "transaction date", "posted date"},
    "destinatario": HEADERS["destinatario"]
    | {"description", "payee", "memo", "title", "lancamento"},
    "valor": HEADERS["valor"] | {"amount", "transaction amount"},
    "debito": {"debito", "debit", "saidas", "saida", "valor debito"},
    "credito": {"credito", "credit", "entradas", "entrada", "valor credito"},
    "tipo": {"tipo", "type", "natureza", "d/c", "c/d"},
    "moeda": {"moeda", "currency"},
    "source_id": {"identificador", "fitid", "transaction id", "transaction_id"},
}


def decode_text(content):
    encodings = (
        ["utf-16"] if content.startswith((b"\xff\xfe", b"\xfe\xff")) else ["utf-8-sig", "cp1252"]
    )
    for encoding in encodings:
        try:
            result = content.decode(encoding)
            if any(ord(c) < 32 and c not in "\r\n\t" for c in result):
                break
            return result
        except UnicodeError:
            continue
    raise ExtractionError("Codificação inválida. Exporte em UTF-8 ou Windows-1252.")


def structured_result(content, rows, parser, warnings=()):
    if not rows:
        raise ExtractionError("O arquivo não contém transações para importar.")
    if len(rows) > 5000:
        raise ExtractionError("Limite de 5.000 transações por importação excedido.")
    return PreviewOut(
        arquivo_sha256=hashlib.sha256(content).hexdigest(),
        paginas=0,
        transacoes=rows,
        avisos=list(warnings),
        parser=parser,
        importacao_automatica=True,
    )


def csv_amount(raw):
    value = raw.strip().replace("\u00a0", " ")
    value = re.sub(r"^R\$\s*", "", value, flags=re.I)
    marker = None
    if value[-1:].upper() in {"C", "D"}:
        marker, value = value[-1:].upper(), value[:-1].strip()
    negative = value.startswith("(") and value.endswith(")")
    if negative:
        value = value[1:-1].strip()
        if value.startswith(("+", "-")):
            raise ValueError("Sinal duplicado.")
    if re.fullmatch(r"[+-]?(?:\d{1,3}(?:\.\d{3})+|\d+),\d{1,2}", value):
        amount = Decimal(value.replace(".", "").replace(",", "."))
    elif re.fullmatch(r"[+-]?(?:\d{1,3}(?:,\d{3})+)\.\d{1,2}", value):
        amount = Decimal(value.replace(",", ""))
    elif re.fullmatch(r"[+-]?\d+(?:\.\d{1,2})?", value):
        amount = Decimal(value)
    else:
        raise ValueError("Valor inválido ou ambíguo; informe os centavos sem arredondar.")
    if abs(amount) > Decimal("9999999999999.99"):
        raise ValueError("Valor excede a capacidade do banco.")
    if negative:
        amount = -amount
    if marker == "C" and amount < 0 or marker == "D" and value.startswith("+"):
        raise ValueError("Sinal e indicador C/D discordam.")
    return (-abs(amount) if marker == "D" else amount).quantize(Decimal("0.01"))


def csv_columns(header):
    columns = {}
    for key, aliases in CSV_HEADERS.items():
        matches = [i for i, cell in enumerate(header) if normalized(cell) in aliases]
        if len(matches) > 1:
            raise ExtractionError(f"CSV com mais de uma coluna para {key}. Use um cabeçalho único.")
        if matches:
            columns[key] = matches[0]
    if not {"data", "destinatario"} <= columns.keys():
        raise ExtractionError(
            "CSV precisa de cabeçalhos Data, Destinatário/Descrição e Valor (ou Débito e Crédito)."
        )
    if "valor" in columns:
        if "debito" in columns or "credito" in columns:
            raise ExtractionError("CSV ambíguo: use Valor ou as colunas Débito/Crédito, não ambos.")
    elif not {"debito", "credito"} <= columns.keys():
        raise ExtractionError("CSV precisa de Valor ou de ambas as colunas Débito e Crédito.")
    return columns


def extract_csv(content, reference_year=None):
    source = StringIO(decode_text(content), newline="")
    first = source.readline().rstrip("\r\n")
    delimiter = first[4:] if first.lower() in {"sep=;", "sep=,", "sep=\t"} else None
    if delimiter is None:
        source.seek(0)
        # Detect from the header, not transaction text that can contain commas or tabs.
        for line in source:
            if line.strip():
                first = line
                break
        source.seek(0)
        try:
            delimiter = csv.Sniffer().sniff(first, delimiters=";,\t").delimiter
        except csv.Error:
            raise ExtractionError(
                "Separador CSV não reconhecido. Use vírgula, ponto e vírgula ou tabulação."
            ) from None
    reader = csv.reader(source, delimiter=delimiter, strict=True)
    rows, warnings = [], []
    try:
        header = next((r for r in reader if any(c.strip() for c in r)), [])
        columns = csv_columns(header)
        for cells in reader:
            if not any(c.strip() for c in cells):
                continue
            if len(cells) != len(header):
                raise ValueError("Quantidade de campos diferente do cabeçalho.")
            fields = {key: cells[i].strip() for key, i in columns.items()}
            if fields.get("moeda") and fields["moeda"].upper() not in {"BRL", "R$"}:
                raise ValueError("A importação aceita valores em reais (BRL).")
            if is_summary(fields["destinatario"]):
                warnings.append(f"Linha {reader.line_num}: resumo de saldo/total ignorado.")
                continue
            if "valor" in fields:
                amount = csv_amount(fields["valor"])
            else:
                debit = csv_amount(fields["debito"]) if fields["debito"] else Decimal("0")
                credit = csv_amount(fields["credito"]) if fields["credito"] else Decimal("0")
                if (
                    not (fields["debito"] or fields["credito"])
                    or debit < 0
                    or credit < 0
                    or debit
                    and credit
                ):
                    raise ValueError("Preencha somente débito ou crédito, com valor não negativo.")
                amount = credit - debit
            if fields.get("tipo"):
                kind = normalized(fields["tipo"])
                if kind not in {
                    "d",
                    "debito",
                    "debit",
                    "saida",
                    "c",
                    "credito",
                    "credit",
                    "entrada",
                }:
                    raise ValueError("Tipo deve indicar débito ou crédito.")
                debit_kind = kind in {"d", "debito", "debit", "saida"}
                marker = fields.get("valor", "")[-1:].upper()
                if marker in {"C", "D"} and (marker == "D") != debit_kind:
                    raise ValueError("Tipo e marcador C/D discordam.")
                if not debit_kind and amount < 0:
                    raise ValueError("Valor negativo marcado como crédito.")
                if "valor" not in fields and debit_kind and amount > 0:
                    raise ValueError("Coluna crédito marcada como débito.")
                amount = -abs(amount) if debit_kind else amount
            rows.append(
                TransacaoIn(
                    data=parse_date(fields["data"], reference_year),
                    destinatario=" ".join(fields["destinatario"].split()),
                    valor=amount,
                    source_id=fields.get("source_id") or None,
                )
            )
            if len(rows) > 5000:
                raise ValueError("Limite de 5.000 transações excedido.")
    except (ValueError, csv.Error) as error:
        if isinstance(error, ExtractionError):
            raise
        # Pydantic errors may contain the entire row. Never expose bank data in errors.
        raise ExtractionError(
            f"CSV inválido na linha {reader.line_num}. Confira data, descrição, valor e separadores. Nenhum registro foi gravado."
        ) from None
    return structured_result(content, rows, "csv", warnings)


class BankOfxParser(OfxParser):
    @classmethod
    def parseOfxDateTime(cls, value):
        # We store DATE, so keep the bank's calendar date instead of converting to UTC.
        if not re.fullmatch(
            r"\d{8}(?:\d{6}(?:\.\d+)?(?:\[[+-]?\d+(?:\.\d+)?(?::[^\]]*)?\])?)?", value
        ):
            raise ValueError("Data OFX inválida.")
        return (
            datetime.strptime(value[:14], "%Y%m%d%H%M%S")
            if len(value) >= 14
            else datetime.strptime(value, "%Y%m%d")
        )

    @classmethod
    def parseTransaction(cls, element):
        for tag in ("dtposted", "trnamt", "fitid"):
            matches = element.find_all(tag, recursive=False)
            if len(matches) != 1 or not matches[0].get_text(strip=True):
                raise ValueError("Campo obrigatório ausente ou duplicado.")
        if element.find(["correctfitid", "correctaction", "currency", "origcurrency"]):
            raise ValueError("Correções e conversões de moeda OFX não são suportadas.")
        if not re.fullmatch(r"[+-]?\d+(?:\.\d{1,2})?", element.find("trnamt").get_text(strip=True)):
            raise ValueError("Valor OFX inválido.")
        return super().parseTransaction(element)


def extract_ofx(content):
    source = decode_text(content)
    if len(re.findall(r"<STMTTRN\s*>", source, re.I)) > 5000:
        raise ExtractionError("Limite de 5.000 transações por importação excedido.")
    if re.search(r"<!DOCTYPE|<!ENTITY", source, re.I):
        raise ExtractionError("Declarações externas não são aceitas no OFX.")
    for tag in ("OFX", "STMTTRN", "STMTRS", "CCSTMTRS", "BANKTRANLIST"):
        if len(re.findall(rf"<{tag}\s*>", source, re.I)) != len(
            re.findall(rf"</{tag}\s*>", source, re.I)
        ):
            raise ExtractionError("OFX incompleto ou truncado. Nenhum registro foi gravado.")
    try:
        root = re.search(r"<OFX\s*>", source, re.I)
        if root is None:
            raise ValueError("Raiz OFX ausente.")
        # ofxparse 0.21 defaults XML to ASCII; use a normalized UTF-8 transport
        # header for both XML and SGML after decoding the original exactly once.
        payload = b"OFXHEADER:100\nENCODING:UTF-8\n\n" + source[root.start() :].encode("utf-8")
        document = BankOfxParser.parse(BytesIO(payload), fail_fast=True)
        if len(document.accounts) != 1:
            raise ValueError("Envie uma única conta/cartão por arquivo OFX.")
        rows = []
        for account in document.accounts:
            if account.type not in {AccountType.Bank, AccountType.CreditCard}:
                raise ValueError("Conta OFX não suportada.")
            statement = account.statement
            if (
                statement is None
                or (statement.currency or "").lower() != "brl"
                or statement.discarded_entries
            ):
                raise ValueError("Extrato OFX inválido ou moeda diferente de BRL.")
            ids = set()
            for item in statement.transactions:
                if item.id in ids:
                    raise ValueError("Identificador repetido dentro da conta OFX.")
                ids.add(item.id)
                rows.append(
                    TransacaoIn(
                        destinatario=" ".join((item.payee or item.memo or "").split()),
                        valor=item.amount,
                        data=item.date.date(),
                        source_id=item.id,
                    )
                )
        if len(rows) != len(re.findall(r"<STMTTRN\s*>", source, re.I)):
            raise ValueError("Transações OFX não reconhecidas.")
        if getattr(document, "status", {}).get("code", 0) != 0:
            raise ValueError("OFX com status de erro do banco.")
    except Exception:
        raise ExtractionError(
            "OFX inválido ou não suportado. Exporte transações de conta/cartão em BRL com data, valor e NAME ou MEMO. Nenhum registro foi gravado."
        ) from None
    return structured_result(content, rows, "ofx")


def extract_file(content, filename, *, max_pages=50, reference_year=None):
    suffix = Path(filename or "").suffix.lower()
    if content.startswith(b"%PDF-"):
        return extract_pdf(content, max_pages=max_pages, reference_year=reference_year)
    if suffix == ".csv":
        return extract_csv(content, reference_year)
    if suffix == ".ofx":
        return extract_ofx(content)
    if suffix == ".pdf":
        return extract_pdf(content, max_pages=max_pages, reference_year=reference_year)
    raise ExtractionError("Formato não suportado. Envie um arquivo PDF, OFX ou CSV.")
