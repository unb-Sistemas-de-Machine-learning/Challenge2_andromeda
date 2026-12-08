import type { Metadata } from "next";

import AlertsView from "@/components/alerts/AlertsView";
import FeatureInDevelopment from "@/components/layout/FeatureInDevelopment";
import { demoRoutes } from "@/lib/routes";
import { getAlertsMock, parseAlertsState } from "@/mocks/alerts";

export const metadata: Metadata = {
  title: "Central de alertas · FinApp",
};

// Central de alertas (T13, Figma 116:343). Sem ?estado=, a detecção de alertas
// ainda não tem API: a tela mostra só o que já existe (extratos). O protótipo
// demonstrativo vem de
// ?estado=pendentes|esperado|resolvidos|insuficiente|nenhum|carregando|erro.
export default async function AlertasPage({
  searchParams,
}: {
  searchParams: Promise<{ estado?: string }>;
}) {
  const { estado } = await searchParams;
  if (estado === undefined) {
    return (
      <FeatureInDevelopment
        title="Central de alertas"
        subtitle="Possíveis anomalias nos seus gastos, com o motivo e o método de cada alerta."
        icon="bell"
        description="A detecção de alertas ainda não está conectada à API. Nenhum alerta é exibido e nenhuma ação é registrada até essa integração."
        upcoming={[
          {
            icon: "alert-triangle",
            title: "Gastos acima do habitual",
            description: "Compras comparadas com o seu histórico na mesma categoria.",
          },
          {
            icon: "copy",
            title: "Possíveis cobranças duplicadas",
            description: "Cobranças iguais em intervalo curto, para você conferir.",
          },
          {
            icon: "activity",
            title: "Mudanças de hábito",
            description: "Variações persistentes no seu padrão de consumo.",
          },
          {
            icon: "check-circle",
            title: "Esperado ou resolvido",
            description: "Cada alerta pode ser marcado e sai da contagem de pendentes.",
          },
        ]}
        usage="Os alertas serão calculados a partir dos lançamentos importados e das categorias classificadas. Alertas indicam situações para conferir, não fraudes."
        demoHref={demoRoutes.alertas}
      />
    );
  }

  const state = parseAlertsState(estado);
  const { key, dataset } = getAlertsMock(state);

  return (
    // key reinicia filtros e avisos ao trocar de estado pela URL.
    <AlertsView key={state} data={dataset} datasetKey={key} initialState={state} />
  );
}
