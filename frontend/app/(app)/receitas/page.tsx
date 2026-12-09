import type { Metadata } from "next";
import MovementsView from "@/components/movements/MovementsView";

export const metadata: Metadata = { title: "Receitas · FinApp" };

export default function IncomePage() {
  return <MovementsView mode="income" />;
}
