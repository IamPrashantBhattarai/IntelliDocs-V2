"""Fine-tuned BERT router: decides whether a query is text retrieval, image retrieval or chat."""
from functools import lru_cache

import torch
from transformers import AutoModelForSequenceClassification, AutoTokenizer

import config
from errors import NotConfiguredError

# Same label mapping as used during training
ID2LABEL = {0: "freewill", 1: "image_retrieval", 2: "text_retrieval"}


@lru_cache(maxsize=1)
def _load_router():
    if not config.ROUTER_MODEL_PATH.exists():
        raise NotConfiguredError(
            f"Router model not found at {config.ROUTER_MODEL_PATH}. "
            "Train it with research/router/train_router.py or set ROUTER_MODEL_PATH in backend/.env."
        )
    device = config.get_device()
    tokenizer = AutoTokenizer.from_pretrained(str(config.ROUTER_MODEL_PATH))
    model = AutoModelForSequenceClassification.from_pretrained(str(config.ROUTER_MODEL_PATH))
    model.to(device).eval()
    return tokenizer, model, device


def predict_category(text: str) -> str:
    tokenizer, model, device = _load_router()
    inputs = tokenizer(text, truncation=True, padding="max_length", max_length=128, return_tensors="pt")
    inputs = {key: value.to(device) for key, value in inputs.items()}
    with torch.no_grad():
        logits = model(**inputs).logits
    return ID2LABEL[torch.argmax(logits, dim=-1).item()]
