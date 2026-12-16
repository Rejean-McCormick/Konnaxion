'use client';
import React, { useState } from 'react';
import { Alert, Button, Card, Space, Tag } from 'antd';
import { useLanguage } from '@/context/LanguageContext';
import { useWorld } from '@/context/WorldContext';
import { dossierContext, discoverExpertise, searchCatalogue } from '@/services/ekohPersonal';
import type { CatalogueRow, Kind, Discovery } from '@/modules/ekoh/personal/contracts';
import { command, compose, sameScope, type Role, type RoleResult, type Need, type Scope } from './compositionLogic';
import EkohProjectHandoff from './EkohProjectHandoff';

const blank = (): Role => ({label:'',needs:[]});
const inputClass='rounded border border-solid border-gray-400 bg-transparent p-2 w-full';

export default function EkohComposition({ children }: { children: React.ReactNode }) {
    const {worldKey,universeKey,runtime,loadingRuntime}=useWorld();
    const {language}=useLanguage();
    const l=(fr:string,en:string)=>language==='fr'?fr:en;
    const [legacy,setLegacy]=useState(false);
    const valid=!!runtime && runtime.world.key===worldKey && runtime.universe.key===universeKey && !loadingRuntime;
    return <div className="space-y-4">
        <Space wrap>
            <Button type={!legacy?'primary':'default'} onClick={()=>setLegacy(false)}>{l('Composer avec EkoH','Build with EkoH')}</Button>
            <Button type={legacy?'primary':'default'} onClick={()=>setLegacy(true)}>{l('Session classique','Classic session')}</Button>
        </Space>
        {legacy?children:valid?<Planner key={universeKey+'/'+worldKey+'/'+runtime!.release.id} worldId={runtime!.world.id} releaseId={runtime!.release.id}/>:<Alert type="info" message={l('Sélectionner un World actif pour composer une équipe.','Select an active World to build a team.')}/>}
    </div>;
}

function Planner({worldId,releaseId}:{worldId:number;releaseId:number}) {
    const {language}=useLanguage();
    const l=(fr:string,en:string)=>language==='fr'?fr:en;
    const [roles,setRoles]=useState<Role[]>([blank()]);
    const [busy,setBusy]=useState(false);
    const [result,setResult]=useState<RoleResult[]|null>(null);
    const [proposalScope,setProposalScope]=useState<Scope|null>(null);
    const [error,setError]=useState('');
    const [generation,setGeneration]=useState(0);
    function change(next:Role[]) {setRoles(next);setResult(null);setError('');}
    async function propose() {
        setResult(null);setError('');setBusy(true);
        try {
            const initial=await dossierContext();
            if(initial.world_id!==worldId||initial.release_id!==releaseId)throw new Error('scope_changed');
            const responses: Discovery[]=[];
            for(const role of roles) responses.push(await discoverExpertise(command(role,language)));
            const final=await dossierContext();
            if(!sameScope(initial,final))throw new Error('scope_changed');
            setProposalScope(initial);setResult(compose(roles,responses));
        } catch(e) {
            setError(e instanceof Error&&e.message==='incomplete_discovery'
                ?l('Trop de résultats pour un rôle. Précisez les compétences recherchées.','Too many results for a role. Refine the required skills.')
                :l('La recherche n’a pas pu être vérifiée. Actualisez et réessayez.','The search could not be verified. Refresh and try again.'));
        } finally {setBusy(false);}
    }
    return <Card title={l('Les talents de votre organisation','Talent in your organization')}>
        <div className="space-y-4">
            <p>{l('Définissez les rôles nécessaires. EkoH recherche les compétences que les personnes ont choisi de partager avec vous. TeamBuilder propose une personne distincte par rôle, sans classement de mérite.','Define the roles needed. EkoH searches skills people chose to share with you. TeamBuilder proposes a different person for each role, without ranking merit.')}</p>
            <fieldset disabled={busy} className="border-0 p-0 space-y-3">
                {roles.map((role,i)=><RoleEditor key={generation+':'+i} role={role} index={i} busy={busy} onChange={r=>change(roles.map((old,j)=>i===j?r:old))} onRemove={roles.length>1?()=>{setGeneration(g=>g+1);change(roles.filter((_,j)=>i!==j));}:undefined}/>)}
                <Space wrap>
                    <Button data-testid="ekoh-add-role" disabled={busy||roles.length===6} onClick={()=>change([...roles,blank()])}>{l('Ajouter un rôle','Add role')}</Button>
                    <Button data-testid="ekoh-propose-team" type="primary" loading={busy} disabled={roles.some(r=>!r.label.trim()||!r.needs.length)} onClick={()=>void propose()}>{l('Proposer une équipe','Propose a team')}</Button>
                </Space>
            </fieldset>
            {error&&<Alert type="error" message={error}/>}
            {result&&<section aria-label={l('Proposition EkoH','EkoH proposal')} className="space-y-3">
                <Alert type="info" message={l('Proposition à examiner','Proposal to review')} description={l('Aucune affectation ni invitation envoyée. Confirmez la disponibilité et actualisez la recherche avant toute décision. Les résultats reflètent les partages au moment des recherches.','No assignment or invitation sent. Confirm availability and refresh before deciding. Results reflect sharing at the time of each search.')}/>
                <h2 className="text-xl font-semibold" data-testid="ekoh-team-coverage">{result.filter(r=>r.selected).length} / {result.length} {l('rôles couverts','roles covered')}</h2>
                {result.map((r,i)=><Card size="small" key={i} title={r.role.label}>
                    <p>{r.role.needs.map(n=>n.label).join(' · ')}</p>
                    <p className="font-semibold">{r.selected?r.selected.name:l('Aucune personne distincte proposée','No distinct person proposed')}</p>
                    <p>{r.candidates.length} {l('personne(s) identifiable(s) correspondant aux besoins','identifiable matching person(s)')}</p>
                    {r.anonymous>0&&<p>{r.anonymous} {l('correspondance(s) anonyme(s), non affectable(s)','anonymous match(es), not assignable')}</p>}
                    {r.candidates.some(c=>c.key!==r.selected?.key)&&<details><summary>{l('Autres correspondances','Other matches')}</summary><ul>{r.candidates.filter(c=>c.key!==r.selected?.key).map(c=><li key={c.key}>{c.name}</li>)}</ul></details>}
                </Card>)}
                {proposalScope&&<EkohProjectHandoff result={result} scope={proposalScope} onBusy={setBusy}/>}
            </section>}
        </div>
    </Card>;
}

