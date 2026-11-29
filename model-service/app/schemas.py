from typing import Literal

from pydantic import BaseModel, Field, PrivateAttr, model_validator

from app.language.purposes import CATALOG

# Allowed purpose values come from app/language/purposes.json (덕민님's classification plan).
Purpose = Literal[CATALOG.ids]  # type: ignore[valid-type]

# How an answer was produced, so Spring can mark the event for user review.
#   NO_SPEECH               nothing was said (empty transcript)
#   SUMMARY_FROM_TRANSCRIPT the LLM summary had no word the visitor said; the transcript is used
#   RULES_FALLBACK          the LLM failed or is not loaded; keyword rules decided
Flag = Literal["NO_SPEECH", "SUMMARY_FROM_TRANSCRIPT", "RULES_FALLBACK"]


def _check_subtype(model):
    allowed = CATALOG.subtypes(model.purpose)
    if model.subtype is not None and model.subtype not in allowed:
        raise ValueError(f"subtype {model.subtype!r} is not valid for {model.purpose}")
    return model


class Detection(BaseModel):
    label: Literal["person", "package", "animal"]
    confidence: float = Field(ge=0, le=1)
    # Where it is (x1, y1, x2, y2 as ratios of the image), for the door-zone/usual-photo filter.
    # Private: not part of the API response.
    _box: tuple[float, float, float, float] | None = PrivateAttr(default=None)

    @property
    def box(self) -> tuple[float, float, float, float] | None:
        return self._box

    def at(self, box) -> "Detection":
        self._box = tuple(float(v) for v in box)
        return self


class DetectResponse(BaseModel):
    detections: list[Detection]
    # LOW_VISIBILITY: the frame shows (almost) nothing — covered lens or unlit hallway.
    flags: list[Literal["LOW_VISIBILITY"]] = Field(default_factory=list)


class BaselineResponse(BaseModel):
    photos: int  # usual photos registered
    packages: int  # packages remembered across them
    zone: list[list[float]]  # door zone polygon (ratios); empty = whole image


class TranscribeResponse(BaseModel):
    transcript: str


class AnalyzeRequest(BaseModel):
    transcript: str


class Analysis(BaseModel):
    summary: str
    purpose: Purpose
    subtype: str | None = None  # only for purposes that have subtypes (DELIVERY)
    flags: list[Flag] = Field(default_factory=list)

    @model_validator(mode="after")
    def _subtype_belongs_to_purpose(self):
        return _check_subtype(self)


class AudioProcessResponse(BaseModel):
    transcript: str
    purpose: Purpose
    subtype: str | None = None
    summary: str
    flags: list[Flag] = Field(default_factory=list)

    @model_validator(mode="after")
    def _subtype_belongs_to_purpose(self):
        return _check_subtype(self)
