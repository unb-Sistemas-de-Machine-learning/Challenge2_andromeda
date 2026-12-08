import type { Metadata } from "next";

import ApiStatus from "@/components/ApiStatus";
import StatementImporter from "@/components/StatementImporter";
import PageHeader from "@/components/layout/PageHeader";

export const metadata: Metadata = {
  title: "Importar extratos · FinApp",
};

// Importação de extratos com a API real (/imports/*). Os componentes são os da
// antiga página inicial, sem mudança de lógica; o redesenho (T6, T8 e T9) vem depois.
export default function ImportarPage() {
  return (
    <>
      <PageHeader
        title="Importar extratos"
        subtitle="Envie PDF digital, CSV ou OFX e acompanhe o processamento das suas importações."
        demo={false}
      />
      <StatementImporter />
      <div className="api-status">
        <ApiStatus />
      </div>
    </>
  );
}
