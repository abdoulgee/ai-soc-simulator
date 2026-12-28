"""The available provider adapters. A new provider is added here and nowhere else."""

from collections.abc import Callable

from app.ai.provider import AiProvider, ProviderConfig, ProviderKind
from app.ai.providers.anthropic import AnthropicProvider
from app.ai.providers.openai_compatible import OpenAiCompatibleProvider

PROVIDERS: dict[ProviderKind, Callable[[ProviderConfig], AiProvider]] = {
    "anthropic": AnthropicProvider,
    "openai_compatible": OpenAiCompatibleProvider,
}


def create_provider(config: ProviderConfig) -> AiProvider:
    return PROVIDERS[config.kind](config)