function RoleEditor({role,index,busy,onChange,onRemove}:{role:Role;index:number;busy:boolean;onChange:(r:Role)=>void;onRemove?:()=>void}) {
    const {language}=useLanguage();
    const l=(fr:string,en:string)=>language==='fr'?fr:en;
    const [query,setQuery]=useState(''),[kind,setKind]=useState<Kind>('know-how');
    const [rows,setRows]=useState<CatalogueRow[]>([]),[searching,setSearching]=useState(false),[error,setError]=useState(false);
    const [next,setNext]=useState<number|null>(null);
    async function search(offset=0){
        setSearching(true);setRows([]);setNext(null);setError(false);
        try {const page=await searchCatalogue(query.trim(),kind,language,offset);setRows(page.results.filter(r=>r.status==='released'));setNext(page.next_offset);}
        catch {setError(true);}finally{setSearching(false);}
    }
    function add(row:CatalogueRow) {
        const n:Need={uri:row.uri,kind,label:row.label??row.uri};
        onChange({...role,needs:[...role.needs,n]});
    }
    return <Card size="small" title={l('Rôle','Role')+' '+(index+1)}>
        <fieldset disabled={searching} className="space-y-2 border-0 p-0">
            <label className="block">{l('Nom du rôle','Role name')}<input data-testid={'ekoh-role-name-'+index} className={inputClass} value={role.label} maxLength={100} onChange={e=>onChange({...role,label:e.target.value})}/></label>
            <label className="block">{l('Type de compétence','Skill type')}<select className={inputClass} value={kind} onChange={e=>{setKind(e.target.value as Kind);setRows([]);setNext(null);}}><option value="know-how">{l('Savoir-faire','Know-how')}</option><option value="knowledge">{l('Connaissance','Knowledge')}</option><option value="occupation">{l('Profession','Occupation')}</option></select></label>
            <label className="block">{l('Rechercher dans ESCO','Search ESCO')}<input data-testid={'ekoh-role-search-'+index} className={inputClass} value={query} onChange={e=>{setQuery(e.target.value);setRows([]);setNext(null);}}/></label>
            <Button data-testid={'ekoh-role-search-button-'+index} disabled={!query.trim()} loading={searching} onClick={()=>void search()}>{l('Rechercher','Search')}</Button>
            {error&&<Alert type="error" message={l('Catalogue indisponible','Catalogue unavailable')}/>}
            <div className="flex flex-wrap gap-2">{rows.map(row=><Button data-testid={'ekoh-role-skill-'+index+'-'+row.uri.split('/').pop()} key={row.uri} disabled={role.needs.length===16||role.needs.some(n=>n.kind===kind&&n.uri===row.uri)} onClick={()=>add(row)}>{row.label??row.uri}</Button>)}</div>
            {next!==null&&<Button onClick={()=>void search(next)}>{l('Résultats suivants','Next results')}</Button>}
            <div className="flex flex-wrap gap-2">{role.needs.map((n,i)=><Tag key={n.kind+n.uri} closable={!busy} onClose={e=>{e.preventDefault();onChange({...role,needs:role.needs.filter((_,j)=>i!==j)});}}>{n.label}</Tag>)}</div>
            {onRemove&&<Button danger onClick={onRemove}>{l('Retirer ce rôle','Remove role')}</Button>}
        </fieldset>
    </Card>;
}
