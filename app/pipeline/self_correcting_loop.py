from datetime import datetime,timezone
from uuid import uuid4
from pathlib import Path
import hashlib
from app.database import connect,json_dump
from app.schemas import EvaluationResult,Status
from app.evaluators.quality_evaluator import QualityEvaluator
from app.correction.correction_engine import build_correction_prompt
from app.integrations.chatgpt_handoff import ChatGPTHandoffProvider
from app.config import MAX_CORRECTION_ATTEMPTS

def now():return datetime.now(timezone.utc).isoformat()
def rowdict(r):return dict(r) if r else None
class SelfCorrectingLoop:
 def __init__(self,evaluator=None,provider=None,max_attempts=MAX_CORRECTION_ATTEMPTS):self.evaluator=evaluator or QualityEvaluator();self.provider=provider or ChatGPTHandoffProvider();self.max_attempts=max_attempts
 def _evaluate(self,image_path,brief,expected_ratio):
  try:return self.evaluator.evaluate(image_path,brief,expected_ratio)
  except Exception as exc:return EvaluationResult(status=Status.NOT_EVALUATED,checks={'pipeline':Status.NOT_EVALUATED},evaluator_notes=[f"Evaluation failed safely: {type(exc).__name__}: {str(exc)[:200]}"])
 def _save_eval(self,run_id,attempt,path,result):
  with connect() as c:c.execute('INSERT INTO evaluations(run_id,attempt,image_path,status,result_json,created_at) VALUES(?,?,?,?,?,?)',(run_id,attempt,str(path),result.status.value,json_dump(result.model_dump(mode='json')),now()))
 def _handoff(self,run_id,case,defects,attempt):
  prompt=self.provider.create_handoff(run_id=run_id,test_id=case.test_id,asset_id=case.asset_id,request_id=case.request_id,artifact_url=case.image_url,brief=case.prompt,defects=defects,attempt=attempt)
  with connect() as c:
   c.execute('UPDATE runs SET correction_prompt=?,state=?,updated_at=? WHERE run_id=?',(prompt,'AWAITING_CORRECTION',now(),run_id))
   c.execute('INSERT INTO corrections(run_id,attempt,prompt,created_at) VALUES(?,?,?,?)',(run_id,attempt,prompt,now()))
  return prompt
 def start(self,case,image_path):
  rid=str(uuid4()); ts=now()
  with connect() as c:c.execute('INSERT INTO runs(run_id,test_id,state,created_at,updated_at,original_path,original_asset_id,original_request_id) VALUES(?,?,?,?,?,?,?,?)',(rid,case.test_id,'CREATED',ts,ts,str(image_path),case.asset_id,case.request_id))
  with connect() as c:c.execute('UPDATE runs SET state=?,updated_at=? WHERE run_id=?',('EVALUATING',now(),rid))
  result=self._evaluate(image_path,case.prompt,case.expected_aspect_ratio)
  state='COMPLETED' if result.status==Status.PASS else 'AWAITING_CORRECTION' if result.status==Status.FAIL else 'HUMAN_REVIEW'
  final=result.status.value if result.status==Status.PASS else None
  self._save_eval(rid,0,image_path,result)
  if state=='AWAITING_CORRECTION': self._handoff(rid,case,result.defects,1)
  else:
   with connect() as c:c.execute('UPDATE runs SET state=?,updated_at=?,final_status=? WHERE run_id=?',(state,now(),final,rid))
  return self.get_run(rid)
 def submit_corrected(self,run_id,path,new_asset_id=None,new_request_id=None):
  with connect() as c:
   run=c.execute('SELECT * FROM runs WHERE run_id=?',(run_id,)).fetchone()
   if not run:raise KeyError('Run not found')
   if run['state']!='AWAITING_CORRECTION':raise ValueError(f"Run is not awaiting correction ({run['state']})")
   digest=hashlib.sha256(Path(path).read_bytes()).hexdigest()
   prior=c.execute('SELECT corrected_path FROM corrections WHERE run_id=? AND corrected_path IS NOT NULL',(run_id,)).fetchall()
   if any(Path(x['corrected_path']).is_file() and hashlib.sha256(Path(x['corrected_path']).read_bytes()).hexdigest()==digest for x in prior):raise ValueError('This corrected image was already submitted for this run.')
   attempt=run['attempt_count']+1
   if attempt>self.max_attempts:raise ValueError('Maximum correction attempts reached')
   c.execute('UPDATE runs SET state=?,attempt_count=?,updated_at=? WHERE run_id=?',('CORRECTED_IMAGE_UPLOADED',attempt,now(),run_id))
   c.execute('UPDATE corrections SET corrected_path=?,new_asset_id=?,new_request_id=?,corrected_at=? WHERE run_id=? AND attempt=(SELECT MAX(attempt) FROM corrections WHERE run_id=?)',(str(path),new_asset_id,new_request_id,now(),run_id,run_id))
  with connect() as c:c.execute('UPDATE runs SET state=?,updated_at=? WHERE run_id=?',('RE_EVALUATING',now(),run_id))
  case_from=self.get_case_for_run(run_id); result=self._evaluate(path,case_from['prompt'],case_from['expected_aspect_ratio']); self._save_eval(run_id,attempt,path,result)
  before=self.evaluations(run_id)[-2]['result']; before_codes={d['code'] for d in before.get('defects',[])}; after_codes={d.code for d in result.defects}
  delta={'resolved':sorted(before_codes-after_codes),'remaining':sorted(before_codes&after_codes),'new':sorted(after_codes-before_codes)}
  if result.status==Status.PASS:state='COMPLETED';final='PASS'
  elif result.status==Status.FAIL and attempt<self.max_attempts:state='AWAITING_CORRECTION';final=None
  else:state='HUMAN_REVIEW';final='HUMAN_REVIEW'
  with connect() as c:c.execute('UPDATE runs SET state=?,updated_at=?,final_status=? WHERE run_id=?',(state,now(),final,run_id))
  if state=='AWAITING_CORRECTION':self._handoff(run_id,self._case_obj(case_from),result.defects,attempt+1)
  out=self.get_run(run_id);out['comparison']=delta;return out
 def _case_obj(self,d):
  from app.schemas import Case
  return Case(**d)
 def get_case_for_run(self,run_id):
  from app.services.dataset_service import find_case
  with connect() as c:r=c.execute('SELECT test_id FROM runs WHERE run_id=?',(run_id,)).fetchone()
  if not r:raise KeyError('Run not found')
  case=find_case(r['test_id']);return case.model_dump()
 def evaluations(self,run_id):
  with connect() as c: rows=c.execute('SELECT * FROM evaluations WHERE run_id=? ORDER BY attempt',(run_id,)).fetchall()
  return [{**dict(r),'result':__import__('json').loads(r['result_json'])} for r in rows]
 def get_run(self,run_id):
  with connect() as c:r=c.execute('SELECT * FROM runs WHERE run_id=?',(run_id,)).fetchone()
  if not r:raise KeyError('Run not found')
  d=dict(r);d['evaluations']=self.evaluations(run_id);return d
 def latest(self,limit=100):
  with connect() as c:return [dict(r) for r in c.execute('SELECT * FROM runs ORDER BY created_at DESC LIMIT ?',(limit,)).fetchall()]
