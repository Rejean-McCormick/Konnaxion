'use client';
import React, { useState } from 'react';
import { Alert, Button, Card, Space, Tag } from 'antd';
import { useLanguage } from '@/context/LanguageContext';
import { searchCatalogue } from '@/services/ekohPersonal';
import { type CatalogueRow, type Kind, type Json } from './contracts';
import { object, type Obj } from './nativeContracts';

const value = (x: unknown) => typeof x === 'string' ? x : '';
const fields = ['occupation_refs','skill_refs','knowledge_refs'] as const;
const kinds = ['occupation','know-how','knowledge'] as const;
const contexts = ['practice','employment','training','mentoring','volunteering','other'];
const states = ['declared','assigned','performed_claimed','contribution_unknown'];
const levels = ['beginner','assisted','autonomous','advanced','expert'];

export default function NativeExperienceEditor({ initial, busy, onPrepare, onCancel }: {
    initial: Obj | null; busy: boolean; onPrepare: (data: Json) => void; onCancel: () => void;
}) {
    const { language, t } = useLanguage();
    const l = (fr: string,en: string) => language === 'fr' ? fr : en;
    const ctx = initial ? object(initial.context) : {};
    const priorRefs = initial ? object(initial.semantic_refs) : {};
    const [kind,setKind]=useState<Kind>('know-how');
    const [query,setQuery]=useState('');
    const [rows,setRows]=useState<CatalogueRow[]>([]);
    const [refs,setRefs]=useState<Record<string,string[]>>({occupation_refs:[],skill_refs:[],knowledge_refs:[]});
    const [labels,setLabels]=useState<Record<string,string>>({});
    const [searching,setSearching]=useState(false),[err,setErr]=useState(false);
    const [contextKind,setContextKind]=useState(value(ctx.kind)||'practice');
    const [searchOffset,setSearchOffset]=useState(0),[nextOffset,setNextOffset]=useState<number|null>(null);
    const field=fields[kinds.indexOf(kind)]!;
    const box='rounded border border-solid border-gray-400 bg-transparent p-2 w-full';
    async function search(offset=0) {
        setSearching(true);setErr(false);setRows([]);
        try {const res=await searchCatalogue(query,kind,language,offset);setRows(res.results.filter(r=>r.status==='released'));setSearchOffset(offset);setNextOffset(res.next_offset);}
        catch {setErr(true);setNextOffset(null);}
        finally {setSearching(false);}
    }
    const input=(name:string,label:string,initialValue='',required=false,area=false)=><label className="block space-y-1"><span>{label}</span>{area?<textarea className={box} name={name} rows={3} required={required} defaultValue={initialValue} maxLength={2000}/>:<input className={box} name={name} required={required} defaultValue={initialValue} maxLength={2000}/>}</label>;
    const labelsContext:Record<string,string>={practice:l('Pratique personnelle','Personal practice'),employment:l('Emploi','Employment'),training:l('Formation','Training'),mentoring:l('Mentorat','Mentoring'),volunteering:l('Bénévolat','Volunteering'),other:l('Autre','Other')};
    const labelsLevel:Record<string,string>={beginner:l('Débutant','Beginner'),assisted:l('Avec assistance','Assisted'),autonomous:l('Autonome','Autonomous'),advanced:l('Avancé','Advanced'),expert:l('Expert','Expert')};
    return <Card title={initial?l('Modifier une expérience','Edit experience'):l('Ajouter une expérience','Add experience')}>
        <form className="space-y-3" onSubmit={e=>{e.preventDefault();const f=new FormData(e.currentTarget);
            const data=Object.fromEntries(['task','contribution','outcome','conditions','performance_state','level'].map(k=>[k,String(f.get(k)??'').trim()]));
            onPrepare({...data,semantic_refs:refs,...(!initial?{kind:contextKind,organization_label:String(f.get('organization_label')??''),role_title:String(f.get('role_title')??''),department:String(f.get('department')??'')}: {})});
        }}>
            <fieldset disabled={busy||searching} className="space-y-3 border-0 p-0">
                {!initial && <><label className="block space-y-1"><span>{l('Type d’expérience','Type of experience')}</span><select className={box} value={contextKind} onChange={e=>setContextKind(e.target.value)}>{contexts.map(k=><option key={k} value={k}>{labelsContext[k]}</option>)}</select></label>
                    <div className="grid gap-3 md:grid-cols-3">{input('organization_label',l('Organisation','Organization'),'',contextKind==='employment')}{input('role_title',l('Rôle','Role'),'',contextKind==='employment')}{input('department',l('Service','Department'))}</div></>}
                {initial && <p>{labelsContext[contextKind]} · {value(ctx.organization_label)} · {value(ctx.role_title)}</p>}
                {input('task',l('Ce que tu as fait','What you did'),value(initial?.task),true,true)}
                {input('contribution',l('Ta contribution','Your contribution'),value(initial?.contribution),true,true)}
                {input('conditions',l('Contexte et conditions','Context and conditions'),value(ctx.conditions),true,true)}
                {input('outcome',l('Résultat','Outcome'),value(initial?.outcome),false,true)}
                <label className="block space-y-1"><span>{l('État de réalisation','Performance state')}</span><select className={box} name="performance_state" defaultValue={value(initial?.performance_state)||'performed_claimed'}>{states.map(k=><option key={k} value={k}>{t('ui.ekoh.personal.'+k,undefined,k)}</option>)}</select></label>
                <div className="rounded border border-solid border-gray-400 p-3 space-y-2">
                    <strong>{l('Compétences et références ESCO','Skills and ESCO references')}</strong>
                    {initial && <p>{l('Les références existantes restent conservées.','Existing references are preserved.')} {fields.reduce((n,f)=>n+(Array.isArray(priorRefs[f])?(priorRefs[f] as unknown[]).length:0),0)}</p>}
                    <label className="block"><span>{l('Type de référence','Reference type')}</span><select className={box} value={kind} onChange={e=>{setKind(e.target.value as Kind);setRows([]);setNextOffset(null);setSearchOffset(0);}}>{kinds.map(k=><option key={k} value={k}>{t('ui.ekoh.personal.'+k,undefined,k)}</option>)}</select></label>
                    <div className="flex flex-wrap gap-2"><input className={box} aria-label={l('Rechercher dans ESCO','Search ESCO')} value={query} onChange={e=>{setQuery(e.target.value);setRows([]);setNextOffset(null);setSearchOffset(0);}}/><Button loading={searching} disabled={!query.trim()} onClick={()=>void search()}>{l('Rechercher','Search')}</Button></div>
                    {err && <Alert type="error" message={l('Recherche indisponible','Search unavailable')}/>}
                    {rows.map(r=><Button block key={r.uri} className="!h-auto !whitespace-normal" disabled={(refs[field]??[]).includes(r.uri)||(Array.isArray(priorRefs[field])&&(priorRefs[field] as unknown[]).includes(r.uri))} onClick={()=>{setRefs(v=>({...v,[field]:[...(v[field]??[]),r.uri]}));setLabels(v=>({...v,[r.uri]:r.label??r.uri}));}}>{r.label??r.uri}</Button>)}
                    {(searchOffset>0||nextOffset!==null)&&<Space><Button disabled={searchOffset===0} onClick={()=>void search(Math.max(0,searchOffset-25))}>{l('Précédent','Previous')}</Button><Button disabled={nextOffset===null} onClick={()=>void search(nextOffset??0)}>{l('Suivant','Next')}</Button></Space>}
                    {fields.flatMap(f=>(refs[f]??[]).map(uri=><Tag key={uri} closable onClose={()=>setRefs(v=>({...v,[f]:(v[f]??[]).filter(x=>x!==uri)}))}>{labels[uri]??uri}</Tag>))}
                </div>
                <label className="block space-y-1"><span>{l('Niveau autoévalué de cette expérience (facultatif)','Self-assessed level of this experience (optional)')}</span><select className={box} name="level" defaultValue=""><option value="">{l('Ne pas ajouter d’évaluation','Do not add an assessment')}</option>{levels.map(k=><option key={k} value={k}>{labelsLevel[k]}</option>)}</select></label>
                <Space wrap><Button type="primary" htmlType="submit" loading={busy}>{l('Prévisualiser la révision','Preview revision')}</Button><Button onClick={onCancel}>{l('Annuler la modification','Cancel edit')}</Button></Space>
            </fieldset>
        </form>
    </Card>;
}
