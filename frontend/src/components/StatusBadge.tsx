import clsx from "clsx";

const statusStyles: Record<string, string> = {
  executed: "bg-emerald-500/20 text-emerald-400",
  discarded_confidence: "bg-yellow-500/20 text-yellow-400",
  expired: "bg-gray-500/20 text-gray-400",
  invalid: "bg-red-500/20 text-red-400",
  balance_insufficient: "bg-orange-500/20 text-orange-400",
};

function formatLabel(status: string) {
  return status
    .replace(/_/g, " ")
    .replace(/\b\w/g, (c) => c.toUpperCase());
}

interface StatusBadgeProps {
  status: string;
}

export default function StatusBadge({ status }: StatusBadgeProps) {
  return (
    <span
      className={clsx(
        "inline-block rounded-full px-2.5 py-0.5 text-xs font-medium",
        statusStyles[status] ?? "bg-gray-500/20 text-gray-400",
      )}
    >
      {formatLabel(status)}
    </span>
  );
}
