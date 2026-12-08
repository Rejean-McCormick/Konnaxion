/** Wire contracts of GC2a–e. No client-side authorization or scoring. */
export const release = '1.2.1';
export const axes = ['quality', 'expertise', 'frequency'] as const;
export const refFields = ['occupation_refs', 'skill_refs', 'knowledge_refs'] as const;
export const kinds = ['occupation', 'know-how', 'knowledge'] as const;
export type Kind = typeof kinds[number];
export type Resource = 'experience' | 'competence';
export type Purpose = 'discovery' | 'consultation' | 'calculation' | 'smart_vote';
export type Json = Record<string, unknown>;
export type References = Record<typeof refFields[number], string[]>;
export type RecordRow = {
    experience_id?: string;
    competence_id?: string;
    revision: number;
    state: string;
    declaration: Json | null;
    experience_state?: string;
    citation_state?: string;
    valuation_state?: string;
};
export type ConsentRow = {
    grant_id: string;
    resource_type: Resource;
    resource_id: string;
    revision: number;
    recipient_id: number;
    purpose: Purpose;
    fields: string[];
    starts_at: string;
    expires_at: string;
    state: string;
    revoked_at: string | null;
    organization_scope_id?: number;
};
export type Page<T> = {
    results: T[];
    next_offset: number | null;
};
export type CatalogueRow = {
    uri: string;
    label: string | null;
    status: string;
    label_locale: string | null;
};
export type Domain = {
    code: string;
    score: string;
    metrics?: Record<string, string>;
    sources?: Json[];
};
export type Reading = {
    state: string;
    as_of: string;
    lens: Json;
    reading_sha256: string;
    domains: Domain[];
    explanations: Json[];
    inputs: Json[];
};
export type Person = {
    person_key: string;
    identity: {
        level: string;
        display_name?: string;
        alias?: string;
    };
    matches: Json[];
    domains: Domain[];
};
export type Discovery = Page<Person> & {
    total: number;
    as_of: string;
    lens: Json | null;
    reference_labels: CatalogueRow[];
};
export const selfMethod = 'ekoh-personal-self-assessment/1';
export const selfScale = 'urn:ekoh:scale:personal-0-100:1';
export const dimensions = ['quality', 'mastery', 'frequency', 'complexity', 'autonomy', 'responsibility', 'duration', 'ability_to_teach'] as const;
export function text(form: FormData, key: string): string { return String(form.get(key) ?? '').trim(); }
export function lines(value: string): string[] { return value.split(/[\n,]/).map(v => v.trim()).filter(Boolean); }
export function refs(form: FormData): References { return { occupation_refs: lines(text(form, 'occupation_refs')), skill_refs: lines(text(form, 'skill_refs')), knowledge_refs: lines(text(form, 'knowledge_refs')) }; }
export function optional(form: FormData, keys: string[]): Json { return Object.fromEntries(keys.flatMap(k => text(form, k) ? [[k, text(form, k)]] : [])); }
export function positive(value: string): number { const n = Number(value); if (!/^\d+$/.test(value) || !Number.isSafeInteger(n) || n < 1 || n > 2147483647)
    throw new Error('invalid_id'); return n; }
export function numberIn(value: string, lo: number, hi: number): number { const n = Number(value); if (!value.trim() || !Number.isFinite(n) || n < lo || n > hi)
    throw new Error('invalid_number'); return n; }
export function jsonObject(value: string): Json { const v: unknown = JSON.parse(value); if (!v || typeof v !== 'object' || Array.isArray(v))
    throw new Error('invalid_json_object'); return v as Json; }
export function jsonArray(value: string): unknown[] { const v: unknown = JSON.parse(value); if (!Array.isArray(v))
    throw new Error('invalid_json_array'); return v; }
