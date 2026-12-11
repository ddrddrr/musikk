import { useState } from "react";
import { useDebounce } from "use-debounce";

import { EmptyState } from "@/features/common/EmptyState.tsx";
import { Spinner } from "@/features/ui/spinner.tsx";

import { QueryErrorBox } from "@/features/common/QueryErrorBox.tsx";
import { useSearchResults } from "@/features/search/api/queries.ts";
import { SearchType } from "@/features/search/types.ts";
import { Input } from "@/features/ui/input.tsx";

import { CollectionCard } from "@/features/collections/components/CollectionCard.tsx";
import { Collection } from "@/features/collections/types.ts";
import { AttachmentObj } from "@/features/publications/types.ts";
import { SongCard } from "@/features/songs/components/SongCard.tsx";
import { SongContainer } from "@/features/songs/components/SongContainer.tsx";
import { UserCard } from "@/features/user/components/UserCard.tsx";
import { BaseUser } from "@/features/user/types.ts";

const QUERY_TIMEOUT = 300; // ms

const SEARCH_TARGETS_BY_TYPE: Record<SearchType, string> = {
    song: "songs",
    album: "albums",
    playlist: "playlists",
    user: "users",
    artist: "artists",
};

interface SearchWindowProps {
    onItemSelect?: (obj: AttachmentObj) => void;
    songMode?: "container" | "card";
    type?: SearchType;
}

export function SearchWindow({ onItemSelect, songMode = "card", type }: SearchWindowProps) {
    const [query, setQuery] = useState("");
    const [debouncedQuery] = useDebounce(query, QUERY_TIMEOUT);

    const { isSuccess, error, data, refetch, isPlaceholderData } = useSearchResults({
        q: debouncedQuery,
        type,
    });
    const searchTargets = type
        ? SEARCH_TARGETS_BY_TYPE[type]
        : "songs, albums, artists, playlists, and users";

    const shouldShowResults = debouncedQuery.trim().length > 0 && isSuccess;

    const renderSongs = () => {
        if (!data?.songs?.length) return null;

        const containerClass =
            songMode === "card" ? "grid grid-cols-2 gap-2" : "flex flex-col gap-2";

        return (
            <div>
                <h3 className="mb-2 text-sm font-semibold">Songs</h3>
                <div className={containerClass}>
                    {data.songs.map((song) => {
                        return songMode === "container" ? (
                            <SongContainer
                                key={song.uuid}
                                collectionSong={song}
                                size="sm"
                                className={onItemSelect ? "cursor-pointer" : undefined}
                            />
                        ) : (
                            <SongCard
                                key={song.uuid}
                                collectionSong={song}
                                onClick={onItemSelect}
                                size="sm"
                            />
                        );
                    })}
                </div>
            </div>
        );
    };

    const renderCollections = (label: string, items: Collection[]) => {
        if (!items?.length) return null;

        return (
            <div>
                <h3 className="mb-2 text-sm font-semibold">{label}</h3>
                <div className="grid grid-cols-2 gap-2">
                    {items.map((collection) => (
                        <CollectionCard
                            key={collection.uuid}
                            collection={collection}
                            size="sm"
                            onClick={onItemSelect}
                        />
                    ))}
                </div>
            </div>
        );
    };

    const renderUsers = (label: string, items: BaseUser[]) => {
        if (!items?.length) return null;

        return (
            <div>
                <h3 className="mb-2 text-sm font-semibold">{label}</h3>
                <div className="grid grid-cols-2 gap-2">
                    {items.map((user) => (
                        <UserCard key={user.uuid} user={user} size="sm" onClick={onItemSelect} />
                    ))}
                </div>
            </div>
        );
    };

    return (
        <div className="flex w-full flex-col">
            <div className="flex-shrink-0">
                <Input
                    value={query}
                    onChange={(e) => setQuery(e.target.value)}
                    className="w-full"
                />
            </div>

            <div className="results-container min-h-[200px] flex-1 overflow-y-auto pt-4">
                {error && <QueryErrorBox message="Search failed" onRetry={() => void refetch()} />}

                {debouncedQuery.trim().length === 0 && !data && (
                    <EmptyState
                        variant="inline"
                        message={`Start typing to search ${searchTargets}`}
                    />
                )}

                {isPlaceholderData && (
                    <div className="flex items-center justify-center py-2">
                        <Spinner />
                    </div>
                )}

                {shouldShowResults && data && (
                    <div className="flex flex-col gap-4">
                        {renderSongs()}
                        {renderCollections("Albums", data.albums)}
                        {renderCollections("Playlists", data.playlists)}
                        {renderUsers("Artists", data.artists)}
                        {renderUsers("Users", data.users)}

                        {!data.songs?.length &&
                            !data.playlists?.length &&
                            !data.albums?.length &&
                            !data.artists?.length &&
                            !data.users?.length && (
                                <EmptyState
                                    variant="inline"
                                    message="No results found"
                                    className="py-2"
                                />
                            )}
                    </div>
                )}
            </div>
        </div>
    );
}
