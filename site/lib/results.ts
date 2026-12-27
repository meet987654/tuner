import json from "../generated/results.json";
import type { Results } from "./types";

export const results = json as unknown as Results;
