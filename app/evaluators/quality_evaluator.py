from app.evaluators.rule_evaluator import evaluate_rules
from app.evaluators.ocr_evaluator import evaluate_ocr
from app.evaluators.vision_evaluator import VisionEvaluator
from app.schemas import EvaluationResult,Status
import time

class QualityEvaluator:
    def __init__(self,vision=None): self.vision=vision or VisionEvaluator()
    def evaluate(self,image_path,brief,expected_ratio=None):
        started=time.perf_counter()
        rule=evaluate_rules(image_path,expected_ratio); ocr=evaluate_ocr(image_path,brief); vision=self.vision.evaluate(image_path,brief)
        defects=[]; seen=set()
        for d in [*rule.get('defects',[]),*ocr.get('defects',[]),*vision.get('defects',[])]:
            key=(d.code,d.description,d.expected,d.actual)
            if key not in seen: seen.add(key); defects.append(d)
        checks={'rule':rule['status'],'ocr':ocr['status'],'vision':vision['status']}
        incomplete=any(v==Status.NOT_EVALUATED for v in checks.values())
        status=Status.FAIL if defects else Status.NEEDS_REVIEW if incomplete else Status.PASS
        return EvaluationResult(status=status,defects=defects,checks=checks,extracted_text=ocr.get('text',[]),evaluator_notes=rule.get('notes',[])+ocr.get('notes',[])+vision.get('notes',[]),width=rule.get('width'),height=rule.get('height'),aspect_ratio=rule.get('aspect_ratio'),latency_ms=round((time.perf_counter()-started)*1000),cost=vision.get('cost'))
