import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import streamlit as st
import streamlit.components.v1 as components
import html
from app.database import init_db,connect
from app.services.dataset_service import load_cases,find_case
from app.services.image_service import save_bytes,local_image_path
from app.pipeline.self_correcting_loop import SelfCorrectingLoop
from app.services.benchmark_service import benchmark,export_results

st.set_page_config(page_title='Creative Quality Pipeline',layout='wide')
init_db();loop=SelfCorrectingLoop()
st.title('Self-correcting Creative Pipeline')
st.caption('Semi-automated: Python evaluates and prepares corrections; ChatGPT + Vita Dream MCP runs only after you send the handoff prompt.')
pages=['Dataset','Quality Evaluation','Correction Handoff','Before & After','Benchmark']
page=st.sidebar.radio('Pages',pages)
try: cases=load_cases()
except Exception as e:st.error(str(e));st.stop()
ids=[c.test_id for c in cases]
if page=='Dataset':
 st.header('Dataset');st.info(f'{len(cases)} cases available. Failed 429 submissions are excluded. Artifact URLs may require manual download and upload.')
 st.dataframe([{'Test ID':c.test_id,'Render status':c.render_status,'Asset ID':c.asset_id,'Artifact URL':c.image_url,'Expected ratio':c.expected_aspect_ratio} for c in cases],use_container_width=True)
 tid=st.selectbox('Select Test ID',ids);case=find_case(tid);st.write(case.prompt);st.link_button('Open Original Dream Artifact',case.image_url) if case.image_url else None
 uploaded=st.file_uploader('Upload original image',type=['png','jpg','jpeg','webp','bmp','tif','tiff'],key='original')
 if uploaded and st.button('Evaluate'):
  try:
   p=save_bytes(uploaded.getvalue(),tid,'original',filename=uploaded.name);r=loop.start(case,p);st.session_state['run_id']=r['run_id'];st.success(f"Run {r['run_id']}: {r['state']}")
  except Exception as e:st.error(str(e))
 if uploaded: st.image(uploaded,caption='Selected original image',use_container_width=True)
 local=local_image_path(tid,'original')
 if local: st.image(str(local),caption='Saved original image',use_container_width=True)
 if st.session_state.get('run_id'):st.code(st.session_state['run_id'])
elif page=='Quality Evaluation':
 st.header('Quality Evaluation');runs=loop.latest();
 if not runs:st.info('Evaluate an uploaded image first.')
 for r in runs:
  with st.expander(f"{r['test_id']} | {r['state']} | {r['run_id']}"):
   if Path(r['original_path']).exists():st.image(r['original_path'],caption='Original image',use_container_width=True)
   for ev in loop.evaluations(r['run_id']):
    data=ev['result'];st.subheader(f"Attempt {ev['attempt']} | {data['status']}");st.json(data)
   if r['state']=='AWAITING_CORRECTION':
    if st.button('Generate Correction Prompt',key='generate_'+r['run_id']): st.code(r['correction_prompt'])
    st.caption('Correction prompt is saved with this run and can be reused after refreshing the page.')
elif page=='Correction Handoff':
 st.header('ChatGPT Handoff');runs=[r for r in loop.latest() if r['state']=='AWAITING_CORRECTION']
 if not runs:st.info('No run is awaiting a correction.')
 else:
  r=st.selectbox('Run',runs,format_func=lambda x:f"{x['test_id']} | {x['run_id']}")
  if Path(r['original_path']).exists():st.image(r['original_path'],caption='Original image',use_container_width=True)
  st.text_area('Correction prompt',r['correction_prompt'],height=330)
  escaped=html.escape(r['correction_prompt'])
  components.html(f"<textarea id=\"handoff-copy\" style=\"width:98%;height:55px\">{escaped}</textarea><button onclick=\"navigator.clipboard.writeText(this.previousElementSibling.value).then(()=>this.innerText=\'Copied\')\">Copy Correction Prompt</button>",height=95)
  st.link_button('Open ChatGPT','https://chatgpt.com/')
  c=next(c for c in cases if c.test_id==r['test_id']);st.link_button('Open Original Dream Artifact',c.image_url) if c.image_url else None
  f=st.file_uploader('Upload corrected image returned by Dream',type=['png','jpg','jpeg','webp','bmp','tif','tiff'],key='corrected');a=st.text_input('New Asset ID (optional)');q=st.text_input('New Request ID (optional)')
  if f and st.button('Re-evaluate corrected image'):
   try:
    p=save_bytes(f.getvalue(),r['test_id'],'corrected',r['attempt_count']+1,f.name);out=loop.submit_corrected(r['run_id'],p,a or None,q or None);st.success(f"Re-evaluation state: {out['state']}");st.json(out.get('comparison',{}))
   except Exception as e:st.error(str(e))
elif page=='Before & After':
 st.header('Before & After');runs=loop.latest()
 if not runs:st.info('No runs yet.')
 else:
  selected=st.selectbox('Run to compare',runs,format_func=lambda x:f"{x['test_id']} | {x['state']}")
  r=loop.get_run(selected['run_id'])
  ev=r['evaluations'];cols=st.columns(2)
  for col,label,item in zip(cols,['Original Image','Latest Image'],[ev[0] if ev else None,ev[-1] if ev else None]):
   col.subheader(label)
   if item and Path(item['image_path']).exists():col.image(item['image_path'],use_container_width=True)
  if len(ev)>=2:
   before={x['code'] for x in ev[0]['result'].get('defects',[])};after={x['code'] for x in ev[-1]['result'].get('defects',[])};st.write({'Resolved':sorted(before-after),'Remaining':sorted(before&after),'New':sorted(after-before),'Attempts':r['attempt_count'],'Final state':r['state']})
  if r['state']=='HUMAN_REVIEW':
   st.warning('Evaluator coverage or correction limits require a human decision.')
   if st.button('Approve after human review',key='approve_'+r['run_id']):
    with connect() as c:c.execute("UPDATE runs SET human_review_status='approved',final_status='PASS',state='COMPLETED' WHERE run_id=?",(r['run_id'],))
    st.rerun()
   if st.button('Reject after human review',key='reject_'+r['run_id']):
    with connect() as c:c.execute("UPDATE runs SET human_review_status='rejected',final_status='FAIL' WHERE run_id=?",(r['run_id'],))
    st.rerun()
elif page=='Benchmark':
 st.header('Benchmark');b=benchmark();st.caption('Semi-automated ChatGPT Handoff. Metrics are based only on saved evaluation runs.')
 cols=st.columns(4);cols[0].metric('Evaluated images',b['images_evaluated']);cols[1].metric('Correction success',f"{b['correction_success_rate']:.1%}" if b['correction_success_rate'] is not None else 'N/A');cols[2].metric('New defect rate',f"{b['new_defect_rate']:.1%}" if b['new_defect_rate'] is not None else 'N/A');cols[3].metric('Final Pass Rate',f"{b['final_pass_rate']:.1%}" if b['final_pass_rate'] is not None else 'N/A')
 st.write('Detection precision / recall / F1:',b['defect_detection_precision'],b['defect_detection_recall'],b['defect_detection_f1']);st.write('Average correction attempts:',b['average_correction_attempts']);st.bar_chart(b['defects_by_code']);st.json(b['runs'])
 if st.button('Export result files'):
  try:export_results();st.success('Wrote evaluation_results.xlsx, correction_results.xlsx and benchmark_report.json in results/.')
  except Exception as e:st.error(str(e))
