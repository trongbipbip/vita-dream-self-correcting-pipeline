from contextlib import asynccontextmanager
from pathlib import Path
from datetime import datetime,timezone
from fastapi import FastAPI,File,Form,HTTPException,UploadFile
from fastapi.responses import FileResponse
from app.database import init_db,connect
from app.schemas import ReviewDecision
from app.services.dataset_service import load_cases,find_case
from app.services.image_service import save_bytes,local_image_path
from app.pipeline.self_correcting_loop import SelfCorrectingLoop
from app.services.benchmark_service import benchmark,export_results

@asynccontextmanager
async def lifespan(app):init_db();yield
app=FastAPI(title='Self-correcting Creative Pipeline',version='0.1.0',lifespan=lifespan)
loop=SelfCorrectingLoop()
@app.get('/health')
def health():return {'status':'ok','correction_provider':'chatgpt_handoff','dream_mcp_direct':'inactive'}
@app.get('/cases')
def cases():
 try:return [c.model_dump() for c in load_cases()]
 except Exception as e:raise HTTPException(500,str(e))
@app.post('/runs')
async def start_run(test_id:str=Form(...),file:UploadFile|None=File(None)):
 try:
  case=find_case(test_id)
  data=await file.read() if file else None
  path=save_bytes(data,test_id,'original',filename=file.filename if file else 'upload.png') if file else local_image_path(test_id,'original')
  if path is None:raise HTTPException(400,'Upload an image. Image URL is an artifact page and is not treated as a direct image URL.')
  return loop.start(case,path)
 except KeyError as e:raise HTTPException(404,str(e))
 except ValueError as e:raise HTTPException(400,str(e))
 except RuntimeError as e:raise HTTPException(503,str(e))
@app.get('/runs')
def get_runs():return loop.latest()
@app.get('/runs/{run_id}')
def get_run(run_id:str):
 try:return loop.get_run(run_id)
 except KeyError as e:raise HTTPException(404,str(e))
@app.get('/runs/{run_id}/handoff')
def handoff(run_id:str):
 try:
  r=loop.get_run(run_id)
  if r['state']!='AWAITING_CORRECTION':raise HTTPException(409,f"Run is {r['state']}, not awaiting correction")
  return {'run_id':run_id,'test_id':r['test_id'],'prompt':r['correction_prompt']}
 except KeyError as e:raise HTTPException(404,str(e))
@app.post('/runs/{run_id}/corrected')
async def corrected(run_id:str,file:UploadFile=File(...),asset_id:str|None=Form(None),request_id:str|None=Form(None)):
 try:
  r=loop.get_run(run_id)
  if r['state']!='AWAITING_CORRECTION': raise HTTPException(409,f"Run is {r['state']}, not awaiting correction")
  attempt=r['attempt_count']+1
  path=save_bytes(await file.read(),r['test_id'],'corrected',attempt,file.filename)
  return loop.submit_corrected(run_id,path,asset_id,request_id)
 except KeyError as e:raise HTTPException(404,str(e))
 except ValueError as e:raise HTTPException(409,str(e))
 except RuntimeError as e:raise HTTPException(503,str(e))
@app.post('/runs/{run_id}/review')
def review_run(run_id:str,decision:ReviewDecision):
 if decision.decision not in {'approved','rejected'}:raise HTTPException(400,'decision must be approved or rejected')
 with connect() as c:
  row=c.execute('SELECT state FROM runs WHERE run_id=?',(run_id,)).fetchone()
  if not row:raise HTTPException(404,'Run not found')
  if row['state']!='HUMAN_REVIEW':raise HTTPException(409,'Run is not awaiting human review')
  ts=datetime.now(timezone.utc).isoformat()
  if decision.decision=='approved':c.execute('UPDATE runs SET human_review_status=?,final_status=?,state=?,updated_at=? WHERE run_id=?',('approved','PASS','COMPLETED',ts,run_id))
  else:c.execute('UPDATE runs SET human_review_status=?,final_status=?,updated_at=? WHERE run_id=?',('rejected','FAIL',ts,run_id))
 return loop.get_run(run_id)
@app.get('/benchmark')
def get_benchmark():return benchmark()
@app.post('/exports')
def exports():
 try:return export_results()
 except ImportError as e:raise HTTPException(503,f'Excel export dependency unavailable: {e}')
@app.get('/images/{kind}/{name}')
def image(kind:str,name:str):
 if kind not in {'original','corrected'}:raise HTTPException(404)
 folder=(Path(__file__).resolve().parents[1]/'images'/kind).resolve();p=(folder/name).resolve()
 if p.parent!=folder or not p.is_file():raise HTTPException(404)
 return FileResponse(p)
