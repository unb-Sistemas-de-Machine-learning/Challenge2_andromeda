
from typing import Any


QUESTIONNAIRE_VERSION = "v1"

PERFIS = {
    "Construtor": 0,
    "Camaleão": 0,
    "Planejador": 0,
    "Despreocupado": 0,
    "Sonhador": 0
}

# Cada alternativa distribui 2 pontos.
# Quando há dois perfis, cada um recebe 1 ponto.

PERGUNTAS = [
    {
        "pergunta": "1. Quando você recebe seu salário ou alguma renda, o que costuma fazer?",
        "opcoes": [
            ("Organizo o dinheiro e separo uma parte para guardar.", {"Construtor": 2}),
            ("Pago as contas e vejo o que sobra.", {"Camaleão": 2}),
            ("Distribuo o dinheiro conforme meu planejamento.", {"Planejador": 2}),
            ("Uso o dinheiro para aproveitar o momento.", {"Despreocupado": 2}),
            ("Penso em como usar o dinheiro para realizar projetos maiores.", {"Sonhador": 2})
        ]
    },
    {
        "pergunta": "2. Como você acompanha seus gastos?",
        "opcoes": [
            ("Anoto ou registro praticamente todos os meus gastos.", {"Construtor": 2}),
            ("Acompanho apenas quando sinto necessidade.", {"Camaleão": 2}),
            ("Utilizo planilhas, aplicativos ou algum planejamento.", {"Planejador": 2}),
            ("Normalmente não acompanho meus gastos.", {"Despreocupado": 2}),
            ("Tenho mais atenção aos gastos quando estou juntando dinheiro para um objetivo.", {"Sonhador": 2})
        ]
    },
    {
        "pergunta": "3. Ao final do mês, o que geralmente acontece com seu dinheiro?",
        "opcoes": [
            ("Consigo guardar uma quantia, mesmo que pequena.", {"Construtor": 2}),
            ("Geralmente gasto tudo com contas e necessidades.", {"Camaleão": 2}),
            ("Já tenho uma quantia planejada para guardar ou investir.", {"Planejador": 2}),
            ("Gasto o que sobra com lazer e outras vontades.", {"Despreocupado": 2}),
            ("Tento juntar dinheiro para tirar algum projeto do papel.", {"Sonhador": 2})
        ]
    },
    {
        "pergunta": "4. Se surgisse uma despesa inesperada hoje, como você lidaria com ela?",
        "opcoes": [
            ("Utilizaria minha reserva ou economias.", {"Construtor": 2}),
            ("Tentaria reorganizar as contas do mês.", {"Camaleão": 2}),
            ("Usaria minha reserva e revisaria meu planejamento.", {"Planejador": 2}),
            ("Daria um jeito de pagar, mesmo sem ter me preparado.", {"Despreocupado": 2}),
            ("Tentaria encontrar uma oportunidade de conseguir dinheiro extra.", {"Sonhador": 2})
        ]
    },
    {
        "pergunta": "5. Qual frase mais representa sua relação com dinheiro?",
        "opcoes": [
            ("Dinheiro deve ser administrado com cuidado.", {"Construtor": 2}),
            ("Dinheiro serve principalmente para atender às necessidades.", {"Camaleão": 2}),
            ("Dinheiro é uma ferramenta para construir segurança e patrimônio.", {"Planejador": 2}),
            ("Dinheiro é para aproveitar a vida.", {"Despreocupado": 2}),
            ("Dinheiro é um meio para realizar grandes ideias.", {"Sonhador": 2})
        ]
    },
    {
        "pergunta": "6. Como você costuma lidar com objetivos financeiros?",
        "opcoes": [
            ("Estabeleço pequenas metas e avanço gradualmente.", {"Construtor": 2}),
            ("Tenho objetivos, mas adapto conforme minha situação.", {"Camaleão": 2}),
            ("Defino prazos, valores e acompanho meu progresso.", {"Planejador": 2}),
            ("Prefiro não me prender a metas financeiras.", {"Despreocupado": 2}),
            ("Tenho grandes objetivos, mesmo que ainda não saiba como alcançá-los.", {"Sonhador": 2})
        ]
    },
    {
        "pergunta": "7. Qual é sua maior dificuldade ao administrar dinheiro?",
        "opcoes": [
            ("Manter a disciplina para economizar sempre.", {"Construtor": 2}),
            ("Conseguir guardar dinheiro depois de pagar as contas.", {"Camaleão": 2}),
            ("Encontrar as melhores estratégias para alcançar meus objetivos.", {"Planejador": 2}),
            ("Controlar a vontade de gastar.", {"Despreocupado": 2}),
            ("Transformar meus grandes planos em pequenas ações.", {"Sonhador": 2})
        ]
    },
    {
        "pergunta": "8. Quando pensa no seu futuro financeiro, o que vem à cabeça?",
        "opcoes": [
            ("Ter estabilidade e segurança construídas aos poucos.", {"Construtor": 2}),
            ("Conseguir manter uma vida financeira equilibrada.", {"Camaleão": 2}),
            ("Ter patrimônio, investimentos e independência financeira.", {"Planejador": 2}),
            ("Ter liberdade para aproveitar a vida sem tantas preocupações.", {"Despreocupado": 2}),
            ("Realizar projetos grandes e conquistar coisas que parecem distantes.", {"Sonhador": 2})
        ]
    },
    {
        "pergunta": "9. Se recebesse uma quantia inesperada de dinheiro, o que faria?",
        "opcoes": [
            ("Guardaria a maior parte.", {"Construtor": 2}),
            ("Usaria para colocar as contas em dia e atender necessidades.", {"Camaleão": 2}),
            ("Dividiria entre reserva, investimentos e objetivos.", {"Planejador": 2}),
            ("Compraria algo que desejo ou aproveitaria a oportunidade.", {"Despreocupado": 2}),
            ("Investiria em uma ideia ou projeto que tenho em mente.", {"Sonhador": 2})
        ]
    },
    {
        "pergunta": "10. Como está sua reserva financeira atualmente?",
        "opcoes": [
            ("Tenho uma reserva e procuro aumentá-la regularmente.", {"Construtor": 2}),
            ("Guardo quando sobra, mas nem sempre consigo.", {"Camaleão": 2}),
            ("Tenho uma reserva com uma meta de valor definida.", {"Planejador": 2}),
            ("Não costumo separar dinheiro para emergências.", {"Despreocupado": 2}),
            ("Ainda não tenho reserva porque priorizo outros projetos.", {"Sonhador": 2})
        ]
    },
    {
        "pergunta": "11. Quando deseja comprar algo que não é essencial, você...",
        "opcoes": [
            ("Pensa bastante e avalia se pode guardar esse dinheiro.", {"Construtor": 2}),
            ("Compra se a situação financeira permitir naquele momento.", {"Camaleão": 2}),
            ("Compara preços, avalia o impacto e decide conforme o planejamento.", {"Planejador": 2}),
            ("Compra se tiver vontade e dinheiro disponível.", {"Despreocupado": 2}),
            ("Avalia se a compra pode contribuir para algum objetivo maior.", {"Sonhador": 2})
        ]
    },
    {
        "pergunta": "12. O que mais motivaria você a melhorar sua vida financeira?",
        "opcoes": [
            ("Ter tranquilidade e segurança no dia a dia.", {"Construtor": 2}),
            ("Conseguir lidar melhor com as despesas e imprevistos.", {"Camaleão": 2}),
            ("Fazer meu dinheiro crescer e alcançar independência.", {"Planejador": 2}),
            ("Ter mais liberdade para aproveitar o presente.", {"Despreocupado": 2}),
            ("Conseguir realizar meus sonhos e projetos.", {"Sonhador": 2})
        ]
    },
    {
        "pergunta": "13. Se perceber que gastou mais do que havia planejado, o que faz?",
        "opcoes": [
            ("Reduzo outros gastos para compensar.", {"Construtor": 2}),
            ("Adapto meu orçamento conforme a necessidade.", {"Camaleão": 2}),
            ("Reviso meu planejamento e identifico onde errei.", {"Planejador": 2}),
            ("Não me preocupo muito, pois já aconteceu.", {"Despreocupado": 2}),
            ("Procuro uma maneira de conseguir renda extra.", {"Sonhador": 2})
        ]
    },
    {
        "pergunta": "14. Antes de fazer uma compra de valor significativo, você...",
        "opcoes": [
            ("Espera e pensa se realmente precisa.", {"Construtor": 2}),
            ("Avalia se consegue pagar naquele momento.", {"Camaleão": 2}),
            ("Pesquisa preços, condições e alternativas.", {"Planejador": 2}),
            ("Compra quando sente que vale a pena.", {"Despreocupado": 2}),
            ("Pensa se o dinheiro poderia ser usado em algum projeto.", {"Sonhador": 2})
        ]
    },
    {
        "pergunta": "15. Com que frequência você estabelece metas financeiras de longo prazo?",
        "opcoes": [
            ("Frequentemente, com metas pequenas e alcançáveis.", {"Construtor": 2}),
            ("Às vezes, dependendo da minha situação.", {"Camaleão": 2}),
            ("Frequentemente, com prazos e valores definidos.", {"Planejador": 2}),
            ("Raramente, prefiro pensar no presente.", {"Despreocupado": 2}),
            ("Frequentemente, mas minhas metas costumam ser ambiciosas.", {"Sonhador": 2})
        ]
    },
    {
        "pergunta": "16. Quando recebe uma renda extra, qual costuma ser sua prioridade?",
        "opcoes": [
            ("Guardar uma parte para o futuro.", {"Construtor": 2}),
            ("Resolver alguma necessidade imediata.", {"Camaleão": 2}),
            ("Distribuir entre reserva, investimentos e metas.", {"Planejador": 2}),
            ("Aproveitar para comprar algo ou fazer algo que desejo.", {"Despreocupado": 2}),
            ("Usar para começar ou desenvolver um projeto.", {"Sonhador": 2})
        ]
    },
    {
        "pergunta": "17. Quando surge uma oportunidade de compra ou investimento, você...",
        "opcoes": [
            ("Prefere esperar e ter certeza antes de decidir.", {"Construtor": 2}),
            ("Avalia se a oportunidade cabe na situação atual.", {"Camaleão": 2}),
            ("Analisa riscos, benefícios e compara alternativas.", {"Planejador": 2}),
            ("Aproveita se parecer interessante naquele momento.", {"Despreocupado": 2}),
            ("Gosta de aproveitar oportunidades que podem gerar grandes resultados.", {"Sonhador": 2})
        ]
    },
    {
        "pergunta": "18. Com que frequência você revisa sua situação financeira?",
        "opcoes": [
            ("Toda semana ou sempre que necessário.", {"Construtor": 2}),
            ("Quando as contas apertam ou surge algum problema.", {"Camaleão": 2}),
            ("Regularmente, seguindo uma rotina de planejamento.", {"Planejador": 2}),
            ("Quase nunca.", {"Despreocupado": 2}),
            ("Quando preciso avaliar se estou avançando em algum projeto.", {"Sonhador": 2})
        ]
    },
    {
        "pergunta": "19. Qual alternativa mais combina com sua forma de economizar?",
        "opcoes": [
            ("Prefiro guardar pequenas quantias com frequência.", {"Construtor": 2}),
            ("Guardo o que consigo depois de pagar as despesas.", {"Camaleão": 2}),
            ("Defino uma quantia mensal para alcançar uma meta.", {"Planejador": 2}),
            ("Tenho dificuldade em deixar dinheiro parado.", {"Despreocupado": 2}),
            ("Acredito que pequenas quantias não fazem muita diferença e foco em conseguir valores maiores.", {"Sonhador": 2})
        ]
    },
    {
        "pergunta": "20. Quando enfrenta uma dificuldade financeira, qual é sua reação mais comum?",
        "opcoes": [
            ("Corto gastos e reorganizo minhas economias.", {"Construtor": 2}),
            ("Adapto minhas despesas à nova realidade.", {"Camaleão": 2}),
            ("Faço um plano para resolver o problema e evitar que se repita.", {"Planejador": 2}),
            ("Tento resolver conforme as coisas acontecem.", {"Despreocupado": 2}),
            ("Busco alternativas para aumentar minha renda e mudar a situação.", {"Sonhador": 2})
        ]
    }
]


