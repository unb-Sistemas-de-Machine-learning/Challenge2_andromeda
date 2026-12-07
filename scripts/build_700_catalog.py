"""Build the seven-category draft catalog from the earlier 500-name catalog."""

from __future__ import annotations

import csv
import random
import re
import unicodedata
from collections import Counter, defaultdict
from datetime import date, timedelta
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "output" / "extrato_500_empresas_rascunho.csv"
DESTINATION = ROOT / "output" / "extrato_700_empresas_7_categorias_rascunho.csv"
DIRECTORY = "https://www.usefattura.com.br/ferramentas/identificador-cobranca-fatura-cartao"

# Only an example descriptor explicitly paired with the named merchant in the
# public directory is promoted. A shared processor name is not attributed to
# an individual seller.
DIRECTORY_DESCRIPTORS = {
    "Globoplay": "GLOBOPLAY*",
    "Paramount+": "PARAMOUNT*",
    "Oldflix": "OLDFLIX*",
    "Crunchyroll": "CRUNCHYROLL*",
    "Steam": "STEAMGAMES.COM",
    "PlayStation Store": "PLAYSTATION*",
    "Xbox Game Pass": "XBOX GAME PASS",
    "Roblox": "ROBLOX*",
    "Epic Games Store": "EPIC GAMES*",
    "Riot Games": "RIOT GAMES*",
    "Sympla": "SYMPLA*",
    "Eventim": "EVENTIM*",
    "Ingresso.com": "INGRESSO.COM*",
    "Total Acesso": "TOTALACESSO*",
    "Pão de Açúcar": "PAO DE ACUCAR",
    "Minuto Pão de Açúcar": "PAO DE ACUCAR",
    "Carrefour": "CARREFOUR*",
    "Atacadão": "ATACADAO*",
    "Assaí Atacadista": "ASSAI ATACADISTA*",
    "Sam's Club": "SAMS CLUB*",
    "Localiza": "LOCALIZA*",
    "Movida": "MOVIDA*",
    "Unidas": "UNIDAS*",
    "Turbi": "TURBI*",
    "Shell Box": "SHELL BOX*",
    "Smart Fit": "SMARTFIT*",
    "Bio Ritmo": "BIO RITMO",
    "Wellhub": "WELLHUB*",
    "TotalPass": "TOTALPASS*",
    "Hotmart": "HOTMART*",
    "Kiwify": "KIWIFY*",
    "Udemy": "UDEMY*",
    "Alura": "ALURA*",
    "Gran Cursos Online": "GRAN CURSOS*",
    "Estratégia Concursos": "ESTRATEGIA*",
    "Passei Direto": "PASSEI DIRETO*",
    "Shopee": "SHOPEE*",
    "SHEIN": "SHEIN*",
    "AliExpress": "ALIEXPRESS*",
    "Temu": "TEMU*",
    "Amazon Brasil": "AMAZON.COM.BR",
    "Magazine Luiza": "MAGAZINE LUIZA*",
    "Netshoes": "NETSHOES*",
    "KaBuM!": "KABUM*",
    "Petz": "PETZ*",
    "Cobasi": "COBASI*",
    "Petlove": "PETLOVE*",
}

EXTRA_CASA = """
Águas de Niterói|Águas de Manaus|Águas Guariroba|Águas de Teresina|Águas de Joinville|Águas de Cuiabá|Águas de Campo Grande|DAE Jundiaí|DAE Americana|DAE Bauru|DMAE Porto Alegre|DMAE Uberlândia|SAAE Indaiatuba|SAAE São Carlos|SAAE Jacareí|SAAE Itabira|HughesNet Brasil|Viasat Brasil|Ligga Telecom|Energisa Minas Rio|Energisa São Paulo|Energisa Acre
""".strip().split("|")

