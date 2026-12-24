from pathlib import Path
import pytest
import app.database as database
from app.pipeline.self_correcting_loop import SelfCorrectingLoop
from app.schemas import Case,EvaluationResult,Defect,Status

class SequenceEvaluator:
    def __init__(self,results):self.results=list(results)
    def evaluate(self,*args,**kwargs):return self.results.pop(0)
def failed(code='E02'):return EvaluationResult(status=Status.FAIL,defects=[Defect(code=code,description=code,severity='major',evidence='visible evidence',suggested_correction='fix')],checks={'rule':Status.FAIL,'ocr':Status.PASS,'vision':Status.PASS})
def passed():return EvaluationResult(status=Status.PASS,checks={'rule':Status.PASS,'ocr':Status.PASS,'vision':Status.PASS})
def make_case():return Case(test_id='T01_V1',prompt='Brand: Demo; CTA: Buy',asset_id='asset-old',request_id='req-old',image_url='https://dream.test/artifact/asset-old',expected_aspect_ratio='1:1')
def test_pass_does_not_generate_correction(tmp_path,monkeypatch):
 monkeypatch.setattr(database,'DB_PATH',tmp_path/'db.sqlite');database.init_db();img=tmp_path/'original.png';img.write_bytes(b'fake for injected evaluator')
 r=SelfCorrectingLoop(SequenceEvaluator([passed()])).start(make_case(),img)
 assert r['state']=='COMPLETED' and r['correction_prompt'] is None and r['attempt_count']==0

def test_state_persists_and_compares_before_after(tmp_path,monkeypatch):
 monkeypatch.setattr(database,'DB_PATH',tmp_path/'db.sqlite');database.init_db();a=tmp_path/'a.png';b=tmp_path/'b.png';a.write_bytes(b'a');b.write_bytes(b'b')
 loop=SelfCorrectingLoop(SequenceEvaluator([failed('E02'),passed()]))
 r=loop.start(make_case(),a);assert r['state']=='AWAITING_CORRECTION' and r['run_id'] in r['correction_prompt']
 out=loop.submit_corrected(r['run_id'],b,'asset-new','req-new')
 assert out['state']=='COMPLETED' and out['comparison']=={'resolved':['E02'],'remaining':[],'new':[]}
 assert loop.get_run(r['run_id'])['attempt_count']==1
 with pytest.raises(ValueError):loop.submit_corrected(r['run_id'],b)

def test_attempt_cap_routes_to_human_review(tmp_path,monkeypatch):
 monkeypatch.setattr(database,'DB_PATH',tmp_path/'db.sqlite');database.init_db();loop=SelfCorrectingLoop(SequenceEvaluator([failed('E02'),failed('E02'),failed('E03'),failed('E04')]),max_attempts=2)
 a=tmp_path/'a.png';a.write_bytes(b'a');r=loop.start(make_case(),a)
 for n in (1,2):
  p=tmp_path/f'{n}.png';p.write_bytes(bytes([n]));out=loop.submit_corrected(r['run_id'],p)
 assert out['state']=='HUMAN_REVIEW' and out['attempt_count']==2
 with pytest.raises(ValueError):loop.submit_corrected(r['run_id'],p)

def test_run_cannot_accept_duplicate_correction_after_state_changed(tmp_path,monkeypatch):
 monkeypatch.setattr(database,'DB_PATH',tmp_path/'db.sqlite');database.init_db();p=tmp_path/'a.png';p.write_bytes(b'a')
 loop=SelfCorrectingLoop(SequenceEvaluator([failed(),passed()]));r=loop.start(make_case(),p);loop.submit_corrected(r['run_id'],p)
 with pytest.raises(ValueError):loop.submit_corrected(r['run_id'],p)


def test_same_corrected_image_cannot_create_another_attempt(tmp_path,monkeypatch):
 monkeypatch.setattr(database,'DB_PATH',tmp_path/'db.sqlite');database.init_db()
 loop=SelfCorrectingLoop(SequenceEvaluator([failed('E02'),failed('E03'),failed('E04')]))
 original=tmp_path/'original.png';first=tmp_path/'first.png';second=tmp_path/'second.png'
 original.write_bytes(b'original');first.write_bytes(b'same corrected output');second.write_bytes(b'same corrected output')
 run=loop.start(make_case(),original);loop.submit_corrected(run['run_id'],first)
 with pytest.raises(ValueError,match='already submitted'):loop.submit_corrected(run['run_id'],second)
 assert loop.get_run(run['run_id'])['attempt_count']==1