def aplicar_questionario() -> list[int | None]:
    respostas = []

    print("=" * 60)
    print("QUESTIONÁRIO DE PERFIL FINANCEIRO")
    print("=" * 60)

    print("\nResponda de acordo com seu comportamento habitual.")
    print("Não existe resposta certa ou errada.")
    print("Digite 0 caso nenhuma alternativa represente você.\n")

    for questao in PERGUNTAS:
        print("\n" + questao["pergunta"])

        for indice, (texto, _) in enumerate(questao["opcoes"], start=1):
            print(f"{indice}. {texto}")

        print("0. Depende / Não sei / Prefiro não responder")

        while True:
            try:
                escolha = int(input("\nSua resposta: "))

                if 0 <= escolha <= len(questao["opcoes"]):
                    break

                print("Escolha uma opção válida.")

            except ValueError:
                print("Digite apenas o número da alternativa.")

        if escolha == 0:
            respostas.append(None)
        else:
            respostas.append(escolha)

    return respostas


def classificar_respostas(respostas: list[int | None]) -> dict[str, Any]:
    if len(respostas) != len(PERGUNTAS):
        raise ValueError(f"Informe exatamente {len(PERGUNTAS)} respostas.")

    pontuacao = PERFIS.copy()
    respostas_validas = 0

    for indice_pergunta, escolha in enumerate(respostas):
        if escolha is None:
            continue

        if isinstance(escolha, bool) or not isinstance(escolha, int):
            raise ValueError("Cada resposta deve ser um número inteiro ou nula.")
        if escolha == 0:
            continue

        opcoes = PERGUNTAS[indice_pergunta]["opcoes"]
        if not 1 <= escolha <= len(opcoes):
            raise ValueError(
                f"Resposta da pergunta {indice_pergunta + 1} fora do intervalo."
            )

        respostas_validas += 1
        resposta = opcoes[escolha - 1][1]

        for perfil, pontos in resposta.items():
            pontuacao[perfil] += pontos

    if respostas_validas < 10:
        return {
            "status": "insuficiente",
            "pontuacao": pontuacao,
            "percentuais": {},
            "respostas_validas": respostas_validas
        }

    total = sum(pontuacao.values())

    percentuais = {
        perfil: (pontos / total) * 100
        for perfil, pontos in pontuacao.items()
    }

    ranking = sorted(
        percentuais.items(),
        key=lambda item: item[1],
        reverse=True
    )

    principal, percentual_principal = ranking[0]
    secundario, percentual_secundario = ranking[1]

    diferenca = percentual_principal - percentual_secundario

    if diferenca < 7:
        status = "misto"
    else:
        status = "classificado"

    return {
        "status": status,
        "principal": principal,
        "secundario": secundario,
        "pontuacao": pontuacao,
        "percentuais": percentuais,
        "respostas_validas": respostas_validas,
        "diferenca": diferenca
    }


