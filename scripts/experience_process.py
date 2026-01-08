import os
import json
import re
import time
import glob
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple
import pandas as pd
from openai import OpenAI
from tqdm import tqdm
SKIPPED_PARQUET_ROW_INDICES = set()
FAIL_LOG_LIMIT = int(os.getenv('FAIL_LOG_LIMIT', '3'))
_FAIL_LOG_COUNT = 0
_FAIL_LOG_LOCK = threading.Lock()
API_KEY = os.environ.get('API_KEY', '')
BASE_URL = os.environ.get('BASE_URL', '')
MODEL = os.environ.get('MODEL', 'gpt-4o')
DEFAULT_INPUT_COST_PER_TOKEN = 2.5e-07
DEFAULT_OUTPUT_COST_PER_TOKEN = 2e-06
INPUT_PARQUET = os.getenv('INPUT_PARQUET', 'issue_pr_v0_train.parquet')
OUTPUT_PARQUET = os.getenv('OUTPUT_PARQUET', 'issue_pr_v0_train_processed_issues_with_memory_1230.jsonl')
OUTPUT_FORMAT = os.getenv('OUTPUT_FORMAT', 'auto').lower()
MAX_WORKERS = int(os.getenv('MAX_WORKERS', '200'))
TEST_MODE = os.getenv('TEST_MODE', 'false').lower() in ('1', 'true', 'yes', 'y')
TEST_LIMIT = int(os.getenv('TEST_LIMIT', '10'))
RETRIES = int(os.getenv('RETRIES', '2'))
RETRY_SLEEP_SEC = float(os.getenv('RETRY_SLEEP_SEC', '2.0'))
EXPERIENCE_CARD_KEYS = ['Problem Summary', 'Signals', 'Root Cause', 'Fix Strategy', 'Patch Digest', 'Verification']
LEGACY_OUTPUT_KEYS = ['bug_description', 'bug_keywords', 'fix_experience']

