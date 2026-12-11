import { SearchParams } from "@/features/search/types.ts";

export const searchKeys = {
    base: ["search"] as const,
    result: (params: SearchParams) => [...searchKeys.base, params] as const,
};
