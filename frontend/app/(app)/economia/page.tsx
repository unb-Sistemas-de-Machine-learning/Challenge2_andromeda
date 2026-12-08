import type { Metadata } from "next";

import FeatureInDevelopment from "@/components/layout/FeatureInDevelopment";
import SavingsView from "@/components/savings/SavingsView";
import { demoRoutes } from "@/lib/routes";
import { getSavingsMock, parseSavingsState } from "@/mocks/savings";

export const metadata: Metadata = {
  title: "Economia · FinApp",
};

// Economia (T14, Figma 119:343). Sem ?estado=, as análises de economia ainda
// não têm API: a tela mostra só o que já existe (extratos). O protótipo
// demonstrativo vem de
// ?estado=visao-geral|feedback|sem-oportunidades|saldo-negativo|insuficiente|carregando|erro.
export default async function EconomiaPage({
  searchParams,
}: {
  searchParams: Promise<{ estado?: string }>;
}) {
  const { estado } = await searchParams;
  if (estado === undefined) {
    return (
      <FeatureInDevelopment
        title="Economia"
        subtitle="Onde você pode economizar e sugestões de planejamento, com base no seu histórico."
        icon="lightbulb"
        description="As análises de economia dependem da classificação das transações e de um serviço que ainda não está disponível. Nenhuma estimativa é exibida até essa integração."
        upcoming={[
          {
            icon: "lightbulb",
            title: "Oportunidades de economia",
            description: "Categorias em que seus gastos ficaram acima da sua média.",
          },
          {
            icon: "line-chart",
            title: "Simulação",
            description: "Quanto você reservaria ao reduzir um gasto, mês a mês.",
          },
          {
            icon: "thumbs-up",
            title: "Recomendações com feedback",
            description: "Cada sugestão mostra a base de cálculo e você indica se foi útil.",
          },
        ]}
        usage="A economia será estimada a partir dos lançamentos importados, comparando cada categoria com a sua média. Valores serão estimativas, não consultoria financeira."
        demoHref={demoRoutes.economia}
      />
    );
  }

  const state = parseSavingsState(estado);

  return (
    // key reinicia simulação e feedback ao trocar de estado pela URL.
    <SavingsView key={state} data={getSavingsMock(state)} initialState={state} />
  );
}
