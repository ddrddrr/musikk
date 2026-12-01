import { ChevronDown } from "lucide-react";
import { Link } from "react-router-dom";

import { ChatAttachmentsList } from "@/features/publications/components/chat/ChatAttachmentsList.tsx";
import { useChatDisplay } from "@/features/publications/hooks/useChatDisplay.ts";
import { Chat } from "@/features/publications/types.ts";
import { Button } from "@/features/ui/button.tsx";
import { Popover, PopoverContent, PopoverTrigger } from "@/features/ui/popover.tsx";
import { ScrollArea } from "@/features/ui/scroll-area.tsx";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/features/ui/tabs.tsx";
import { UserAvatar } from "@/features/user/components/UserAvatar.tsx";
import { UserIdentifier } from "@/features/user/components/UserIdentifier.tsx";

interface ChatHeaderProps {
    chat: Chat;
}

export function ChatHeader({ chat }: ChatHeaderProps) {
    const { otherMember, title, image } = useChatDisplay(chat);

    return (
        <div className="flex border-b-2 border-foreground bg-muted p-3">
            <Popover>
                <h2 className="min-w-0">
                    <PopoverTrigger asChild>
                        <Button
                            variant="ghost"
                            size="fit"
                            className="max-w-full gap-3 px-1 text-lg font-bold text-foreground"
                        >
                            <UserAvatar src={image} alt="" size="sm" />
                            <span className="truncate">{title}</span>
                            <ChevronDown className="size-4 shrink-0" />
                        </Button>
                    </PopoverTrigger>
                </h2>

                <PopoverContent align="start" className="w-64">
                    <Tabs defaultValue={chat.is_direct ? "info" : "members"}>
                        <TabsList className="w-full">
                            {chat.is_direct ? (
                                <TabsTrigger value="info">Info</TabsTrigger>
                            ) : (
                                <TabsTrigger value="members">Members</TabsTrigger>
                            )}
                            <TabsTrigger value="attachments">Attachments</TabsTrigger>
                        </TabsList>

                        {chat.is_direct && otherMember && (
                            <TabsContent value="info">
                                <div className="flex flex-col items-center gap-2 py-2">
                                    <UserAvatar
                                        src={otherMember.avatar}
                                        alt={otherMember.display_name}
                                        size="md"
                                    />
                                    <Button
                                        variant="link"
                                        size="fit"
                                        className="text-sm font-semibold"
                                        asChild
                                    >
                                        <Link to={`/users/${otherMember.uuid}`}>
                                            {otherMember.display_name}
                                        </Link>
                                    </Button>
                                    {otherMember.bio && (
                                        <div className="max-h-20 overflow-y-auto text-sm text-muted-foreground">
                                            <p className="whitespace-pre-wrap">{otherMember.bio}</p>
                                        </div>
                                    )}
                                </div>
                            </TabsContent>
                        )}

                        {!chat.is_direct && (
                            <TabsContent value="members">
                                {/*TODO: should scroll area be used more in general? eg in search/songs for collection etc
                                should this border variant be moved there?*/}
                                <div className={"rounded-sm border border-foreground"}>
                                    <ScrollArea className="max-h-48">
                                        <div className="flex flex-col gap-2 py-2">
                                            {chat.members.map((member) => (
                                                <UserIdentifier key={member.uuid} user={member} />
                                            ))}
                                        </div>
                                    </ScrollArea>
                                </div>
                            </TabsContent>
                        )}

                        <TabsContent value="attachments">
                            <ChatAttachmentsList chatUUID={chat.uuid} />
                        </TabsContent>
                    </Tabs>
                </PopoverContent>
            </Popover>
        </div>
    );
}
