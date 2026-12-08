// Rotas das telas do menu. `null` = tela ainda não implementada nesta branch;
// os links aparecem desabilitados em vez de levar a uma página 404.

export const routes = {
  dashboard: "/dashboard",
  perfil: "/perfil",
  perfilEditar: "/perfil/editar",
  // Importação de extratos (StatementImporter, /imports/*). A tela redesenhada
  // (T6, T8 e T9) é a próxima etapa.
  importar: "/importar",
  transacoes: "/transacoes",
  receitas: "/receitas",
  pessoas: "/pessoas",
  recorrentes: "/recorrentes",
  alertas: "/alertas",
  economia: "/economia",
  objetivos: "/objetivos",
} as const satisfies Record<string, string | null>;

// Telas demonstrativas (?estado=), com a persona fictícia e o selo "Dados
// demonstrativos". Os cartões do Dashboard demonstrativo levam a elas para a
// demonstração não cair no modo real, que ainda não tem API para essas telas.
export const demoRoutes = {
  recorrentes: `${routes.recorrentes}?estado=lista`,
  alertas: `${routes.alertas}?estado=pendentes`,
  economia: `${routes.economia}?estado=visao-geral`,
  objetivos: `${routes.objetivos}?estado=acompanhamento`,
} as const;
