'use client';

/**
 * Kidaxion Web: participation scolaire dans les projets Konnaxion autorisés.
 * L'API Konnaxion filtre les projets et messages côté serveur; cette vue
 * ne donne AUCUN droit Orgo. Les tâches réelles ne sont pas simulées ici.
 */
import React, { useCallback, useEffect, useState } from 'react';
import api from '@/api';

const SCHOOL_CATEGORY = 'ekole.school';
const SUGGESTIONS = [
  'J’ai besoin d’aide pour cette activité.',
  'Peux-tu m’expliquer la consigne ?',
  'Je peux aider mon équipe.',
  'Je souhaite demander une revue à mon enseignant.',
] as const;

type Project = {id:number; title:string; category:string; description:string};
type Message = {id:number; project:number; content:string; author:string; created_at:string};
type Collection<T> = T[] | {results:T[]};
function rows<T>(data:Collection<T>):T[] { return Array.isArray(data) ? data : data.results ?? []; }

export default function KidaxionPage(): JSX.Element {
  const [projects,setProjects]=useState<Project[]>([]);
  const [project,setProject]=useState<number | null>(null);
  const [messages,setMessages]=useState<Message[]>([]);
  const [busy,setBusy]=useState(false);
  const [notice,setNotice]=useState('');
  const [loading,setLoading]=useState(true);
  const selected=projects.find(item=>item.id===project);

  useEffect(()=>{
    let live=true;
    (async()=>{
      try {
        const data=await api.get<Collection<Project>>('keenkonnect/projects/',{}, {category:SCHOOL_CATEGORY});
        const allowed=rows(data).filter(x=>x.category?.toLowerCase()===SCHOOL_CATEGORY);
        if(live){setProjects(allowed);setProject(allowed[0]?.id ?? null);setNotice('');}
      } catch(e) { if(live)setNotice('Connecte-toi avec ton compte autorisé pour voir les projets de ta classe.'); }
      finally {if(live)setLoading(false);}
    })();
    return ()=>{live=false;};
  },[]);

  const refresh=useCallback(async()=>{
    if(project===null)return;
    try {
      const data=await api.get<Collection<Message>>('keenkonnect/messages/',{}, {project});
      setMessages(rows(data).filter(item=>item.project===project));
    } catch(e){setMessages([]);setNotice('Les messages ne sont pas accessibles à ton compte.');}
  },[project]);
  useEffect(()=>{void refresh();},[refresh]);

  async function postMessage(content:string){
    if(project===null || busy)return;
    setBusy(true);setNotice('');
    try {
      // One of four approved templates. The server checks school membership,
      // content and project scope. An HTTP success is a message, not a task win.
      await api.post('keenkonnect/messages/',{project,content});
      setNotice('Message transmis à ton projet. Il ne valide pas ta tâche.');
      await refresh();
    } catch(e) {setNotice('Message refusé ou connexion interrompue. Demande de l’aide à ton enseignant.');}
    finally {setBusy(false);}
  }

  return <main lang="fr-CA" style={{maxWidth:780,margin:'auto',padding:'24px 16px',fontFamily:'system-ui,sans-serif',lineHeight:1.5}}>
    <h1><a href="http://127.0.0.1:47653/" target="_blank" rel="noopener noreferrer" aria-label="Ouvrir Wormhole" title="Ouvrir Wormhole"><svg width="46" height="24" viewBox="0 0 209 92" fill="currentColor" aria-hidden="true" focusable="false"><path d="M 0.742 88.660 C 1.021 87.933 1.649 87.056 3.008 86.253 L 47.249 84.031 C 79.037 82.435 91.556 81.797 91.728 81.766 C 92.346 81.651 92.918 81.171 93.291 80.453 C 93.439 80.169 93.622 79.641 93.623 79.500 C 93.623 79.421 89.585 72.157 73.032 42.459 C 61.707 22.141 56.898 13.069 52.047 3.849 A 2.12 2.12 0 0 1 55.887 1.919 C 63.821 14.239 72.278 27.028 80.003 38.982 C 97.657 66.299 102.396 73.613 102.540 73.766 C 102.972 74.224 103.551 74.500 104.075 74.497 C 104.730 74.493 105.469 74.063 105.876 73.447 C 105.943 73.346 115.795 57.399 127.770 38.011 C 139.744 18.622 149.544 2.931 149.859 2.412 A 2.12 2.12 0 0 1 153.651 4.411 C 153.369 4.985 145.693 21.234 135.174 41.882 L 116.049 79.424 L 116.128 79.692 C 116.226 80.025 116.486 80.551 116.672 80.796 C 116.875 81.063 117.257 81.419 117.469 81.537 C 117.570 81.594 117.752 81.665 117.874 81.696 C 118.075 81.748 122.019 81.930 161.878 83.723 L 205.661 85.694 L 205.897 85.828 C 206.819 86.352 207.904 87.536 207.904 88.246 C 207.904 88.990 206.604 90.274 205.764 90.660 L 205.609 90.731 C 138.079 90.768 70.549 90.947 3.019 90.960 C 1.677 90.226 1.154 89.416 0.742 88.660 Z"/></svg></a> Kidaxion · Mes projets</h1>
    <p>Travaille avec ton équipe. Pour les tâches et les réussites, c’est ton enseignant qui confirme.</p>
    {loading ? <p role="status">Chargement…</p> : projects.length===0 ? <p>Aucun projet de classe accessible pour ce compte.</p> : <>
      <label htmlFor="kidaxion-project">Choisis ton projet</label>
      <select id="kidaxion-project" value={project??''} onChange={e=>setProject(Number(e.target.value))}
        style={{display:'block',padding:12,width:'100%',fontSize:18,marginTop:6}}>
        {projects.map(item=><option key={item.id} value={item.id}>{item.title}</option>)}
      </select>
      <section aria-labelledby="kidaxion-project-title" style={{marginTop:20}}>
        <h2 id="kidaxion-project-title">{selected?.title}</h2><p>{selected?.description}</p>
        <h3>Je peux communiquer</h3>
        <div style={{display:'flex',flexWrap:'wrap',gap:10}}>
          {SUGGESTIONS.map(sentence=><button key={sentence} type="button" disabled={busy}
            onClick={()=>void postMessage(sentence)} style={{padding:'12px 14px',fontSize:16,borderRadius:12,border:'1px solid #888',cursor:'pointer',background:'#fff',color:'#111'}}>{sentence}</button>)}
        </div>
        <h3>Messages de mon équipe</h3>
        <button onClick={()=>void refresh()} type="button" style={{padding:'10px 12px'}}>Actualiser les messages</button>
        {messages.length===0 ? <p>Pas encore de messages à afficher.</p> : <ul style={{paddingLeft:24}}>
          {messages.map(item=><li key={item.id} style={{padding:'8px 0'}}>{item.content}</li>)}
        </ul>}
        <h3>Mes tâches et mon portfolio</h3>
        <p>Les tâches Orgo et les preuves Ékole seront affichées lorsque ta séance sera autorisée et reliée. Aucun résultat n’est déduit de ces messages.</p>
      </section>
    </>}
    <p aria-live="polite" role="status">{notice}</p>
  </main>;
}
