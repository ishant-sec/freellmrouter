"""Registry of 14 Free-Tier OpenAI-Compatible LLM Providers."""

from dataclasses import dataclass
from typing import Dict, List


@dataclass(frozen=True)
class ProviderConfig:
    id: str
    name: str
    base_url: str
    default_model: str
    env_var: str
    requires_key: bool = True
    priority: int = 10
    fallback_models: tuple[str, ...] = ()
    monthly_token_limit: int = 6_000_000


PROVIDERS: Dict[str, ProviderConfig] = {
    "groq": ProviderConfig(
        id="groq",
        name="Groq",
        base_url="https://api.groq.com/openai/v1",
        default_model="openai/gpt-oss-120b",
        env_var="GROQ_API_KEY",
        priority=1,
        fallback_models=("openai/gpt-oss-20b", "qwen/qwen3.8-27b", "llama-3.1-8b-instant"),
    ),
    "cerebras": ProviderConfig(
        id="cerebras",
        name="Cerebras",
        base_url="https://api.cerebras.ai/v1",
        default_model="llama-3.3-70b",
        env_var="CEREBRAS_API_KEY",
        priority=2,
    ),
    "gemini": ProviderConfig(
        id="gemini",
        name="Google Gemini",
        base_url="https://generativelanguage.googleapis.com/v1beta/openai",
        default_model="gemini-2.5-flash",
        env_var="GEMINI_API_KEY",
        priority=3,
    ),
    "sambanova": ProviderConfig(
        id="sambanova",
        name="SambaNova",
        base_url="https://api.sambanova.ai/v1",
        default_model="Meta-Llama-3.3-70B-Instruct",
        env_var="SAMBANOVA_API_KEY",
        priority=4,
    ),
    "cohere": ProviderConfig(
        id="cohere",
        name="Cohere",
        base_url="https://api.cohere.ai/compatibility/v1",
        default_model="command-r-plus",
        env_var="COHERE_API_KEY",
        priority=5,
    ),
    "openrouter": ProviderConfig(
        id="openrouter",
        name="OpenRouter (:free)",
        base_url="https://openrouter.ai/api/v1",
        default_model="meta-llama/llama-3.3-70b-instruct:free",
        env_var="OPENROUTER_API_KEY",
        priority=6,
    ),
    "github": ProviderConfig(
        id="github",
        name="GitHub Models",
        base_url="https://models.inference.ai.azure.com",
        default_model="gpt-4o-mini",
        env_var="GITHUB_TOKEN",
        priority=7,
    ),
    "nvidia": ProviderConfig(
        id="nvidia",
        name="NVIDIA NIM",
        base_url="https://integrate.api.nvidia.com/v1",
        default_model="meta/llama-3.1-70b-instruct",
        env_var="NVIDIA_API_KEY",
        priority=8,
    ),
    "huggingface": ProviderConfig(
        id="huggingface",
        name="HuggingFace Router",
        base_url="https://router.huggingface.co/v1",
        default_model="Qwen/Qwen2.5-72B-Instruct",
        env_var="HF_TOKEN",
        priority=9,
    ),
    "mistral": ProviderConfig(
        id="mistral",
        name="Mistral",
        base_url="https://api.mistral.ai/v1",
        default_model="mistral-small-latest",
        env_var="MISTRAL_API_KEY",
        priority=10,
    ),
    "together": ProviderConfig(
        id="together",
        name="Together AI",
        base_url="https://api.together.xyz/v1",
        default_model="meta-llama/Llama-3.3-70B-Instruct-Turbo-Free",
        env_var="TOGETHER_API_KEY",
        priority=11,
    ),
    "deepseek": ProviderConfig(
        id="deepseek",
        name="DeepSeek",
        base_url="https://api.deepseek.com/v1",
        default_model="deepseek-chat",
        env_var="DEEPSEEK_API_KEY",
        priority=12,
    ),
    "cloudflare": ProviderConfig(
        id="cloudflare",
        name="Cloudflare Workers AI",
        base_url="https://api.cloudflare.com/client/v4/accounts/ACCOUNT_ID/ai/v1",
        default_model="@cf/meta/llama-3.1-8b-instruct",
        env_var="CLOUDFLARE_API_TOKEN",
        priority=13,
    ),
    "ollama": ProviderConfig(
        id="ollama",
        name="Ollama (Local)",
        base_url="http://127.0.0.1:11434/v1",
        default_model="llama3.2",
        env_var="OLLAMA_API_KEY",
        requires_key=False,
        priority=99,
    ),
}


def ordered_providers() -> List[ProviderConfig]:
    return sorted(PROVIDERS.values(), key=lambda p: p.priority)
