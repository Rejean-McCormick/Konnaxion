'use client';
import React,{useEffect,useState} from 'react';
import {Alert,Button,Card,Checkbox,Input,Space,Tag,Typography} from 'antd';
import api from '@/api';
import {useLanguage} from '@/context/LanguageContext';

type Scope={universe:string;world:string;world_id:number;release_id:number;project_id:number};
type State={format:'keenkonnect.katalyse-flow/1';scope:Scope;state:string;intention?:string;summary?:string;recommendation?:string;projection_digest?:string;decision?:string;resource_ref?:string;demo_review?:boolean;production_admitted:false};
export default function KatalyseFlowPanel({scope,ready,onReturn}:{scope:Scope;ready:boolean;onReturn:()=>void}){
    const {language}=useLanguage(),l=(fr:string,en:string)=>language==='fr'?fr:en;
    const [value,setValue]=useState<State|null>(null),[busy,setBusy]=useState(true),[error,setError]=useState(false);
    const [intention,setIntention]=useState(l('Faire le point sur le travail et préparer la prochaine revue.','Review work and prepare the next checkpoint.'));
    const [disclosure,setDisclosure]=useState(false),[reviewConfirm,setReviewConfirm]=useState(false),[comment,setComment]=useState('');
    const endpoint='keenkonnect/projects/'+scope.project_id+'/katalyse-flow/';
    function checked(v:State){
        if(v.format!=='keenkonnect.katalyse-flow/1'||Object.keys(scope).some(k=>v.scope[k as keyof Scope]!==scope[k as keyof Scope])||v.production_admitted!==false)throw Error('scope');
        return v;
    }
    useEffect(()=>{
        let cancelled=false;
        api.get<State>(endpoint).then(v=>{if(!cancelled)setValue(checked(v));}).catch(()=>{if(!cancelled)setError(true);}).finally(()=>{if(!cancelled)setBusy(false);});
        return ()=>{cancelled=true;};
        // Parent keys this panel by project, World and release.
        // eslint-disable-next-line react-hooks/exhaustive-deps
    },[scope.project_id,scope.release_id]);
    async function refresh(){
        setBusy(true);setError(false);
        try{setValue(checked(await api.get<State>(endpoint)));}catch{setError(true);}finally{setBusy(false);}
    }
    async function act(op:string,extra:Record<string,unknown>={}){
        if(busy)return;
        setBusy(true);setError(false);
        try{
            const v=checked(await api.post<State>(endpoint,{format:'keenkonnect.katalyse-flow/1',scope,op,...extra}));
            setValue(v);setReviewConfirm(false);
            if(op==='return'||op==='feedback')onReturn();
        }catch{setError(true);}finally{setBusy(false);}
    }
    const state=value?.state??'loading';
    const fresh=['idle','feedback','cancelled','expired','failed'].includes(state);
    const label=({idle:l('Prêt','Ready'),starting:l('Préparation','Preparing'),prepared:l('À réviser','To review'),reviewed:l('Revue effectuée','Reviewed'),returned:l('Décision requise','Decision required'),changes_requested:l('Révision demandée','Revision requested'),feedback:l('Décision enregistrée','Decision recorded'),expired:l('Session expirée','Session expired'),failed:l('Préparation interrompue','Preparation interrupted'),cancelled:l('Session fermée','Session closed'),loading:l('Chargement','Loading')} as Record<string,string>)[state]||state;
    return <Card type="inner" title={l('Lancer une analyse Katalyse','Start a Katalyse analysis')} data-testid="katalyse-flow">
        <Space direction="vertical" style={{width:'100%'}} size="middle">
            <Space wrap><Tag color={state==='feedback'?'success':'processing'} data-testid="katalyse-flow-state">{label}</Tag><Button size="small" loading={busy} onClick={()=>void refresh()}>{l('Actualiser','Refresh')}</Button></Space>
            {fresh&&<>
                <Typography.Text>{l('Intention de l’analyse','Analysis intention')}</Typography.Text>
                <Input.TextArea aria-label={l('Intention','Intention')} value={intention} maxLength={1000} rows={2} disabled={busy} onChange={e=>setIntention(e.target.value)}/>
                <Checkbox checked={disclosure} disabled={busy} onChange={e=>setDisclosure(e.target.checked)} data-testid="katalyse-disclosure">{l('Je confirme le partage des seuls états et références opérationnels du projet.','I confirm sharing only project operational states and references.')}</Checkbox>
                {!ready&&<Alert type="info" message={l('Reliez et vérifiez d’abord les tâches dans Orgo.','Link and verify tasks in Orgo first.')}/>}
                <Button type="primary" disabled={!ready||!disclosure||!intention.trim()||busy} loading={busy} data-testid="katalyse-start" onClick={()=>void act('start',{intention,confirm_disclosure:true})}>{l('Préparer l’analyse','Prepare analysis')}</Button>
            </>}
            {value?.summary&&<><Typography.Paragraph>{value.summary}</Typography.Paragraph>{value.recommendation&&<Typography.Paragraph>{value.recommendation}</Typography.Paragraph>}</>}
            {state==='prepared'&&<>
                <Alert type="info" message={l('Revue de qualification : rôle de réviseur distinct dans Katalyse, joué manuellement. Ce n’est pas une validation indépendante en production.','Qualification review: separate native Katalyse reviewer role, played manually. This is not independent production validation.')}/>
                <Input.TextArea aria-label={l('Commentaire de revue','Review comment')} value={comment} maxLength={1000} onChange={e=>setComment(e.target.value)} disabled={busy} data-testid="katalyse-review-comment"/>
                <Checkbox checked={reviewConfirm} onChange={e=>setReviewConfirm(e.target.checked)} disabled={busy} data-testid="katalyse-review-confirm">{l('Je prends explicitement le rôle de réviseur de démonstration.','I explicitly take the demo reviewer role.')}</Checkbox>
                <Space wrap>
                    <Button type="primary" disabled={busy||!reviewConfirm||!comment.trim()} loading={busy} data-testid="katalyse-review-approve" onClick={()=>void act('review',{decision:'approve',comment,confirm_demo_reviewer:true})}>{l('Valider pour retour','Approve for return')}</Button>
                    <Button disabled={busy||!reviewConfirm||!comment.trim()} onClick={()=>void act('review',{decision:'request_changes',comment,confirm_demo_reviewer:true})}>{l('Demander une révision','Request revision')}</Button>
                </Space>
            </>}
            {state==='reviewed'&&<Button type="primary" loading={busy} disabled={busy} data-testid="katalyse-return" onClick={()=>void act('return')}>{l('Retourner la proposition au projet','Return proposal to project')}</Button>}
            {state==='returned'&&<>
                <Typography.Text>{l('Décidez séparément de la suite à donner à cette proposition. Aucune publication ni tâche automatique ne sera créée.','Decide separately what to do with this proposal. No publication or automatic task will be created.')}</Typography.Text>
                <Space wrap>
                    <Button disabled={busy} onClick={()=>void act('feedback',{decision:'accepted'})}>{l('Accepter la proposition','Accept proposal')}</Button>
                    <Button disabled={busy} data-testid="katalyse-feedback-changes" onClick={()=>void act('feedback',{decision:'changes_requested'})}>{l('Demander des modifications','Request changes')}</Button>
                    <Button disabled={busy} onClick={()=>void act('feedback',{decision:'rejected'})}>{l('Refuser la proposition','Reject proposal')}</Button>
                </Space>
            </>}
            {state==='feedback'&&<Alert type="success" data-testid="katalyse-flow-feedback" message={l('Décision transmise à Katalyse','Decision sent to Katalyse')} description={value?.decision==='changes_requested'?l('Modifications demandées.','Changes requested.'):value?.decision==='accepted'?l('Proposition acceptée par le projet; aucune publication.','Proposal accepted by the project; no publication.'):l('Proposition refusée.','Proposal rejected.')}/>}
            {['starting','prepared','reviewed','returned','changes_requested','failed','expired'].includes(state)&&<Button disabled={busy} onClick={()=>void act('cancel')}>{l('Fermer cette session de travail','Close this work session')}</Button>}
            {error&&<Alert type="error" message={l('L’opération n’a pas été confirmée. Actualisez la session avant de continuer.','Operation not confirmed. Refresh the session before continuing.')}/>}
        </Space>
    </Card>;
}
