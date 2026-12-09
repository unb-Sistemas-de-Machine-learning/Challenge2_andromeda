// Formatação no padrão brasileiro (moeda, percentual e datas).

const currencyFormatter = new Intl.NumberFormat("pt-BR", {
  style: "currency",
  currency: "BRL",
  minimumFractionDigits: 2,
  maximumFractionDigits: 2,
});

const percentFormatter = new Intl.NumberFormat("pt-BR", {
  minimumFractionDigits: 1,
  maximumFractionDigits: 1,
});

// Intl usa espaço não separável entre "R$" e o número; normalizamos para espaço comum.
function normalizeSpaces(value: string): string {
  return value.replace(/ /g, " ");
}

// R$ 1.234,56
export function formatCurrency(value: number): string {
  return normalizeSpaces(currencyFormatter.format(value));
}

// "+ R$ 650,00" para receitas e "− R$ 286,40" para despesas.
export function formatSignedCurrency(value: number): string {
  const sign = value < 0 ? "−" : "+";
  return `${sign} ${formatCurrency(Math.abs(value))}`;
}

// 33,6%
export function formatPercent(value: number): string {
  return `${percentFormatter.format(value)}%`;
}

// "R$ 8 mil" ou "R$ 500" para eixos de gráfico.
export function formatCompactCurrency(value: number): string {
  if (value === 0) return "R$ 0";
  if (Math.abs(value) >= 1000) {
    return `R$ ${normalizeSpaces(
      new Intl.NumberFormat("pt-BR", { maximumFractionDigits: 1 }).format(
        value / 1000,
      ),
    )} mil`;
  }
  return `R$ ${Math.round(value)}`;
}

// Converte "2026-11-05" em partes numéricas sem depender de fuso horário.
function parseIsoDate(iso: string): [string, string, string] {
  const [year, month, day] = iso.slice(0, 10).split("-");
  return [year, month, day];
}

// dd/mm
export function formatDateShort(iso: string): string {
  const [, month, day] = parseIsoDate(iso);
  return `${day}/${month}`;
}

// dd/mm/aaaa
export function formatDate(iso: string): string {
  const [year, month, day] = parseIsoDate(iso);
  return `${day}/${month}/${year}`;
}

// Converte texto digitado ("1.234,56" ou "1234.56") em número; NaN se inválido.
export function parseCurrencyInput(input: string): number {
  const cleaned = input.replace(/[R$\s]/g, "").trim();
  if (!cleaned) return Number.NaN;
  const normalized = cleaned.includes(",")
    ? cleaned.replace(/\./g, "").replace(",", ".")
    : cleaned;
  return /^-?\d+(\.\d+)?$/.test(normalized) ? Number(normalized) : Number.NaN;
}

// Valor numérico para exibição em campos de formulário: 1234.5 -> "1.234,50".
export function formatCurrencyInput(value: number): string {
  return normalizeSpaces(
    new Intl.NumberFormat("pt-BR", {
      minimumFractionDigits: 2,
      maximumFractionDigits: 2,
    }).format(value),
  );
}
