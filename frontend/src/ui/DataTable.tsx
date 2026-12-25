import type { ReactNode } from "react";
import { type Async, AsyncView, EmptyState } from "./async";

export interface Column<T> {
  key: string;
  header: string;
  cell: (row: T) => ReactNode;
  /** Numbers line up on the right. */
  align?: "left" | "right";
}

interface DataTableProps<T> {
  /** Read out by screen readers, and shown above the table when `showCaption` is set. */
  caption: string;
  showCaption?: boolean;
  /** For screen readers, where a page has several tables with the same caption. */
  fullName?: string;
  columns: Column<T>[];
  rows: Async<T[]>;
  rowKey: (row: T) => string;
  empty: { title: string; text?: string };
}

/** A wide table scrolls inside its own box, so the page never scrolls sideways. */
export function DataTable<T>({
  caption,
  showCaption = false,
  fullName = caption,
  columns,
  rows,
  rowKey,
  empty,
}: DataTableProps<T>) {
  return (
    <AsyncView value={rows} isEmpty={(data) => data.length === 0} empty={<EmptyState {...empty} />} lines={5}>
      {(data) => (
        <div className="table-scroll" role="region" aria-label={fullName} tabIndex={0}>
          <table>
            <caption className={showCaption ? undefined : "sr-only"}>{caption}</caption>
            <thead>
              <tr>
                {columns.map((c) => (
                  <th key={c.key} scope="col" className={c.align === "right" ? "right" : undefined}>
                    {c.header}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {data.map((row) => (
                <tr key={rowKey(row)}>
                  {columns.map((c) => (
                    <td key={c.key} className={c.align === "right" ? "right" : undefined}>
                      {c.cell(row)}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </AsyncView>
  );
}
