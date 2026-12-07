import type { Metadata } from "next";

import AlertsView from "@/components/alerts/AlertsView";
import { getAlertsMock, parseAlertsState } from "@/mocks/alerts";

export const metadata: Metadata = {
  title: "Central de alertas · FinApp",
};

// Central de alertas (T13, Figma 116:343). O estado mockado vem de
// ?estado=pendentes|esperado|resolvidos|insuficiente|nenhum|carregando|erro
// (padrão: pendentes).
export default async function AlertasPage({
  searchParams,
}: {
  searchParams: Promise<{ estado?: string }>;
}) {
  const { estado } = await searchParams;
  const state = parseAlertsState(estado);
  const { key, dataset } = getAlertsMock(state);

  return (
    // key reinicia filtros e avisos ao trocar de estado pela URL.
    <AlertsView key={state} data={dataset} datasetKey={key} initialState={state} />
  );
}
