'use client';

import { Alert, Button, Card, List, Space, Spin } from 'antd';
import Link from 'next/link';
import { useRef, useState } from 'react';
import { get } from '@/services/_request';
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
type SimulationPhase = 'before' | 'shared' | 'revoked';
type SimulationPerson = {
    employee_code: string;
    display_name: string;
    canonical_name: string;
    canonical_role: string;
    matches: { task: string; context_kind: string; experience_ref: string;
        valuations: { dimension: string; value_state: string; value?: unknown; context?: string }[] }[];
    synthetic: true;
};
type SimulationResult = {
    synthetic: true;
    world_id: number;
    release_id: number;
    phase: SimulationPhase;
    results: SimulationPerson[];
};

function SimulationSearch({ language, worldId, releaseId }: {
    language: 'fr' | 'en'; worldId: number; releaseId: number;
}) {
    const fr = language === 'fr';
    const levelLabel: Record<string, string> = fr
        ? { assisted: 'Accompagné', autonomous: 'Autonome', advanced: 'Avancé' }
        : { assisted: 'Assisted', autonomous: 'Autonomous', advanced: 'Advanced' };
    const contextLabel: Record<string, string> = fr
        ? { employment: 'Travail', practice: 'Pratique personnelle', training: 'Formation', mentoring: 'Mentorat', volunteering: 'Bénévolat', other: 'Autre' }
        : { employment: 'Work', practice: 'Personal practice', training: 'Training', mentoring: 'Mentoring', volunteering: 'Volunteering', other: 'Other' };
    const phaseLabel = fr
        ? { before: 'Avant le partage', shared: 'Partage actif', revoked: 'Après révocation' }
        : { before: 'Before sharing', shared: 'Sharing active', revoked: 'After revocation' };
    const [result, setResult] = useState<SimulationResult | null>(null);
    const [busy, setBusy] = useState(false);
    const [failed, setFailed] = useState(false);
    const inFlight = useRef(false);
    async function search(phase: SimulationPhase) {
        if (inFlight.current) return;
        inFlight.current = true;
        setBusy(true);
        setFailed(false);
        setResult(null);
        try {
            const next = await get<SimulationResult>('v1/ekoh/simulation/expertise/', {
                params: { uri: cameraUri, locale: language, phase },
            });
            if (!next.synthetic || next.world_id !== worldId || next.release_id !== releaseId || next.phase !== phase) {
                throw new Error('simulation_scope_mismatch');
            }
            setResult(next);
        } catch {
            setFailed(true);
        } finally {
            setBusy(false);
            inFlight.current = false;
        }
    }
    return (
        <Card title={fr ? 'Simulation FakePlant — personnes fictives' : 'FakePlant simulation — fictional people'}>
            <Space direction="vertical" className="w-full">
                <Alert type="info" showIcon message={fr
                    ? 'Autorisations scénarisées. Aucun consentement personnel réel n’est créé.'
                    : 'Scripted sharing. No real personal consent is created.'} />
                <p>{fr ? 'Rechercher la compétence caméra avant le partage de Karim, pendant le partage, puis après sa révocation simulée.'
                    : 'Search for camera skills before Karim shares, while sharing, and after simulated revocation.'}</p>
                <Space wrap>
                    <Button disabled={busy} onClick={() => void search('before')}>{fr ? 'Avant le partage' : 'Before sharing'}</Button>
                    <Button type="primary" disabled={busy} onClick={() => void search('shared')}>{fr ? 'Partage actif' : 'Sharing active'}</Button>
                    <Button disabled={busy} onClick={() => void search('revoked')}>{fr ? 'Après révocation' : 'After revocation'}</Button>
                </Space>
                {busy && <Spin />}
                {failed && <Alert type="error" showIcon message={fr ? 'Simulation indisponible dans ce World.' : 'Simulation unavailable in this World.'} />}
                {result && (
                    <>
                    <strong>{phaseLabel[result.phase]} · {result.results.length} {fr ? 'personne(s)' : 'people'}</strong>
                    <List dataSource={result.results} rowKey={person => person.employee_code}
                        locale={{ emptyText: fr ? 'Aucun résultat simulé.' : 'No simulated results.' }}
                        renderItem={person => (
                            <List.Item>
                                <List.Item.Meta
                                    title={person.display_name + ' · ' + person.canonical_name}
                                    description={<Space direction="vertical" size="small">
                                        <span>{person.employee_code + ' · ' + person.canonical_role}</span>
                                        {person.matches.map(match => {
                                            const mastery = match.valuations.find(v => v.dimension === 'mastery' && v.value_state === 'known');
                                            return <div key={match.experience_ref}>
                                                <span>{match.task}</span>
                                                <div>{contextLabel[match.context_kind] ?? match.context_kind} · {mastery
                                                    ? (levelLabel[String(mastery.value)] ?? String(mastery.value)) + (fr ? ' (autoévaluation fictive)' : ' (fictional self-assessment)')
                                                    : (fr ? 'Niveau non évalué' : 'Level not assessed')}</div>
                                                {mastery?.context && <div>{mastery.context}</div>}
                                            </div>;
                                        })}
                                    </Space>}
                                />
                            </List.Item>
                        )} />
                    </>
                )}
            </Space>
        </Card>
    );
}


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
                    <SimulationSearch key={`simulation:${runtime.world.id}:${runtime.release.id}:${language}`}
                        language={language} worldId={runtime.world.id} releaseId={runtime.release.id} />
                    <CameraSearch key={`${runtime.world.id}:${runtime.release.id}:${language}`}
                        labels={labels} language={language} worldId={runtime.world.id} releaseId={runtime.release.id} />
                    <Link href={w.href("/ekoh/personal")}>{labels.share}</Link>
                </Space>
            ) : <Alert showIcon type="info" message={labels.scope} />}
        </KeenPageShell>
    );
}
