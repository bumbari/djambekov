import json
import os
import sys
import time
import zipfile
from google import genai
from google.genai.errors import APIError
from pydantic import BaseModel

print("1. Starting English translation script...", flush=True)

if not os.environ.get("GEMINI_API_KEY"):
    print("ERROR: GEMINI_API_KEY environment variable is not set!", file=sys.stderr)
    sys.exit(1)

INPUT_ZIP = "collection_translated.zip"
PROGRESS_DIR = "translated_cache_en"
OUTPUT_ZIP = "collection_ce_ru_en.zip"
MODEL_NAME = "gemini-3.5-flash-lite"

if not os.path.exists(INPUT_ZIP):
    print(f"ERROR: '{INPUT_ZIP}' not found in {os.getcwd()}", file=sys.stderr)
    sys.exit(1)

os.makedirs(PROGRESS_DIR, exist_ok=True)
client = genai.Client()
print(f"2. Gemini client initialized (model={MODEL_NAME}), opening zip...", flush=True)

SYSTEM_PROMPT = """You are an academic philologist specializing in Chechen folklore (илли, дийцарш, кицанаш).
Translate the given Chechen stanza into English with strict literal and philological fidelity.
You are provided with BOTH the original Chechen lines ("ce") as the primary source of truth, and a literal Russian translation ("ru") as a parallel semantic reference.

Rules:
1. Return a JSON object with a "lines" list containing the EXACT same number of strings as the input "ce" list, translated line-by-line.
2. Rely primarily on the original Chechen grammar, syntax, and imagery; use the Russian lines only to help disambiguate rare or dialectal Chechen vocabulary.
3. Preserve formulaic repetitions, parallelisms, and oral epic markers.
4. Render Chechen epic evidential particles (тов, бах) naturally as "they say" or "it is told".
5. Keep key cultural and historical terms accurate (e.g., къонах -> qonakh [noble/valiant man], яхь -> yakh [noble rivalry/honor], тайпа -> taip [clan], илли -> illi [heroic epic song]).
6. Do not modernize, summarize, or embellish; keep the English faithful to the original line breaks.
"""

class StanzaTranslation(BaseModel):
    lines: list[str]

def translate_stanza_bilingual(ce_lines: list[str], ru_lines: list[str] | None = None) -> list[str]:
    if not ce_lines:
        return []

    payload = {"ce": ce_lines}
    if ru_lines and len(ru_lines) == len(ce_lines):
        payload["ru_reference"] = ru_lines

    for attempt in range(6):
        try:
            response = client.models.generate_content(
                model=MODEL_NAME,
                contents=json.dumps(payload, ensure_ascii=False),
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

def is_already_translated_en(variant: dict) -> bool:
    en = variant.get("en")
    if not en:
        return False
    if isinstance(en, str):
        return len(en.strip()) > 120 and "unavailable" not in en.lower()
    if isinstance(en, list):
        flat = [
            line
            for item in en
            for line in (item if isinstance(item, list) else [item])
        ]
        # Skip only if it has >3 lines and isn't a 1-sentence summary placeholder
        if len(flat) <= 3:
            return False
        return "associated with the figures" not in flat[0].lower()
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

        try:
            data = json.loads(raw.decode("utf-8"))
        except json.JSONDecodeError as e:
            print(f"ERROR: Invalid JSON in {item.filename}: {e}", file=sys.stderr)
            sys.exit(1)

        updated = False

        for v_idx, variant in enumerate(data.get("variants", [])):
            ce = variant.get("ce")
            ru = variant.get("ru")

            if not ce:
                continue

            if is_already_translated_en(variant):
                print(f"   [{item.filename}] variant {v_idx}: 'en' already translated, skipping", flush=True)
                continue

            print(f"   [{item.filename}] translating variant {v_idx} to English...", flush=True)

            # Case A: 2D list of stanzas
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
                    print(f"      stanza {s_idx + 1}/{len(ce)} ({len(ce_stanza)} lines)...", flush=True)
                    en_stanzas.append(translate_stanza_bilingual(ce_stanza, ru_stanza))
                    time.sleep(2.0)

                variant["en"] = en_stanzas
                updated = True

            # Case B: 1D list of lines
            elif isinstance(ce, list):
                ru_list = ru if isinstance(ru, list) else None
                variant["en"] = translate_stanza_bilingual(ce, ru_list)
                updated = True
                time.sleep(2.0)

            # Case C: Single string
            elif isinstance(ce, str):
                ru_lines = ru.splitlines() if isinstance(ru, str) else None
                variant["en"] = "\n".join(translate_stanza_bilingual(ce.splitlines(), ru_lines))
                updated = True
                time.sleep(2.0)

            # Clean up old "English translation unavailable." footnote if present
            if updated and isinstance(variant.get("foot"), dict):
                if variant["foot"].get("en") == "English translation unavailable.":
                    del variant["foot"]["en"]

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
