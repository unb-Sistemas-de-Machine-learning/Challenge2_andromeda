import type { Metadata } from "next";

import TransactionsView from "@/components/transactions/TransactionsView";
import { parseFilters } from "@/lib/transactions";
import { getTransactionsMock, parseTransactionsState } from "@/mocks/transactions";

export const metadata: Metadata = {
  title: "Transações · FinApp",
};

type SearchParams = Record<string, string | string[] | undefined>;

// Transações (T11, Figma 104:312). O estado mockado vem de
// ?estado=lista|correcao|carregando|erro|vazio (padrão: lista) e os filtros
// iniciais de ?categoria=&tipo=&periodo=&min=&max=. Com ?origem=dashboard, a
// lista indica que foi aberta pelo cartão "Gastos por categoria".
export default async function TransacoesPage({
  searchParams,
}: {
  searchParams: Promise<SearchParams>;
}) {
  const query = await searchParams;
  const state = parseTransactionsState(query.estado);
  const data = getTransactionsMock(state);

  return (
    <TransactionsView
      // key reinicia filtros e interações ao trocar de estado pela URL.
      key={JSON.stringify(query)}
      data={data}
      initialState={state}
      initialFilters={parseFilters(query)}
      fromDashboard={query.origem === "dashboard"}
    />
  );
}
