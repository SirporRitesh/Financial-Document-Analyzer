import { formatYoy } from "./format";

export default function YoyBadge({ change }: { change: number | null }) {
  if (change === null) return null;
  const arrow = change > 0 ? "▲" : change < 0 ? "▼" : "■";
  return (
    <span className="badge" title="Change from the prior year">
      <span aria-hidden="true">{arrow} </span>
      {formatYoy(change)}
    </span>
  );
}
