from app.evaluators.quality_evaluator import QualityEvaluator
from app.evaluators.ocr_evaluator import evaluate_ocr
from app.evaluators.vision_evaluator import VisionEvaluator
from app.schemas import Status

def test_missing_image_does_not_pass():
    result=QualityEvaluator().evaluate('does-not-exist.png','brief','1:1')
    assert result.status != Status.PASS

def test_vision_unconfigured_is_not_fabricated():
    r=VisionEvaluator(provider='',api_key='',model='').evaluate('missing.png','brief')
    assert r['status']==Status.NOT_EVALUATED and not r['defects']

def test_ocr_reports_unavailable_or_real_result_without_fake_labels():
    r=evaluate_ocr('missing.png','T?n th??ng hi?u: TEST')
    assert r['status'] in (Status.NOT_EVALUATED,Status.FAIL,Status.PASS)
    assert isinstance(r['defects'],list)

def test_rule_image_geometry_when_pillow_available(tmp_path):
    import pytest
    Image=pytest.importorskip('PIL.Image')
    from app.evaluators.rule_evaluator import evaluate_rules
    p=tmp_path/'square.png';Image.new('RGB',(100,100),'white').save(p)
    r=evaluate_rules(p,'1:1')
    assert r['status']==Status.PASS and r['width']==100 and r['height']==100
    bad=evaluate_rules(p,'4:5')
    assert bad['status']==Status.FAIL and bad['defects'][0].code=='E06'

def test_ocr_rules_with_mocked_provider(monkeypatch):
    import sys,types
    pil=types.ModuleType('PIL');image_module=types.SimpleNamespace(open=lambda path:object());pil.Image=image_module
    ocr=types.ModuleType('pytesseract');ocr.image_to_string=lambda image,lang:'Brand Demo'
    monkeypatch.setitem(sys.modules,'PIL',pil);monkeypatch.setitem(sys.modules,'pytesseract',ocr)
    result=evaluate_ocr('mock.png','CTA: Buy now')
    assert result['status']==Status.FAIL and result['defects'][0].code=='E02'

def test_vision_response_is_parsed_without_real_api_call(monkeypatch):
    import sys,types,json
    import app.evaluators.vision_evaluator as module
    class ImageStub:
        def convert(self,mode):return self
        def save(self,buffer,format):buffer.write(b'image bytes')
    pil=types.ModuleType('PIL');pil.Image=types.SimpleNamespace(open=lambda path:ImageStub())
    monkeypatch.setitem(sys.modules,'PIL',pil)
    class FakeResponse:
        def raise_for_status(self):pass
        def json(self):return {'output':[{'content':[{'type':'output_text','text':json.dumps({'defects':[{'code':'E10','description':'Extra claim','severity':'minor','evidence':'Visible slogan','expected':'Only brief claims','actual':'Extra slogan','suggested_correction':'Remove it'}]})}]}]}
    calls=[]
    def fake_post(*args,**kwargs):calls.append(kwargs);return FakeResponse()
    monkeypatch.setattr(module.httpx,'post',fake_post)
    result=module.VisionEvaluator('openai','test-key','test-model').evaluate('mock.png','brief')
    assert result['status']==Status.FAIL and result['defects'][0].code=='E10' and len(calls)==1

def test_vision_404_records_model_error_code_without_secrets(monkeypatch):
    import sys,types,httpx
    import app.evaluators.vision_evaluator as module
    class ImageStub:
        def convert(self,mode):return self
        def save(self,buffer,format):buffer.write(b'image bytes')
    pil=types.ModuleType('PIL');pil.Image=types.SimpleNamespace(open=lambda path:ImageStub())
    monkeypatch.setitem(sys.modules,'PIL',pil)
    request=httpx.Request('POST','https://api.openai.com/v1/responses')
    response=httpx.Response(404,json={'error':{'code':'model_not_found','type':'invalid_request_error','message':'private detail'}},headers={'x-request-id':'req-test'},request=request)
    monkeypatch.setattr(module.httpx,'post',lambda *args,**kwargs:response)
    monkeypatch.setattr(module.httpx,'get',lambda *args,**kwargs:httpx.Response(200,request=httpx.Request('GET','https://api.openai.com/v1/models/gpt-5-mini')))
    result=module.VisionEvaluator('openai','secret-test-key','gpt-5-mini').evaluate('mock.png','brief')
    note=result['notes'][0]
    assert result['status']==Status.NOT_EVALUATED and 'model_not_found' in note and 'req-test' in note
    assert 'secret-test-key' not in note and 'private detail' not in note
