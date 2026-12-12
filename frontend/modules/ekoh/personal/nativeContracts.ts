/** Keep original JSON decimal spellings and duplicate keys until server validation. */
export type Scope = { world_id: number; release_id: number };
export type Obj = Record<string, unknown>;
export type NativeContext = Scope & { subject_ref: string; native_admission: boolean };
export type Preview = { source_candidate_sha256: string; state_ref: string; revision: number; experience_count: number; reference_count: number; catalogue_resolved: boolean; lineage: string; native_admission: false };
export type Receipt = { state_ref: string; revision: number; experience_count: number; source_candidate_sha256: string; native_admission: true; projection: { type: string; id: string; revision: number }[] };
export type AdmissionRead = { scope: Scope; admission: Receipt | null; capsule: unknown };
export const MAX_BYTES = 1024 * 1024;
export function object(v: unknown): Obj {
    if (!v || typeof v !== 'object' || Array.isArray(v)) throw new Error('invalid_native_json');
    return v as Obj;
}
export const parse = (raw: string): Obj => object(JSON.parse(raw));
function bounded(raw: string) {
    if (new TextEncoder().encode(raw).length > MAX_BYTES) throw new Error('native_size_limit');
    return raw;
}
export function capsuleRaw(artifact: string, state?: string): string {
    const a = parse(bounded(artifact));
    if (state !== undefined) {
        parse(bounded(state));
        return bounded('{"artifact":'+artifact+', "state":'+state+'}');
    }
    if (!('artifact' in a) || !('state' in a)) throw new Error('invalid_native_json');
    return artifact;
}
export function documentOf(raw: string): Obj {
    return object(object(object(parse(raw).artifact).payload).document);
}
export function sameScope(a: Scope, b: Scope) {
    return a.world_id === b.world_id && a.release_id === b.release_id;
}
export function previewBody(scope: Scope, raw: string, operation: 'bind_blank' | 'preview') {
    return bounded('{"scope":'+JSON.stringify(scope)+',"operation":'+JSON.stringify(operation)+',"capsule":'+raw+'}');
}
export function admissionBody(scope: Scope, raw: string, preview: Preview, previous: number) {
    if (preview.native_admission !== false || !preview.catalogue_resolved ||
        preview.revision !== previous + 1 || !/^[a-f0-9]{64}$/.test(preview.source_candidate_sha256)) throw new Error('invalid_native_preview');
    return bounded('{"scope":'+JSON.stringify(scope)+',"accept":true,"expected_previous_revision":'+previous+
        ',"preview_sha256":'+JSON.stringify(preview.source_candidate_sha256)+',"capsule":'+raw+'}');
}
/** Extract a top-level JSON value without reserializing its numbers.
 * The source commitment is over Python compact JSON, not JS number formatting.
 */
export function rawMember(raw: string, key: string): string {
    parse(raw);
    let i = 0;
    const ws = () => { while (/\s/.test(raw[i] ?? '') && i < raw.length) i++; };
    const stringEnd = () => {
        if (raw[i++] !== '"') throw new Error('invalid_native_json');
        while (i < raw.length) {
            const c = raw[i++];
            if (c === '\\') i++;
            else if (c === '"') return;
        }
        throw new Error('invalid_native_json');
    };
    const valueEnd = () => {
        if (raw[i] === '"') { stringEnd(); return; }
        if (raw[i] === '{' || raw[i] === '[') {
            let depth = 0;
            while (i < raw.length) {
                if (raw[i] === '"') { stringEnd(); continue; }
                const c = raw[i++];
                if (c === '{' || c === '[') depth++;
                if (c === '}' || c === ']') depth--;
                if (!depth) return;
            }
        } else {
            while (i < raw.length && !/[,}\]]/.test(raw[i]!)) i++;
            return;
        }
        throw new Error('invalid_native_json');
    };
    ws(); i++;
    for (;;) {
        ws();
        if (raw[i] === '}') break;
        const start = i; stringEnd(); const k = JSON.parse(raw.slice(start, i));
        ws(); if (raw[i++] !== ':') throw new Error('invalid_native_json');
        ws(); const valueStart = i; valueEnd();
        if (k === key) return raw.slice(valueStart, i).trim();
        ws(); if (raw[i++] !== ',') break;
    }
    throw new Error('invalid_native_json');
}
