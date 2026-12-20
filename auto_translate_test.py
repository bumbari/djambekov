import json
import os
import sys
import time
import zipfile
from google import genai
from google.genai.errors import APIError
from pydantic import BaseModel

print("1. Script started...", flush=True)

if not os.environ.get("GEMINI_API_KEY"):
    print("ERROR: GEMINI_API_KEY environment variable is not set!", file=sys.stderr)
    sys.exit(1)

INPUT_ZIP = "collection.zip"
OUTPUT_ZIP = "collection_translated.zip"
PROGRESS_DIR = "translated_cache"
MODEL_NAME = "gemini-3.5-flash-lite"

if not os.path.exists(INPUT_ZIP):
    print(f"ERROR: '{INPUT_ZIP}' not found in {os.getcwd()}", file=sys.stderr)
    sys.exit(1)

os.makedirs(PROGRESS_DIR, exist_ok=True)
client = genai.Client()
print(f"2. Gemini client initialized (model={MODEL_NAME}), opening zip...", flush=True)

SYSTEM_PROMPT = """You are an academic philologist specializing in Chechen folklore (илли, дийцарш, кицанаш).
Translate the given Chechen lines (a JSON list of strings) into Russian with strict literal and philological fidelity.

Rules:
1. Return a JSON object with a "lines" list containing the EXACT same number of strings as the input list, translated line-by-line.
2. Preserve formulaic repetitions, syntax, and epic markers.
3. Render epic evidential particles (тов, бах) as «мол», «говорят».
4. Use accurate historical and cultural folklore equivalents:
   - дакъаза ма вала / яла -> не впади в беду / да не постигнет тебя горе (NOT «будь проклят»)
   - гӀалагӀазкхи -> терский (гребенской) казак (NOT «гусар»)
   - базан стол -> тисовый стол (NOT «торговый стол»)
   - са цӀена гила -> чистокровный скакун
   - оьзиган шед -> плеть из жилы
   - цӀоькъалом / цӀоькъа гила -> барс / барсовый (пегий) скакун
   - яхь -> честь, благородное соперничество
   - хьанал / хьарам бин -> сделал дозволенным / запретным (свободным)
   - тов / бах -> мол / говорят
"""

class StanzaTranslation(BaseModel):
    lines: list[str]

def translate_lines(lines: list[str]) -> list[str]:
    if not lines:
        return []
    for attempt in range(6):
        try:
            response = client.models.generate_content(
                model=MODEL_NAME,
                contents=json.dumps(lines, ensure_ascii=False),
                config={
                    "system_instruction": SYSTEM_PROMPT,
                    "temperature": 0.1,
                    "response_mime_type": "application/json",
                    "response_schema": StanzaTranslation,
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

def is_already_translated(variant: dict) -> bool:
    if variant.get("summary_only") is True:
        return False
    ru = variant.get("ru")
    if not ru:
        return False
    if isinstance(ru, str):
        return len(ru.strip()) > 120
    if isinstance(ru, list):
        flat = [
            line
            for item in ru
            for line in (item if isinstance(item, list) else [item])
        ]
        return len(flat) > 3
    return False

with zipfile.ZipFile(INPUT_ZIP, "r") as zin:
    entries = zin.infolist()
    print(f"3. Found {len(entries)} entries in {INPUT_ZIP}.", flush=True)

    for item in entries:
        if item.is_dir():
            continue

        cached_path = os.path.join(PROGRESS_DIR, item.filename)
        os.makedirs(os.path.dirname(cached_path), exist_ok=True)

        # Resume support: skip files already saved to translated_cache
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

        if data.get("summary_only") is True:
            for v in data.get("variants", []):
                v["ru"] = None

        for v_idx, variant in enumerate(data.get("variants", [])):
            ce = variant.get("ce")
            if not ce:
                continue

            if is_already_translated(variant):
                print(f"   [{item.filename}] variant {v_idx}: already translated, skipping", flush=True)
                continue

            print(f"   [{item.filename}] translating variant {v_idx}...", flush=True)

            if isinstance(ce, list) and ce and isinstance(ce[0], list):
                ru_stanzas = []
                for s_idx, stanza in enumerate(ce):
                    if len(stanza) == 1 and len(stanza[0].strip()) <= 5:
                        ru_stanzas.append(stanza)
                        continue
                    print(f"      stanza {s_idx + 1}/{len(ce)} ({len(stanza)} lines)...", flush=True)
                    ru_stanzas.append(translate_lines(stanza))
                    time.sleep(2.0)
                variant["ru"] = ru_stanzas
                updated = True

            elif isinstance(ce, list):
                variant["ru"] = translate_lines(ce)
                updated = True
                time.sleep(2.0)

            elif isinstance(ce, str):
                variant["ru"] = "\n".join(translate_lines(ce.splitlines()))
                updated = True
                time.sleep(2.0)

        if updated and "summary_only" in data:
            del data["summary_only"]

        with open(cached_path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=1)

        print(f"Done: {item.filename} (updated={updated})", flush=True)

# Pack everything from translated_cache into OUTPUT_ZIP
with zipfile.ZipFile(OUTPUT_ZIP, "w", zipfile.ZIP_DEFLATED) as zout:
    for root, _, files in os.walk(PROGRESS_DIR):
        for file in sorted(files):
            full_path = os.path.join(root, file)
            arcname = os.path.relpath(full_path, PROGRESS_DIR).replace("\\", "/")
            zout.write(full_path, arcname)

print("4. All finished! Saved to", OUTPUT_ZIP, flush=True)
