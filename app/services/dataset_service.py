from pathlib import Path
import pandas as pd
import zipfile, xml.etree.ElementTree as ET
from app.config import DATASET_PATH
from app.schemas import Case

REQUIRED=["Test ID","Prompt","Image URL","Request ID","Asset ID","Status","AI Check","Defect Code","Defect Description by Human","Severity","Suggested Correction","Expected Aspect Ratio","Actual Aspect Ratio"]

def load_cases(path:Path=DATASET_PATH)->list[Case]:
    if not path.exists(): raise FileNotFoundError(f"Dataset not found: {path}")
    try:
        df=pd.read_excel(path,engine="openpyxl").fillna("")
        records=df.to_dict(orient="records")
    except ImportError:
        records=_read_xlsx_stdlib(path)
    columns=set(records[0]) if records else set()
    missing=[c for c in REQUIRED if c not in columns]
    if missing: raise ValueError("Missing dataset columns: "+", ".join(missing))
    out=[]
    for row in records:
        test_id=str(row.get("Test ID","")).strip()
        if not test_id: continue
        # 429 submission-error rows are excluded, independent of labels/status wording.
        submission_code=str(row.get("Submission Error Code","")).strip()
        render_status=str(row.get("Status", "")).casefold()
        if submission_code=="429" or "429" in submission_code or "submission rejected" in render_status or "rate limit" in render_status: continue
        out.append(Case(test_id=test_id,prompt=str(row.get("Prompt", "")),request_id=str(row.get("Request ID", "")) or None,asset_id=str(row.get("Asset ID", "")) or None,image_url=str(row.get("Image URL", "")) or None,render_status=str(row.get("Status", "")),expected_aspect_ratio=str(row.get("Expected Aspect Ratio", "")) or None,actual_aspect_ratio=str(row.get("Actual Aspect Ratio", "")) or None,source_row={str(k):v for k,v in row.items()}))
    return out

def _read_xlsx_stdlib(path:Path)->list[dict]:
    """Minimal first-sheet reader used only when openpyxl is unavailable."""
    ns={"m":"http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
    with zipfile.ZipFile(path) as z:
        shared=[]
        if "xl/sharedStrings.xml" in z.namelist():
            root=ET.fromstring(z.read("xl/sharedStrings.xml"))
            shared=["".join(t.text or "" for t in si.findall(".//m:t",ns)) for si in root.findall("m:si",ns)]
        sheet=ET.fromstring(z.read("xl/worksheets/sheet1.xml")); rows=[]; headers=None
        for row in sheet.findall(".//m:sheetData/m:row",ns):
            values={}
            for cell in row.findall("m:c",ns):
                ref=cell.get("r",""); col="".join(x for x in ref if x.isalpha()); v=cell.find("m:v",ns); value=v.text if v is not None else ""
                if cell.get("t")=="s" and value: value=shared[int(value)]
                elif cell.get("t")=="inlineStr": value="".join(t.text or "" for t in cell.findall(".//m:t",ns))
                values[col]=value
            if headers is None:
                headers=values; continue
            rows.append({headers[k]:v for k,v in values.items() if k in headers})
        return rows

def find_case(test_id:str,path:Path=DATASET_PATH)->Case:
    for case in load_cases(path):
        if case.test_id==test_id:return case
    raise KeyError(f"Test ID not found or excluded as a failed submission: {test_id}")
