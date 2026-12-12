'use client';
import React, { useEffect, useRef, useState } from 'react';
import { Alert, Button, Card, Space, Tag, Spin } from 'antd';
import { useLanguage } from '@/context/LanguageContext';
import * as api from '@/services/ekohNative';
import NativeExperienceEditor from './NativeExperienceEditor';
import { capsuleRaw, documentOf, object, rawMember, sameScope, MAX_BYTES, type Scope, type Preview, type Receipt, type NativeContext, type AdmissionRead } from './nativeContracts';

const text = (v: unknown) => typeof v === 'string' ? v : '';
function errorMessage(e: unknown) {
    const response = (e as { response?: { data?: { code?: unknown }; status?: number } })?.response;
    return typeof response?.data?.code === 'string' ? response.data.code : response?.status ? 'HTTP ' + response.status :
        e instanceof Error && /^[a-z_]+$/.test(e.message) ? e.message : 'request_failed';
}
function download(raw: string) {
    const url = URL.createObjectURL(new Blob([raw], { type: 'application/json' }));
    const a = document.createElement('a'); a.href = url; a.download = 'Kristal-EkoH.json'; a.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
}

export default function NativeDossierPanel({ scope, onExperiences }: { scope: Scope; onExperiences: () => void }) {
    const { language } = useLanguage();
    const l = (fr: string, en: string) => language === 'fr' ? fr : en;
    const [context, setContext] = useState<NativeContext | null>(null);
    const [receipt, setReceipt] = useState<Receipt | null>(null);
    const [saved, setSaved] = useState('');
    const [artifact, setArtifact] = useState<File | null>(null);
    const [state, setState] = useState<File | null>(null);
    const [raw, setRaw] = useState('');
    const [preview, setPreview] = useState<Preview | null>(null);
    const [confirmed, setConfirmed] = useState(false);
    const [editRef, setEditRef] = useState<string | null | undefined>(undefined);
    const [busy, setBusy] = useState(false);
    const [loaded, setLoaded] = useState(false);
    const [error, setError] = useState('');
    const [notice, setNotice] = useState('');
    const alive = useRef(false), lock = useRef(false);
    const scopeRef = useRef(scope);
    async function run(job: () => Promise<void>) {
        if (lock.current) return;
        lock.current = true; setBusy(true); setError(''); setNotice('');
        try { await job(); }
        catch (e) { if (alive.current) setError(errorMessage(e)); }
        finally { lock.current = false; if (alive.current) setBusy(false); }
    }
    async function refresh() {
        const expected = scopeRef.current;
        const ctx = await api.nativeContext();
        const read = await api.readNative();
        const data = JSON.parse(read) as AdmissionRead;
        if (!sameScope(ctx, expected) || !sameScope(data.scope, expected) ||
            ctx.native_admission !== Boolean(data.admission)) throw new Error('invalid_native_scope');
        if (!alive.current) return;
        setContext(ctx); setReceipt(data.admission); setSaved(data.admission ? rawMember(read, 'capsule') : '');
        setLoaded(true);
    }
    useEffect(() => {
        alive.current = true; void run(refresh);
        return () => { alive.current = false; };
        // Remounted by parent on owner/world/release changes.
        // eslint-disable-next-line react-hooks/exhaustive-deps
    }, []);
    function resetPreview() { setRaw(''); setPreview(null); setConfirmed(false); setError(''); setNotice(''); }
    async function inspect() {
        if (!artifact || !context) return;
        if (artifact.size + (state?.size ?? 0) > MAX_BYTES) throw new Error('native_size_limit');
        const incoming = capsuleRaw(await artifact.text(), state ? await state.text() : undefined);
        const doc = documentOf(incoming);
        const bind = text(doc.subject_ref).startsWith('urn:kristal:unbound:');
        const res = await api.previewNative(scope, incoming, bind ? 'bind_blank' : 'preview');
        if (!sameScope(res.scope, scope)) throw new Error('invalid_native_scope');
        if (bind && !res.capsule) throw new Error('invalid_native_preview');
        const candidate = bind ? JSON.stringify(res.capsule) : incoming;
        documentOf(candidate);
        const verified = bind ? res.preview : res;
        if (!verified || verified.native_admission !== false || !verified.catalogue_resolved) throw new Error('invalid_native_preview');
        if (!alive.current) return;
        setRaw(candidate); setPreview(verified); setConfirmed(false);
    }
    async function prepareDraft(command: Record<string, unknown>) {
        if (!context) return;
        resetPreview();
        const response = await api.draftNative(scope, { expected_previous_revision: receipt?.revision ?? 0, ...command });
        const data = JSON.parse(response) as { scope: Scope; preview: Preview };
        if (!sameScope(data.scope, scope) || data.preview.native_admission !== false || !data.preview.catalogue_resolved) throw new Error('invalid_native_preview');
        const candidate = rawMember(response, 'capsule');
        documentOf(candidate);
        if (!alive.current) return;
        setRaw(candidate);setPreview(data.preview);setConfirmed(false);setEditRef(undefined);
    }
    async function accept() {
        if (!preview || !confirmed || !raw || !context) return;
        const result = await api.acceptNative(scope, raw, preview, receipt?.revision ?? 0);
        if (result.admission.native_admission !== true || result.admission.source_candidate_sha256 !== preview.source_candidate_sha256) throw new Error('invalid_native_receipt');
        if (!alive.current) return;
        setReceipt(result.admission); setSaved(raw); setPreview(null); setRaw(''); setConfirmed(false);
        setArtifact(null); setState(null);
        setNotice(l('Kristal enregistré. Les expériences et compétences sont privées par défaut.', 'Kristal saved. Experiences and skills are private by default.'));
        await refresh();
    }
    const savedExperiences = saved ? object(documentOf(saved).experiences) : {};
    const d = raw && preview ? documentOf(raw) : null;
    const experiences = d ? Object.entries(object(d.experiences)) : [];
    const canAccept = !!preview && preview.revision === (receipt?.revision ?? 0) + 1 &&
        (!receipt || receipt.state_ref === preview.state_ref);
    return <Space direction="vertical" className="w-full" size="middle">
        <Card title="Kristal EkoH" extra={loaded ? <Tag color={receipt ? 'green' : 'default'}>{receipt ? l('Enregistré', 'Saved') : l('Aucun dossier enregistré', 'No dossier saved')}</Tag> : null}>
            <p>{l('Ton parcours, tes expériences et tes compétences, dans un dossier personnel que tu contrôles.', 'Your background, experiences and skills in a personal dossier you control.')}</p>
            {receipt && <div className="mt-3 space-y-2">
                <p>{l('Révision', 'Revision')} {receipt.revision} · {receipt.experience_count} {l('expériences', 'experiences')} · {receipt.projection.filter(x => x.type === 'competence').length} {l('déclarations de compétences', 'skill declarations')}</p>
                <Space wrap><Button onClick={() => download(saved)} disabled={!saved}>{l('Télécharger mon Kristal', 'Download my Kristal')}</Button><Button onClick={onExperiences}>{l('Voir mes expériences', 'View my experiences')}</Button></Space>
            </div>}
            {!loaded && busy && <Spin />}
            <Button className="mt-3" disabled={busy} onClick={() => void run(refresh)}>{l('Actualiser', 'Refresh')}</Button>
        </Card>
        {error && <Alert type="error" showIcon message={l('Opération impossible', 'Operation failed')} description={error}/>}
        {notice && <Alert type="success" showIcon message={notice}/>}
        {loaded && !preview && editRef === undefined && <Card title={l('Construire mon parcours','Build my background')}>
            <Space wrap>{!receipt && <Button disabled={busy} onClick={()=>void run(()=>prepareDraft({operation:'create_blank'}))}>{l('Créer mon Kristal vierge','Create my blank Kristal')}</Button>}
            <Button type="primary" disabled={busy} onClick={()=>setEditRef(null)}>{l('Ajouter une expérience','Add experience')}</Button></Space>
            {Object.entries(savedExperiences).map(([ref,v])=><div key={ref} className="flex flex-wrap items-center justify-between gap-2 mt-3"><span>{text(object(v).task)}</span><Button disabled={busy} onClick={()=>setEditRef(ref)}>{l('Modifier','Edit')}</Button></div>)}
        </Card>}
        {loaded && editRef !== undefined && <NativeExperienceEditor key={editRef ?? 'new'} initial={editRef === null ? null : object(savedExperiences[editRef])} busy={busy} onCancel={()=>setEditRef(undefined)} onPrepare={experience=>void run(()=>prepareDraft({operation:'upsert_experience',experience_ref:editRef,experience}))}/>}
        {loaded && <Card title={receipt ? l('Importer une révision', 'Import a revision') : l('Importer un Kristal', 'Import a Kristal')}>
            <p>{l('Sélectionne un dossier JSON combiné (artefact et état), ou les deux fichiers natifs produits par Arketype.', 'Select a combined JSON dossier (artifact and state), or the two native files produced by Arketype.')}</p>
            <div className="mt-3 grid gap-3 md:grid-cols-2">
                <label className="block space-y-2"><span>{l('Dossier combiné ou artefact', 'Combined dossier or artifact')}</span><input type="file" accept=".json,application/json" disabled={busy || editRef !== undefined} onChange={e => {setArtifact(e.target.files?.[0] ?? null);resetPreview();}}/></label>
                <label className="block space-y-2"><span>{l('État natif (si fichiers séparés)', 'Native state (if separate files)')}</span><input type="file" accept=".json,application/json" disabled={busy || editRef !== undefined} onChange={e => {setState(e.target.files?.[0] ?? null);resetPreview();}}/></label>
            </div>
            <Button className="mt-3" type="primary" loading={busy} disabled={!artifact || busy || editRef !== undefined} onClick={() => void run(inspect)}>{l('Vérifier et prévisualiser', 'Verify and preview')}</Button>
        </Card>}
        {preview && d && <Card title={l('Aperçu du dossier', 'Dossier preview')}>
            <Alert type="success" showIcon message={l('Intégrité et références ESCO vérifiées', 'Integrity and ESCO references verified')}/>
            <p className="mt-3">{l('Révision', 'Revision')} {preview.revision} · {preview.experience_count} {l('expériences', 'experiences')} · {preview.reference_count} {l('références ESCO', 'ESCO references')}</p>
            {experiences.map(([ref, value]) => {
                const exp = object(value); const ctx = object(exp.context);
                return <Card key={ref} size="small" className="mb-2" title={text(exp.task)}>
                    <p>{[text(ctx.organization_label),text(ctx.role_title),text(ctx.conditions)].filter(Boolean).join(' · ')}</p>
                    <p>{text(exp.contribution)}</p><p>{text(exp.outcome)}</p>
                    {Array.isArray(exp.valuations) && exp.valuations.length > 0 && <ul>{exp.valuations.map((v,i) => {const row=object(v);return <li key={i}>{text(row.dimension)} : {row.value === undefined ? text(row.value_state) : String(row.value)} · {text(row.basis)}</li>;})}</ul>}
                    <details><summary>{l('Détails et références', 'Details and references')}</summary><pre className="max-h-64 overflow-auto whitespace-pre-wrap break-all text-xs">{JSON.stringify(exp,null,2)}</pre></details>
                </Card>;
            })}
            {!experiences.length && <p>{l('Ce Kristal est vierge.', 'This Kristal is blank.')}</p>}
            <Alert type="info" showIcon message={l('Aucun partage ni score automatique. Une nouvelle révision rend les anciens partages de ces déclarations caducs.', 'No automatic sharing or score. A new revision invalidates prior shares of these declarations.')}/>
            {!canAccept && <Alert type="warning" className="mt-2" message={l('Cette révision ne correspond pas à la prochaine révision attendue.', 'This revision is not the next expected revision.')}/>}
            <label className="block my-3"><input type="checkbox" checked={confirmed} disabled={!canAccept || busy} onChange={e => setConfirmed(e.target.checked)} /> {l('Je confirme vouloir enregistrer ce dossier dans ce World.', 'I confirm that I want to save this dossier in this World.')}</label>
            <Space wrap>
                <Button type="primary" loading={busy} disabled={!confirmed || !canAccept || busy} onClick={() => void run(accept)}>{l('Enregistrer mon Kristal', 'Save my Kristal')}</Button>
                <Button disabled={busy} onClick={() => download(raw)}>{l('Télécharger le dossier vérifié', 'Download verified dossier')}</Button>
                <Button disabled={busy} onClick={resetPreview}>{l('Annuler', 'Cancel')}</Button>
            </Space>
        </Card>}
    </Space>;
}
