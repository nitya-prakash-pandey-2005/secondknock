import type { ReactNode } from "react";
import { Link } from "wouter";
import { type Async, AsyncView, EmptyState } from "./async";

interface ItemListProps<T> {
  label: string;
  items: Async<T[]>;
  itemKey: (item: T) => string;
  title: (item: T) => ReactNode;
  detail?: (item: T) => ReactNode;
  /** Badges or a time on the right. */
  side?: (item: T) => ReactNode;
  /** With this, every row is a button. */
  onSelect?: (item: T) => void;
  /** With this, every row is a link, which can also be opened in a new tab. */
  href?: (item: T) => string;
  selectedKey?: string;
  empty: { title: string; text?: string; action?: ReactNode };
}

export function ItemList<T>(props: ItemListProps<T>) {
  const { label, items, itemKey, title, detail, side, onSelect, href, selectedKey, empty } = props;
  return (
    <AsyncView value={items} isEmpty={(data) => data.length === 0} empty={<EmptyState {...empty} />} lines={4}>
      {(data) => (
        <ul className="item-list" aria-label={label}>
          {data.map((item) => {
            const key = itemKey(item);
            const content = (
              <>
                <span className="item-text">
                  <span className="item-title">{title(item)}</span>
                  {detail && <span className="item-detail">{detail(item)}</span>}
                </span>
                {side && <span className="item-side">{side(item)}</span>}
              </>
            );
            return (
              <li key={key}>
                {href ? (
                  <Link
                    href={href(item)}
                    id={`row-${key}`}
                    className="item"
                    aria-current={key === selectedKey || undefined}
                  >
                    {content}
                  </Link>
                ) : onSelect ? (
                  <button
                    type="button"
                    className="item"
                    aria-current={key === selectedKey || undefined}
                    onClick={() => onSelect(item)}
                  >
                    {content}
                  </button>
                ) : (
                  <div className="item">{content}</div>
                )}
              </li>
            );
          })}
        </ul>
      )}
    </AsyncView>
  );
}
