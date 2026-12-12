import { useId, type ReactNode } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  LabelList,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import type { CashflowItem, Metric } from "./api";
import { formatValue, priorValue } from "./format";

// Validated with the dataviz palette checker: an ordinal pair and a categorical pair.
const PRIOR = "#84b9f3";
const CURRENT = "#1b64be";
const INFLOW = "#257de0";
const OUTFLOW = "#f47230";
const AXIS = { fontSize: 12, fill: "#4a5568" };
const SIZE = { width: 640, height: 280 }; // used until the container is measured

/** One chart per unit, so no axis ever mixes dollars with dollars-per-share. */
export function comparisonGroups(metrics: Metric[]): [string, Metric[]][] {
  const groups = new Map<string, Metric[]>();
  for (const m of metrics) groups.set(m.unit, [...(groups.get(m.unit) ?? []), m]);
  return [...groups].filter(
    ([, list]) => list.length > 1 && list.some((m) => priorValue(m.value, m.yoy_change_pct) !== null),
  );
}

function Figure(props: { title: string; note: string; keys: [string, string][]; children: ReactNode }) {
  const id = useId();
  return (
    <figure className="panel" aria-labelledby={id}>
      <figcaption>
        <h3 id={id}>{props.title}</h3>
        <ul className="legend">
          {props.keys.map(([label, color]) => (
            <li key={label}>
              <span className="swatch" style={{ background: color }} />
              {label}
            </li>
          ))}
        </ul>
      </figcaption>
      {props.children}
      <p className="muted note">{props.note}</p>
    </figure>
  );
}

export function ComparisonChart({ unit, metrics }: { unit: string; metrics: Metric[] }) {
  const data = metrics.map((m) => ({
    name: m.name,
    current: m.value,
    prior: priorValue(m.value, m.yoy_change_pct),
  }));
  return (
    <Figure
      title="Current and prior year"
      keys={[
        ["Current year", CURRENT],
        ["Prior year", PRIOR],
      ]}
      note={`In ${unit}. Prior-year values are worked back from the change on the previous year.`}
    >
      <ResponsiveContainer width="100%" height={data.length * 52 + 40} initialDimension={SIZE}>
        <BarChart data={data} layout="vertical" barGap={2} margin={{ right: 16 }}>
          <CartesianGrid horizontal={false} stroke="#e3e7ee" />
          <XAxis type="number" tick={AXIS} tickFormatter={(v) => formatValue(v, unit)} />
          <YAxis type="category" dataKey="name" width={116} tick={AXIS} tickLine={false} />
          <Tooltip formatter={(v) => formatValue(Number(v), unit)} cursor={{ fill: "#eef1f5" }} />
          <ReferenceLine x={0} stroke="#9aa5b4" />
          <Bar name="Current year" dataKey="current" fill={CURRENT} barSize={14} radius={[0, 4, 4, 0]} isAnimationActive={false} />
          <Bar name="Prior year" dataKey="prior" fill={PRIOR} barSize={14} radius={[0, 4, 4, 0]} isAnimationActive={false} />
        </BarChart>
      </ResponsiveContainer>
    </Figure>
  );
}

export function CashFlowChart({ items, unit }: { items: CashflowItem[]; unit?: string }) {
  const format = (value: number) => (unit ? formatValue(value, unit) : value.toLocaleString("en-US"));
  const data = items.map((c) => ({ ...c, fill: c.direction === "inflow" ? INFLOW : OUTFLOW }));
  return (
    <Figure
      title="Cash in and out"
      keys={[
        ["Cash in", INFLOW],
        ["Cash out", OUTFLOW],
      ]}
      note="Selected items from the cash flow statement, on one scale."
    >
      <ResponsiveContainer width="100%" height={data.length * 52 + 40} initialDimension={SIZE}>
        <BarChart data={data} layout="vertical" margin={{ right: 64 }}>
          <XAxis type="number" hide />
          <YAxis type="category" dataKey="label" width={140} tick={AXIS} tickLine={false} />
          <Tooltip
            formatter={(v, _, entry) => [
              format(Number(v)),
              entry.payload.direction === "inflow" ? "Cash in" : "Cash out",
            ]}
            cursor={{ fill: "#eef1f5" }}
          />
          <Bar dataKey="amount" barSize={20} radius={[0, 4, 4, 0]} isAnimationActive={false}>
            <LabelList
              dataKey="amount"
              position="right"
              formatter={(v) => format(Number(v))}
              fill="#14213d"
              fontSize={12}
            />
          </Bar>
        </BarChart>
      </ResponsiveContainer>
    </Figure>
  );
}
