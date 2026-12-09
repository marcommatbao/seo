"""Separate saved-set and custom scan bounds. Commas remain the input separator."""
from pydantic import BaseModel, ConfigDict, field_validator

MAX_SCAN_PROMPTS = 15
MAX_SAVED_PROMPTS = 50
MAX_PROMPT_LENGTH = 2000


def validate_scan_prompts(prompts: list[str]) -> list[str]:
    if len(prompts) > MAX_SCAN_PROMPTS:
        raise ValueError("At most 15 custom prompts are allowed")
    return validate_prompt_lengths(prompts)


def validate_prompt_lengths(prompts: list[str]) -> list[str]:
    if any(not p.strip() or len(p) > MAX_PROMPT_LENGTH for p in prompts):
        raise ValueError("Each prompt must contain 1–2000 characters")
    return prompts


class SavedPromptSetCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str
    prompts: list[str]

    @field_validator("name")
    @classmethod
    def valid_name(cls, value):
        value = value.strip()
        if not value or len(value) > 100 or any(ord(c) < 32 for c in value):
            raise ValueError("Name must contain 1–100 characters on one line")
        return value

    @field_validator("prompts")
    @classmethod
    def valid_prompts(cls, value):
        validate_prompt_lengths(value)
        if not 1 <= len(value) <= MAX_SAVED_PROMPTS or any("," in p or "\n" in p or "\r" in p for p in value):
            raise ValueError("Supply 1–50 prompts without comma or newline separators")
        return [p.strip() for p in value]
