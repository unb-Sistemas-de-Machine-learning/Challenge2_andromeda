"""Fictional OFX/CSV exports; regression tests for signs, dates and atomic imports."""

import pytest
from finapp_common.parsers.parser import ExtractionError
from finapp_common.parsers.structured import extract_csv, extract_ofx

CSV = "Data;Descrição;Valor;Saldo\n04/12/2026;Mercado São João;-1.234,56;9.000,00\n05/12/2026;Pix recebido;200,10;9.200,10\n"


def ofx_sample(*, sgml=False, card=False):
    account = (
        "<CCACCTFROM><ACCTID>0001</ACCTID></CCACCTFROM>"
        if card
        else "<BANKACCTFROM><BANKID>000</BANKID><ACCTID>0001</ACCTID><ACCTTYPE>CHECKING</ACCTTYPE></BANKACCTFROM>"
    )
    statement = "CCSTMTRS" if card else "STMTRS"
    wrapper = "CREDITCARDMSGSRSV1" if card else "BANKMSGSRSV1"
    response = "CCSTMTTRNRS" if card else "STMTTRNRS"
    body = f"""<OFX><{wrapper}><{response}><TRNUID>1</TRNUID>
<STATUS><CODE>0</CODE><SEVERITY>INFO</SEVERITY></STATUS>
<{statement}><CURDEF>BRL</CURDEF>{account}
<BANKTRANLIST><DTSTART>20261201</DTSTART><DTEND>20261231</DTEND>
<STMTTRN><TRNTYPE>DEBIT</TRNTYPE><DTPOSTED>20261204233000[-3:BRT]</DTPOSTED>
<TRNAMT>-1234.56</TRNAMT><FITID>fake-1</FITID><NAME>Mercado São João</NAME><MEMO>Compra fictícia</MEMO></STMTTRN>
<STMTTRN><TRNTYPE>CREDIT</TRNTYPE><DTPOSTED>20261205000000[+3:TEST]</DTPOSTED>
<TRNAMT>200.10</TRNAMT><FITID>fake-2</FITID><MEMO>Pix recebido</MEMO></STMTTRN>
</BANKTRANLIST><LEDGERBAL><BALAMT>9000.00</BALAMT><DTASOF>20261231</DTASOF></LEDGERBAL>
</{statement}></{response}></{wrapper}></OFX>"""
    if sgml:
        import re

        body = re.sub(
            r"</(?:TRNUID|CODE|SEVERITY|CURDEF|BANKID|ACCTID|ACCTTYPE|DTSTART|DTEND|TRNTYPE|DTPOSTED|TRNAMT|FITID|NAME|MEMO|BALAMT|DTASOF)>",
            "\n",
            body,
        )
        return (
            "OFXHEADER:100\nDATA:OFXSGML\nVERSION:102\nSECURITY:NONE\nENCODING:USASCII\nCHARSET:1252\nCOMPRESSION:NONE\nOLDFILEUID:NONE\nNEWFILEUID:NONE\n\n"
            + body
        ).encode("cp1252")
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n<?OFX OFXHEADER="200" VERSION="211" SECURITY="NONE" OLDFILEUID="NONE" NEWFILEUID="NONE"?>\n'
        + body
    ).encode()


def expected_rows():
    return [
        {"data": "2026-12-04", "destinatario": "Mercado São João",
         "valor": "-1234.56", "method": None},
        {"data": "2026-12-05", "destinatario": "Pix recebido",
         "valor": "200.10", "method": None},
    ]


def test_ofx_multiple_accounts_cannot_share_one_upload_account_key():
    import re

    source = ofx_sample().decode()
    statement = re.search(r"<STMTTRNRS>.*?</STMTTRNRS>", source, re.S).group()
    second = statement.replace("<ACCTID>0001", "<ACCTID>0002")
    combined = source.replace("</BANKMSGSRSV1>", second + "</BANKMSGSRSV1>")
    with pytest.raises(ExtractionError):
        extract_ofx(combined.encode())


@pytest.mark.parametrize("sgml", [True, False])
@pytest.mark.parametrize("card", [True, False])
def test_ofx_versions_bank_card_encoding_and_local_calendar_date(sgml, card):
    result = extract_ofx(ofx_sample(sgml=sgml, card=card))
    assert [r.model_dump(mode="json") for r in result.transacoes] == expected_rows()
    assert result.importacao_automatica and not result.conciliado
    assert result.paginas == 0 and result.parser == "ofx"


@pytest.mark.parametrize("encoding", ["utf-8-sig", "cp1252", "utf-16"])
def test_csv_brazilian_amounts_and_encodings(encoding):
    result = extract_csv(CSV.encode(encoding))
    assert [r.model_dump(mode="json") for r in result.transacoes] == expected_rows()
    assert result.importacao_automatica and not result.conciliado


