'use client';

import { Alert, Button, Card, List, Space, Spin } from 'antd';
import Link from 'next/link';
import { useRef, useState } from 'react';
import KeenPageShell from '@/app/keenkonnect/KeenPageShell';
import { useLanguage } from '@/context/LanguageContext';
import { useWorld } from '@/context/WorldContext';
import { release, type Discovery } from '@/modules/ekoh/personal/contracts';
import { discoverExpertise, dossierContext, searchCatalogue } from '@/services/ekohPersonal';

const cameraUri = 'http://data.europa.eu/esco/skill/10cade4f-df4d-4408-8924-5994976fc798';
const copy = {
    fr: {
        title: 'Tourner une vidéo de formation',
        brief: 'Préparer une courte vidéo de prise en main avec un plan d’ensemble et des plans rapprochés des gestes à montrer.',
        scope: 'Ouvrez un World de FakePlant avec votre compte, sans mode Voir en tant que.',
        need: 'Compétence recherchée',
        translation: 'Pour ce tournage, la recherche « caméraman » utilise le concept ESCO « utiliser une caméra ».',
        consent: 'Seules les personnes qui vous ont donné un droit de découverte pour cette compétence peuvent apparaître.',
        search: 'Chercher les personnes qui ont partagé',
        empty: 'Aucune personne visible pour cette compétence.',
        noConcept: 'La référence « utiliser une caméra » est indisponible dans le catalogue ESCO 1.2.1.',
        failed: 'La recherche a échoué. Vérifiez la session et le World actif, puis réessayez.',
        share: 'Gérer mes partages dans Mon EkoH',
        masked: 'Identité masquée',
        next: 'Suivant',
        previous: 'Précédent',
    },
    en: {
        title: 'Film a training video',
        brief: 'Prepare a short tutorial with a wide shot and close-ups of the actions learners need to see.',
        scope: 'Open a FakePlant World with your own account, outside View As mode.',
        need: 'Required skill',
        translation: 'For this shoot, the “camera operator” search uses the ESCO concept “operate a camera”.',
        consent: 'Only people who granted you discovery access for this skill can appear.',
        search: 'Find people who shared this skill',
        empty: 'No one is visible to you for this skill.',
        noConcept: 'The “operate a camera” reference is unavailable in ESCO 1.2.1.',
        failed: 'Search failed. Check your session and active World, then try again.',
        share: 'Manage my shares in My EkoH',
        masked: 'Hidden identity',
        next: 'Next',
        previous: 'Previous',
    },
} as const;

type Copy = typeof copy[keyof typeof copy];

function CameraSearch({ labels, language, worldId, releaseId }: {
    labels: Copy;
    language: 'en' | 'fr';
    worldId: number;
    releaseId: number;
}) {
    const [result, setResult] = useState<Discovery | null>(null);
    const [offset, setOffset] = useState(0);
    const [error, setError] = useState<'failed' | 'noConcept' | null>(null);
    const [busy, setBusy] = useState(false);
    const inFlight = useRef(false);

    async function search(nextOffset = 0) {
        if (inFlight.current) return;
        inFlight.current = true;
        setBusy(true);
        setResult(null);
        setError(null);
        try {
            const scope = await dossierContext();
            if (scope.world_id !== worldId || scope.release_id !== releaseId) {
                setError('failed');
                return;
            }
            const concepts = await searchCatalogue(cameraUri, 'know-how', language);
            const camera = concepts.results.find(row => row.uri === cameraUri && row.status === 'released');
            if (!camera) {
                setError('noConcept');
                return;
            }
            const response = await discoverExpertise({
                format: 'ekoh.expertise-discovery/1',
                esco_release: release,
                skill_refs: [camera.uri],
                locale: language,
                limit: 25,
                offset: nextOffset,
            });
            setOffset(nextOffset);
            setResult(response);
        } catch {
            setError('failed');
        } finally {
            inFlight.current = false;
            setBusy(false);
        }
    }

    return (
        <Card title={labels.need}>
            <Space direction="vertical" size="middle" className="w-full">
                <p>{labels.translation}</p>
                <p>{labels.consent}</p>
                <Button type="primary" loading={busy} onClick={() => void search()}>{labels.search}</Button>
                {error && <Alert showIcon type="error" message={labels[error]} />}
                {result && (
                    <>
                        <List
                            dataSource={result.results}
                            locale={{ emptyText: labels.empty }}
                            rowKey={person => person.person_key}
                            renderItem={person => (
                                <List.Item>
                                    {person.identity.display_name ?? person.identity.alias ?? labels.masked}
                                </List.Item>
                            )}
                        />
                        {(offset > 0 || result.next_offset !== null) && (
                            <Space>
                                <Button disabled={offset === 0} onClick={() => void search(Math.max(0, offset - 25))}>
                                    {labels.previous}
                                </Button>
                                <Button disabled={result.next_offset === null} onClick={() => {
                                    if (result.next_offset !== null) void search(result.next_offset);
                                }}>
                                    {labels.next}
                                </Button>
                            </Space>
                        )}
                    </>
                )}
            </Space>
        </Card>
    );
}

export default function FakePlantTrainingVideoPage() {
    const { language } = useLanguage();
    const labels = copy[language];
    const w = useWorld();
    const runtime = w.runtime;
    const eligible = !w.runtimeError && runtime !== null && w.universeKey === 'fakeplant'
        && runtime.universe.key === w.universeKey && runtime.world.key === w.worldKey && !runtime.view_as;

    return (
        <KeenPageShell title={labels.title} description={labels.brief}>
            {w.loadingRuntime ? <Spin /> : eligible && runtime ? (
                <Space direction="vertical" className="w-full" size="middle">
                    <CameraSearch key={`${runtime.world.id}:${runtime.release.id}:${language}`}
                        labels={labels} language={language} worldId={runtime.world.id} releaseId={runtime.release.id} />
                    <Link href={w.href("/ekoh/personal")}>{labels.share}</Link>
                </Space>
            ) : <Alert showIcon type="info" message={labels.scope} />}
        </KeenPageShell>
    );
}
