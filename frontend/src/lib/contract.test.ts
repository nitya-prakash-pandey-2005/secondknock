// @vitest-environment node
import path from "node:path";
import ts from "typescript";
import { describe, expect, it } from "vitest";
import { mustBeThere, type Part, type Schema, SCHEMA, shapeProblems } from "../../e2e/mock/shape";
import { busyDesk, manyRuns } from "../../e2e/mock/busy";
import { brands, conversations, hostile, metrics, noMetrics, overviewOf, runs, summaryOf } from "../../e2e/mock/data";
import { CALL_OUTCOMES, ERROR_CODES, EVENTS, HANDOVERS } from "./labels";

/** The name in contract.ts, and the name of the server's model. All types inside are compared too. */
const PAIRS: [part: Part, type: string, model: string][] = [
  ["desk", "Me", "Me"],
  ["desk", "ConversationPage", "ConversationPage"],
  ["desk", "Detail", "Detail"],
  ["desk", "Overview", "Overview"],
  ["desk", "Metrics", "Metrics"],
  ["desk", "Quality", "Quality"],
  ["desk", "BrandList", "BrandList"],
  ["desk", "Credentials", "Credentials"],
  ["desk", "Seen", "Seen"],
  ["desk", "PersonMessage", "PersonMessage"],
  ["desk", "BrandSettings", "BrandSettings"],
  ["desk", "Choices", "Choices"],
  ["desk", "PersonAction", "PersonAction"],
  ["desk", "PhoneNumber", "PhoneNumber"],
  ["desk", "Story", "Story"],
  ["chat", "Chat", "Chat"],
  ["chat", "NewChat", "NewChat"],
  ["chat", "NewMessage", "NewMessage"],
  ["chat", "CallStep", "CallStep"],
  ["chat", "AnswerCall", "AnswerCall"],
  ["chat", "EndCall", "EndCall"],
  ["chat", "TelegramDoor", "TelegramDoor"],
  ["chat", "WhatsAppDoor", "WhatsAppDoor"],
];

/** Both sides are written down in this form. A field that may be left out ends with "?". */
type Shape = string | { list: Shape } | { either: Shape[] } | { [field: string]: Shape };

function either(options: Shape[]): Shape {
  const flat = options.flatMap((o) => (typeof o === "object" && "either" in o ? (o.either as Shape[]) : [o]));
  const unique = new Map(flat.map((o) => [JSON.stringify(o), o]));
  const sorted = [...unique].sort(([a], [b]) => (a < b ? -1 : 1)).map(([, shape]) => shape);
  return sorted.length === 1 ? (sorted[0] as Shape) : { either: sorted };
}

function ofServer(part: Part, schema: Schema): Shape {
  const go = (inner: Schema) => ofServer(part, inner);
  if (schema.$ref) return go(SCHEMA[part].models[schema.$ref] as Schema);
  if (schema.enum) return either(schema.enum.map((value) => JSON.stringify(value)));
  if (schema.anyOf) return either(schema.anyOf.map(go));
  if (schema.type === "array") return { list: go(schema.items as Schema) };
  if (schema.type === "integer") return "number";
  if (schema.properties) {
    const fields = Object.entries(schema.properties);
    return Object.fromEntries(
      fields.map(([name, inner]) => [mustBeThere(schema, name) ? name : `${name}?`, go(inner)]),
    );
  }
  if (typeof schema.additionalProperties === "object") return { "*": go(schema.additionalProperties) };
  if (schema.type === "object") return { "*": "unknown" };
  if (typeof schema.type === "string") return schema.type;
  throw new Error(`This test cannot read ${JSON.stringify(schema)}`);
}

const FILE = path.resolve("src/lib/contract.ts");
const program = ts.createProgram([FILE], { strict: true, target: ts.ScriptTarget.ES2022, types: [] });
const checker = program.getTypeChecker();
const source = program.getSourceFile(FILE) as ts.SourceFile;

