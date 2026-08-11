import type { ReactNode } from "react";

export function Collapsible({
  title,
  defaultOpen = false,
  children,
}: {
  title: string;
  defaultOpen?: boolean;
  children: ReactNode;
}) {
  return (
    <details
      className="rounded border border-gray-200 dark:border-gray-700"
      open={defaultOpen}
    >
      <summary className="cursor-pointer select-none px-4 py-3 text-lg font-medium text-gray-900 dark:text-gray-50">
        {title}
      </summary>
      <div className="space-y-3 border-t border-gray-200 px-4 py-3 dark:border-gray-700">
        {children}
      </div>
    </details>
  );
}