def generate_prompt(issue_text: str, pr_title: str, pr_body: str, patch: str) -> str:
    return f"""\nYou are an expert Open Source Software Maintainer. Your task is to analyze the provided GitHub data (Issue, PR, and Patch) to extract the core bug pattern and synthesize a comprehensive fix guide.\n\nPlease output a strictly valid JSON object containing exactly six fields, using these EXACT keys:\n\n1. "Problem Summary": (String) A concise, technical summary of the bug's root cause.\n   - **Requirement**: A compact summary of Issue Content. Focus on the generic pattern or logical error type (e.g., "Race condition in signal \n   handling", "Inconsistent state update during object serialization").\n   - **Constraint**: Make it generalizable. Do NOT include specific repository names, commit hashes, or overly specific variable names.\n\n2. "Signals": (List[String]) High-signal matchable keywords extracted ONLY from the Issue Content.\n   - **Goal**: Help retrieve semantically similar issues across different repositories.\n   - **Requirement**: Return 10-18 items; each item is a short keyword or 2-4 word noun phrase (technical terms). Cover bug mechanism/type, \n   symptom/failure mode, trigger/input/environment, and affected component (generic). Add common synonym/alias expansions when helpful (e.g., \n   "null pointer", "NPE", "nil dereference").\n   - **Constraint**: Avoid vague/stop words ("bug", "issue", "problem") and meaningless/single-letter items. No duplicates.\n\n3. "Root Cause": (String) A concise, evidence-backed explanation of the underlying defect mechanism.\n   - **Requirement**: Explain the causal chain from trigger to failure and the violated assumption. Use Issue evidence (error keywords, stack-trace clues, reproduce steps) and Patch cues to justify the conclusion.\n   - **Uncertainty Handling**: If uncertain, provide 1-2 candidate root causes; for each, list the supporting evidence and what observation/test would disambiguate.\n\n4. "Fix Strategy": (String) A high-level, constraint-aware strategy describing how the bug was addressed.\n   - **Requirement**: Summarize what changed and why at a design level (e.g., add validation or guard, adjust ordering or state transitions, refine parsing rules, strengthen synchronization/locking, improve error handling/reporting). Include constraints and compatibility notes (behavior or API changes, backward compatibility, performance impact). Mention trade-offs/risks and how they were mitigated.\n   - **Constraint**: Do not restate the patch line-by-line here; keep it concise and action-oriented.\n\n5. "Patch Digest": (String) A semantic summary of the patch, highlighting key change chunks and their intent.\n   - **Requirement**: Provide a structured digest grounded in the diff:\n     - **Changed Areas**: list affected components/modules/files (generalized names only).\n     - **Key Chunks**: 3-8 bullet points; each explains a semantic diff chunk (what changed + why) and links it back to the root cause.\n   - **Constraint**: Do NOT paste raw diff or large code blocks; describe semantics only and keep it compact.\n\n6. "Verification": (String) A concrete verification plan and evidence demonstrating the fix.\n   - **Requirement**: Describe how to validate the fix: reproduce steps (before/after), tests added/updated (unit/integration/regression), and important edge cases/boundaries. If the Patch does not include tests, propose minimal verification steps and the expected outcomes.\n   - **Constraint**: Keep it concrete and checkable; avoid vague statements like "fixed" or "works now" without specifying what was verified.\n\nGlobal Constraints (apply to ALL fields):\n- Generalizable only: NO repository/user names, commit hashes, URLs, full file paths, exact internal identifiers, or version/build numbers.\n- Do NOT include extra keys beyond the six specified above.\n\n=== Input Data ===\n[Issue Content (Preview)]\n{issue_text[:30000]}\n\n[PR Title]\n{pr_title}\n\n[PR Body]\n{pr_body[:20000]}\n\n[Patch / Diff]\n{patch[:30000]}\n\n=== Output Format ===\nReturn ONLY the raw JSON string (no Markdown, no code fences, no extra text).\n""".strip()

def _extract_first_json_object_balanced(text: str) -> Optional[str]:
    if not text:
        return None
    start = None
    depth = 0
    in_string = False
    escape = False
    for i, ch in enumerate(text):
        if start is None:
            if ch == '{':
                start = i
                depth = 1
            continue
        if in_string:
            if escape:
                escape = False
                continue
            if ch == '\\':
                escape = True
                continue
            if ch == '"':
                in_string = False
            continue
        if ch == '"':
            in_string = True
            continue
        if ch == '{':
            depth += 1
            continue
        if ch == '}':
            depth -= 1
            if depth == 0:
                return text[start:i + 1].strip()
            continue
    return None

def _extract_json_object(text: str) -> Optional[str]:
    if not text:
        return None
    m = re.search('```json\\s*(\\{[\\s\\S]*?\\})\\s*```', text, re.IGNORECASE)
    if m:
        return m.group(1).strip()
    balanced = _extract_first_json_object_balanced(text)
    if balanced:
        return balanced
    start = text.find('{')
    end = text.rfind('}')
    if start != -1 and end != -1 and (end > start):
        return text[start:end + 1].strip()
    return None

def clean_and_parse_json(llm_output: str) -> Optional[Dict[str, Any]]:
    try:
        return json.loads(llm_output)
    except json.JSONDecodeError:
        extracted = _extract_json_object(llm_output)
        if not extracted:
            return None
        try:
            return json.loads(extracted)
        except Exception:
            return None

def _normalize_text_field(v: Any) -> Optional[str]:
    if v is None:
        return None
    if isinstance(v, str):
        s = v.strip()
        return s if s else None
    try:
        if isinstance(v, (dict, list, tuple)):
            s = json.dumps(v, ensure_ascii=False)
        else:
            s = str(v)
        s = (s or '').strip()
        return s if s else None
    except Exception:
        return None

