import json
import os
import sys
import time
import zipfile
from google import genai
from google.genai.errors import APIError
from pydantic import BaseModel

print("1. Starting bilingual (ce + ru -> en) translation script...", flush=True)

if not os.environ.get("GEMINI_API_KEY"):
    print("ERROR: GEMINI_API_KEY environment variable is not set!", file=sys.stderr)
    sys.exit(1)

INPUT_ZIP = "collection_prose_ru.zip"
PROGRESS_DIR = "translated_cache_prose_en"
OUTPUT_ZIP = "collection_prose_ce_ru_en.zip"
MODEL_NAME = "gemini-3.5-flash-lite"

if not os.path.exists(INPUT_ZIP):
    print(f"ERROR: '{INPUT_ZIP}' not found in {os.getcwd()}", file=sys.stderr)
    sys.exit(1)

os.makedirs(PROGRESS_DIR, exist_ok=True)
client = genai.Client()
print(f"2. Gemini client initialized (model={MODEL_NAME}), opening zip...", flush=True)

SYSTEM_PROMPT = """You are an academic philologist specializing in Chechen folklore (илли, дийцарш, забарш, кицанаш).
Translate the given Chechen text blocks (prose paragraphs or poetic lines) into English with strict literal and philological fidelity.
You are provided with BOTH the original Chechen ("ce") as the primary source of truth, and a literal Russian translation ("ru_reference") as a parallel semantic aid.

Rules:
1. Return a JSON object with a "lines" list containing the EXACT same number of strings as the input "ce" list.
2. Rely primarily on the original Chechen grammar, syntax, and imagery; use the Russian lines only to help disambiguate rare or dialectal Chechen vocabulary.
3. Preserve internal newlines (\n), dialogue markers, formulaic repetitions, and narrative pacing.
4. Render Chechen narrative evidential particles (боху, тов, бах) naturally as "they say" or "it is told".
5. Keep cultural and kinship terms accurate (e.g., стунцахой -> wife's relatives/in-laws, нуц -> son-in-law, стуннана -> mother-in-law, бод -> dough/kneaded batter, текх -> wooden trough/tray, къонах -> qonakh [noble man], яхь -> yakh [noble rivalry/honor]).
6. Do not summarize, modernize, or embellish.
"""

class TextBlockTranslation(BaseModel):
    lines: list[str]

def translate_bilingual(ce_list: list[str], ru_list: list[str] | None = None) -> list[str]:
    if not ce_list:
        return []

    payload = {"ce": ce_list}
    if ru_list and len(ru_list) == len(ce_list):
        payload["ru_reference"] = ru_list

    for attempt in range(6):
        try:
            response = client.models.generate_content(
                model=MODEL_NAME,
                contents=json.dumps(payload, ensure_ascii=False),
                config={
                    "system_instruction": SYSTEM_PROMPT,
                    "temperature": 0.1,
                    "response_mime_type": "application/json",
                    "response_schema": TextBlockTranslation,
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

def needs_en_translation(container: dict, is_summary_only: bool) -> bool:
    ce = container.get("ce")
    if not ce:
        return False
    if is_summary_only:
        return True
    en = container.get("en")
    if not en:
        return True
    if isinstance(en, list):
        flat = [
            line
            for item in en
            for line in (item if isinstance(item, list) else [item])
        ]
        total_chars = sum(len(str(x).strip()) for x in flat)
        if total_chars == 0:
            return True
        if len(flat) == 1 and "associated with the figures" in flat[0].lower():
            return True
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

        # 1. Handle "kind": "prose" -> data["paras"]
        paras = data.get("paras")
        if isinstance(paras, dict) and needs_en_translation(paras, is_summary):
            ce_paras = paras["ce"]
            ru_paras = paras.get("ru") if isinstance(paras.get("ru"), list) else None
            print(f"   [{item.filename}] translating 'paras' to English ({len(ce_paras)} block(s))...", flush=True)
            paras["en"] = translate_bilingual(ce_paras, ru_paras)
            updated = True
            time.sleep(4.2)

        # 2. Handle "variants" (songs/epics)
        for v_idx, variant in enumerate(data.get("variants", [])):
            if needs_en_translation(variant, is_summary):
                ce = variant["ce"]
                ru = variant.get("ru")
                print(f"   [{item.filename}] translating variant {v_idx} to English...", flush=True)

                if isinstance(ce, list) and ce and isinstance(ce[0], list):
                    en_stanzas = []
                    for s_idx, ce_stanza in enumerate(ce):
                        if len(ce_stanza) == 1 and len(ce_stanza[0].strip()) <= 5:
                            en_stanzas.append(ce_stanza)
                            continue
                        ru_stanza = (
                            ru[s_idx]
                            if isinstance(ru, list) and s_idx < len(ru) and isinstance(ru[s_idx], list)
                            else None
                        )
                        en_stanzas.append(translate_bilingual(ce_stanza, ru_stanza))
                        time.sleep(4.2)
                    variant["en"] = en_stanzas
                elif isinstance(ce, list):
                    ru_list = ru if isinstance(ru, list) else None
                    variant["en"] = translate_bilingual(ce, ru_list)
                    time.sleep(4.2)

                if isinstance(variant.get("foot"), dict) and variant["foot"].get("en") == "English translation unavailable.":
                    del variant["foot"]["en"]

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
