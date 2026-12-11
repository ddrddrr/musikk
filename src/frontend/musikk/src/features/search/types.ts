import { ApiOperations } from "@/api/types.ts";

type SearchQuery = ApiOperations["search_retrieve"]["parameters"]["query"];

export type SearchType = NonNullable<SearchQuery["type"]>;

export interface SearchParams {
    q: string;
    type?: SearchType;
}
