"""Selectable-text statements: reconciled bank adapters and a generic review fallback."""

import hashlib
import re
import unicodedata
from datetime import date
from decimal import Decimal
from io import BytesIO

import pdfplumber
from pdfminer.pdfdocument import PDFPasswordIncorrect
from pdfplumber.utils.exceptions import PdfminerException
from pydantic import ValidationError

from . import nubank
from .schemas import PreviewOut, TransacaoIn

DATE = r"(?:\d{4}-\d{2}-\d{2}|\d{2}/\d{2}(?:/\d{4})?)"
DATED_LINE = re.compile(rf"^\s*({DATE})(?=\s|$)\s*(.*)$")
MONEY = re.compile(r"(?:R\$\s*)?[+-]?(?:\d{1,3}(?:\.\d{3})+|\d+),\d{2}(?:\s*[CD])?", re.I)
MONEY_IN_LINE = re.compile(r"(?<![\d.,])" + MONEY.pattern + r"(?![\d.,])", re.I)
SUMMARY = re.compile(
    r"(?:saldo(?: (?:anterior|final|atual|disponivel|do dia|em conta))?"
    r"|total(?: (?:da fatura|de compras|de lancamentos|de despesas|do periodo))?"
    r"|totais|limite(?: disponivel| total| do cartao)?|subtotal)"
)
HEADERS = {
    "data": {"data", "data da compra", "data do lancamento", "data da transacao"},
    "destinatario": {"destinatario", "descricao", "historico", "estabelecimento", "favorecido"},
    "valor": {"valor", "valor r$", "valor (r$)", "valor da transacao", "valor da compra"},
}


class ExtractionError(ValueError):
    pass


def normalized(text):
    text = unicodedata.normalize("NFKD", text or "")
    return " ".join("".join(c for c in text if not unicodedata.combining(c)).lower().split())


def is_summary(text):
    # Exact summary labels only: a merchant called "Total Atacado" is still a transaction.
    return SUMMARY.fullmatch(normalized(MONEY_IN_LINE.sub("", text)).strip(" :")) is not None


def parse_date(text: str, reference_year: int | None) -> date:
    text = text.strip()
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", text):
        return date.fromisoformat(text)
    if re.fullmatch(r"\d{2}/\d{2}/\d{4}", text):
        day, month, year = map(int, text.split("/"))
    elif re.fullmatch(r"\d{2}/\d{2}", text) and reference_year is not None:
        day, month = map(int, text.split("/"))
        year = reference_year
    else:
        raise ValueError("Data incompleta ou inválida; informe o ano de referência.")
    return date(year, month, day)


def parse_money(text: str) -> Decimal:
    text = " ".join(text.split()).strip()
    if not MONEY.fullmatch(text):
        raise ValueError("Valor monetário inválido ou ambíguo.")
    value = re.sub(r"^R\$\s*", "", text, flags=re.I)
    marker = value[-1].upper() if value[-1].upper() in "CD" else None
    if marker:
        value = value[:-1].strip()
    amount = Decimal(value.replace(".", "").replace(",", "."))
    if marker and ((marker == "C" and amount < 0) or (marker == "D" and value.startswith("+"))):
        raise ValueError("Sinal e marcador de débito/crédito contraditórios.")
    return -abs(amount) if marker == "D" else amount


def transaction(date_text, description, amount_text, reference_year):
    description = " ".join(description.split())
    if is_summary(description):
        return None
    return TransacaoIn(
        destinatario=description,
        valor=parse_money(amount_text),
        data=parse_date(date_text, reference_year),
    )


def header_indices(row):
    result = {}
    for name, aliases in HEADERS.items():
        matches = [index for index, value in enumerate(row) if normalized(value) in aliases]
        if len(matches) != 1:
            return None
        result[name] = matches[0]
    return result


