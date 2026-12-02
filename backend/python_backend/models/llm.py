import os
from typing import Any, Optional
from config.settings import (
    OPENROUTER_API_KEY,
    OPENROUTER_MODEL_NAME,
    OPENROUTER_BASE_URL,
    LEGAL_ASSISTANT_MODELS,
    CONTRACT_ANALYZER_MODELS,
    CASE_PREDICTOR_MODELS,
)


class LLMResponse:
    """Standardized response container matching LangChain's response interface."""
    def __init__(self, content: str, model_used: str = "", truncated: bool = False):
        self.content = content
        self.model_used = model_used  # Actual model that handled the request
        self.truncated = truncated  # True if the model hit its output token limit

    def __str__(self) -> str:
        return self.content


class OpenRouterLLMWrapper:
    """
    OpenRouter LLM wrapper with priority fallback chain support.
    Tries models in order, skips any that return 404/402/429/500,
    and logs which model was actually used.
    """
    def __init__(
        self,
        models: list,
        temperature: float = 0.0,
        max_tokens: int = 2500,
    ):
        # Accept either a single model string or a priority list
        if isinstance(models, str):
            self.models = [models]
        else:
            self.models = models
        self.temperature = temperature
        self.max_tokens = max_tokens
        self._init_client()

    def _init_client(self):
        if not OPENROUTER_API_KEY:
            raise RuntimeError(
                "OPENROUTER_API_KEY is not set. Please add your key to backend/python_backend/.env"
            )
        from openai import OpenAI
        self.client = OpenAI(
            base_url=OPENROUTER_BASE_URL,
            api_key=OPENROUTER_API_KEY,
            timeout=180,
            max_retries=1,
        )

    def invoke(
        self,
        prompt: Any,
        max_tokens: Optional[int] = None,
        skip_models: int = 0,
        reasoning: bool = True,
    ) -> LLMResponse:
        """
        Tries each model in priority order.
        On 404/402/429/500 errors, gracefully moves to the next.
        Logs which model was actually used.

        max_tokens overrides the default output limit for this call.
        skip_models starts further down the chain (used when retrying a bad answer).
        reasoning=False turns off hidden "thinking", which counts towards max_tokens and
        can leave a structured JSON answer cut off.
        """
        prompt_text = prompt.to_string() if hasattr(prompt, "to_string") else str(prompt)

        last_error = None
        for model in self.models[skip_models:] or self.models:
            try:
                completion = self.client.chat.completions.create(
                    model=model,
                    temperature=self.temperature,
                    max_tokens=max_tokens or self.max_tokens,
                    messages=[{"role": "user", "content": prompt_text}],
                    extra_body=None if reasoning else {"reasoning": {"enabled": False}},
                )
                actual_model = getattr(completion, "model", model)
                choice = completion.choices[0]
                message = choice.message
                content = (message.content or "").strip()
                # If content is empty (e.g. reasoning model consumed all tokens into reasoning)
                if not content and reasoning and getattr(message, "reasoning", None):
                    content = message.reasoning.strip()

                if not content:
                    print(f"[LLM] Model '{model}' returned empty content, trying next in chain...")
                    continue

                print(f"[LLM] Model used: {actual_model}")
                return LLMResponse(
                    content=content,
                    model_used=actual_model,
                    truncated=choice.finish_reason == "length",
                )

            except Exception as e:
                err_str = str(e).lower()
                last_error = e

                # 404 = model rotated/unavailable on free tier
                # 402 = requires credits
                # 429 = rate limited upstream
                # 500/502/503/504 = temporary provider outage
                if any(k in err_str for k in ["404", "unavailable", "402", "credits", "429", "rate limit", "502", "503", "504", "overloaded"]):
                    print(f"[LLM] Model '{model}' temporary issue ({e}), falling back to next model...")
                    continue
                else:
                    print(f"[LLM] Model '{model}' encountered unexpected error: {e}, attempting next model...")
                    continue

        # All models in chain exhausted
        print(f"[LLM] All models in fallback chain exhausted. Last error: {last_error}")
        raise last_error or RuntimeError("All models returned empty content")



# Cache keyed by (tuple(models), temperature)
_llm_cache: dict = {}


def get_llm(
    model: Optional[str] = None,
    models: Optional[list] = None,
    temperature: float = 0.0,
) -> OpenRouterLLMWrapper:
    """
    Returns a cached OpenRouterLLMWrapper.
    - Pass `models` (list) for a fallback chain.
    - Pass `model` (str) for a single model.
    - Pass neither to use the global default.
    """
    if models is not None:
        resolved = models
    elif model is not None:
        resolved = [model]
    else:
        resolved = [OPENROUTER_MODEL_NAME]

    cache_key = (tuple(resolved), temperature)
    if cache_key not in _llm_cache:
        _llm_cache[cache_key] = OpenRouterLLMWrapper(models=resolved, temperature=temperature)
    return _llm_cache[cache_key]


def get_legal_assistant_llm(temperature: float = 0.0) -> OpenRouterLLMWrapper:
    """Returns LLM configured with the Legal Assistant model priority chain."""
    return get_llm(models=LEGAL_ASSISTANT_MODELS, temperature=temperature)


def get_contract_analyzer_llm(temperature: float = 0.0) -> OpenRouterLLMWrapper:
    """Returns LLM configured with the Contract Analyzer model priority chain."""
    return get_llm(models=CONTRACT_ANALYZER_MODELS, temperature=temperature)


def get_case_predictor_llm(temperature: float = 0.0) -> OpenRouterLLMWrapper:
    """Returns LLM configured with the Case Predictor model priority chain."""
    return get_llm(models=CASE_PREDICTOR_MODELS, temperature=temperature)


def invoke_llm(
    prompt: str,
    system_prompt: Optional[str] = None,
    model: Optional[str] = None,
    temperature: float = 0.0,
) -> str:
    """Direct helper to run a prompt via OpenRouter and return the string response."""
    llm = get_llm(model=model, temperature=temperature)
    full_prompt = f"{system_prompt}\n\n{prompt}" if system_prompt else prompt
    return llm.invoke(full_prompt).content
