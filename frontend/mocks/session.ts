// Usuário e dados da sidebar mockados (persona do protótipo: Marina Costa).
// A autenticação real continua em lib/api.ts; aqui não há integração com ela.

// O contador de alertas vem da Central de alertas (mocks/alerts).
export interface SidebarData {
  lastImport: string | null; // ISO
}

export const currentUser = {
  name: "Marina Costa",
  firstName: "Marina",
  email: "marina.costa@exemplo.com",
  initials: "MC",
  subtitle: "Conta demonstrativa",
};

// Os números variam com o estado do dashboard escolhido em ?estado=.
const sidebarByState: Record<string, SidebarData> = {
  preenchido: { lastImport: "2026-11-29" },
  insuficiente: { lastImport: "2026-11-29" },
  vazio: { lastImport: null },
};

export function getSidebarMock(state: string | null): SidebarData {
  return sidebarByState[state ?? ""] ?? sidebarByState.preenchido;
}
