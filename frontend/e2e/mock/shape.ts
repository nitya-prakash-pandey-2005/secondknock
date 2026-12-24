import { readFileSync } from "node:fs";
import path from "node:path";

/** The parts of JSON Schema that Pydantic uses for our models. */
export interface Schema {
  $ref?: string;
  type?: string;
  format?: string;
  enum?: string[];
  anyOf?: Schema[];
  items?: Schema;
  properties?: Record<string, Schema>;
  required?: string[];
  additionalProperties?: boolean | Schema;
  pattern?: string;
  maxLength?: number;
  minItems?: number;
  maxItems?: number;
  minimum?: number;
  maximum?: number;
}
interface Routes {
  models: Record<string, Schema>;
  errors: Record<string, number>;
}
export type Part = "desk" | "chat";

/** Made from the server's code by scripts/api-schema.py, where the command is. */
export const SCHEMA = JSON.parse(readFileSync(path.resolve("api-schema.json"), "utf8")) as Record<Part, Routes> & {
  words: Record<"timeline_kinds" | "handover_reasons" | "write_problems" | "call_outcomes", string[]>;
};

const FORMATS: Record<string, RegExp> = {
  uuid: /^[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}$/i,
  date: /^\d{4}-\d{2}-\d{2}$/,
  "date-time": /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d+)?(Z|[+-]\d{2}:\d{2})$/,
};

/** Everything in `value` that the server's model does not allow. An empty list means that it fits. */
export function shapeProblems(part: Part, model: string, value: unknown): string[] {
  return problems(part, { $ref: model }, value, "");
}

function problems(part: Part, schema: Schema, value: unknown, where: string): string[] {
  const at = where || "the whole";
  if (schema.$ref) {
    const model = SCHEMA[part].models[schema.$ref];
    return model ? problems(part, model, value, where) : [`${at}: the server has no model ${schema.$ref}`];
  }
  if (schema.anyOf) {
    const each = schema.anyOf.map((option) => problems(part, option, value, where));
    if (each.some((found) => found.length === 0)) return [];
    // With `null` as the other choice, only the first one can explain what is wrong.
    return value === null ? [`${at}: may not be null`] : (each[0] ?? []);
  }
  if (schema.enum)
    return schema.enum.includes(value as string)
      ? []
      : [`${at}: ${JSON.stringify(value)} is not one of ${schema.enum.join(", ")}`];
  switch (schema.type) {
    case "null":
      return value === null ? [] : [`${at}: not null`];
    case "boolean":
      return typeof value === "boolean" ? [] : [`${at}: not a boolean`];
    case "integer":
      if (!Number.isInteger(value)) return [`${at}: not an integer`];
      return inRange(schema, value as number) ? [] : [`${at}: out of range`];
    case "number":
      return typeof value === "number" && Number.isFinite(value) ? [] : [`${at}: not a number`];
    case "string":
      return text(schema, value, at);
    case "array": {
      if (!Array.isArray(value)) return [`${at}: not a list`];
      if (value.length < (schema.minItems ?? 0) || value.length > (schema.maxItems ?? Infinity))
        return [`${at}: wrong number of entries`];
      return value.flatMap((item, i) => problems(part, schema.items ?? {}, item, `${where}[${i}]`));
    }
    case "object":
      return fields(part, schema, value, where);
    default:
      return [];
  }
}

const inRange = ({ minimum = -Infinity, maximum = Infinity }: Schema, n: number) => n >= minimum && n <= maximum;

function text({ format, pattern, maxLength = Infinity }: Schema, value: unknown, at: string): string[] {
  if (typeof value !== "string") return [`${at}: not a text`];
  if (value.length > maxLength) return [`${at}: too long`];
  if (format && FORMATS[format] && !FORMATS[format].test(value)) return [`${at}: not a ${format}`];
  return pattern && !new RegExp(pattern).test(value) ? [`${at}: not in the right form`] : [];
}

/** An answer always has all its fields. In a request, the ones with a default may be left out. */
export const mustBeThere = ({ required, additionalProperties }: Schema, name: string) =>
  additionalProperties !== false || Boolean(required?.includes(name));

function fields(part: Part, schema: Schema, value: unknown, where: string): string[] {
  if (typeof value !== "object" || value === null || Array.isArray(value))
    return [`${where || "the whole"}: no object`];
  const given = value as Record<string, unknown>;
  const place = (name: string) => (where ? `${where}.${name}` : name);
  const others = schema.additionalProperties;
  if (!schema.properties)
    return typeof others === "object"
      ? Object.entries(given).flatMap(([name, inner]) => problems(part, others, inner, place(name)))
      : [];
  const known = Object.entries(schema.properties).flatMap(([name, inner]) => {
    if (given[name] !== undefined) return problems(part, inner, given[name], place(name));
    return mustBeThere(schema, name) ? [`${place(name)}: missing`] : [];
  });
  const unknown = Object.keys(given).filter((name) => !(name in (schema.properties ?? {})));
  return [...known, ...unknown.map((name) => `${place(name)}: the server has no such field`)];
}