@pytest.mark.parametrize(
    "source",
    [
        'date,title,amount\n2026-12-04,"Mercado, São João","-1,234.56"\n2026-12-05,Pix recebido,200.10\n',
        "sep=;\nData;Favorecido;Valor\n04/12/2026;Mercado São João;1.234,56 D\n05/12/2026;Pix recebido;200,10 C\n",
        "Data\tHistórico\tDébito\tCrédito\n04/12/2026\tMercado São João\t1234,56\t\n05/12/2026\tPix recebido\t\t200,10\n",
        "Data;Descrição;Valor;Tipo\n04/12/2026;Mercado São João;1234.56;Débito\n05/12/2026;Pix recebido;200.10;Crédito\n",
        "Data;Descrição;Valor\n04/12/2026;Mercado São João;(1234,56)\n05/12/2026;Pix recebido;R$ 200,10\n",
    ],
)
def test_csv_delimiters_aliases_signs_and_separate_columns(source):
    expected = expected_rows()
    if "Mercado, São João" in source:
        expected[0]["destinatario"] = "Mercado, São João"
    assert [r.model_dump(mode="json") for r in extract_csv(source.encode()).transacoes] == expected


def test_csv_optional_year_quotes_newlines_and_summary():
    source = 'Data;Descrição;Valor\n04/12;"Mercado\nSão João";-1234.56\n;Saldo final;500\n'
    result = extract_csv(source.encode(), reference_year=2026)
    assert result.transacoes[0].destinatario == "Mercado São João"
    assert result.transacoes[0].data.isoformat() == "2026-12-04"
    assert len(result.transacoes) == 1 and result.avisos


@pytest.mark.parametrize(
    "source",
    [
        "Data;Descrição;Valor\n31/02/2026;Loja;10.00",
        "Data;Descrição;Valor\n04/12;Loja;10.00",
        "Data;Descrição;Valor\n04/12/2026;Loja;1.234",
        "Data;Descrição;Valor\n04/12/2026;Loja;NaN",
        "Data;Descrição;Valor\n04/12/2026;Loja;=1+1",
        "Data;Descrição;Valor\n04/12/2026;Loja;999999999999999999999999999999999.00",
        "Data;Descrição;Valor\n04/12/2026;;10.00",
        'Data;Descrição;Valor\n04/12/2026;"Loja;10.00',
        "Data;Descrição;Valor\n04/12/2026;Loja;10.00;extra",
        "Data;Descrição;Valor;Valor\n04/12/2026;Loja;10.00;20.00",
        "Data;Descrição;Valor;Débito;Crédito\n04/12/2026;Loja;10.00;10.00;",
        "Data;Descrição;Débito;Crédito\n04/12/2026;Loja;10.00;20.00",
        "Data;Descrição;Débito;Crédito\n04/12/2026;Loja;;",
        "Data;Descrição;Valor;Tipo\n04/12/2026;Loja;-10.00;Crédito",
        "Data;Descrição;Valor;Tipo\n04/12/2026;Loja;10.00 C;Débito",
        "Data;Descrição;Valor;Moeda\n04/12/2026;Loja;10.00;USD",
        "Data;Descrição;Valor;Tipo\n04/12/2026;Loja;10.00;Desconhecido",
        "Data;Descrição;Valor\n",
        "sem cabeçalho",
    ],
)
def test_bad_csv_rejects_whole_file(source):
    with pytest.raises(ExtractionError):
        extract_csv(source.encode())


@pytest.mark.parametrize(
    "old,new",
    [
        (b"</OFX>", b""),
        (b"<TRNAMT>-1234.56</TRNAMT>", b""),
        (b"-1234.56", b"null"),
        (b"-1234.56", b"-1.234"),
        (b"fake-2", b"fake-1"),
        (b"20261204233000", b"20260231233000"),
        (b"<CURDEF>BRL", b"<CURDEF>USD"),
        (b"<MEMO>Pix recebido</MEMO>", b""),
        (b"<FITID>fake-2</FITID>", b"<FITID>fake-2</FITID><CORRECTFITID>old</CORRECTFITID>"),
        (b"<CODE>0", b"<CODE>2000"),
        (
            b"<DTPOSTED>20261205000000[+3:TEST]</DTPOSTED>",
            b"<DTPOSTED>20261205</DTPOSTED><DTPOSTED>20261206</DTPOSTED>",
        ),
    ],
)
def test_bad_ofx_rejects_whole_file(old, new):
    with pytest.raises(ExtractionError):
        extract_ofx(ofx_sample().replace(old, new))
