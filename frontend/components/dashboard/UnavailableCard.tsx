import Card, { CardHeader } from "@/components/ui/Card";
import DataNotice from "@/components/ui/DataNotice";
import type { Notice } from "@/mocks/dashboard/types";

// Cartão do Dashboard real cujo dado ainda não tem API: mantém o lugar do
// cartão no layout e explica o que falta, sem números demonstrativos.
export default function UnavailableCard({
  id,
  className,
  title,
  subtitle,
  notice,
}: {
  id?: string;
  className?: string;
  title: string;
  subtitle: string;
  notice: Notice;
}) {
  return (
    <Card id={id} className={className}>
      <CardHeader title={title} subtitle={subtitle} />
      <DataNotice {...notice} />
    </Card>
  );
}
