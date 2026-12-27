"""Strict request models for the PassAudit API (Pydantic v2)."""
from __future__ import annotations

from typing import List, Optional, Union

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StrictBool,
    StrictFloat,
    StrictInt,
    StrictStr,
    model_validator,
)


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=False)


class PolicyInput(StrictModel):
    min: StrictInt = Field(..., ge=0, le=128)
    max: StrictInt = Field(..., ge=0, le=128)
    required: List[StrictStr] = Field(default_factory=list, max_length=4)
    r: StrictInt = Field(default=0, ge=0, le=10)
    bans: List[StrictStr] = Field(default_factory=list, max_length=32)
    alphabet_mode: StrictStr = "ascii95"
    custom_alphabet: Optional[StrictStr] = None
    speed: Union[StrictInt, StrictFloat] = Field(
        default=1_000_000_000, gt=0, allow_inf_nan=False
    )

    @model_validator(mode="after")
    def validate_policy(self) -> "PolicyInput":
        if self.min > self.max:
            raise ValueError("Độ dài tối thiểu phải nhỏ hơn hoặc bằng tối đa")

        if self.alphabet_mode not in {"ascii94", "ascii95", "custom"}:
            raise ValueError("alphabet_mode chỉ nhận ascii94, ascii95 hoặc custom")
        if len(self.required) != len(set(self.required)):
            raise ValueError("Danh sách lớp bắt buộc không được trùng")
        allowed = {"lower", "upper", "digit", "symbol"} if self.alphabet_mode != "custom" else {"custom"}
        if any(name not in allowed for name in self.required):
            choices = ", ".join(sorted(allowed))
            raise ValueError(f"Lớp bắt buộc không hợp lệ; các giá trị được phép: {choices}")

        if self.alphabet_mode == "custom":
            if not self.custom_alphabet:
                raise ValueError("Bảng chữ cái tùy chỉnh không được để trống")
            if len(self.custom_alphabet) > 512:
                raise ValueError("Bảng chữ cái tùy chỉnh tối đa 512 ký tự")
            if len(set(self.custom_alphabet)) != len(self.custom_alphabet):
                raise ValueError("Bảng chữ cái tùy chỉnh không được có ký tự trùng")
        elif self.custom_alphabet is not None:
            raise ValueError("Chỉ được gửi custom_alphabet khi alphabet_mode là custom")

        if any(not ban for ban in self.bans):
            raise ValueError("Chuỗi cấm không được để trống")
        if any(len(ban) > 20 for ban in self.bans):
            raise ValueError("Mỗi chuỗi cấm tối đa 20 ký tự")
        if len(set(self.bans)) != len(self.bans):
            raise ValueError("Danh sách chuỗi cấm không được trùng")
        return self


class CountRequest(PolicyInput):
    pass


class CompareRequest(StrictModel):
    a: PolicyInput
    b: PolicyInput


class SampleRequest(PolicyInput):
    pass


class PassphraseRequest(StrictModel):
    num_words: StrictInt = Field(default=6, ge=1, le=32)
    separator: StrictStr = Field(default="-", max_length=8)
    add_digit: StrictBool = False

    @model_validator(mode="after")
    def validate_separator(self) -> "PassphraseRequest":
        if any(ord(ch) < 32 for ch in self.separator):
            raise ValueError("Dấu phân cách không được chứa ký tự điều khiển")
        return self


class MarkovEstimateRequest(StrictModel):
    n_targets: StrictInt = Field(default=5, ge=1, le=20)
    n_samples: StrictInt = Field(default=1000, ge=2, le=10000)
    max_length: StrictInt = Field(default=32, ge=1, le=128)
    seed: Optional[StrictInt] = None


class PatternsRequest(StrictModel):
    pass


class PinsRequest(StrictModel):
    min_len: StrictInt = Field(default=4, ge=1, le=128)
    max_len: StrictInt = Field(default=6, ge=1, le=128)
    no_repeat: StrictBool = False
    no_adj_repeat: StrictBool = False
    no_sequential: StrictBool = False
    ban_years: StrictBool = False

    @model_validator(mode="after")
    def validate_lengths(self) -> "PinsRequest":
        if self.min_len > self.max_len:
            raise ValueError("Độ dài PIN tối thiểu phải nhỏ hơn hoặc bằng tối đa")
        return self
