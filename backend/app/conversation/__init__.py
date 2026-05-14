from .store import ConversationStore

# 全局共享的会话存储单例
shared_store = ConversationStore()

__all__ = ["ConversationStore", "shared_store"]
