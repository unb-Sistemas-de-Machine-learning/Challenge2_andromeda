import type { Metadata } from "next";

import RecurringView from "@/components/recurring/RecurringView";
import { getRecurringMock, parseRecurringState } from "@/mocks/recurring";

export const metadata: Metadata = {
  title: "Recorrentes e assinaturas · FinApp",
};

// Recorrentes e assinaturas (T12, Figma 107:312). O estado mockado vem de
// ?estado=lista|sucesso|insuficiente|vazio|carregando|erro (padrão: lista).
export default async function RecorrentesPage({
  searchParams,
}: {
  searchParams: Promise<{ estado?: string }>;
}) {
  const { estado } = await searchParams;
  const state = parseRecurringState(estado);

  return (
    // key reinicia confirmações e descartes ao trocar de estado pela URL.
    <RecurringView key={state} data={getRecurringMock(state)} initialState={state} />
  );
}
