from types import SimpleNamespace

from scripts.clean_cnpj_business import business_name


def row(fantasy, legal):
    return SimpleNamespace(nome_fantasia=fantasy, razao_social=legal)


def test_rejects_civil_names_and_cnpj_prefixed_mei():
    assert business_name(row("", "52.841.452 MARCELO AUGUSTO PEDROSO DE OLIVEIRA")) is None
    assert business_name(row("", "MARILIA PINHEIRO FILIPONI")) is None
    assert business_name(row("KAREN P C PASSOS", "KAREN P C PASSOS SERVICOS ADMINISTRATIVOS LTDA")) is None


def test_keeps_business_names():
    assert business_name(row("MERCADINHO SANTO ANTONIO", "CRISTIANO BATISTA")) == "MERCADINHO SANTO ANTONIO"
    assert business_name(row("", "CLINICA FOUR MEDICS LTDA")) == "CLINICA FOUR MEDICS LTDA"
