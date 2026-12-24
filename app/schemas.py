from enum import Enum
from typing import Any
from pydantic import BaseModel, Field
class Status(str, Enum): PASS="PASS"; FAIL="FAIL"; NEEDS_REVIEW="NEEDS_REVIEW"; NOT_EVALUATED="NOT_EVALUATED"
class PipelineState(str, Enum): CREATED="CREATED"; EVALUATING="EVALUATING"; PASS="PASS"; FAIL="FAIL"; CORRECTION_GENERATED="CORRECTION_GENERATED"; AWAITING_CORRECTION="AWAITING_CORRECTION"; CORRECTED_IMAGE_UPLOADED="CORRECTED_IMAGE_UPLOADED"; RE_EVALUATING="RE_EVALUATING"; HUMAN_REVIEW="HUMAN_REVIEW"; COMPLETED="COMPLETED"
class Defect(BaseModel): code:str; description:str; severity:str="medium"; evidence:str=""; expected:str=""; actual:str=""; suggested_correction:str=""; source:str="rule"
class EvaluationResult(BaseModel): status:Status; defects:list[Defect]=Field(default_factory=list); checks:dict[str,Status]=Field(default_factory=dict); extracted_text:list[str]=Field(default_factory=list); evaluator_notes:list[str]=Field(default_factory=list); width:int|None=None; height:int|None=None; aspect_ratio:float|None=None; latency_ms:int|None=None; cost:float|None=None
class Case(BaseModel): test_id:str; prompt:str=""; request_id:str|None=None; asset_id:str|None=None; image_url:str|None=None; render_status:str=""; expected_aspect_ratio:str|None=None; actual_aspect_ratio:str|None=None; source_row:dict[str,Any]=Field(default_factory=dict)

class ReviewDecision(BaseModel): decision:str
