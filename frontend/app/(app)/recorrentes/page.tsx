import type { Metadata } from "next";

import FeatureInDevelopment from "@/components/layout/FeatureInDevelopment";
import RecurringView from "@/components/recurring/RecurringView";
import { demoRoutes } from "@/lib/routes";
import { getRecurringMock, parseRecurringState } from "@/mocks/recurring";

export const metadata: Metadata = {
  title: "Recorrentes e assinaturas · FinApp",
};

// Recorrentes e assinaturas (T12, Figma 107:312). Sem ?estado=, a detecção de
// recorrências ainda não tem API: a tela mostra só o que já existe (extratos).
// O protótipo demonstrativo vem de
// ?estado=lista|sucesso|insuficiente|vazio|carregando|erro.
export default async function RecorrentesPage({
  searchParams,
}: {
  searchParams: Promise<{ estado?: string }>;
}) {
  const { estado } = await searchParams;
  if (estado === undefined) {
    return (
      <FeatureInDevelopment
        title="Recorrentes e assinaturas"
        subtitle="Despesas fixas e assinaturas identificadas nos seus extratos."
        icon="repeat"
        description="A detecção automática de assinaturas e despesas fixas ainda não está disponível na API. Nenhuma recorrência é exibida até essa integração."
        upcoming={[
          {
            icon: "repeat",
            title: "Recorrências detectadas",
            description: "Cobranças que se repetem com frequência e valor semelhantes.",
          },
          {
            icon: "check-circle",
            title: "Confirmação ou descarte",
            description: "Você decide quais sugestões entram nos seus compromissos fixos.",
          },
          {
            icon: "wallet",
            title: "Total mensal recorrente",
            description: "Soma das recorrências confirmadas e participação nas despesas do mês.",
          },
        ]}
        usage="Quando a detecção estiver ativa, os lançamentos dos extratos importados serão analisados para identificar cobranças repetidas."
        demoHref={demoRoutes.recorrentes}
      />
    );
  }

  const state = parseRecurringState(estado);

  return (
    // key reinicia confirmações e descartes ao trocar de estado pela URL.
    <RecurringView key={state} data={getRecurringMock(state)} initialState={state} />
  );
}
