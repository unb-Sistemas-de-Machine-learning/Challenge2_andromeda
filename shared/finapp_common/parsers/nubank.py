"""Nubank checking-account PDF: dated groups, positioned columns and reconciliation.

No customer names, account identifiers or document-specific totals are embedded here.
The adapter fails closed if daily groups or the statement summary do not reconcile.
"""

import hashlib
import re
import unicodedata
from datetime import date
from decimal import Decimal

from .schemas import PreviewOut, TransacaoIn

MONTHS = dict(
    zip(
        ("JAN", "FEV", "MAR", "ABR", "MAI", "JUN", "JUL", "AGO", "SET", "OUT", "NOV", "DEZ"),
        range(1, 13),
    )
)
AMOUNT = r"\d{1,3}(?:\.\d{3})*,\d{2}|\d+,\d{2}"
MONEY = re.compile(rf"^(?:[+-]\s*)?({AMOUNT})$")
GROUP = re.compile(
    rf"^(?:(\d{{2}})\s+([A-Z]{{3}})\s+(\d{{4}})\s+)?Total de (entradas|saídas)\s+([+-])\s*({AMOUNT})$",
    re.I,
)


class NubankError(ValueError):
    pass


def decimal(text):
    return Decimal(text.replace(".", "").replace(",", "."))


def plain(text):
    return "".join(
        c for c in unicodedata.normalize("NFKD", text.casefold()) if not unicodedata.combining(c)
    )


def matches(text):
    text = plain(text)
    return "nubank.com.br" in text and "movimentacoes" in text and "total de entradas" in text


def lines(page):
    groups = []
    for word in sorted(page.extract_words(), key=lambda w: (w["top"], w["x0"])):
        if not groups or abs(groups[-1][0] - word["top"]) > 3:
            groups.append((word["top"], []))
        groups[-1][1].append(word)
    return [(y, sorted(words, key=lambda w: w["x0"])) for y, words in groups]


def recipient(parts):
    text = " ".join(" ".join(parts).split())
    # CPF/CNPJ may wrap across lines; strip identifying bank details after the name.
    text = re.split(r"\s+-\s+(?=[•*\d])", text, maxsplit=1)[0].strip()
    if not text or len(text) > 255:
        raise NubankError("Não foi possível separar um destinatário completo no extrato Nubank.")
    return text


def extract(document, content):
    first = document.pages[0].extract_text() or ""
    summary = {}
    for label, key in (
        ("Total de entradas", "credit"),
        ("Total de saídas", "debit"),
        ("Saldo inicial", "opening"),
        ("Saldo final do período", "closing"),
    ):
        found = re.search(rf"{label}\s*[+-]?\s*({AMOUNT})(?!\d)", first, re.I)
        if not found:
            raise NubankError("Resumo do extrato Nubank incompleto; nenhuma transação foi gravada.")
        summary[key] = decimal(found.group(1))

    result = []
    pending = None
    current_date = None
    expected = None
    group_total = Decimal("0")
    sign = None
    group_count = 0

    def finish_transaction():
        nonlocal pending, group_total
        if pending is None:
            return
        operation = plain(" ".join(pending["operation"]))
        if (
            ("enviada" in operation or "pagamento" in operation)
            and sign != -1
            or "recebida" in operation
            and sign != 1
        ):
            raise NubankError(
                "Tipo de transação e grupo de entrada/saída discordam no extrato Nubank."
            )
        try:
            result.append(
                TransacaoIn(
                    method=" ".join(pending["operation"]),
                    destinatario=recipient(pending["description"]),
                    data=current_date,
                    valor=pending["amount"] * sign,
                )
            )
        except ValueError:
            raise NubankError(
                "Há um lançamento Nubank incompleto. Nenhuma transação foi gravada."
            ) from None
        group_total += pending["amount"]
        pending = None

    def finish_group():
        finish_transaction()
        if expected is not None and group_total != expected:
            raise NubankError(
                f"Os lançamentos de {current_date:%d/%m/%Y} não conferem com o total do grupo no PDF. Nenhuma transação foi gravada."
            )

    for page_number, page in enumerate(document.pages, 1):
        page_lines = lines(page)
        started = False
        for _, words in page_lines:
            text = " ".join(w["text"] for w in words)
            normalized = plain(text)
            if "valores em r$" in normalized:
                started = page_number > 1
                continue
            if normalized == "movimentacoes":
                started = True
                continue
            if not started:
                continue
            if normalized.startswith(
                (
                    "tem alguma duvida",
                    "o saldo liquido",
                    "nao nos responsabilizamos",
                    "asseguramos a autenticidade",
                    "caso a solucao",
                    "extrato gerado",
                )
            ):
                break
            group = GROUP.fullmatch(text)
            if group:
                finish_group()
                day, month, year, kind, symbol, amount = group.groups()
                if day:
                    try:
                        current_date = date(int(year), MONTHS[month.upper()], int(day))
                    except (ValueError, KeyError):
                        raise NubankError("Data de grupo Nubank inválida.") from None
                if current_date is None:
                    raise NubankError("Não foi encontrada a data do grupo de lançamentos Nubank.")
                sign = 1 if plain(kind) == "entradas" else -1
                if symbol != ("+" if sign == 1 else "-"):
                    raise NubankError("Sinal do total de grupo Nubank inválido.")
                expected = decimal(amount)
                group_total = Decimal("0")
                group_count += 1
                continue
            if "total de entradas" in normalized or "total de saidas" in normalized:
                raise NubankError("Grupo Nubank não reconhecido; nenhuma transação foi gravada.")

            money_words = [
                w for w in words if w["x1"] / page.width > 0.88 and MONEY.fullmatch(w["text"])
            ]
            operation = " ".join(w["text"] for w in words if 0.19 <= w["x0"] / page.width < 0.43)
            description = " ".join(
                w["text"] for w in words if w["x0"] / page.width >= 0.43 and w not in money_words
            )
            if money_words:
                if len(money_words) != 1 or not operation or current_date is None or sign is None:
                    raise NubankError("Colunas de um lançamento Nubank não reconhecidas.")
                finish_transaction()
                pending = {
                    "amount": decimal(MONEY.fullmatch(money_words[0]["text"]).group(1)),
                    "operation": [operation],
                    "description": [description],
                }
            elif pending is not None:
                if operation:
                    pending["operation"].append(operation)
                if description:
                    pending["description"].append(description)
            elif operation or description:
                raise NubankError("Continuação de lançamento sem origem no extrato Nubank.")
        page.close()

    finish_group()
    credit = sum((row.valor for row in result if row.valor > 0), Decimal("0"))
    debit = -sum((row.valor for row in result if row.valor < 0), Decimal("0"))
    if not result or not group_count or len(result) > 5000:
        raise NubankError("Quantidade de lançamentos Nubank inválida.")
    if credit != summary["credit"] or debit != summary["debit"]:
        raise NubankError(
            "Os lançamentos não conferem com os totais do período Nubank. Nenhuma transação foi gravada."
        )
    if summary["opening"] + credit - debit != summary["closing"]:
        raise NubankError(
            "O saldo inicial e as movimentações não conferem com o saldo final Nubank."
        )
    return PreviewOut(
        arquivo_sha256=hashlib.sha256(content).hexdigest(),
        paginas=len(document.pages),
        transacoes=result,
        avisos=[],
        parser="nubank_conta",
        conciliado=True,
        importacao_automatica=True,
    )
