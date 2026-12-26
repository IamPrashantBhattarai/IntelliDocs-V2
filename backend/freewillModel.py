"""Groq LLM access, shared by general chat and document question answering."""
from functools import lru_cache

from langchain_core.messages import HumanMessage
from langchain_groq import ChatGroq

import config
from errors import NotConfiguredError, UpstreamError


@lru_cache(maxsize=1)
def get_llm() -> ChatGroq:
    if not config.GROQ_API_KEY:
        raise NotConfiguredError(
            "Chat needs a Groq key. Add GROQ_API_KEY to backend/.env "
            "(free at https://console.groq.com/keys) and restart the backend."
        )
    return ChatGroq(
        temperature=0.1, model_name=config.GROQ_MODEL, groq_api_key=config.GROQ_API_KEY, timeout=60
    )


def chat_with_groq(prompt: str) -> str:
    """Send one prompt to the LLM and return its reply. Raises AppError on failure."""
    llm = get_llm()
    try:
        return llm.invoke([HumanMessage(content=prompt)]).content
    except Exception as e:
        raise UpstreamError(f"The language model ({config.GROQ_MODEL}) failed: {e}") from e
