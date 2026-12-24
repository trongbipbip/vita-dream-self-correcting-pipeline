from app.correction.correction_engine import build_correction_prompt
from app.integrations.chatgpt_handoff import ChatGPTHandoffProvider
from app.schemas import Defect

def test_prompt_is_localized_and_preserves_mandatory_content():
    d=Defect(code='E10',description='Unapproved slogan',severity='minor',evidence='Slogan visible top right',expected='Only brief-approved text',actual='Extra slogan',suggested_correction='Remove the slogan')
    prompt=build_correction_prompt('T01_V1','T?n th??ng hi?u: DREAM COFFEE\nCTA: ??T NGAY\nT?o banner.',[d])
    assert 'Remove the slogan' in prompt and 'DREAM COFFEE' in prompt and '??T NGAY' in prompt
    assert 'smallest localized changes' in prompt and 'Do not replace the whole image' in prompt

def test_handoff_contains_ids_artifact_and_no_claim_of_success():
    d=Defect(code='E08',description='Text clipped',evidence='Right edge',expected='Fully visible',actual='Clipped')
    p=ChatGPTHandoffProvider().create_handoff(run_id='run-1',test_id='T02_V1',asset_id='asset-1',request_id='req-1',artifact_url='https://example.test/artifact/asset-1',brief='Keep CTA: Buy now',defects=[d])
    assert 'run-1' in p and 'asset-1' in p and 'req-1' in p and 'example.test/artifact' in p
    assert 'Do not resubmit after a timeout' in p and 'Do not invent identifiers' in p

def test_no_prompt_without_detected_defect():
    import pytest
    with pytest.raises(ValueError):build_correction_prompt('T01','brief',[])

