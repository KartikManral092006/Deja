const COUNT = new Intl.NumberFormat("en-US");
const DAY_TIME = new Intl.DateTimeFormat("en-IN", {
  timeZone: "Asia/Kolkata",
  day: "numeric",
  month: "short",
  hour: "2-digit",
  minute: "2-digit",
  hourCycle: "h23",
});
const DAY = new Intl.DateTimeFormat("en-IN", { timeZone: "Asia/Kolkata", day: "numeric", month: "short" });
const HOUR_MS = 3_600_000;

export function count(value: number): string {
  return COUNT.format(value);
}

export function rupees(amount: number): string {
  return `₹${COUNT.format(amount)}`;
}

export function ratio(part: number, whole: number): number {
  return whole ? part / whole : 0;
}

export function percent(part: number, whole: number): string {
  return whole ? `${Math.round((100 * part) / whole)}%` : "–";
}

export function outOf(part: number, whole: number): string {
  return `${count(part)} of ${count(whole)}`;
}

export function oneDecimal(value: number): string {
  return value.toFixed(1);
}

export function when(iso: string): string {
  return `${DAY_TIME.format(new Date(iso))} IST`;
}

export function day(iso: string): string {
  return DAY.format(new Date(iso));
}

export function gap(fromIso: string, toIso: string): string {
  const hours = (Date.parse(toIso) - Date.parse(fromIso)) / HOUR_MS;
  if (hours < 1) return "minutes later";
  if (hours < 36) {
    const rounded = Math.round(hours);
    return `${rounded} ${rounded === 1 ? "hour" : "hours"} later`;
  }
  const days = Math.round(hours / 24);
  return `${days} days later`;
}

export function seedLabel(seeds: readonly (number | string)[]): string {
  return seeds.length === 1 ? `seed ${seeds[0]}` : `seeds ${seeds.join(", ")}`;
}

export function times(value: number): string {
  return value === 1 ? "once" : `${count(value)} times`;
}
