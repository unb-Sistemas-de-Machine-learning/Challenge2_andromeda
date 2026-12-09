import type { Metadata } from "next";

import GoalsView from "@/components/goals/GoalsView";
import FeatureInDevelopment from "@/components/layout/FeatureInDevelopment";
import { demoRoutes } from "@/lib/routes";
import { getGoalsMock, parseGoalsState } from "@/mocks/goals";

export const metadata: Metadata = {
  title: "Objetivos · FinApp",
};

// Objetivos (T15, Figma 123:343). Sem ?estado=, o cadastro de objetivos ainda
// não tem API: a tela mostra só o que já existe (extratos). O protótipo
// demonstrativo vem de ?estado=acompanhamento|sem-objetivos|insuficiente|carregando|erro.
export default async function ObjetivosPage({
  searchParams,
}: {
  searchParams: Promise<{ estado?: string }>;
}) {
  const { estado } = await searchParams;
  if (estado === undefined) {
    return (
      <FeatureInDevelopment
        title="Objetivos"
        subtitle="Acompanhe o progresso dos seus objetivos financeiros."
        icon="target"
        description="O cadastro de objetivos e o acompanhamento das metas ainda não têm API. Nenhum objetivo é exibido ou salvo até essa integração."
        upcoming={[
          {
            icon: "target",
            title: "Metas com prazo",
            description: "Valor-alvo, prazo e qual é o seu objetivo principal.",
          },
          {
            icon: "trending-up",
            title: "Progresso e aportes",
            description: "Quanto já foi reservado e o ritmo necessário para chegar lá.",
          },
          {
            icon: "calendar",
            title: "Projeção",
            description: "Quando a meta deve ser alcançada no ritmo atual.",
          },
        ]}
        usage="O progresso será calculado com os extratos importados assim que os objetivos puderem ser cadastrados."
        demoHref={demoRoutes.objetivos}
      />
    );
  }

  const state = parseGoalsState(estado);

  return <GoalsView key={state} data={getGoalsMock(state)} initialState={state} />;
}
