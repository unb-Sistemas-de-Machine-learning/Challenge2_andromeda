import type { Metadata } from "next";
import type { ReactNode } from "react";

import "./globals.css";

// Metadados globais da aplicação
export const metadata: Metadata = {
  title: "FinApp",
  description: "Gestão e análise financeira pessoal.",
};

// Layout principal
export default function RootLayout({
  children,
}: Readonly<{
  children: ReactNode;
}>) {
  return (
    <html lang="pt-BR">
      <body>{children}</body>
    </html>
  );
}