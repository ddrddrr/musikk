import { api_client } from "@/api/axiosConf.ts";
import { ApiSchemas } from "@/api/types.ts";
import { Collection, CollectionSong } from "@/features/collections/types.ts";
import { SearchURLs } from "@/features/search/api/endpoints.ts";
import { searchKeys } from "@/features/search/api/queryKeys.ts";
import { SearchParams } from "@/features/search/types.ts";
import { BaseUser } from "@/features/user/types.ts";
import { keepPreviousData, useQuery } from "@tanstack/react-query";

interface SearchResults {
    songs: CollectionSong[];
    playlists: Collection[];
    albums: Collection[];
    users: BaseUser[];
    artists: BaseUser[];
}

async function performSearch(params: SearchParams): Promise<SearchResults> {
    const res = await api_client.get<ApiSchemas["SearchResults"]>(SearchURLs.searchMain, {
        params,
    });
    const { songs, playlists, albums, users, artists } = res.data;

    return {
        songs: songs.map((song) => ({ ...song, kind: "collectionSong" as const })),
        playlists: playlists.map((playlist) => ({ ...playlist, kind: "collection" as const })),
        albums: albums.map((album) => ({ ...album, kind: "collection" as const })),
        users: users.map((user) => ({ ...user, kind: "user" as const })),
        artists: artists.map((artist) => ({ ...artist, kind: "user" as const })),
    };
}

export function useSearchResults(params: SearchParams) {
    return useQuery({
        queryKey: searchKeys.result(params),
        queryFn: () => performSearch(params),
        enabled: !!params.q.trim(),
        placeholderData: keepPreviousData,
    });
}