def extract_pdf(content: bytes, *, max_pages=50, reference_year=None) -> PreviewOut:
    if not content.startswith(b"%PDF-"):
        raise ExtractionError("O arquivo não é um PDF válido.")
    rows, warnings = [], []
    missing_year = False
    try:
        with pdfplumber.open(BytesIO(content)) as document:
            pages = len(document.pages)
            if not pages or pages > max_pages:
                raise ExtractionError(f"O PDF deve ter entre 1 e {max_pages} páginas.")
            if nubank.matches(document.pages[0].extract_text() or ""):
                return nubank.extract(document, content)
            for page_number, page in enumerate(document.pages, 1):
                text = page.extract_text() or ""
                if not text.strip():
                    warnings.append(
                        f"Página {page_number}: sem texto extraível; OCR não disponível."
                    )
                    continue
                recognized_boxes = []
                # Ruled tables allow a separate balance column and wrapped descriptions.
                for table in page.find_tables():
                    table_rows = table.extract()
                    indices = None
                    for row in table_rows:
                        found = header_indices(row)
                        if found:
                            indices = found
                            if table.bbox not in recognized_boxes:
                                recognized_boxes.append(table.bbox)
                            continue
                        if indices is None or not any(row):
                            continue
                        cells = {key: row[index] or "" for key, index in indices.items()}
                        if is_summary(cells["destinatario"]):
                            continue
                        if re.fullmatch(r"\d{2}/\d{2}", cells["data"].strip()):
                            missing_year = True
                        try:
                            item = transaction(
                                cells["data"], cells["destinatario"], cells["valor"], reference_year
                            )
                            if item:
                                rows.append(item)
                        except (ValueError, ValidationError):
                            warnings.append(
                                f"Página {page_number}: linha de tabela não extraída; confira o PDF."
                            )

                def outside_tables(obj):
                    # Coordinates refer to the page, including repeated headers on each page.
                    x = (obj.get("x0", 0) + obj.get("x1", 0)) / 2
                    y = (obj.get("top", 0) + obj.get("bottom", 0)) / 2
                    return not any(
                        x0 <= x <= x1 and top <= y <= bottom
                        for x0, top, x1, bottom in recognized_boxes
                    )

                remainder = page.filter(outside_tables).extract_text() or ""
                for line in remainder.splitlines():
                    match = DATED_LINE.match(line)
                    if not match:
                        continue
                    date_text, rest = match.groups()
                    if is_summary(rest):
                        continue
                    if re.fullmatch(r"\d{2}/\d{2}", date_text):
                        missing_year = True
                    amounts = list(MONEY_IN_LINE.finditer(rest))
                    if len(amounts) != 1 or rest[amounts[0].end() :].strip():
                        warnings.append(
                            f"Página {page_number}: lançamento datado com colunas ambíguas não extraído."
                        )
                        continue
                    amount = amounts[0]
                    try:
                        item = transaction(
                            date_text, rest[: amount.start()], amount.group(), reference_year
                        )
                        if item:
                            rows.append(item)
                    except (ValueError, ValidationError):
                        warnings.append(
                            f"Página {page_number}: lançamento com data, destinatário ou valor inválido não extraído."
                        )
                page.close()
    except ExtractionError:
        raise
    except nubank.NubankError as error:
        raise ExtractionError(str(error)) from None
    except PDFPasswordIncorrect:
        raise ExtractionError("PDF protegido por senha. Exporte uma cópia desbloqueada.") from None
    except PdfminerException as error:
        if error.args and isinstance(error.args[0], PDFPasswordIncorrect):
            raise ExtractionError(
                "PDF protegido por senha. Exporte uma cópia desbloqueada."
            ) from None
        raise ExtractionError(
            "Não foi possível ler o PDF. Verifique se está íntegro e desbloqueado."
        ) from None
    except Exception:
        # Parser errors must not expose paths, document content or library internals.
        raise ExtractionError(
            "Não foi possível ler o PDF. Verifique se está íntegro e desbloqueado."
        ) from None

    if missing_year and reference_year is None:
        raise ExtractionError("Há datas sem ano. Informe o ano de referência e envie novamente.")
    if not rows:
        raise ExtractionError(
            "O layout deste PDF ainda não foi reconhecido. Nenhum registro foi gravado. "
            "Será necessário adaptar o leitor ao formato deste banco. "
            "Se o PDF for uma imagem digitalizada, também será necessário OCR, ainda não disponível."
        )
    if len(rows) > 5000:
        raise ExtractionError("Limite de 5.000 transações por importação excedido.")
    if missing_year:
        warnings.append(
            f"Datas sem ano receberam {reference_year}. Confira especialmente faturas que cruzam dezembro/janeiro."
        )
    warnings.append(
        "Confira todas as páginas: textos fora dos formatos suportados podem não ter sido reconhecidos. Saldo, total e limite não são transações."
    )
    return PreviewOut(
        arquivo_sha256=hashlib.sha256(content).hexdigest(),
        paginas=pages,
        transacoes=rows,
        avisos=list(dict.fromkeys(warnings)),
    )
