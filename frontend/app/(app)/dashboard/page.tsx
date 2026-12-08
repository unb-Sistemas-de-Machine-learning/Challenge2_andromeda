import type { Metadata } from "next";

import DashboardView from "@/components/dashboard/DashboardView";
import EmptyDashboard from "@/components/dashboard/EmptyDashboard";
import PageHeader from "@/components/layout/PageHeader";
import { ButtonLink } from "@/components/ui/Button";
import { routes } from "@/lib/routes";
import { getDashboardMock, parseDashboardState } from "@/mocks/dashboard";

export const metadata: Metadata = {
  title: "Dashboard · FinApp",
};

// Dashboard (T7). O estado mockado vem de ?estado=preenchido|insuficiente|vazio
// (padrão: preenchido). Quando houver API, só a origem dos dados muda.
export default async function DashboardPage({
  searchParams,
}: {
  searchParams: Promise<{ estado?: string }>;
}) {
  const { estado } = await searchParams;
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
