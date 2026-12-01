import { useUserUUID } from "@/features/auth/hooks/useUserUUID.ts";
import { Chat } from "@/features/publications/types.ts";

// a direct Chat has no title or image, we render the other person's initials and name instead
export function useChatDisplay(chat: Chat) {
    const currentUserUUID = useUserUUID();

    const otherMember = chat.is_direct
        ? chat.members.find((m) => m.uuid !== currentUserUUID)
        : undefined;

    return {
        otherMember,
        title: chat.is_direct ? (otherMember?.display_name ?? "") : chat.title,
        image: chat.is_direct ? otherMember?.avatar : chat.image,
    };
}
