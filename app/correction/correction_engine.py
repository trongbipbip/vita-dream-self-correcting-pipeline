from app.schemas import Defect

def mandatory_lines(brief: str) -> list[str]:
    labels=("t\u00ean th\u01b0\u01a1ng hi\u1ec7u", "cta", "gi\u00e1", "ng\u00e0y", "gi\u1ea3m", "s\u1ed1 l\u01b0\u1ee3ng", "n\u1ed9i dung b\u1eaft bu\u1ed9c", "brand", "must", "required", "price", "date", "offer")
    keep=[]
    for line in brief.splitlines():
        s=line.strip()
        if s and (s.startswith(("-", "?", "*")) or ":" in s) and any(k in s.casefold() for k in labels): keep.append(s.lstrip("-?* ").strip())
    return list(dict.fromkeys(keep))

def build_correction_prompt(test_id: str, brief: str, defects: list[Defect], attempt: int = 1) -> str:
    if not defects: raise ValueError("Cannot generate a correction prompt without detected defects.")
    blocks=[]
    for d in defects:
        blocks.append(f"- {d.code} ({d.severity}): {d.description}\n  Evidence: {d.evidence or 'Not supplied'}\n  Expected: {d.expected or 'Follow the brief'}\n  Actual: {d.actual or 'See evidence'}\n  Correction: {d.suggested_correction or 'Correct only this defect.'}")
    defect_text="\n".join(blocks)
    preserve="\n".join(f"- {x}" for x in mandatory_lines(brief)) or "- All exact product, brand and promotion details specified in the original brief"
    return f"Test ID: {test_id}\nCorrection attempt: {attempt}\n\nDetected defects:\n{defect_text}\n\nEdit the referenced original image to correct only the defects above. Make the smallest localized changes possible. Preserve every part that already meets the brief.\n\nOriginal brief:\n{brief}\n\nMust preserve:\n{preserve}\n- Original product appearance and composition outside the defective area\n- Original aspect ratio and canvas when currently correct\n- No new promotional text, claims, prices, dates, logos or other information\nDo not replace the whole image unless localized editing cannot fix the defect."
