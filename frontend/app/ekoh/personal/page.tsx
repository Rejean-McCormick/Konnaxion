'use client';
import React, { useEffect, useState } from 'react';
import Link from 'next/link';
import { Alert, Button, Spin } from 'antd';
import EkohPageShell from '@/app/ekoh/EkohPageShell';
import { useWorld } from '@/context/WorldContext';
import { useLanguage } from '@/context/LanguageContext';
import { dossierContext } from '@/services/ekohPersonal';
import PersonalWorkspace from '@/modules/ekoh/personal/PersonalWorkspace';
function ScopedWorkspace({ worldId, releaseId }: {
    worldId: number;
    releaseId: number;
}) {
    const { t } = useLanguage();
    const [identity, setIdentity] = useState<number | null>(null), [failed, setFailed] = useState(false), [attempt, setAttempt] = useState(0);
    useEffect(() => { let active = true; setIdentity(null); setFailed(false); void dossierContext().then(v => { if (!active)
        return; if (v.world_id !== worldId || v.release_id !== releaseId || !Number.isSafeInteger(v.owner_id) || v.owner_id < 1) {
        setFailed(true);
        return;
    } setIdentity(v.owner_id); }).catch(() => { if (active)
        setFailed(true); }); return () => { active = false; }; }, [worldId, releaseId, attempt]);
    if (failed)
        return <Alert type="error" showIcon message={t('ui.ekoh.personal.context_error')} action={<Button onClick={() => setAttempt(v => v + 1)}>{t('ui.ekoh.personal.refresh')}</Button>}/>;
    return identity === null ? <Spin /> : <PersonalWorkspace key={`${worldId}:${releaseId}:${identity}`} ownerId={identity} worldId={worldId} releaseId={releaseId}/>;
}
export default function PersonalPage() {
    const { t, language } = useLanguage();
    const w = useWorld();
    const r = w.runtime;
    const ready = Boolean(!w.loadingRuntime && !w.runtimeError && r && r.world.key === w.worldKey && r.universe.key === w.universeKey && !r.view_as);
    return <EkohPageShell title={t('ui.ekoh.personal.title')} subtitle={t('ui.ekoh.personal.subtitle')} primaryAction={ready && w.universeKey === 'fakeplant' ? <Link href={w.href("/keenkonnect/projects/fakeplant-video")}>{language === 'fr' ? 'Tourner une vidéo de formation' : 'Film a training video'}</Link> : undefined}>{w.loadingRuntime ? <Spin /> : ready && r ? <ScopedWorkspace key={`${r.universe.id}:${r.world.id}:${r.release.id}`} worldId={r.world.id} releaseId={r.release.id}/> : <Alert showIcon type="warning" message={t('ui.ekoh.personal.world_required')}/>}</EkohPageShell>;
}
