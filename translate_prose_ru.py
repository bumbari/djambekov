import json
import os
import sys
import time
import zipfile
from google import genai
from google.genai.errors import APIError
from pydantic import BaseModel

print("1. Starting prose Russian translation script...", flush=True)

if not os.environ.get("GEMINI_API_KEY"):
    print("ERROR: GEMINI_API_KEY environment variable is not set!", file=sys.stderr)
    sys.exit(1)

INPUT_ZIP = "collection.zip"
PROGRESS_DIR = "translated_cache_prose"
OUTPUT_ZIP = "collection_prose_ru.zip"
MODEL_NAME = "gemini-3.5-flash-lite"

if not os.path.exists(INPUT_ZIP):
    print(f"ERROR: '{INPUT_ZIP}' not found in {os.getcwd()}", file=sys.stderr)
    sys.exit(1)

os.makedirs(PROGRESS_DIR, exist_ok=True)
client = genai.Client()
print(f"2. Gemini client initialized (model={MODEL_NAME}), opening zip...", flush=True)

SYSTEM_PROMPT = """You are an academic philologist specializing in Chechen folklore (илли, дийцарш, забарш, кицанаш).
Translate the given Chechen prose paragraphs (a JSON list of strings) into Russian with strict literal and philological fidelity.

Rules:
1. Return a JSON object with a "lines" list containing the EXACT same number of strings as the input list.
2. Preserve internal newlines (\n), dialogue markers, and traditional narrative formulas.
3. Render Chechen narrative evidential particles (боху, тов, бах) naturally as «говорят», «мол».
4. Keep cultural and kinship terms accurate (e.g., стунцахой -> родственники жены/тесть и тёща, нуц -> зять, стуннана -> тёща, бод -> тесто/замешанная мука, текх -> корыто/лоток).
5. Do not summarize or modernize the folklore style.
"""

class ParagraphTranslation(BaseModel):
    lines: list[str]

def translate_paragraphs(paras: list[str]) -> list[str]:
    if not paras:
        return []
    for attempt in range(6):
        try:
            response = client.models.generate_content(
                model=MODEL_NAME,
                contents=json.dumps(paras, ensure_ascii=False),
                config={
                    "system_instruction": SYSTEM_PROMPT,
                    "temperature": 0.1,
                    "response_mime_type": "application/json",
                    "response_schema": ParagraphTranslation,
                },
            )
            parsed = json.loads(response.text)
            return parsed["lines"]
        except APIError as e:
            if e.code in (429, 500, 503):
                wait = min(60, 5 * (2 ** attempt))
                print(f"      Rate limit / temporary error ({e.code}), retrying in {wait}s...", flush=True)
                time.sleep(wait)
            else:
                raise
    raise RuntimeError("Exceeded max retries for API call.")

def needs_ru_translation(container: dict, is_summary_only: bool) -> bool:
    ce = container.get("ce")
    if not ce:
        return False
    if is_summary_only:
        return True
    ru = container.get("ru")
    if not ru:
        return True
    if isinstance(ru, list):
        total_chars = sum(len(str(x).strip()) for x in ru)
        return total_chars == 0
    return False

with zipfile.ZipFile(INPUT_ZIP, "r") as zin:
    entries = zin.infolist()
    print(f"3. Found {len(entries)} entries in {INPUT_ZIP}.", flush=True)

    for item in entries:
        if item.is_dir():
            continue

        cached_path = os.path.join(PROGRESS_DIR, item.filename)
        os.makedirs(os.path.dirname(cached_path), exist_ok=True)

        if os.path.exists(cached_path):
            print(f"Cached (already done): {item.filename}", flush=True)
            continue

        raw = zin.read(item.filename)
        if not item.filename.endswith(".json"):
            with open(cached_path, "wb") as f:
                f.write(raw)
            continue

        data = json.loads(raw.decode("utf-8"))
        updated = False
        is_summary = data.get("summary_only") is True

        # Handle "kind": "prose" -> data["paras"]
        paras = data.get("paras")
        if isinstance(paras, dict) and needs_ru_translation(paras, is_summary):
            ce_paras = paras["ce"]
            print(f"   [{item.filename}] translating 'paras' ({len(ce_paras)} block(s))...", flush=True)
            paras["ru"] = translate_paragraphs(ce_paras)
            updated = True
            time.sleep(4.2)  # Stay safely within free-tier RPM limits

        # Also handle "variants" if any exist in the same zip
        for v_idx, variant in enumerate(data.get("variants", [])):
            if needs_ru_translation(variant, is_summary):
                ce = variant["ce"]
                print(f"   [{item.filename}] translating variant {v_idx}...", flush=True)
                if isinstance(ce, list) and ce and isinstance(ce[0], list):
                    ru_stanzas = []
                    for stanza in ce:
                        if len(stanza) == 1 and len(stanza[0].strip()) <= 5:
                            ru_stanzas.append(stanza)
                            continue
                        ru_stanzas.append(translate_paragraphs(stanza))
                        time.sleep(4.2)
                    variant["ru"] = ru_stanzas
                elif isinstance(ce, list):
                    variant["ru"] = translate_paragraphs(ce)
                    time.sleep(4.2)
                updated = True

        if updated and "summary_only" in data:
            del data["summary_only"]

        with open(cached_path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=1)

        print(f"Done: {item.filename} (updated={updated})", flush=True)

with zipfile.ZipFile(OUTPUT_ZIP, "w", zipfile.ZIP_DEFLATED) as zout:
    for root, _, files in os.walk(PROGRESS_DIR):
        for file in sorted(files):
            full_path = os.path.join(root, file)
            arcname = os.path.relpath(full_path, PROGRESS_DIR).replace("\\", "/")
            zout.write(full_path, arcname)

print("4. All finished! Saved to", OUTPUT_ZIP, flush=True)
