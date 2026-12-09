import type { Metadata } from "next";

import AlertsView from "@/components/alerts/AlertsView";
import RealAlertsView from "@/components/alerts/RealAlertsView";
import { getAlertsMock, parseAlertsState } from "@/mocks/alerts";

export const metadata: Metadata = {
  title: "Central de alertas · FinApp",
};

export default async function AlertasPage({
  searchParams,
}: {
  searchParams: Promise<{ estado?: string }>;
}) {
  const { estado } = await searchParams;

  // Sem ?estado=, usa os dados reais do backend.
  if (estado === undefined) {
    return <RealAlertsView />;
  }

  // Os estados demonstrativos permanecem disponíveis para testes visuais.
  const state = parseAlertsState(estado);
  const { key, dataset } = getAlertsMock(state);

  return (
    <AlertsView
      key={state}
      data={dataset}
      datasetKey={key}
      initialState={state}
    />
  );
}
