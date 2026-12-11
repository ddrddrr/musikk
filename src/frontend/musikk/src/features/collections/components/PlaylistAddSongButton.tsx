import { useAddSongToCollection } from "@/features/collections/api/mutations.ts";
import { CollectionDetailed } from "@/features/collections/types.ts";
import { ActionButtonSize } from "@/features/common/types.ts";
import { AttachmentObj } from "@/features/publications/types.ts";
import { SearchPopoverContent } from "@/features/search/SearchPopoverContent.tsx";
import { Button } from "@/features/ui/button.tsx";
import { Popover, PopoverTrigger } from "@/features/ui/popover.tsx";
import { IconTooltip } from "@/features/ui/tooltip.tsx";
import { ListPlus } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";

interface PlaylistAddSongButtonProps {
    playlist: CollectionDetailed;
    size: ActionButtonSize;
}

export function PlaylistAddSongButton({ playlist, size }: PlaylistAddSongButtonProps) {
    const [open, setOpen] = useState(false);
    const addSongMutation = useAddSongToCollection();

    const handleSelect = (item: AttachmentObj) => {
        if (item.kind !== "collectionSong") return;
        setOpen(false);

        const songUUID = item.song.uuid;
        // the "Add to Playlist" submenu never adds a song twice either
        if (playlist.songs.some((cs) => cs.song.uuid === songUUID)) {
            toast.info("Already in this playlist");
            return;
        }
        addSongMutation.mutate({ collectionUUID: playlist.uuid, songUUID });
    };

    return (
        <Popover open={open} onOpenChange={setOpen}>
            <IconTooltip label="Add Songs">
                <PopoverTrigger asChild>
                    <Button variant="muted" size={`icon-${size}`} aria-label="Add Songs">
                        <ListPlus />
                    </Button>
                </PopoverTrigger>
            </IconTooltip>
            <SearchPopoverContent type="song" songMode="card" onItemSelect={handleSelect} />
        </Popover>
    );
}
