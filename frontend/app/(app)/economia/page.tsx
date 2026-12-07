import type { Metadata } from "next";

import SavingsView from "@/components/savings/SavingsView";
import { getSavingsMock, parseSavingsState } from "@/mocks/savings";

export const metadata: Metadata = {
  title: "Economia · FinApp",
};

// Economia (T14, Figma 119:343). O estado mockado vem de
// ?estado=visao-geral|feedback|sem-oportunidades|saldo-negativo|insuficiente|carregando|erro
// (padrão: visão geral).
export default async function EconomiaPage({
  searchParams,
}: {
  searchParams: Promise<{ estado?: string }>;
}) {
  const { estado } = await searchParams;
  const state = parseSavingsState(estado);

  return (
    // key reinicia simulação e feedback ao trocar de estado pela URL.
    <SavingsView key={state} data={getSavingsMock(state)} initialState={state} />
  );
}
