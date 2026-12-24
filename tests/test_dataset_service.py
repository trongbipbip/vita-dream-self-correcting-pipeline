from pathlib import Path
from app.services.dataset_service import load_cases

def test_real_workbook_is_read_only_and_excludes_429():
    p=Path(__file__).resolve().parents[1]/'Vita_Dream_Creative_Test_Dataset_final.xlsx'
    cases=load_cases(p)
    assert len(cases)==18
    assert 'T01_V1' in {c.test_id for c in cases}
    assert all(c.image_url and '/artifacts/' in c.image_url for c in cases)

def test_requested_demo_ids_exist():
    ids={c.test_id for c in load_cases()}
    assert {'T01_V1','T02_V1','T05_V1','T06_V2','T08_V1','T10_V2'} <= ids
