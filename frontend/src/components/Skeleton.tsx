export function KpiSkeleton() {
  return (
    <div className="saas-card p-5 space-y-3">
      <div className="flex items-center justify-between">
        <div className="skeleton-shimmer h-3.5 w-24" />
        <div className="skeleton-shimmer h-8 w-8 rounded-xl" />
      </div>
      <div className="skeleton-shimmer h-8 w-16" />
      <div className="skeleton-shimmer h-2 w-full rounded-full" />
    </div>
  );
}

export function ChartSkeleton() {
  return (
    <div className="saas-card p-5 space-y-4">
      <div className="space-y-1.5">
        <div className="skeleton-shimmer h-4 w-36" />
        <div className="skeleton-shimmer h-3 w-48" />
      </div>
      <div className="skeleton-shimmer h-48 w-full rounded-xl" />
    </div>
  );
}

export function TableRowsSkeleton({ rows = 6 }: { rows?: number }) {
  return (
    <>
      {Array.from({ length: rows }).map((_, i) => (
        <tr key={i} className="border-b border-slate-100 dark:border-slate-800/70">
          <td className="px-5 py-4">
            <div className="space-y-2">
              <div className="skeleton-shimmer h-4 w-56" />
              <div className="skeleton-shimmer h-3 w-36" />
            </div>
          </td>
          <td className="px-4 py-4">
            <div className="skeleton-shimmer h-4 w-24" />
          </td>
          <td className="px-4 py-4">
            <div className="flex gap-1.5">
              <div className="skeleton-shimmer h-5 w-20 rounded-full" />
              <div className="skeleton-shimmer h-5 w-14 rounded-md" />
            </div>
          </td>
          <td className="px-4 py-4">
            <div className="skeleton-shimmer h-4 w-24" />
          </td>
          <td className="px-4 py-4">
            <div className="skeleton-shimmer h-5 w-20 rounded-full" />
          </td>
          <td className="px-5 py-4 text-right">
            <div className="ml-auto skeleton-shimmer h-7 w-24 rounded-lg" />
          </td>
        </tr>
      ))}
    </>
  );
}
