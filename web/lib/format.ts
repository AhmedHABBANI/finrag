import type { Calculation, Input } from "./api";

/** A figure as a filing prints it: 4835 -> "4,835", -1577 -> "(1,577)". */
export function figure(value: number): string {
  const decimals = (String(Math.abs(value)).split(".")[1] ?? "").length;
  const text = Math.abs(value).toLocaleString("en-US", {
    minimumFractionDigits: decimals,
    maximumFractionDigits: decimals,
  });
  return value < 0 ? `(${text})` : text;
}

/** Writings of a value that may appear in a PDF text item, digits only. */
export function writings(value: number): string[] {
  const plain = String(Math.abs(value));
  const grouped = figure(Math.abs(value));
  return [...new Set([grouped, plain])];
}

/** Text of a PDF item reduced to what matters for matching figures. */
export function bare(text: string): string {
  return text.replace(/[$()%\s]/g, "");
}

/** Result with its unit: "1.57" and "x" -> "1.57x", "8.7" and "%" -> "8.7%". */
export function withUnit(display: string, unit: string): { value: string; unit: string } {
  const u = unit.trim();
  if (u === "%" || u.toLowerCase() === "percent") return { value: `${display}%`, unit: "" };
  if (["x", "times", "ratio"].includes(u.toLowerCase())) return { value: `${display}x`, unit: "" };
  return { value: display, unit: u };
}

/** The calculation written with the figures it uses: "(4,835 + 1,020) / 6,369". */
export function expressionWithFigures(
  calc: Calculation,
  inputs: Input[],
  calcs: Calculation[],
): string {
  const values = new Map<string, string>();
  for (const i of inputs) values.set(i.id, figure(i.value));
  for (const c of calcs) values.set(c.id, c.display);
  return calc.expression
    .replace(/\b[A-Za-z_]\w*\b/g, (id) => values.get(id) ?? id)
    .replace(/\*/g, "×")
    .replace(/\//g, "÷");
}