EXTRA_EDUCACAO = """
Alura|Udemy|Coursera|edX|Domestika|Hotmart|Kiwify|Gran Cursos Online|Estratégia Concursos|Descomplica|Stoodi|Me Salva!|Qconcursos|Passei Direto|Duolingo|Babbel|Open English|Cambly|EF English Live|Berlitz|Kumon|Método Supera|Red Balloon|inFlux English School|Rockfeller Language Center|Universidade São Judas Tadeu|Universidade Anhembi Morumbi|Universidade de Fortaleza|PUC-Minas|PUC-Campinas|PUC-RS|Universidade Positivo|UniRitter|Unisinos|Universidade Tiradentes|Unifacs|Faculdade Pitágoras|Unifatecie|Uninter|Unigranrio|Universidade Veiga de Almeida|Universidade Salgado de Oliveira|Universidade de Caxias do Sul|Universidade de Passo Fundo|Universidade Feevale|Universidade de Santa Cruz do Sul|Universidade do Vale do Itajaí|Universidade do Sul de Santa Catarina|UniSociesc|Centro Universitário Belas Artes de São Paulo|ESPM|Ibmec|FIA Business School|Fundação Dom Cabral|Faculdade Israelita Albert Einstein|Faculdade Cásper Líbero|Centro Universitário FMU|Centro Universitário UniCarioca|UniBH|UniCEUB|Universidade Católica de Brasília|Universidade Católica de Santos|Universidade Católica de Pernambuco|PUC-Goiás|UniMetrocamp|UniAraguaia|Unifametro|UniDomBosco|UniOpet|UniFil|Colégio Marista|Colégio Objetivo|Colégio Positivo|Colégio Etapa|Colégio Anglo|Colégio Bernoulli|Poliedro Educação|Coc Sistema de Ensino|SAS Educação|Geekie
""".strip().split("|")

EXTRA_OUTRAS = """
Lojas Renner|C&A|Riachuelo|Marisa|Zara|Hering|Reserva|FARM Rio|Arezzo|Schutz|Anacapri|Melissa|Nike|Adidas|Decathlon|Centauro|Netshoes|Dafiti|Zattini|Kanui|Havaianas|Vivara|Levi's|Lacoste|Tommy Hilfiger|Calvin Klein|Youcom|Shoulder|Le Lis|Animale|Amaro|Posthaus|Lojas Torra|Pernambucanas|SHEIN|Shopee|AliExpress|Temu|Amazon Brasil|Magazine Luiza|Casas Bahia|Ponto|Havan|Americanas|Kalunga|Fast Shop|Mercado Livre|KaBuM!|Pichau|TerabyteShop|Samsung Brasil|Apple Store Brasil|Motorola Brasil|Xiaomi Brasil|Dell Brasil|Lenovo Brasil|Positivo Tecnologia|O Boticário|Natura|Eudora|Quem Disse, Berenice?|Avon|Sephora|Beleza na Web|Ikesaki|Época Cosméticos|MAC Cosmetics|L'Occitane au Brésil|Granado|Phebo|Mahogany|Mary Kay|Jequiti|Água de Cheiro|The Body Shop|Petz|Cobasi|Petlove|Zee.Dog|Petland|Lojas Colombo|Tok&Stok|Mobly|Madesa|MadeiraMadeira|Pandora|Camicado|Leroy Merlin|Telhanorte|C&C Casa e Construção|Obramax|Ferreira Costa|Docol|Tramontina|Multicoisas|Miniso|Imaginarium|Ri Happy|PBKids|Brinquedos Estrela|Livraria Leitura|Livraria Cultura|Saraiva
""".strip().split("|")


def key(value: str) -> str:
    value = unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "", value.casefold())


def simulated_descriptor(name: str) -> str:
    return re.sub(r"[^A-Z0-9 ]+", "", unicodedata.normalize("NFKD", name.upper()).encode("ascii", "ignore").decode())[:28].strip()


