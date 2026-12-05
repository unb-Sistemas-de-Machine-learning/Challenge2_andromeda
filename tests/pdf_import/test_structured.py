"""Fictional OFX/CSV exports; regression tests for signs, dates and atomic imports."""

import pytest
from app.database.models import Transacao
from app.modules.extratos.parser import ExtractionError
from app.modules.extratos.structured import extract_csv, extract_file, extract_ofx
from sqlalchemy import func, select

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
        {"data": "2026-12-04", "destinatario": "Mercado São João", "valor": "-1234.56"},
        {"data": "2026-12-05", "destinatario": "Pix recebido", "valor": "200.10"},
    ]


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


@pytest.mark.parametrize(
    "extension,content",
    [("CSV", CSV.encode()), ("ofx", ofx_sample()), ("ofx", ofx_sample(sgml=True))],
)
def test_upload_preview_auto_save_readback_and_duplicate(client, extension, content):
    files = {"arquivo": (f"fake.{extension}", content, "application/octet-stream")}
    preview = client.post("/api/extratos/preview", files=files)
    assert preview.status_code == 200, preview.text
    assert client.get("/api/extratos/1").status_code == 404
    result = client.post("/api/extratos/importar", files=files)
    assert result.status_code == 201, result.text
    batch = result.json()["importacao"]
    assert [
        {k: v for k, v in r.items() if k != "id"} for r in batch["transacoes"]
    ] == expected_rows()
    assert client.get(f"/api/extratos/{batch['id']}").json() == batch
    duplicate = client.post("/api/extratos/importar", files=files)
    assert duplicate.status_code == 200 and duplicate.json()["status"] == "ja_importado"
    with client.app.state.session_factory() as db:
        assert db.scalar(select(func.count()).select_from(Transacao)) == 2


def test_late_csv_error_never_partially_persists(client):
    source = CSV + "06/12/2026;Loja;inválido;0\n"
    result = client.post("/api/extratos/importar", files={"arquivo": ("fake.csv", source.encode())})
    assert result.status_code == 422 and "linha 4" in result.json()["detail"]
    with client.app.state.session_factory() as db:
        assert db.scalar(select(func.count()).select_from(Transacao)) == 0


def test_limits_binary_and_unsupported_files(client):
    for source, filename in [(b"\x00binary", "fake.csv"), (b"text", "fake.xlsx")]:
        with pytest.raises(ExtractionError):
            extract_file(source, filename)
    with pytest.raises(ExtractionError):
        extract_csv(("Data;Descricao;Valor\n" + "04/12/2026;Loja;1\n" * 5001).encode())
    client.app.state.settings.max_upload_bytes = 10
    assert (
        client.post(
            "/api/extratos/importar", files={"arquivo": ("fake.csv", CSV.encode())}
        ).status_code
        == 413
    )