def exibir_resultado(resultado):
    print("\n" + "=" * 60)
    print("RESULTADO DO QUESTIONÁRIO")
    print("=" * 60)

    print(
        f"\nRespostas válidas: "
        f"{resultado['respostas_validas']}/20"
    )

    if resultado["status"] == "insuficiente":
        print("\nNão há respostas suficientes para classificar.")
        print("Responda pelo menos 10 perguntas.")
        return

    print("\nDistribuição dos perfis:")

    ranking = sorted(
        resultado["percentuais"].items(),
        key=lambda item: item[1],
        reverse=True
    )

    for perfil, percentual in ranking:
        print(f"{perfil:15} {percentual:6.2f}%")

    print("\n" + "-" * 60)

    if resultado["status"] == "misto":
        print("RESULTADO: PERFIL MISTO")

        print(
            f"Características predominantes de "
            f"{resultado['principal']} e "
            f"{resultado['secundario']}."
        )

        print(
            "\nOs dois perfis tiveram pontuações próximas. "
            "Não seria adequado forçar uma classificação única."
        )

    else:
        print(f"PERFIL PREDOMINANTE: {resultado['principal']}")

        print(
            f"Perfil secundário: {resultado['secundario']}"
        )

    print("\nObservação:")
    print(
        "A classificação representa tendências de comportamento, "
        "não uma avaliação definitiva da situação financeira."
    )


def main():
    respostas = aplicar_questionario()

    resultado = classificar_respostas(respostas)

    exibir_resultado(resultado)


if __name__ == "__main__":
    main()
