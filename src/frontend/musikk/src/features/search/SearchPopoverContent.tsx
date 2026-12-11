import { AttachmentObj } from "@/features/publications/types.ts";
import { SearchWindow } from "@/features/search/SearchWindow.tsx";
import { SearchType } from "@/features/search/types.ts";
import { PopoverContent } from "@/features/ui/popover.tsx";

interface SearchPopoverContentProps {
    onItemSelect?: (obj: AttachmentObj) => void;
    songMode?: "container" | "card";
    type?: SearchType;
}

export function SearchPopoverContent({ onItemSelect, songMode, type }: SearchPopoverContentProps) {
    return (
        <PopoverContent
            className="max-h-[500px] w-[350px] overflow-y-auto rounded-sm border bg-card p-0 shadow-lg"
            align="center"
        >
            <div className="p-4">
                <SearchWindow onItemSelect={onItemSelect} songMode={songMode} type={type} />
            </div>
        </PopoverContent>
    );
}
