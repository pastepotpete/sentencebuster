"""
detector.py
-----------
Open-source AI-text detector: desklib/ai-text-detector-v1.01, a fine-tuned
DeBERTa-v3-large that currently leads the RAID benchmark. Self-hosted,
so scoring is free after the one-time model download (~1.6GB, downloads
on first use and is cached by Hugging Face afterward).

Model card / reference usage:
https://huggingface.co/desklib/ai-text-detector-v1.01
"""

import torch
import torch.nn as nn
from transformers import AutoTokenizer, AutoConfig, AutoModel, PreTrainedModel

MODEL_NAME = "desklib/ai-text-detector-v1.01"
MAX_LEN = 768

_tokenizer = None
_model = None
_device = None


class DesklibAIDetectionModel(PreTrainedModel):
    config_class = AutoConfig

    def __init__(self, config):
        super().__init__(config)
        self.model = AutoModel.from_config(config)
        self.classifier = nn.Linear(config.hidden_size, 1)
        self.init_weights()

    def forward(self, input_ids, attention_mask=None, labels=None):
        outputs = self.model(input_ids, attention_mask=attention_mask)
        last_hidden_state = outputs[0]
        input_mask_expanded = attention_mask.unsqueeze(-1).expand(last_hidden_state.size()).float()
        sum_embeddings = torch.sum(last_hidden_state * input_mask_expanded, dim=1)
        sum_mask = torch.clamp(input_mask_expanded.sum(dim=1), min=1e-9)
        pooled_output = sum_embeddings / sum_mask
        logits = self.classifier(pooled_output)
        return {"logits": logits}


def _load():
    global _tokenizer, _model, _device
    if _model is None:
        _tokenizer = AutoTokenizer.from_pretrained(MODEL_NAME)
        _model = DesklibAIDetectionModel.from_pretrained(MODEL_NAME)
        _device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        _model.to(_device)
        _model.eval()
    return _tokenizer, _model, _device


def score_ai_likelihood(text: str, max_len: int = MAX_LEN) -> float:
    """
    Returns a 0-100 score: the model's estimated probability that `text`
    is AI-generated. Long documents get truncated to max_len tokens by
    the tokenizer -- fine for a single-document proof of concept, but
    worth chunking-and-averaging if this ever needs to handle long docs
    reliably.
    """
    tokenizer, model, device = _load()
    encoded = tokenizer(
        text,
        padding="max_length",
        truncation=True,
        max_length=max_len,
        return_tensors="pt",
    )
    input_ids = encoded["input_ids"].to(device)
    attention_mask = encoded["attention_mask"].to(device)

    with torch.no_grad():
        outputs = model(input_ids=input_ids, attention_mask=attention_mask)
        probability = torch.sigmoid(outputs["logits"]).item()

    return round(probability * 100, 1)
