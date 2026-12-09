import type { Metadata } from "next";

import StatementImporter from "@/components/StatementImporter";
import PageHeader from "@/components/layout/PageHeader";

export const metadata: Metadata = {
  title: "Importar extratos · FinApp",
};

// Importação de extratos com a API real (/imports/*).
export default function ImportarPage() {
  return (
    <>
      <PageHeader
        title="Importar extratos"
        subtitle="Envie PDF digital, CSV ou OFX e acompanhe o processamento das suas importações."
        demo={false}
      />
      <StatementImporter />
    </>
  );
}