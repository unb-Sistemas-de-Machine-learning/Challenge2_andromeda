import type { Metadata } from "next";

import DashboardLoader from "@/components/dashboard/DashboardLoader";
import DashboardView from "@/components/dashboard/DashboardView";
import EmptyDashboard from "@/components/dashboard/EmptyDashboard";
import PageHeader from "@/components/layout/PageHeader";
import { ButtonLink } from "@/components/ui/Button";
import { routes } from "@/lib/routes";
import { getDashboardMock, parseDashboardState } from "@/mocks/dashboard";

export const metadata: Metadata = {
  title: "Dashboard · FinApp",
};

// Dashboard (T7). Sem ?estado=, mostra os dados reais dos extratos importados
// (DashboardLoader). Com ?estado=preenchido|insuficiente|vazio, os estados
// demonstrativos do protótipo, identificados pelo selo "Dados demonstrativos".
export default async function DashboardPage({
  searchParams,
}: {
  searchParams: Promise<{ estado?: string }>;
}) {
  const { estado } = await searchParams;
  if (estado === undefined) return <DashboardLoader />;

  const data = getDashboardMock(parseDashboardState(estado));

  return (
    <>
      <PageHeader
        title="Visão geral"
        subtitle={data.greeting}
        actions={
          <ButtonLink href={routes.importar} variant="primary" icon="upload">
            Importar dados
          </ButtonLink>
        }
      />
      {data.state === "vazio" ? (
        <EmptyDashboard data={data} />
      ) : (
        // key reinicia filtros e interações ao trocar de estado.
        <DashboardView key={data.state} data={data} />
      )}
    </>
  );
}
