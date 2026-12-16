'use client';
import React,{useEffect,useState} from 'react';
import {Alert,Button,Card,Checkbox,Space,Tag,Typography} from 'antd';
import api,{ApiError} from '@/api';
import {useLanguage} from '@/context/LanguageContext';
import {useWorld} from '@/context/WorldContext';
import KatalyseFlowPanel from './KatalyseFlowPanel';

type Scope={universe:string;world:string;world_id:number;release_id:number;project_id:number};
type Receipt={orgo_task_id:string;status:string;revision:number};
export type CoordinationSnapshot={
    format:'keenkonnect.project-coordination/1';scope:Scope;
    tasks:{id:number;title:string;status:string;due_date:string|null;orgo:Receipt|null;link_exists:boolean}[];
    members:{id:number;name:string;role:string}[];
    orgo_state:'unlinked'|'live'|'unavailable';analysis_state:'absent'|'invalid'|'historical';
    analysis:{resource_id:number;received_at:string;projection_digest:string;summary:string;recommendations:string[];decision:string|null;owner_acceptance:false;canonical_artifact:false;historical:true}|null;
    can_transfer:boolean;production_admitted:false;
};
export default function CoordinationPanel({projectId,onUpdate}:{projectId:number;onUpdate:(v:CoordinationSnapshot|null)=>void}){
    const {language}=useLanguage(),{href,runtime}=useWorld();
    const l=(fr:string,en:string)=>language==='fr'?fr:en;
    const [data,setData]=useState<CoordinationSnapshot|null>(null),[busy,setBusy]=useState(true);
    const [selected,setSelected]=useState<number[]>([]),[error,setError]=useState(false),[hidden,setHidden]=useState(false),[saved,setSaved]=useState(false);
    const endpoint='keenkonnect/projects/'+projectId+'/coordination/';
    function valid(v:CoordinationSnapshot){
        if(v.format!=='keenkonnect.project-coordination/1'||v.scope.project_id!==projectId||v.scope.universe!==runtime?.universe.key||v.scope.world!==runtime?.world.key||v.scope.world_id!==runtime?.world.id||v.scope.release_id!==runtime?.release.id)throw Error('scope');
        return v;
    }
    useEffect(()=>{
        let cancelled=false;
        setData(null);onUpdate(null);setBusy(true);setHidden(false);setError(false);setSelected([]);
        api.get<CoordinationSnapshot>(endpoint).then(v=>{
            if(cancelled)return;const checked=valid(v);setData(checked);onUpdate(checked);
        }).catch(e=>{if(!cancelled){if(e instanceof ApiError&&[401,403,404].includes(e.status))setHidden(true);else setError(true);}})
        .finally(()=>{if(!cancelled)setBusy(false);});
        return ()=>{cancelled=true;};
        // The parent keys this component on World, release and project identity.
        // eslint-disable-next-line react-hooks/exhaustive-deps
    },[projectId]);
    async function refresh(){
        setBusy(true);setSaved(false);setError(false);setSelected([]);
        try{const v=valid(await api.get<CoordinationSnapshot>(endpoint));setData(v);onUpdate(v);}
        catch{setError(true);}finally{setBusy(false);}
    }
    async function send(){
        if(!data||!selected.length||selected.length>6||busy||!data.can_transfer)return;
        setBusy(true);setError(false);setSaved(false);
        try{
            const v=valid(await api.post<CoordinationSnapshot>(endpoint,{format:data.format,scope:data.scope,task_ids:selected}));
            setData(v);onUpdate(v);setSelected([]);
            if(selected.every(id=>v.tasks.some(t=>t.id===id&&!!t.orgo)))setSaved(true);else setError(true);
        }catch{setError(true);}finally{setBusy(false);}
    }
    const status=(s:string)=>({
        todo:l('À faire','To do'),doing:l('En cours','In progress'),done:l('Terminée','Done'),
        PENDING:l('En attente','Pending'),IN_PROGRESS:l('En cours','In progress'),ON_HOLD:l('En pause','On hold'),
        COMPLETED:l('Terminée','Completed'),FAILED:l('En échec','Failed'),ESCALATED:l('Escaladée','Escalated'),CANCELLED:l('Annulée','Cancelled')
    } as Record<string,string>)[s]||s;
    if(hidden)return null;
    if(!data)return <Card size="small" title={l('Coordination du projet','Project coordination')} loading={busy}>
        {error&&<Alert type="warning" message={l('Coordination indisponible.','Coordination unavailable.')} action={<Button onClick={()=>void refresh()}>{l('Réessayer','Retry')}</Button>}/>}
    </Card>;
    const linked=data.tasks.filter(t=>!!t.orgo).length;
    const available=data.tasks.filter(t=>t.status==='todo').map(t=>t.id);
    return <Card title={l('Coordination du projet','Project coordination')} style={{marginBottom:16}} data-testid="project-coordination">
        <Space direction="vertical" size="middle" style={{width:'100%'}}>
            <Typography.Text type="secondary">{l('Constituez votre équipe selon les compétences partagées, coordonnez le travail et examinez les propositions.','Build your team from shared skills, coordinate work and review proposals.')}</Typography.Text>
            <Space wrap size="large">
                <Tag data-testid="coordination-members">{data.members.length} {l('membre(s) lié(s)','linked member(s)')}</Tag>
                <Tag color={linked?'success':'default'} data-testid="coordination-orgo-count">{linked}/{data.tasks.length} {l('tâche(s) Orgo vérifiée(s)','verified Orgo task(s)')}</Tag>
                <Tag color={data.analysis?'processing':'default'}>{l('Katalyse','Katalyse')}: {data.analysis?l('Proposition reçue','Proposal received'):l('Aucune proposition vérifiée','No verified proposal')}</Tag>
            </Space>
            <Space wrap>
                <Button href={href('/teambuilder/create')}>{l('Rechercher des compétences dans EkoH','Find skills in EkoH')}</Button>
                <Button loading={busy} onClick={()=>void refresh()}>{l('Actualiser','Refresh')}</Button>
                {data.can_transfer&&available.length>0&&available.length<=6&&<Button disabled={busy} onClick={()=>setSelected(available)} data-testid="coordination-select-all">{l('Sélectionner les tâches ouvertes','Select open tasks')}</Button>}
            </Space>
            <div style={{display:'grid',gap:8}}>
                {data.tasks.map(t=><div key={t.id} style={{display:'flex',alignItems:'center',gap:10,flexWrap:'wrap',padding:'8px 0',borderBottom:'1px solid #d9d9d9'}} data-testid={'coordination-task-'+t.id}>
                    {data.can_transfer&&t.status==='todo'&&<Checkbox disabled={busy} checked={selected.includes(t.id)} onChange={e=>setSelected(v=>e.target.checked?(v.length<6?[...v,t.id]:v):v.filter(x=>x!==t.id))} aria-label={t.title}/>}
                    <Typography.Text strong style={{flex:'1 1 240px'}}>{t.title}</Typography.Text>
                    <Tag>KeenKonnect · {status(t.status)}</Tag>
                    <Tag color={t.orgo?'green':'default'}>Orgo · {t.orgo?status(t.orgo.status):t.link_exists?l('Non vérifiée','Unverified'):l('Non reliée','Not linked')}</Tag>
                </div>)}
            </div>
            {data.can_transfer&&<Button type="primary" disabled={!selected.length||busy} loading={busy} onClick={()=>void send()} data-testid="coordination-transfer">{l('Relier les tâches sélectionnées à Orgo','Link selected tasks to Orgo')}</Button>}
            {data.orgo_state==='unavailable'&&<Alert type="warning" message={l('Les liens sont conservés, mais Orgo est indisponible. Aucun état courant n’est supposé.','Links are preserved but Orgo is unavailable. No current status is assumed.')}/>}
            {saved&&<Alert type="success" message={l('Tâches reliées et vérifiées dans Orgo.','Tasks linked and verified in Orgo.')}/>}
            {error&&<Alert type="error" message={l('L’opération n’a pas été confirmée. Actualisez et réessayez. Les mêmes tâches ne seront pas dupliquées.','Operation not confirmed. Refresh and retry. The same tasks will not be duplicated.')}/>}
            {data.scope.project_id===7&&<KatalyseFlowPanel key={data.scope.release_id+'/'+data.scope.project_id} scope={data.scope} ready={data.orgo_state==='live'&&data.tasks.length>0&&data.tasks.every(t=>!!t.orgo)} onReturn={()=>void refresh()}/>}
            <Card type="inner" title={l('Retour de Katalyse','Katalyse return')}>
                {data.analysis?<Space direction="vertical" data-testid="coordination-katalyse-return">
                    <Tag color="gold" data-testid="coordination-katalyse-decision">{data.analysis.decision==='changes_requested'?l('Modifications demandées','Changes requested'):data.analysis.decision==='accepted'?l('Proposition acceptée','Proposal accepted'):data.analysis.decision==='rejected'?l('Proposition refusée','Proposal rejected'):l('En attente de décision','Awaiting decision')}</Tag>
                    <Typography.Paragraph>{data.analysis.summary}</Typography.Paragraph>
                    {data.analysis.recommendations.map((s,i)=><Typography.Paragraph key={i}>{s}</Typography.Paragraph>)}
                    <Typography.Text type="secondary">{l('Proposition de qualification reçue le ','Qualification proposal received on ')}{new Date(data.analysis.received_at).toLocaleString(language==='fr'?'fr-CA':'en-CA')}. {l('Aucune publication canonique.','No canonical publication.')}</Typography.Text>
                </Space>:<Typography.Text type="secondary">{data.analysis_state==='invalid'?l('Retour non vérifiable.','Return cannot be verified.'):l('Aucun retour Katalyse enregistré.','No Katalyse return recorded.')}</Typography.Text>}
            </Card>
        </Space>
    </Card>;
}
