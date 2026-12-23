import { X } from "lucide-react";
import { Button } from "./Button";
import { SelectField, type Option } from "./fields";

export interface Filter {
  id: string;
  label: string;
  options: Option[];
}

interface FilterBarProps {
  label: string;
  filters: Filter[];
  /** Chosen value for each filter ID. A missing or empty value means "All". */
  values: Record<string, string>;
  onChange: (values: Record<string, string>) => void;
  /** For example "12 conversations". Announced when it changes. */
  summary?: string;
}

export function FilterBar({ label, filters, values, onChange, summary }: FilterBarProps) {
  const active = filters.some((f) => values[f.id]);
  return (
    <div className="filter-bar" role="group" aria-label={label}>
      {filters.map((f) => (
        <SelectField
          key={f.id}
          label={f.label}
          value={values[f.id] ?? ""}
          options={[{ value: "", label: "All" }, ...f.options]}
          onChange={(value) => onChange({ ...values, [f.id]: value })}
        />
      ))}
      {active && (
        <Button variant="ghost" icon={X} onClick={() => onChange({})}>
          Clear filters
        </Button>
      )}
      <p className="filter-summary" role="status">
        {summary}
      </p>
    </div>
  );
}
