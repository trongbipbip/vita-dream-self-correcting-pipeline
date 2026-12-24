import json
from collections import Counter
from pathlib import Path
import pandas as pd
from app.database import connect
from app.config import ROOT

def benchmark():
 wait_by_run={}
 with connect() as c:
  runs=[dict(r) for r in c.execute('SELECT * FROM runs').fetchall()]
  evaluations=[dict(r) for r in c.execute('SELECT e.*,r.test_id,r.attempt_count,r.state,r.final_status FROM evaluations e JOIN runs r USING(run_id)').fetchall()]
  corrections=[dict(r) for r in c.execute('SELECT * FROM corrections').fetchall()]
  for cor in corrections:
   if cor.get('corrected_at'):
    from datetime import datetime
    try: wait_by_run.setdefault(cor['run_id'],[]).append((datetime.fromisoformat(cor['corrected_at'])-datetime.fromisoformat(cor['created_at'])).total_seconds())
    except ValueError: pass
 final=[];codes=Counter(); resolved=0; introduced=0; comparisons=0
 for run in runs:
  ev=[e for e in evaluations if e['run_id']==run['run_id']]
  all_codes=[]
  for e in ev:
   data=json.loads(e['result_json']);all_codes.append({d['code'] for d in data.get('defects',[])});codes.update(d['code'] for d in data.get('defects',[]))
  before=all_codes[0] if all_codes else set();after=all_codes[-1] if all_codes else set()
  if len(all_codes)>1:comparisons+=1;resolved+=len(before-after);introduced+=1 if after-before else 0
  final.append({'run_id':run['run_id'],'test_id':run['test_id'],'original_image_path':run['original_path'],'corrected_image_path':ev[-1]['image_path'] if len(ev)>1 else None,'original_defects':sorted(before),'remaining_defects':sorted(after),'resolved_defects':sorted(before-after),'newly_introduced_defects':sorted(after-before),'attempt_count':run['attempt_count'],'final_status':run['final_status'] or run['state'],'human_review_status':run['human_review_status'],'evaluator_latency_ms':json.loads(ev[-1]['result_json']).get('latency_ms') if ev else None,'manual_handoff_wait_seconds':sum(wait_by_run.get(run['run_id'],[])) if wait_by_run.get(run['run_id']) else None,'cost':json.loads(ev[-1]['result_json']).get('cost') if ev else None})
 pass_count=sum(1 for r in runs if r['final_status']=='PASS');finalized=sum(1 for r in runs if r['final_status'] is not None);total=len(runs)
 return {'mode':'SEMI_AUTOMATED_CHATGPT_HANDOFF','total_runs':total,'images_evaluated':len(evaluations),'defect_detection_precision':'N/A (no human-confirmed ground truth)','defect_detection_recall':'N/A (no human-confirmed ground truth)','defect_detection_f1':'N/A (no human-confirmed ground truth)','correction_success_rate':(sum(1 for r in runs if r['attempt_count']>0 and r['final_status']=='PASS')/sum(1 for r in runs if r['attempt_count']>0)) if any(r['attempt_count']>0 for r in runs) else None,'new_defect_rate':introduced/comparisons if comparisons else None,'finalized_runs':finalized,'final_pass_rate':pass_count/finalized if finalized else None,'average_correction_attempts':sum(r['attempt_count'] for r in runs)/total if total else None,'defects_by_code':dict(sorted(codes.items())),'runs':final,'timing_note':'Evaluator latency and human ChatGPT handoff wait are separate. Manual wait is measured from handoff generation to image upload, not Dream render latency.'}

def export_results():
 ROOT.joinpath('results').mkdir(exist_ok=True); data=benchmark(); runs=data.pop('runs')
 with connect() as c:
  evaldf=pd.read_sql_query('SELECT r.test_id,e.run_id,e.attempt,e.image_path,e.status,e.result_json,e.created_at FROM evaluations e JOIN runs r USING(run_id)',c)
  corrdf=pd.read_sql_query('SELECT r.test_id,c.* FROM corrections c JOIN runs r USING(run_id)',c)
 evaldf.to_excel(ROOT/'results'/'evaluation_results.xlsx',index=False)
 corrdf.to_excel(ROOT/'results'/'correction_results.xlsx',index=False)
 data['runs']=runs;(ROOT/'results'/'benchmark_report.json').write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
 return data