function ofPage(type: ts.Type): Shape {
  if (type.flags & ts.TypeFlags.Boolean) return "boolean";
  if (type.isUnion()) return either(type.types.filter((t) => !(t.flags & ts.TypeFlags.Undefined)).map(ofPage));
  if (type.isStringLiteral()) return JSON.stringify(type.value);
  if (checker.isArrayType(type)) return { list: ofPage(checker.getTypeArguments(type as ts.TypeReference)[0]!) };
  if (type.flags & (ts.TypeFlags.Object | ts.TypeFlags.Intersection)) {
    const open = checker.getIndexInfoOfType(type, ts.IndexKind.String);
    if (open) return { "*": ofPage(open.type) };
    return Object.fromEntries(
      checker.getPropertiesOfType(type).map((field) => {
        const isOptional = field.flags & ts.SymbolFlags.Optional;
        return [isOptional ? `${field.name}?` : field.name, ofPage(checker.getTypeOfSymbol(field))];
      }),
    );
  }
  // `boolean | null` arrives here in three parts.
  if (type.flags & ts.TypeFlags.BooleanLiteral) return "boolean";
  return checker.typeToString(type);
}

function pageType(name: string): ts.Type {
  const found = checker.getExportsOfModule(checker.getSymbolAtLocation(source)!).find((s) => s.name === name);
  if (!found) throw new Error(`contract.ts has no type ${name}`);
  return checker.getDeclaredTypeOfSymbol(found);
}

describe("our types are the server's models", () => {
  it.each(PAIRS)("%s: %s", (part, type, model) => {
    expect(ofPage(pageType(type))).toEqual(ofServer(part, { $ref: model }));
  });

  it("leaves out no model of the server", () => {
    const seen = new Set<string>();
    const visit = (part: Part, schema: unknown) => {
      if (!schema || typeof schema !== "object") return;
      const ref = (schema as Schema).$ref;
      if (typeof ref === "string" && !seen.has(`${part} ${ref}`)) {
        seen.add(`${part} ${ref}`);
        visit(part, SCHEMA[part].models[ref]);
      }
      for (const inner of Object.values(schema)) visit(part, inner);
    };
    for (const [part, , model] of PAIRS) visit(part, { $ref: model });
    const all = (["desk", "chat"] as const).flatMap((p) => Object.keys(SCHEMA[p].models).map((m) => `${p} ${m}`));
    expect([...seen].sort()).toEqual(all.sort());
  });
});

describe("the examples of the browser tests could come from the server", () => {
  it.each([...conversations(), hostile(), ...busyDesk().conversations.slice(0, 3)].map((c) => [c.awb, c]))(
    "conversation %s",
    (_, detail) => {
      expect(shapeProblems("desk", "Detail", detail)).toEqual([]);
      expect(shapeProblems("desk", "Summary", summaryOf(detail))).toEqual([]);
    },
  );
  it.each([
    ["Overview", overviewOf(conversations())],
    ["Overview", overviewOf([])],
    ["Overview", busyDesk().overview],
    ["Metrics", metrics()],
    ["Metrics", noMetrics()],
    ["Quality", { items: runs() }],
    ["Quality", { items: manyRuns() }],
    ["BrandList", { items: brands() }],
  ])("%s", (model, value) => expect(shapeProblems("desk", model, value)).toEqual([]));

  it("and a wrong one is noticed", () => {
    const [good] = brands();
    const wrong = { ...good, extra: 1, tone: "loud", name: undefined, max_reschedules: 1.5, id: "x" };
    expect(shapeProblems("desk", "BrandView", wrong)).toEqual([
      "id: not a uuid",
      "name: missing",
      'tone: "loud" is not one of warm, neutral',
      "max_reschedules: not an integer",
      "extra: the server has no such field",
    ]);
  });
});

describe("the server's own words", () => {
  const { timeline_kinds, handover_reasons, write_problems, call_outcomes } = SCHEMA.words;
  it.each(timeline_kinds)("timeline: %s has a label", (kind) => expect(EVENTS).toHaveProperty(kind));
  it.each(handover_reasons)("handover: %s has a label", (reason) => expect(HANDOVERS).toHaveProperty(reason));
  it.each(write_problems)("courier problem: %s has a label", (code) => expect(ERROR_CODES).toHaveProperty(code));
  it.each(call_outcomes)("end of a call: %s has a label", (outcome) => expect(CALL_OUTCOMES).toHaveProperty(outcome));
  it("are really there", () => {
    expect(timeline_kinds).toContain("call_ended");
    expect(call_outcomes).toContain("declined");
    expect(timeline_kinds).toContain("write_settled");
    expect(timeline_kinds).toContain("taken_over");
    expect(handover_reasons).toContain("courier_unclear");
    expect(write_problems).toContain("NO_ANSWER");
  });
});
