'use client';
import React, { useEffect, useRef, useState, type FormEvent, type ReactNode } from 'react';
import { Alert, Button, Card, Empty, Space, Spin, Tabs, Tag } from 'antd';
import { useLanguage } from '@/context/LanguageContext';
import * as api from '@/services/ekohPersonal';
import * as c from './contracts';
import NativeDossierPanel from './NativeDossierPanel';
const prefix = 'ui.ekoh.personal.';
const useLabels = () => { const { t } = useLanguage(); return (key: string) => t(prefix + key, undefined, key); };
const box = 'rounded border border-solid border-gray-400 bg-transparent p-2 w-full';
const pretty = (v: unknown) => JSON.stringify(v, null, 2) ?? '';
const asText = (v: unknown) => typeof v === 'string' ? v : '';
const asObject = (v: unknown): c.Json => v && typeof v === 'object' && !Array.isArray(v) ? v as c.Json : {};
const asLines = (v: unknown) => Array.isArray(v) ? v.join('\n') : '';
const localDate = (date: Date) => new Date(date.getTime() - date.getTimezoneOffset() * 60000).toISOString().slice(0, 16);
function errorCode(e: unknown): string { const data = (e as {
    response?: {
        data?: {
            code?: unknown;
        };
        status?: number;
    };
})?.response; return typeof data?.data?.code === 'string' ? data.data.code : data?.status ? `HTTP ${data.status}` : e instanceof SyntaxError ? 'invalid_json' : e instanceof Error && /^(invalid_[a-z_]+)$/.test(e.message) ? e.message : 'request_failed'; }
function useAction() {
    const [busy, setBusy] = useState(false), [error, setError] = useState('');
    const active = useRef(false), locked = useRef(false);
    useEffect(() => { active.current = true; return () => { active.current = false; }; }, []);
    async function run(fn: () => Promise<void>) { if (locked.current)
        return; locked.current = true; setBusy(true); setError(''); try {
        await fn();
    }
    catch (e) {
        if (active.current)
            setError(errorCode(e));
    }
    finally {
        locked.current = false;
        if (active.current)
            setBusy(false);
    } }
    return { busy, error, run };
}
function ErrorNotice({ error }: {
    error: string;
}) { const l = useLabels(); return error ? <Alert type="error" showIcon message={l('error')} description={error}/> : null; }
function Detail({ value, label }: {
    value: unknown;
    label?: string;
}) { const l = useLabels(); return <details><summary>{label ?? l('details')}</summary><pre className="max-h-96 overflow-auto whitespace-pre-wrap break-all text-xs">{pretty(value)}</pre></details>; }
function Field({ name, value = '', type = 'text', required = false, area = false, label, min, max, step, readOnly = false }: {
    name: string;
    value?: string | number;
    type?: string;
    required?: boolean;
    area?: boolean;
    label?: string;
    min?: number;
    max?: number;
    step?: number;
    readOnly?: boolean;
}) { const l = useLabels(); return <label className="block min-w-0 space-y-1"><span>{label ?? l(name)}</span>{area ? <textarea className={box} name={name} defaultValue={value} required={required} rows={3} readOnly={readOnly}/> : <input className={box} name={name} defaultValue={value} type={type} required={required} min={min} max={max} step={step} readOnly={readOnly}/>}</label>; }
function Select({ name, values, value, onChange, label }: {
    name: string;
    values: readonly string[];
    value?: string;
    onChange?: (v: string) => void;
    label?: string;
}) { const l = useLabels(); return <label className="block space-y-1"><span>{label ?? l(name)}</span><select className={box} name={name} defaultValue={value ?? values[0]} onChange={e => onChange?.(e.target.value)}>{values.map(v => <option key={v} value={v}>{v === 'discovery' ? l('discovery_purpose') : v === '' ? l('not_measured') : l(v)}</option>)}</select></label>; }
function CataloguePicker({ kind, name, initial = [], single = false }: {
    kind: c.Kind;
    name: string;
    initial?: string[];
    single?: boolean;
}) {
    const l = useLabels();
    const { language } = useLanguage();
    const [query, setQuery] = useState(''), [rows, setRows] = useState<c.CatalogueRow[]>([]), [selected, setSelected] = useState(initial), [labels, setLabels] = useState<Record<string, string>>({}), [offset, setOffset] = useState(0), [next, setNext] = useState<number | null>(null);
    const a = useAction();
    async function load(n: number) { setRows([]); setNext(null); const result = await api.searchCatalogue(query, kind, language, n); setRows(result.results.filter(r => r.status === 'released')); setOffset(n); setNext(result.next_offset); }
    return <div className="space-y-2 rounded border border-solid border-gray-400 p-3"><strong>{l(kind)}</strong><input type="hidden" name={name} value={single ? selected[0] ?? '' : selected.join('\n')}/><div className="flex flex-wrap gap-2"><input className="min-w-32 flex-1 rounded border border-solid border-gray-400 bg-transparent p-2" aria-label={l('catalogue_query') + ' ' + l(kind)} value={query} disabled={a.busy} onChange={e => { setQuery(e.target.value); setRows([]); setNext(null); setOffset(0); }}/><Button disabled={!query.trim() || a.busy} onClick={() => void a.run(() => load(0))}>{l('search')}</Button></div><ErrorNotice error={a.error}/><div className="space-y-1">{rows.map(r => <Button className="!h-auto !whitespace-normal text-left" block key={r.uri} disabled={selected.includes(r.uri)} onClick={() => { setSelected(s => single ? [r.uri] : [...s, r.uri]); setLabels(v => ({ ...v, [r.uri]: r.label ?? r.uri })); }}>{r.label ?? r.uri} ({r.label_locale ?? '—'})</Button>)}</div>{(offset > 0 || next !== null) && <Space><Button disabled={a.busy || offset === 0} onClick={() => void a.run(() => load(Math.max(0, offset - 25)))}>{l('previous')}</Button><Button disabled={a.busy || next === null} onClick={() => void a.run(() => load(next ?? 0))}>{l('next')}</Button></Space>}{selected.map(uri => <div key={uri} className="flex items-center gap-2 break-all"><span className="flex-1">{labels[uri] ?? uri}</span><Button size="small" onClick={() => setSelected(s => s.filter(v => v !== uri))}>{l('remove')}</Button></div>)}</div>;
}
function RefPickers({ data = {} }: {
    data?: c.Json;
}) { return <div className="grid gap-3 md:grid-cols-3">{c.refFields.map((f, i) => <CataloguePicker key={f} kind={c.kinds[i]!} name={f} initial={c.lines(asLines(data[f]))}/>)}</div>; }
function ExperienceFields({ data }: {
    data: c.Json;
}) { const l = useLabels(); const ctx = asObject(data.context); return <><div className="grid gap-3 md:grid-cols-2"><Select name="context_kind" values={['employment', 'practice', 'training', 'mentoring', 'volunteering', 'other']} value={asText(ctx.kind) || 'employment'}/>{['organization_label', 'department', 'role_title'].map(k => <Field key={k} name={k} value={asText(ctx[k])}/>)}<Field name="start" type="date" value={asText(ctx.start)}/><Field name="end" type="date" value={asText(ctx.end)}/></div><Field name="conditions" area value={asText(ctx.conditions)}/><Field name="task" required area value={asText(data.task)}/><Field name="contribution" required area value={asText(data.contribution)}/><Field name="outcome" area value={asText(data.outcome)}/><Select name="performance_state" values={['declared', 'assigned', 'performed_claimed', 'contribution_unknown']} value={asText(data.performance_state) || 'declared'}/><RefPickers data={asObject(data.semantic_refs)}/><details><summary>{l('orgo_task')}</summary><p>{l('orgo_help')}</p><Field name="orgo_task" area value={data.orgo_task ? pretty(data.orgo_task) : ''}/></details></>; }
function ExperienceLink({ initial }: {
    initial: c.Json;
}) {
    const l = useLabels();
    const a = useAction();
    const [link, setLink] = useState(initial), [page, setPage] = useState<c.Page<c.RecordRow> | null>(null), [offset, setOffset] = useState(0);
    async function load(n: number) { setPage(null); const p = await api.dossierPage('experience', n); setPage(p); setOffset(n); }
    return <Card size="small" title={l('experience_link')}><input type="hidden" name="experience_id" value={asText(link.experience_id)}/><input type="hidden" name="experience_revision" value={typeof link.revision === 'number' ? link.revision : ''}/>{link.experience_id ? <><p className="break-all">{asText(link.experience_id)} · {l('revision')} {String(link.revision)}</p><Button onClick={() => setLink({})}>{l('remove')}</Button></> : <p>{l('not_linked')}</p>}<Button loading={a.busy} onClick={() => void a.run(() => load(0))}>{l('select_experience')}</Button><ErrorNotice error={a.error}/>{page?.results.filter(r => r.state !== 'withdrawn').map(row => <div key={c.recordId(row)} className="my-2"><Button className="!h-auto !whitespace-normal" block onClick={() => { setLink({ experience_id: c.recordId(row), revision: row.revision }); setPage(null); }}>{asText(row.declaration?.task) || c.recordId(row)} · {l('revision')} {row.revision}</Button></div>)}{page && <Space><Button disabled={a.busy || offset === 0} onClick={() => void a.run(() => load(Math.max(0, offset - 25)))}>{l('previous')}</Button><Button disabled={a.busy || page.next_offset == null} onClick={() => void a.run(() => load(page.next_offset ?? 0))}>{l('next')}</Button></Space>}</Card>;
}
function ExistingValuations({ initial }: {
    initial: unknown;
}) {
    const l = useLabels();
    const [raw, setRaw] = useState(pretty(initial ?? []));
    let values: unknown[] | null = null;
    try {
        values = c.jsonArray(raw);
    }
    catch { /* Preserve invalid advanced edits until corrected. */ }
    return <div className="space-y-2">{values?.map((v, i) => { const obj = asObject(v); return <div key={i} className="flex flex-wrap items-center gap-2"><span className="flex-1">{l(asText(obj.dimension))}: {obj.value === undefined ? l(asText(obj.value_state)) : String(obj.value)} · {asText(obj.assessed_on)}</span><Button size="small" onClick={() => setRaw(pretty(values!.filter((_, j) => j !== i)))}>{l('remove')}</Button></div>; })}<details><summary>{l('advanced_valuations')}</summary><p>{l('advanced_valuation_help')}</p><label className="block"><span>{l('valuations')}</span><textarea name="valuations" rows={6} className={box} value={raw} onChange={e => setRaw(e.target.value)}/></label></details></div>;
}
function CompetenceFields({ data }: {
    data: c.Json;
}) {
    const l = useLabels();
    const [kind, setKind] = useState<c.Kind>(data.kind === 'knowledge' ? 'knowledge' : 'know-how');
    const link = asObject(data.experience);
    return <><Select name="kind" values={['know-how', 'knowledge']} value={kind} onChange={v => setKind(v as c.Kind)}/><CataloguePicker key={kind} kind={kind} name="uri" single initial={data.kind === kind && typeof data.uri === 'string' ? [data.uri] : []}/><Field name="note" value={asText(data.note)} area/><ExperienceLink initial={link}/><Card size="small" title={l('measurements')}><p>{l('measurement_help')}</p><div className="grid gap-3 md:grid-cols-3">{c.dimensions.filter(d => d !== 'ability_to_teach' && d !== 'duration').map(d => <Field key={d} name={'measure_' + d} label={l(d)} type="number" min={0} max={100} step={0.01}/>)}<Select name="measure_ability_to_teach" label={l('ability_to_teach')} values={['', 'true', 'false']}/></div><Field name="assessed_on" type="date" value={localDate(new Date()).slice(0, 10)}/><Field name="valuation_context" area/><ExistingValuations initial={data.valuations}/></Card><Card size="small" title={l('citations')}><Alert type="info" message={l('citation_warning')}/>{['assertion_refs', 'provenance_refs', 'evidence_refs', 'validation_refs'].map(k => <Field key={k} name={k} value={asLines(data[k])} area/>)}<details><summary>{l('candidate_citation')}</summary><Field name="candidate_citation" area value={data.candidate_citation ? pretty(data.candidate_citation) : ''}/></details></Card></>;
}
function Dossier({ resource, onShare }: {
    resource: c.Resource;
    onShare: (r: c.Resource, row: c.RecordRow) => void;
}) {
    const l = useLabels();
    const a = useAction();
    const [page, setPage] = useState<c.Page<c.RecordRow> | null>(null), [offset, setOffset] = useState(0), [editing, setEditing] = useState<{
        id: string;
        row: c.RecordRow | null;
    } | null>(null), [history, setHistory] = useState<c.RecordRow | null>(null), [saved, setSaved] = useState(false);
    async function load(n = 0) { setPage(null); setHistory(null); const result = await api.dossierPage(resource, n); setPage(result); setOffset(n); }
    useEffect(() => { void a.run(() => load()); }, []); // scoped component is remounted on resource/world change
    function edit(row: c.RecordRow | null) { setSaved(false); setHistory(null); setEditing({ id: row ? c.recordId(row) : crypto.randomUUID(), row }); }
    function submit(e: FormEvent<HTMLFormElement>) { e.preventDefault(); if (!editing)
        return; const form = new FormData(e.currentTarget); void a.run(async () => { const payload = resource === 'experience' ? c.experience(form) : c.competence(form); await api.saveDossier(resource, editing.id, c.command((editing.row?.revision ?? 0) + 1, payload)); setEditing(null); setSaved(true); await load(offset); }); }
    return <Space direction="vertical" size="middle" className="w-full"><ErrorNotice error={a.error}/>{saved && <Alert type="success" message={l('saved')}/>}<Space wrap><Button type="primary" disabled={a.busy} onClick={() => edit(null)}>{l('create')}</Button><Button disabled={a.busy} onClick={() => void a.run(() => load(offset))}>{l('refresh')}</Button></Space>{editing && <Card title={editing.row ? l('revise') : l('create')}><Alert type="info" message={l('declaration_notice')}/><form key={editing.id + String(editing.row?.revision)} onSubmit={submit} className="space-y-3"><fieldset disabled={a.busy} className="space-y-3 border-0 p-0">{resource === 'experience' ? <ExperienceFields data={editing.row?.declaration ?? {}}/> : <CompetenceFields data={editing.row?.declaration ?? {}}/>}<Space><Button htmlType="submit" type="primary" loading={a.busy}>{l('save')}</Button><Button onClick={() => setEditing(null)}>{l('cancel')}</Button></Space></fieldset></form></Card>}{a.busy && !page ? <Spin /> : null}{page?.results.length === 0 && <Empty description={l('empty')}/>} {page?.results.map(row => <Card size="small" key={c.recordId(row)} title={asText(row.declaration?.task) || asText(row.declaration?.uri) || l('withdrawn')}><p className="break-all text-xs">{c.recordId(row)} · {l('revision')} {row.revision}</p><Tag>{l(row.state)}</Tag>{row.experience_state && <Tag>{l(row.experience_state)}</Tag>}{row.citation_state && <Tag>{l(row.citation_state)}</Tag>}<Detail value={row.declaration}/><Space wrap>{row.state !== 'withdrawn' && <><Button disabled={a.busy} onClick={() => edit(row)}>{l('revise')}</Button><Button disabled={a.busy} onClick={() => onShare(resource, row)}>{l('share')}</Button><Button danger disabled={a.busy} onClick={() => { if (window.confirm(l('withdraw_confirm')))
        void a.run(async () => { await api.saveDossier(resource, c.recordId(row), c.command(row.revision + 1, null)); setEditing(null); await load(offset); }); }}>{l('withdraw')}</Button></>}{row.revision > 1 && <Button disabled={a.busy} onClick={() => { const value = window.prompt(l('revision_prompt'), String(row.revision - 1)); if (value)
        void a.run(async () => setHistory(await api.dossierRevision(resource, c.recordId(row), c.positive(value)))); }}>{l('history')}</Button>}</Space></Card>)}{history && <Card title={l('history')}><Detail value={history}/><Button onClick={() => setHistory(null)}>{l('close')}</Button></Card>}<Space><Button disabled={a.busy || offset === 0} onClick={() => void a.run(() => load(Math.max(0, offset - 25)))}>{l('previous')}</Button><Button disabled={a.busy || page?.next_offset == null} onClick={() => void a.run(() => load(page?.next_offset ?? 0))}>{l('next')}</Button></Space></Space>;
}
function Consent({ selection, ownerId, onClear }: {
    selection: {
        resource: c.Resource;
        row: c.RecordRow;
    } | null;
    ownerId: number;
    onClear: () => void;
}) {
    const l = useLabels();
    const a = useAction();
    const [page, setPage] = useState<c.Page<c.ConsentRow> | null>(null), [offset, setOffset] = useState(0), [purpose, setPurpose] = useState<c.Purpose>('consultation'), [projection, setProjection] = useState<c.Json | null>(null);
    const id = useRef<string | null>(null);
    async function load(n = 0) { setPage(null); const p = await api.consentPage(n); setPage(p); setOffset(n); }
    useEffect(() => { void a.run(() => load()); }, []);
    function submit(e: FormEvent<HTMLFormElement>) { e.preventDefault(); if (!selection)
        return; const form = new FormData(e.currentTarget); void a.run(async () => { const payload = c.consent(form, selection.resource, selection.row, purpose); id.current ??= crypto.randomUUID(); await api.saveConsent(id.current, payload); id.current = null; onClear(); await load(); }); }
    return <Space direction="vertical" className="w-full" size="middle"><Alert type="info" message={l('consent_help')}/><p>{l('own_id')}: <strong>{ownerId}</strong></p><ErrorNotice error={a.error}/>{selection ? <Card title={l('share')}><p className="break-all">{c.recordId(selection.row)} · {l('revision')} {selection.row.revision}</p><form className="space-y-3" onSubmit={submit}><fieldset disabled={a.busy} className="space-y-3 border-0 p-0"><Field name="recipient_id" type="number" min={1} required value={ownerId}/><Select name="purpose" values={['consultation', 'discovery', 'calculation', 'smart_vote']} value={purpose} onChange={v => setPurpose(v as c.Purpose)}/><Field name="organization_scope_id" type="number" min={1}/><div className="grid gap-3 md:grid-cols-2"><Field name="starts_at" type="datetime-local" required value={localDate(new Date())}/><Field name="expires_at" type="datetime-local" required value={localDate(new Date(Date.now() + 30 * 86400000))}/></div><p>{l('required_fields')}: {c.requiredFields(selection.resource).map(l).join(', ')}</p>{c.optionalFields(selection.resource, purpose).map(f => <label key={purpose + f} className="block"><input type="checkbox" name={`field_${f}`}/> {l(f)}</label>)}{purpose === 'calculation' && <Alert type="warning" message={l('inference_warning')}/>} {purpose === 'smart_vote' && <Alert type="warning" message={l('smart_vote_notice')}/>}<label className="block"><input type="checkbox" required/> {l('consent_confirm')}</label><Space><Button type="primary" htmlType="submit" loading={a.busy}>{l('authorize')}</Button><Button onClick={() => { id.current = null; onClear(); }}>{l('cancel')}</Button></Space></fieldset></form></Card> : <p>{l('select_resource_help')}</p>}<Button disabled={a.busy} onClick={() => void a.run(() => load(offset))}>{l('refresh')}</Button>{page?.results.length === 0 && <Empty description={l('empty')}/>} {page?.results.map(g => <Card key={g.grant_id} size="small" title={`${l(g.purpose === 'discovery' ? 'discovery_purpose' : g.purpose)} · ${l(g.state)}`}><p className="break-all">{g.grant_id}</p><p>{l('recipient_id')}: {g.recipient_id} · {l('revision')} {g.revision}</p><p>{new Date(g.starts_at).toLocaleString()} — {new Date(g.expires_at).toLocaleString()}</p><Detail value={g}/>{!g.revoked_at && <Button danger disabled={a.busy} onClick={() => { if (window.confirm(l('revoke_confirm')))
        void a.run(async () => { await api.revokeConsent(g.grant_id); await load(offset); }); }}>{l('revoke')}</Button>}</Card>)}<Space><Button disabled={a.busy || offset === 0} onClick={() => void a.run(() => load(Math.max(0, offset - 25)))}>{l('previous')}</Button><Button disabled={a.busy || page?.next_offset == null} onClick={() => void a.run(() => load(page?.next_offset ?? 0))}>{l('next')}</Button></Space><Card title={l('received')}><form className="space-y-3" onSubmit={e => { e.preventDefault(); const f = new FormData(e.currentTarget); setProjection(null); void a.run(async () => setProjection(await api.sharedProjection(c.text(f, 'grant_id'), c.text(f, 'read_purpose') === 'discovery' ? 'discovery' : 'consultation'))); }}><Field name="grant_id" required/><Select name="read_purpose" values={['consultation', 'discovery']}/><Button htmlType="submit" loading={a.busy}>{l('read')}</Button></form>{projection && <Detail value={projection}/>}</Card></Space>;
}
function LensFields({ name = 'A' }: {
    name?: string;
}) { const l = useLabels(); return <div className="space-y-3"><Field name="lens_name" required value={`Lens ${name}`}/><Select name="mapping" values={['published_direct', 'published_expanded', 'enriched_single']}/><Alert type="info" message={l('mapping_help')}/><div className="grid gap-3 md:grid-cols-3">{c.axes.map((axis, i) => <Field name={'weight_' + axis} key={axis} label={l(axis)} type="number" min={0} max={100} step={1} value={(name === 'B' ? [15, 75, 10] : [30, 50, 20])[i]} required/>)}</div><Field name="max_age_days" type="number" min={1} max={36525}/><details><summary>{l('scales')}</summary><Field name="scales" area value={pretty(c.defaultScales)}/></details></div>; }
function Scores({ domains }: {
    domains: c.Domain[];
}) { const l = useLabels(); const { formatNumber } = useLanguage(); return domains.length ? <div className="space-y-3">{domains.map(d => <div key={d.code}><div className="flex justify-between"><strong>CITE-F {d.code}</strong><span>{formatNumber(Number(d.score), { style: 'percent', maximumFractionDigits: 1 })}</span></div><progress aria-label={`CITE-F ${d.code}`} className="w-full" value={Number(d.score)} max={1}/>{d.metrics && <Detail label={l('metrics')} value={d.metrics}/>}</div>)}</div> : <Empty description={l('no_score')}/>; }
function LensPanel() {
    const l = useLabels();
    const a = useAction();
    const [readings, setReadings] = useState<[
        c.Reading | null,
        c.Reading | null
    ]>([null, null]);
    return <Space direction="vertical" className="w-full" size="middle"><Alert type="info" message={l('lens_notice')}/><ErrorNotice error={a.error}/><div className="grid gap-3 lg:grid-cols-2">{[0, 1].map(i => <Card key={i} title={`${l('reading')} ${i === 0 ? 'A' : 'B'}`}><form className="space-y-3" onSubmit={e => { e.preventDefault(); const f = new FormData(e.currentTarget); setReadings(old => i === 0 ? [null, old[1]] : [old[0], null]); void a.run(async () => { const r = await api.readExpertise(c.lens(f)); setReadings(old => i === 0 ? [r, old[1]] : [old[0], r]); }); }}><fieldset disabled={a.busy} className="space-y-3 border-0 p-0"><LensFields name={i === 0 ? 'A' : 'B'}/><Button type="primary" htmlType="submit" loading={a.busy}>{l('calculate')}</Button></fieldset></form>{readings[i] && <div className="mt-4 space-y-2"><Tag>{l(readings[i]!.state)}</Tag><p>{l('as_of')}: {readings[i]!.as_of}</p><Scores domains={readings[i]!.domains}/><Detail label={l('provenance')} value={readings[i]}/></div>}</Card>)}</div><Button onClick={() => setReadings([null, null])}>{l('clear')}</Button></Space>;
}
function SearchPanel() {
    const l = useLabels();
    const { language } = useLanguage();
    const a = useAction();
    const [result, setResult] = useState<c.Discovery | null>(null);
    const [query, setQuery] = useState<c.Json | null>(null);
    const [offset, setOffset] = useState(0);
    async function load(body: c.Json, n: number) { setResult(null); const response = await api.discoverExpertise({ ...body, offset: n }); setResult(response); setOffset(n); setQuery(body); }
    return <Space direction="vertical" className="w-full" size="middle"><Alert type="info" message={l('discovery_notice')}/><ErrorNotice error={a.error}/><form className="space-y-3" onSubmit={e => { e.preventDefault(); const f = new FormData(e.currentTarget); setResult(null); setQuery(null); void a.run(() => load(c.discovery(f, language), 0)); }}><fieldset disabled={a.busy} className="space-y-3 border-0 p-0"><RefPickers /><Field name="domain_codes"/><Field name="min_score" type="number" min={0} max={1} step={0.01}/><Field name="organization_scope_id" type="number" min={1}/><details><summary>{l('lens_for_domains')}</summary><LensFields /></details><Button type="primary" htmlType="submit" loading={a.busy}>{l('search')}</Button></fieldset></form>{result && <><p>{l('total')}: {result.total} · {l('as_of')}: {result.as_of}</p><Detail label={l('executed_query')} value={query}/><Detail label={l('catalogue_labels')} value={result.reference_labels}/>{result.results.length === 0 && <Empty description={l('empty')}/>} {result.results.map(p => <Card key={p.person_key} title={p.identity.display_name ?? p.identity.alias ?? l('pseudonym')}><Tag>{l(p.identity.level)}</Tag><Scores domains={p.domains}/>{p.matches.map((m, i) => <p key={i} className="break-all">{l(asText(m.kind))}: {result.reference_labels.find(r => r.uri === m.uri)?.label ?? asText(m.uri)}</p>)}<Detail label={l('provenance')} value={{ matches: p.matches, domains: p.domains }}/></Card>)}<Space><Button disabled={a.busy || offset === 0 || !query} onClick={() => { if (query)
        void a.run(() => load(query, Math.max(0, offset - 25))); }}>{l('previous')}</Button><Button disabled={a.busy || result.next_offset == null || !query} onClick={() => { if (query)
        void a.run(() => load(query, result.next_offset ?? 0)); }}>{l('next')}</Button><Button onClick={() => { setResult(null); setQuery(null); }}>{l('clear')}</Button></Space></>}</Space>;
}
export default function PersonalWorkspace({ ownerId, worldId, releaseId }: {
    ownerId: number;
    worldId: number;
    releaseId: number;
}) {
    const l = useLabels();
    const [tab, setTab] = useState('native'), [selection, setSelection] = useState<{
        resource: c.Resource;
        row: c.RecordRow;
    } | null>(null);
    const share = (resource: c.Resource, row: c.RecordRow) => { setSelection({ resource, row }); setTab('consent'); };
    // Render only the active panel: private data never enters the global query
    // cache, localStorage, or other World. Unmount clears forms/results.
    return <Space direction="vertical" className="w-full" size="middle"><Alert type="info" message={l('private_notice')}/><Tabs activeKey={tab} onChange={key => { setSelection(null); setTab(key); }} items={[{ key: 'native', label: 'Kristal EkoH' }, ...['experience', 'competence', 'consent', 'lens', 'discovery'].map(k => ({ key: k, label: l(k) }))]}/>{tab === 'native' && <NativeDossierPanel scope={{ world_id: worldId, release_id: releaseId }} onExperiences={() => setTab('experience')}/>}{tab === 'experience' && <Dossier key="experience" resource="experience" onShare={share}/>} {tab === 'competence' && <Dossier key="competence" resource="competence" onShare={share}/>} {tab === 'consent' && <Consent selection={selection} ownerId={ownerId} onClear={() => setSelection(null)}/>} {tab === 'lens' && <LensPanel />} {tab === 'discovery' && <SearchPanel />}<p className="text-xs">{l('attribution')}</p></Space>;
}