export function recordId(row: RecordRow): string { return row.experience_id ?? row.competence_id ?? ''; }
export function command(revision: number, declaration: Json | null): Json { return declaration === null ? { revision, withdrawn: true } : { revision, declaration }; }
export function experience(form: FormData): Json {
    const context = { kind: text(form, 'context_kind'), ...optional(form, ['organization_label', 'department', 'role_title', 'start', 'end', 'conditions']) };
    const orgo = text(form, 'orgo_task');
    return { format: 'ekoh.personal-declaration/1', esco_release: release, context, task: text(form, 'task'), contribution: text(form, 'contribution'), performance_state: text(form, 'performance_state'), semantic_refs: refs(form), ...optional(form, ['outcome']), ...(orgo ? { orgo_task: jsonObject(orgo) } : {}) };
}
export function competence(form: FormData): Json {
    const link = text(form, 'experience_id');
    const citation = text(form, 'candidate_citation');
    const valuations = jsonArray(text(form, 'valuations') || '[]');
    for (const dimension of dimensions) {
        const raw = text(form, `measure_${dimension}`);
        if (!raw)
            continue;
        const boolean = dimension === 'ability_to_teach';
        if (boolean && !['true', 'false'].includes(raw))
            throw new Error('invalid_boolean');
        valuations.push({ dimension, value_semantics: boolean ? 'boolean' : 'scalar', value_state: 'known', value: boolean ? raw === 'true' : numberIn(raw, 0, 100), method: selfMethod, scale: selfScale, assessed_on: text(form, 'assessed_on'), basis: 'self_assessed', context: text(form, 'valuation_context') });
    }
    return { format: 'ekoh.competence-declaration/1', esco_release: release, kind: text(form, 'kind'), uri: text(form, 'uri'), ...optional(form, ['note']), ...(link ? { experience: { experience_id: link, revision: positive(text(form, 'experience_revision')) } } : {}), ...(citation ? { candidate_citation: jsonObject(citation) } : {}), ...Object.fromEntries(['assertion_refs', 'provenance_refs', 'evidence_refs', 'validation_refs'].map(k => [k, lines(text(form, k))])), valuations };
}
export function requiredFields(resource: Resource): string[] { return resource === 'experience' ? ['semantic_refs'] : ['kind', 'uri']; }
export function optionalFields(resource: Resource, purpose: Purpose): string[] {
    if (purpose === 'consultation')
        return resource === 'experience' ? ['context', 'task', 'contribution', 'outcome', 'performance_state'] : ['note', 'valuations'];
    if (purpose === 'calculation' || purpose === 'smart_vote')
        return resource === 'experience' ? ['performance_state'] : ['valuations'];
    return [];
}
export function consent(form: FormData, resource: Resource, row: RecordRow, purpose: Purpose): Json {
    const scope = text(form, 'organization_scope_id');
    return { format: 'ekoh.consent/1', resource_type: resource, resource_id: recordId(row), revision: row.revision, recipient_id: positive(text(form, 'recipient_id')), purpose, fields: [...requiredFields(resource), ...optionalFields(resource, purpose).filter(f => form.get(`field_${f}`) === 'on')], starts_at: new Date(text(form, 'starts_at')).toISOString(), expires_at: new Date(text(form, 'expires_at')).toISOString(), ...(scope ? { organization_scope_id: positive(scope) } : {}) };
}
export const defaultScales = Object.fromEntries(axes.map(a => [a, { method: selfMethod, scale: selfScale, semantics: 'scalar', min: 0, max: 100 }]));
export function lens(form: FormData): Json {
    const weights = Object.fromEntries(axes.map(a => [a, numberIn(text(form, `weight_${a}`), 0, 100)]));
    if (Object.values(weights).some(v => !Number.isInteger(v)) || !Object.values(weights).some(v => v > 0))
        throw new Error('invalid_lens_weights');
    const age = text(form, 'max_age_days');
    return { format: 'ekoh.expertise-lens/1', name: text(form, 'lens_name'), basis: 'self_assessed', mapping: text(form, 'mapping'), weights, scales: jsonObject(text(form, 'scales')), max_age_days: age ? positive(age) : null };
}
export function discovery(form: FormData, locale: string, offset = 0): Json {
    const domain_codes = lines(text(form, 'domain_codes'));
    const min = text(form, 'min_score');
    const scope = text(form, 'organization_scope_id');
    return { format: 'ekoh.expertise-discovery/1', esco_release: release, ...refs(form), domain_codes, locale, limit: 25, offset, ...(domain_codes.length ? { lens: lens(form), ...(min ? { min_score: numberIn(min, 0, 1) } : {}) } : {}), ...(scope ? { organization_scope_id: positive(scope) } : {}) };
}
