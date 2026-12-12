"""Multi-provider AI engine for RAILSETU AI.

Modules:
- types: normalized message, tool call and response structures
- providers: Gemini, Cloudflare Workers AI and OpenRouter adapters
- orchestrator: intelligent provider selection, fallback and health
- intent: intent detection and entity extraction
- conversation: conversation memory and context-window management
"""
from app.services.ai.types import (
    AIProviderError,
    AIResponse,
    AIErrorKind,
    ToolCall,
)
from app.services.ai.providers import build_providers, AIProvider
from app.services.ai.orchestrator import AIOrchestrator, get_orchestrator
from app.services.ai.intent import Intent, IntentDetector, detect_intent
from app.services.ai.conversation import ConversationStore, get_conversation_store

__all__ = [
    "AIProviderError",
    "AIResponse",
    "AIErrorKind",
    "ToolCall",
    "AIProvider",
    "build_providers",
    "AIOrchestrator",
    "get_orchestrator",
    "Intent",
    "IntentDetector",
    "detect_intent",
    "ConversationStore",
    "get_conversation_store",
]
