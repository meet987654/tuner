/** Shape of generated/results.json. Written by scripts/build-data.ts, never by hand. */

export type Mode = "strict" | "soundAlike" | "judged";
export type Condition = "clean" | "phone";
export type TypeKey = "amounts" | "phones" | "pins" | "ids";

export interface Score {
  hits: number;
  total: number;
  pct: number;
  /** 95% Wilson interval, percent. */
  low: number;
  high: number;
}

export type ModeScores = Record<Mode, Score>;

export interface ConditionResult {
  main: ModeScores;
  byType: Record<TypeKey, ModeScores>;
}

export interface HinglishSystem {
  id: string;
  /** Name used in SUMMARY.md tables. */
  source: string;
  label: string;
  hosting: "hosted" | "open";
  version: string;
  results: Record<Condition, ConditionResult>;
}

export interface Difference {
  points: number;
  low: number;
  high: number;
  /** True when the 95% interval excludes zero. */
  clear: boolean;
}

export interface Pair {
  a: string;
  b: string;
  differences: Record<Mode, Difference>;
}

export interface HindiRow {
  system: string;
  werNorm: number;
  low: number;
  high: number;
  cerNorm: number;
}

export interface Results {
  hinglish: {
    types: { key: TypeKey; count: number }[];
    total: number;
    systems: HinglishSystem[];
    pairs: Record<Condition, Pair[]>;
  };
  hindi: {
    clean: (HindiRow & { language: string; werRaw: number; latency: string })[];
    g711: HindiRow[];
  };
}