def main() -> None:
    with SOURCE.open(encoding="utf-8", newline="") as stream:
        source = list(csv.DictReader(stream, delimiter=";"))
    groups = defaultdict(list)
    for row in source:
        groups[row["categoria"]].append(row)

    selected = {
        "ALIMENTACAO": groups["alimentação"],
        "TRANSPORTE": groups["transporte"],
        "CASA_SERVIÇOS": [row for row in groups["gastos_fixos"] if row["empresa"] not in {"Estácio", "Anhanguera", "UNIP", "Uninove", "Cruzeiro do Sul Virtual", "Unicesumar", "Unopar", "Uniasselvi", "PUC-SP", "PUC-Rio", "PUC-PR", "Insper", "FGV", "Mackenzie", "Senac São Paulo", "SENAI São Paulo", "Wizard", "CCAA", "CNA Idiomas", "Cultura Inglesa", "Fisk", "Yázigi"}],
        "LAZER": groups["lazer"],
        "EDUCACAO": [row for row in groups["gastos_fixos"] if row["empresa"] in {"Estácio", "Anhanguera", "UNIP", "Uninove", "Cruzeiro do Sul Virtual", "Unicesumar", "Unopar", "Uniasselvi", "PUC-SP", "PUC-Rio", "PUC-PR", "Insper", "FGV", "Mackenzie", "Senac São Paulo", "SENAI São Paulo", "Wizard", "CCAA", "CNA Idiomas", "Cultura Inglesa", "Fisk", "Yázigi"}],
        "SAUDE": groups["saúde"],
        "OUTRAS_DESPESAS": [],
    }
    extras = {
        "CASA_SERVIÇOS": EXTRA_CASA,
        "EDUCACAO": EXTRA_EDUCACAO,
        "OUTRAS_DESPESAS": EXTRA_OUTRAS,
    }
    for category, names in extras.items():
        needed = 100 - len(selected[category])
        assert len(names) >= needed, (category, needed, len(names))
        selected[category].extend({"empresa": name, "descricao_na_fatura": "", "status_descritor": "simulado", "fonte_descritor": ""} for name in names[:needed])

    rng = random.Random(7002026)
    rows = []
    for category, entities in selected.items():
        assert len(entities) == 100, (category, len(entities))
        for old in entities:
            name = old["empresa"]
            descriptor = old.get("descricao_na_fatura") or simulated_descriptor(name)
            status = old.get("status_descritor") or "simulado"
            source_url = old.get("fonte_descritor") or ""
            if status == "simulado" and name in DIRECTORY_DESCRIPTORS:
                descriptor = DIRECTORY_DESCRIPTORS[name]
                status = "diretorio_publico"
                source_url = DIRECTORY
            day = date(2026, 1, 1) + timedelta(days=rng.randrange(334))
            hour, minute = rng.randrange(7, 24), rng.randrange(60)
            amount = rng.randrange(990, 200000)
            rows.append({
                "id": len(rows) + 1,
                "categoria": category,
                "empresa_ou_entidade": name,
                "descricao_na_fatura": descriptor,
                "status_descritor": status,
                "fonte_descritor": source_url,
                "data_transacao": day.isoformat(),
                "hora_transacao": f"{hour:02d}:{minute:02d}",
                "valor_brl": f"{amount // 100},{amount % 100:02d}",
            })

    keys = [key(row["empresa_ou_entidade"]) for row in rows]
    duplicates = [name for name, count in Counter(keys).items() if count > 1]
    assert not duplicates, duplicates
    assert len(rows) == 700
    assert all((row["status_descritor"] == "simulado") == (not row["fonte_descritor"]) for row in rows)

    DESTINATION.parent.mkdir(exist_ok=True)
    with DESTINATION.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]), delimiter=";")
        writer.writeheader()
        writer.writerows(rows)
    print(DESTINATION)
    print("categories", dict(Counter(row["categoria"] for row in rows)))
    print("statuses", dict(Counter(row["status_descritor"] for row in rows)))
    print("distinct", len(set(keys)))


if __name__ == "__main__":
    main()
