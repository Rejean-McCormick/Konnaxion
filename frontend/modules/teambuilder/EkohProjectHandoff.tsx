'use client';
import React,{useState} from 'react';
import {Alert,Button,Card,Checkbox,Select} from 'antd';
import {useLanguage} from '@/context/LanguageContext';
import {useWorld} from '@/context/WorldContext';
import {get,post} from '@/services/_request';
import {command,sameScope,type RoleResult,type Scope} from './compositionLogic';

const endpoint='v1/keenkonnect/ekoh-team/';
type Project={id:number;title:string;status:string};
type ProjectList={scope:Scope;projects:Project[]};
type Receipt={project_id:number;scope:Scope;selected_count:number;added_count:number;existing_count:number};

export default function EkohProjectHandoff({result,scope,onBusy}:{result:RoleResult[];scope:Scope;onBusy:(value:boolean)=>void}){
    const {language}=useLanguage(),{href}=useWorld();
    const l=(fr:string,en:string)=>language==='fr'?fr:en;
    const [projects,setProjects]=useState<Project[]|null>(null),[project,setProject]=useState<number|null>(null);
    const [choices,setChoices]=useState<string[]>(result.map(r=>r.selected?.key??''));
    const [confirm,setConfirm]=useState(false),[busy,setBusy]=useState(false),[error,setError]=useState(false);
    const [receipt,setReceipt]=useState<Receipt|null>(null);
    const complete=choices.every(Boolean)&&new Set(choices).size===choices.length;
    function reset(){setConfirm(false);setReceipt(null);setError(false);}
    function loading(value:boolean){setBusy(value);onBusy(value);}
    async function list(){
        reset();setProjects(null);setProject(null);loading(true);
        try{const data=await get<ProjectList>(endpoint);if(!sameScope(data.scope,scope))throw Error('scope');setProjects(data.projects);}
        catch{setError(true);}finally{loading(false);}
    }
    async function submit(){
        if(!complete||!confirm||project===null||busy)return;
        loading(true);setError(false);
        try{
            const data=await post<Receipt>(endpoint,{format:'keenkonnect.ekoh-team/1',scope,project_id:project,
                confirm_participation:true,roles:result.map((r,i)=>({person_key:choices[i],query:command(r.role,language)}))},{timeout:120000});
            if(!sameScope(data.scope,scope)||data.project_id!==project||data.selected_count!==choices.length)throw Error('receipt');
            setReceipt(data);setConfirm(false);
        }catch{setError(true);setConfirm(false);}finally{loading(false);}
    }
    return <Card title={l('Constituer l’équipe dans KeenKonnect','Build the team in KeenKonnect')} size="small">
        <div className="space-y-3">
            <p>{l('Choisissez les participants puis un projet dont vous êtes propriétaire. Le système vérifiera à nouveau les partages avant d’ajouter les membres. Aucune invitation n’est envoyée.','Choose participants and a project you own. Sharing is checked again before adding members. No invitation is sent.')}</p>
            {result.map((r,i)=><label key={i} className="block">{r.role.label}<Select className="w-full" value={choices[i]||undefined} disabled={busy||!!receipt}
                placeholder={l('Choisir une personne','Choose a person')} options={r.candidates.map(c=>({value:c.key,label:c.name,disabled:choices.some((k,j)=>j!==i&&k===c.key)}))}
                onChange={(key:string)=>{reset();setChoices(choices.map((v,j)=>i===j?key:v));}}/></label>)}
            {!complete&&<Alert type="warning" message={l('Tous les rôles doivent être couverts par des personnes distinctes.','All roles must be covered by distinct people.')}/>}
            <Button data-testid="ekoh-load-projects" disabled={busy||!!receipt} onClick={()=>void list()}>{l('Charger mes projets','Load my projects')}</Button>
            {projects!==null&&<><Select data-testid="ekoh-project-select" className="w-full" placeholder={l('Sélectionner un projet','Select a project')} disabled={busy||!!receipt} value={project??undefined} options={projects.map(p=>({value:p.id,label:p.title}))} onChange={(v:number)=>{reset();setProject(v);}}/>
                {!projects.length&&<p><a href={href('/keenkonnect/projects/create-new-project')}>{l('Créer d’abord un projet KeenKonnect','Create a KeenKonnect project first')}</a></p>}</>}
            {project!==null&&complete&&!receipt&&<><Checkbox data-testid="ekoh-team-confirm" disabled={busy} checked={confirm} onChange={e=>setConfirm(e.target.checked)}>{l('Je confirme que les personnes sélectionnées ont accepté de participer à ce projet. Leur appartenance au projet sera visible selon les règles de KeenKonnect.','I confirm the selected people agreed to participate. Their project membership will be visible under KeenKonnect rules.')}</Checkbox>
                <Button data-testid="ekoh-team-submit" type="primary" disabled={!confirm||busy} loading={busy} onClick={()=>void submit()}>{l('Confirmer et ajouter les membres','Confirm and add members')}</Button></>}
            {error&&<Alert type="error" message={l('Le transfert n’a pas été confirmé. Actualisez la recherche et vérifiez les autorisations avant de réessayer.','Transfer could not be confirmed. Refresh discovery and verify permissions before retrying.')}/>}
            {receipt&&<Alert data-testid="ekoh-team-saved" type="success" message={l('Équipe enregistrée','Team saved')} description={<><p>{receipt.added_count} {l('ajout(s),','added,')} {receipt.existing_count} {l('déjà membre(s).','already members.')}</p><a href={href('/keenkonnect/projects/project-workspace?projectId='+receipt.project_id)}>{l('Ouvrir le projet','Open project')}</a></>}/>}
        </div>
    </Card>;
}
