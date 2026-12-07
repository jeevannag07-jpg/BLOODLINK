import type { ReactNode } from "react";

export interface DataTableColumn<T> {
  key: string;
  header: string;
  align?: "left" | "right";
  className?: string;
  render: (row: T) => ReactNode;
}

export interface DataTableProps<T> {
  columns: DataTableColumn<T>[];
  rows: T[];
  getRowKey: (row: T) => string | number;
  onRowClick?: (row: T) => void;
  isRowSelected?: (row: T) => boolean;
  renderMobileRow?: (row: T) => ReactNode;
  headerBar?: ReactNode;
  caption?: string;
}

export function DataTable<T>({
  columns,
  rows,
  getRowKey,
  onRowClick,
  isRowSelected,
  renderMobileRow,
  headerBar,
  caption,
}: DataTableProps<T>) {
  return (
    <div className="bg-surface border border-outline rounded overflow-hidden">
      {headerBar ? (
        <div className="px-gutter-md py-gutter-sm bg-surface-container-low border-b border-outline">
          {headerBar}
        </div>
      ) : null}

      <div className={renderMobileRow ? "hidden md:block overflow-x-auto" : "overflow-x-auto"}>
        <table className="w-full text-left border-collapse">
          {caption ? <caption className="sr-only">{caption}</caption> : null}
          <thead className="bg-surface-container-low border-b border-outline">
            <tr>
              {columns.map((col) => (
                <th
                  key={col.key}
                  scope="col"
                  className={[
                    "px-gutter-sm py-gutter-sm text-secondary-text-on-bg whitespace-nowrap font-label text-label-md uppercase",
                    col.align === "right" ? "text-right" : "text-left",
                    col.className ?? "",
                  ]
                    .filter(Boolean)
                    .join(" ")}
                >
                  {col.header}
                </th>
              ))}
            </tr>
          </thead>
          <tbody className="divide-y divide-outline">
            {rows.map((row) => {
              const selected = isRowSelected ? isRowSelected(row) : false;
              return (
                <tr
                  key={getRowKey(row)}
                  onClick={onRowClick ? () => onRowClick(row) : undefined}
                  className={[
                    "transition-colors duration-state-change",
                    onRowClick ? "cursor-pointer hover:bg-surface-container-low" : "hover:bg-surface-container-low",
                    selected ? "bg-primary-container/40" : "",
                  ]
                    .filter(Boolean)
                    .join(" ")}
                >
                  {columns.map((col) => (
                    <td
                      key={col.key}
                      className={[
                        "px-gutter-sm py-gutter-md",
                        col.align === "right" ? "text-right" : "text-left",
                        col.className ?? "",
                      ]
                        .filter(Boolean)
                        .join(" ")}
                    >
                      {col.render(row)}
                    </td>
                  ))}
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>

      {renderMobileRow ? (
        <div className="md:hidden divide-y divide-outline">
          {rows.map((row) => (
            <div key={getRowKey(row)}>{renderMobileRow(row)}</div>
          ))}
        </div>
      ) : null}
    </div>
  );
}
