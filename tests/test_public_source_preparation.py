"""Source rules must reject civil names and publish only recipient and category."""
import io
import json
import zipfile

import pandas as pd

from scripts.prepare_anp_retailers import prepare as prepare_anp
from scripts.prepare_cadastur_agencies import prepare_frame as prepare_cadastur
from scripts.prepare_cnes_establishments import prepare_zip as prepare_cnes
from scripts.prepare_cultura_viva_spaces import prepare as prepare_cultura
from scripts.prepare_emec_design_subset import prepare as prepare_emec
from scripts.prepare_inep_pe_schools import prepare as prepare_inep
from scripts.prepare_mapa_cultura_spaces import prepare as prepare_mapa
from scripts.prepare_osm_norte import Merchants


def test_anp_requires_cnpj_legal_form_and_fuel_activity():
    source = (
        "RAZAOSOCIAL;CNPJ\n"
        "POSTO CENTRAL LTDA;12345678000190\n"
        "POSTO CENTRAL LTDA;12345678000270\n"
        "MARIA SILVA;12345678000350\n"
        "POSTO SEM CNPJ LTDA;INVALIDO\n"
    ).encode("utf-8")
    result, audit = prepare_anp(source)
    assert list(result.columns) == ["destinatario", "categoria"]
    assert result.to_dict("records") == [{"destinatario": "POSTO CENTRAL LTDA", "categoria": "TRANSPORTE"}]
    assert audit["obtidos"] == 4 and audit["duplicados"] == 1


def test_cadastur_requires_active_legal_agency():
    rows = []
    for name, nature, status in [
        ("ROTA TURISMO", "Sociedade Empresária Limitada", "Regular"),
        ("JOAO SILVA", "Empresário Individual", "Regular"),
        ("ROTA TURISMO", "Sociedade Empresária Limitada", "Regular"),
        ("VIAGENS FECHADAS", "Sociedade Empresária Limitada", "Suspenso"),
    ]:
        rows.append({"Atividade Turística": "Agência de Turismo", "Nome Fantasia": name, "Situação Cadastral": status, "Situação da Atividade": "Operação", "Natureza Jurídica": nature, "Categoria de Atuação": "Agência de Viagens"})
    result, audit = prepare_cadastur(pd.DataFrame(rows))
    assert list(result.columns) == ["destinatario", "categoria"]
    assert result.to_dict("records") == [{"destinatario": "ROTA TURISMO", "categoria": "LAZER"}]
    assert audit["obtidos"] == 4 and audit["duplicados"] == 1


def test_cnes_requires_active_cnpj_and_health_facility():
    records = [
        {"NO_FANTASIA": "CLINICA VIDA", "NU_CNPJ": "12345678000190", "CO_MOTIVO_DESAB": ""},
        {"NO_FANTASIA": "CLINICA VIDA", "NU_CNPJ": "12345678000270", "CO_MOTIVO_DESAB": ""},
        {"NO_FANTASIA": "JOAO SILVA", "NU_CNPJ": "12345678000350", "CO_MOTIVO_DESAB": ""},
        {"NO_FANTASIA": "HOSPITAL FECHADO", "NU_CNPJ": "12345678000430", "CO_MOTIVO_DESAB": "1"},
    ]
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("cnes_estabelecimentos.json", json.dumps(records))
    result, audit = prepare_cnes(buffer.getvalue())
    assert list(result.columns) == ["destinatario", "categoria"]
    assert result.to_dict("records") == [{"destinatario": "CLINICA VIDA", "categoria": "SAUDE"}]
    assert audit["obtidos"] == 4 and audit["duplicados"] == 1 and audit["desativados"] == 1


def test_emec_derivative_keeps_only_active_institution_names():
    frame = pd.DataFrame({"co_ies": ["1", "2", "3"], "ies": ["FACULDADE VIDA", "JOAO SILVA", "UNIVERSIDADE FECHADA"], "situacao": ["Em atividade", "Em atividade", "Extinto"]})
    result, audit = prepare_emec(frame.to_csv(index=False).encode())
    assert list(result.columns) == ["destinatario", "categoria"]
    assert result.to_dict("records") == [{"destinatario": "FACULDADE VIDA", "categoria": "EDUCACAO"}]
    assert audit["mantidos"] == 1


def test_inep_derivative_requires_private_active_school_and_cnpj():
    frame = pd.DataFrame({"nome": ["COLEGIO CENTRAL", "ESCOLA JOAO", "MARIA SILVA", "COLEGIO FECHADO"], "em_atividade": [True, True, True, False], "dependencia": ["Privada", "Municipal", "Privada", "Privada"], "cnpj_escola": ["12345678000190"] * 4, "cnpj_mantenedora": [None] * 4})
    buffer = io.BytesIO()
    frame.to_parquet(buffer, index=False)
    result, audit = prepare_inep(buffer.getvalue())
    assert list(result.columns) == ["destinatario", "categoria"]
    assert result.to_dict("records") == [{"destinatario": "COLEGIO CENTRAL", "categoria": "EDUCACAO"}]
    assert audit["mantidos"] == 1


def test_cultura_viva_excludes_individuals_and_ambiguous_names():
    frame = pd.DataFrame({"Nome": ["CENTRO CULTURAL RAIZES", "CENTRO CULTURAL PESSOA", "MARIA SILVA"], "Tipo": ["Coletivo", "Individual", "Coletivo"]})
    result, audit = prepare_cultura(frame.to_csv(index=False, sep=";").encode("latin1"))
    assert list(result.columns) == ["destinatario", "categoria"]
    assert result.to_dict("records") == [{"destinatario": "CENTRO CULTURAL RAIZES", "categoria": "LAZER"}]
    assert audit["mantidos"] == 1


def test_osm_requires_type_and_explicit_merchant_name():
    handler = Merchants()
    for tags in [{"shop": "supermarket", "name": "SUPERMERCADO CENTRAL"}, {"shop": "supermarket", "name": "MARIA SILVA"}, {"name": "FARMACIA SEM TAG"}]:
        handler.handle(type("Feature", (), {"tags": tags})())
    assert handler.rows == [("SUPERMERCADO CENTRAL", "ALIMENTACAO")]
    assert handler.seen == 2 and handler.ambiguous == 1


def test_mapa_cultura_requires_private_space_and_explicit_name():
    records = [
        {"name": "MUSEU CENTRAL", "status": 1, "type": {"id": 61}},
        {"name": "JOAO SILVA", "status": 1, "type": {"id": 61}},
        {"name": "MUSEU PUBLICO", "status": 1, "type": {"id": 60}},
        {"name": "TEATRO FECHADO", "status": 0, "type": {"id": 31}},
    ]
    result, audit = prepare_mapa(records)
    assert list(result.columns) == ["destinatario", "categoria"]
    assert result.to_dict("records") == [{"destinatario": "MUSEU CENTRAL", "categoria": "LAZER"}]
    assert audit["mantidos"] == 1
