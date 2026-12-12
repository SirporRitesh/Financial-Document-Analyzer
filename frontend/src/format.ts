const SCALES: Record<string, number> = { thousands: 1e3, millions: 1e6, billions: 1e9 };
const plain = new Intl.NumberFormat("en-US", { maximumFractionDigits: 2 });

function money(currency: string, value: number, compact: boolean) {
  return new Intl.NumberFormat("en-US", {
    style: "currency",
    currency,
    notation: compact ? "compact" : "standard",
    minimumFractionDigits: compact ? 0 : 2,
    maximumFractionDigits: compact ? 1 : 2,
  }).format(value);
}

/** Units come from the model, e.g. "USD millions"; unknown ones are shown as written. */
export function formatValue(value: number, unit: string): string {
  const [, currency, scale] = /^([A-Z]{3}) (thousands|millions|billions)$/.exec(unit) ?? [];
  if (currency) return money(currency, value * SCALES[scale], true);
  const perShare = /^([A-Z]{3}) per share$/.exec(unit);
  if (perShare) return money(perShare[1], value, false);
  if (unit === "percent" || unit === "%") return `${value.toFixed(1)}%`;
  return `${plain.format(value)} ${unit}`;
}

export const formatYoy = (change: number) => `${change > 0 ? "+" : ""}${change.toFixed(1)}%`;

/** Last year's figure implied by the change, when that is well defined. */
export function priorValue(value: number, change: number | null): number | null {
  // At -100% or below, the change no longer says what the prior value was.
  if (change === null || change <= -100) return null;
  return value / (1 + change / 100);
}

export const humanize = (text: string) => {
  const words = text.replace(/_/g, " ");
  return words.charAt(0).toUpperCase() + words.slice(1);
};
