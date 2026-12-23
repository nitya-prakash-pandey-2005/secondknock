export interface SavingsInput {
  orders: number;
  failedPercent: number;
  returnCost: number;
  rescuePercent: number;
}

export interface Savings {
  failed: number;
  rescued: number;
  saved: number;
}

/** orders x failed % x rescued % x cost of a return. Nothing is rounded here, only when shown. */
export function estimateSavings({ orders, failedPercent, returnCost, rescuePercent }: SavingsInput): Savings {
  const failed = (orders * failedPercent) / 100;
  const rescued = (failed * rescuePercent) / 100;
  return { failed, rescued, saved: rescued * returnCost };
}

export interface Limits {
  max: number;
  whole: boolean;
}

/** Reads what a visitor typed. An empty box gives neither a value nor an error. */
export function readNumber(text: string, { max, whole }: Limits): { value?: number; error?: string } {
  const digits = text.replace(/[\s,]/g, "");
  if (digits === "") return {};
  if (!/^\d+(\.\d+)?$/.test(digits)) return { error: "Enter a number, like 12 or 12.5." };
  const value = Number(digits);
  if (whole && !Number.isInteger(value)) return { error: "Enter a whole number." };
  if (value > max) return { error: `Enter ${max.toLocaleString("en-IN")} or less.` };
  return { value };
}
