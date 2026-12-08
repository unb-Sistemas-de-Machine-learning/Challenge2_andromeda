import type { Metadata } from "next";
import MovementsView from "@/components/movements/MovementsView";

export const metadata: Metadata = { title: "Pessoas · FinApp" };

export default function PeoplePage() {
  return <MovementsView mode="people" />;
}