def _normalize_signals(v: Any) -> Optional[List[str]]:
    if v is None:
        return None
    items: List[str] = []
    if isinstance(v, (list, tuple)):
        for x in v:
            if x is None:
                continue
            s = x.strip() if isinstance(x, str) else str(x).strip()
            if s:
                items.append(s)
    elif isinstance(v, str):
        s = v.strip()
        if not s:
            return None
        parts = re.split('[\\n;,]+', s)
        for p in parts:
            p = p.strip()
            if p:
                items.append(p)
    else:
        s = str(v).strip()
        if s:
            items.append(s)
    seen: Set[str] = set()
    deduped: List[str] = []
    for it in items:
        if it not in seen:
            seen.add(it)
            deduped.append(it)
    return deduped if deduped else None

def _canonicalize_key_name(k: str) -> str:
    return re.sub('[^a-z0-9]+', '', (k or '').strip().lower())

def normalize_experience_card_output(parsed: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    if not isinstance(parsed, dict):
        return None
    canonical_to_key = {_canonicalize_key_name(k): k for k in EXPERIENCE_CARD_KEYS}
    mapped: Dict[str, Any] = {}
    for k, v in parsed.items():
        if not isinstance(k, str):
            continue
        ck = _canonicalize_key_name(k)
        std_key = canonical_to_key.get(ck)
        if std_key:
            mapped[std_key] = v
    if mapped:
        out = {'Problem Summary': _normalize_text_field(mapped.get('Problem Summary')), 'Signals': _normalize_signals(mapped.get('Signals')), 'Root Cause': _normalize_text_field(mapped.get('Root Cause')), 'Fix Strategy': _normalize_text_field(mapped.get('Fix Strategy')), 'Patch Digest': _normalize_text_field(mapped.get('Patch Digest')), 'Verification': _normalize_text_field(mapped.get('Verification'))}
        if out['Problem Summary'] is None:
            out['Problem Summary'] = out.get('Root Cause') or out.get('Fix Strategy') or out.get('Patch Digest') or out.get('Verification')
        if out['Root Cause'] is None and out.get('Problem Summary') is not None:
            out['Root Cause'] = out.get('Problem Summary')
        if any((out.get(k) is not None for k in EXPERIENCE_CARD_KEYS)) and out.get('Problem Summary') is not None:
            return out
        return None
    if all((k in parsed for k in LEGACY_OUTPUT_KEYS)):
        bug_description = _normalize_text_field(parsed.get('bug_description'))
        fix_experience = _normalize_text_field(parsed.get('fix_experience'))
        out = {'Problem Summary': bug_description, 'Signals': _normalize_signals(parsed.get('bug_keywords')), 'Root Cause': bug_description, 'Fix Strategy': fix_experience, 'Patch Digest': fix_experience, 'Verification': fix_experience}
        if out.get('Problem Summary') is not None:
            return out
        return None
    return None

def call_llm(client: OpenAI, prompt: str) -> Tuple[str, Dict[str, Optional[int]]]:
    resp = client.chat.completions.create(model=MODEL, messages=[{'role': 'system', 'content': 'You are a helpful code analysis assistant.'}, {'role': 'user', 'content': prompt}])
    content = (resp.choices[0].message.content or '').strip()
    usage_obj = getattr(resp, 'usage', None)
    if isinstance(usage_obj, dict):
        prompt_tokens = usage_obj.get('prompt_tokens')
        completion_tokens = usage_obj.get('completion_tokens')
        total_tokens = usage_obj.get('total_tokens')
    else:
        prompt_tokens = getattr(usage_obj, 'prompt_tokens', None)
        completion_tokens = getattr(usage_obj, 'completion_tokens', None)
        total_tokens = getattr(usage_obj, 'total_tokens', None)
    usage = {'prompt_tokens': int(prompt_tokens) if prompt_tokens is not None else None, 'completion_tokens': int(completion_tokens) if completion_tokens is not None else None, 'total_tokens': int(total_tokens) if total_tokens is not None else None}
    return (content, usage)

def process_single_row(index: Any, row: Dict[str, Any], client: OpenAI) -> Tuple[Any, Dict[str, Any]]:
    issue_content = row.get('content_preview', '') or row.get('issue_content', '') or row.get('content', '') or ''
    pr_title = row.get('pr_title', '') or ''
    pr_body = row.get('pr_body', '') or ''
    patch = row.get('patch', '') or ''
    prompt = generate_prompt(issue_content, pr_title, pr_body, patch)
    last_err = None
    last_content: Optional[str] = None
    for attempt in range(RETRIES + 1):
        try:
            content, usage = call_llm(client, prompt)
            last_content = content
            parsed = clean_and_parse_json(content)
            if not parsed:
                last_err = 'JSON Parse Failed'
            else:
                normalized = normalize_experience_card_output(parsed)
                if normalized:
                    normalized['__usage'] = usage
                    return (index, normalized)
                last_err = 'JSON Key/Schema Mismatch'
        except Exception as e:
            last_err = str(e)
        if attempt < RETRIES:
            time.sleep(RETRY_SLEEP_SEC * (attempt + 1))
    try:
        if FAIL_LOG_LIMIT > 0:
            global _FAIL_LOG_COUNT
            with _FAIL_LOG_LOCK:
                if _FAIL_LOG_COUNT < FAIL_LOG_LIMIT:
                    _FAIL_LOG_COUNT += 1
                    print(f'[WARN] Row {index} failed after retries: {last_err}')
                    if last_content:
                        preview = last_content.replace('\r', ' ').replace('\n', ' ')[:400]
                        print(f'[WARN] Model output preview: {preview}')
    except Exception:
        pass
    empty = {k: None for k in EXPERIENCE_CARD_KEYS}
    empty['__usage'] = None
    return (index, empty)
SAVE_INTERVAL = 100

def _has_glob_magic(s: str) -> bool:
    return any((ch in s for ch in ('*', '?', '[')))

def _expand_input_parquet_paths(input_spec: str) -> List[str]:
    spec = (input_spec or '').strip()
    if not spec:
        raise ValueError('Empty input parquet spec.')
    parts = [p.strip() for p in re.split('[;,]', spec) if p.strip()]
    if not parts:
        raise ValueError('Empty input parquet spec.')
    base_dir = Path(__file__).resolve().parent
    out: List[str] = []
    seen: Set[str] = set()

    def add_path(p: Path) -> None:
        p_str = str(p.resolve())
        if p_str not in seen:
            seen.add(p_str)
            out.append(p_str)
    for part in parts:
        part = os.path.expandvars(part).strip()
        if not part:
            continue
        matches: List[str] = []
        if _has_glob_magic(part):
            matches = glob.glob(part)
            if not matches and (not Path(part).is_absolute()):
                matches = glob.glob(str(base_dir / part))
            matches = sorted(matches)
        if matches:
            for m in matches:
                p = Path(m).expanduser()
                if p.exists():
                    add_path(p)
            continue
        p = Path(part).expanduser()
        if p.exists():
            add_path(p)
            continue
        if not p.is_absolute():
            alt = (base_dir / p).expanduser()
            if alt.exists():
                add_path(alt)
                continue
        raise FileNotFoundError(f'Input parquet not found: {part}')
    if not out:
        raise FileNotFoundError(f'No parquet inputs matched: {input_spec}')
    return out

def _read_input_parquet(input_spec: str) -> pd.DataFrame:
    paths = _expand_input_parquet_paths(input_spec)
    if len(paths) == 1:
        return pd.read_parquet(paths[0])
    dfs = [pd.read_parquet(p) for p in paths]
    return pd.concat(dfs, ignore_index=True)

def _infer_output_format(output_path: str, explicit_format: str) -> str:
    fmt = (explicit_format or 'auto').lower()
    if fmt in ('parquet', 'jsonl'):
        return fmt
    ext = os.path.splitext(output_path)[1].lower()
    if ext in ('.jsonl', '.json'):
        return 'jsonl'
    return 'parquet'

def _read_output_file(path: str, fmt: str) -> pd.DataFrame:
    if fmt == 'parquet':
        try:
            return pd.read_parquet(path)
        except Exception:
            try:
                df = pd.read_json(path, lines=True)
                print(f"[WARN] Failed to read output as parquet, but succeeded as JSONL: {path}. Consider using '--output-format jsonl' or renaming the file extension.")
                return df
            except Exception:
                raise
    if fmt == 'jsonl':
        try:
            return pd.read_json(path, lines=True)
        except Exception:
            try:
                df = pd.read_parquet(path)
                print(f"[WARN] Failed to read output as JSONL, but succeeded as parquet: {path}. Consider using '--output-format parquet' or renaming the file extension.")
                return df
            except Exception:
                raise
    raise ValueError(f'Unsupported output format: {fmt}')

def _find_parquet_problem_row_indices(df: pd.DataFrame) -> list:
    bad_indices = []
    string_like_cols = ['Problem Summary', 'Root Cause', 'Fix Strategy', 'Patch Digest', 'Verification']
    cols_to_check = [c for c in string_like_cols if c in df.columns]
    for c in cols_to_check:
        for idx, v in df[c].items():
            if isinstance(v, (dict, list, tuple)):
                bad_indices.append(idx)
                break
    return bad_indices

def _write_output_file(df: pd.DataFrame, path: str, fmt: str) -> None:
    if fmt == 'parquet':
        global SKIPPED_PARQUET_ROW_INDICES

        def _write_parquet_atomic(to_write: pd.DataFrame) -> None:
            tmp_path = f'{path}.tmp'
            to_write.to_parquet(tmp_path, index=False)
            os.replace(tmp_path, path)
        df_to_write = df.drop(index=list(SKIPPED_PARQUET_ROW_INDICES), errors='ignore') if SKIPPED_PARQUET_ROW_INDICES else df
        try:
            _write_parquet_atomic(df_to_write)
            return
        except Exception:
            bad_indices = _find_parquet_problem_row_indices(df_to_write)
            if not bad_indices:
                raise
            before = len(SKIPPED_PARQUET_ROW_INDICES)
            SKIPPED_PARQUET_ROW_INDICES.update(bad_indices)
            newly_skipped = len(SKIPPED_PARQUET_ROW_INDICES) - before
            df_clean = df.drop(index=list(SKIPPED_PARQUET_ROW_INDICES), errors='ignore')
            _write_parquet_atomic(df_clean)
            print(f'[WARN] Parquet write recovered by skipping {newly_skipped} new problematic rows (total skipped: {len(SKIPPED_PARQUET_ROW_INDICES)}).')
            return
    if fmt == 'jsonl':
        tmp_path = f'{path}.tmp'
        df.to_json(tmp_path, orient='records', lines=True, force_ascii=False)
        os.replace(tmp_path, path)
        return
    raise ValueError(f'Unsupported output format: {fmt}')

def main():
    import argparse
    parser = argparse.ArgumentParser(description='Generate Experience Card fields (Problem Summary / Signals / Root Cause / Fix Strategy / Patch Digest / Verification)')
    parser.add_argument('--input', default=INPUT_PARQUET, help='Input parquet path(s). Supports a single path, a comma/semicolon-separated list, or a glob pattern (e.g. group_*.parquet).')
    parser.add_argument('--output', default=OUTPUT_PARQUET, help='Output parquet path')
    parser.add_argument('--output-format', default=OUTPUT_FORMAT, choices=['auto', 'parquet', 'jsonl'], help='Output format: auto (infer by extension), parquet, jsonl')
    parser.add_argument('--max-workers', type=int, default=MAX_WORKERS, help='Thread concurrency')
    parser.add_argument('--test', action='store_true', default=TEST_MODE, help='Test mode')
    parser.add_argument('--test-limit', type=int, default=TEST_LIMIT, help='Rows to process in test mode')
    parser.add_argument('--save-interval', type=int, default=SAVE_INTERVAL, help='Save progress every N rows')
    parser.add_argument('--input-cost-per-token', type=float, default=float(os.getenv('INPUT_COST_PER_TOKEN', str(DEFAULT_INPUT_COST_PER_TOKEN))), help='Cost per input (prompt) token')
    parser.add_argument('--output-cost-per-token', type=float, default=float(os.getenv('OUTPUT_COST_PER_TOKEN', str(DEFAULT_OUTPUT_COST_PER_TOKEN))), help='Cost per output (completion) token')
    args = parser.parse_args()
    if not API_KEY:
        raise RuntimeError('Missing API key.')
    args.output_format = _infer_output_format(args.output, args.output_format)
    client_kwargs: Dict[str, Any] = {'api_key': API_KEY}
    if BASE_URL:
        client_kwargs['base_url'] = BASE_URL
    client = OpenAI(**client_kwargs)
    print(f'Model: {MODEL}')
    print(f'API URL: {BASE_URL}')
    print(f'Output format: {args.output_format}')
    print(f'Cost per token: input={args.input_cost_per_token} / output={args.output_cost_per_token}')
    print(f'Reading data: {args.input} ...')
    df = _read_input_parquet(args.input)
    if args.test:
        print(f'[WARN] Test mode, processing only first {args.test_limit} rows')
        df_to_process = df.head(args.test_limit).copy().reset_index(drop=True)
    else:
        print(f'[INFO] Full mode, processing all {len(df)} rows')
        df_to_process = df.copy().reset_index(drop=True)
    total_rows = len(df_to_process)
    resume_df = None
    if os.path.exists(args.output) and (not args.test):
        print(f'[INFO] Found existing progress file, attempting to resume...')
        try:
            if os.path.getsize(args.output) == 0:
                raise ValueError('Output file exists but is empty.')
            resume_df = _read_output_file(args.output, args.output_format)
        except Exception as e:
            print(f'[WARN] Failed to read existing progress file: {args.output}')
            print(f'[WARN] Reason: {e}')
            backup_path = f'{args.output}.corrupt_{time.strftime('%Y%m%d_%H%M%S')}'
            try:
                os.replace(args.output, backup_path)
                print(f'[WARN] Renamed the progress file to: {backup_path}')
            except Exception as e2:
                print(f'[WARN] Could not rename the progress file: {e2}')
            resume_df = None
    if resume_df is not None:
        existing_df = resume_df
        for col in EXPERIENCE_CARD_KEYS:
            if col not in existing_df.columns:
                existing_df[col] = None
        processed_mask = existing_df['Problem Summary'].notna()
        processed_count = processed_mask.sum()
        print(f'[OK] Already processed: {processed_count} / {total_rows}')
        df_to_process = existing_df.copy()
        pending_indices = df_to_process[~processed_mask].index.tolist()
        if not pending_indices:
            print(f'[OK] All done, nothing to process')
            return
        print(f'[INFO] Pending: {len(pending_indices)} rows')
    else:
        for col in EXPERIENCE_CARD_KEYS:
            if col not in df_to_process.columns:
                df_to_process[col] = None
        pending_indices = df_to_process.index.tolist()
        print(f'[INFO] First run, processing all {len(pending_indices)} rows')
    print(f'Starting concurrent processing (threads: {args.max_workers})...')
    rows_to_process = df_to_process.loc[pending_indices].to_dict(orient='index')
    completed_count = 0
    total_prompt_tokens = 0
    total_completion_tokens = 0
    usage_available_count = 0
    usage_missing_count = 0
    with ThreadPoolExecutor(max_workers=args.max_workers) as executor:
        future_tasks = {executor.submit(process_single_row, idx, row, client): idx for idx, row in rows_to_process.items()}
        for future in tqdm(as_completed(future_tasks), total=len(future_tasks), desc='Processing'):
            idx, result = future.result()
            df_to_process.at[idx, 'Problem Summary'] = result.get('Problem Summary')
            df_to_process.at[idx, 'Signals'] = result.get('Signals')
            df_to_process.at[idx, 'Root Cause'] = result.get('Root Cause')
            df_to_process.at[idx, 'Fix Strategy'] = result.get('Fix Strategy')
            df_to_process.at[idx, 'Patch Digest'] = result.get('Patch Digest')
            df_to_process.at[idx, 'Verification'] = result.get('Verification')
            usage = result.get('__usage') or {}
            pt = usage.get('prompt_tokens')
            ct = usage.get('completion_tokens')
            tt = usage.get('total_tokens')
            if pt is None and tt is not None and (ct is not None):
                pt = tt - ct
            if ct is None and tt is not None and (pt is not None):
                ct = tt - pt
            if isinstance(pt, int) and isinstance(ct, int):
                total_prompt_tokens += pt
                total_completion_tokens += ct
                usage_available_count += 1
            else:
                usage_missing_count += 1
            completed_count += 1
            if completed_count % args.save_interval == 0:
                _write_output_file(df_to_process, args.output, args.output_format)
                success_so_far = df_to_process['Problem Summary'].notna().sum()
                input_cost = total_prompt_tokens * args.input_cost_per_token
                output_cost = total_completion_tokens * args.output_cost_per_token
                total_cost = input_cost + output_cost
                print(f'\n[SAVE] Progress saved ({success_so_far}/{total_rows}) | tokens(in/out)={total_prompt_tokens}/{total_completion_tokens} | cost={total_cost:.6f}')
    success_count = df_to_process['Problem Summary'].notna().sum()
    print(f'\nProcessing complete. Successfully parsed: {success_count} / {total_rows}')
    input_cost = total_prompt_tokens * args.input_cost_per_token
    output_cost = total_completion_tokens * args.output_cost_per_token
    total_cost = input_cost + output_cost
    print('\n=== Token & Cost Summary ===')
    print(f'prompt_tokens   : {total_prompt_tokens}')
    print(f'completion_tokens: {total_completion_tokens}')
    print(f'total_tokens    : {total_prompt_tokens + total_completion_tokens}')
    print(f'input_cost      : {input_cost:.6f}')
    print(f'output_cost     : {output_cost:.6f}')
    print(f'total_cost      : {total_cost:.6f}')
    if usage_missing_count:
        print(f'[WARN] Usage missing for {usage_missing_count} rows (available: {usage_available_count}), cost may be underestimated')
    print(f'Saving to: {args.output}')
    _write_output_file(df_to_process, args.output, args.output_format)
    print('[OK] Saved successfully!')
    if args.output_format == 'parquet':
        print(f'[SUMMARY] Total skipped rows due to parquet serialization errors: {len(SKIPPED_PARQUET_ROW_INDICES)}')
    print('\n=== Preview ===')
    for i, r in df_to_process.head(2).iterrows():
        print(f'\n[ID: {i}]')
        print(f'Problem Summary: {r.get('Problem Summary')}')
        print(f'Signals        : {r.get('Signals')}')
        print(f'Root Cause     : {r.get('Root Cause')}')
        print(f'Fix Strategy   : {str(r.get('Fix Strategy'))[:160]}...')
        print(f'Patch Digest   : {str(r.get('Patch Digest'))[:160]}...')
        print(f'Verification   : {str(r.get('Verification'))[:160]}...')
if __name__ == '__main__':
    main()
