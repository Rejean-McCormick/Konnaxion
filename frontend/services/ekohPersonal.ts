/** Use the canonical scoped Axios transport, cookies and CSRF protection. */
import { get, put, post, del } from './_request';
import type { CatalogueRow, ConsentRow, Discovery, Json, Kind, Page, Reading, RecordRow, Resource } from '@/modules/ekoh/personal/contracts';
const base = 'v1/ekoh/';
const me = base + 'me/';
const collection = (r: Resource) => r === 'experience' ? 'experiences' : 'competences';
const idPath = (id: string) => { if (!/^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(id))
    throw new Error('invalid_id'); return id; };
export const dossierContext = () => get<{
    owner_id: number;
    world_id: number;
    release_id: number;
}>(me + 'context/');
export const dossierPage = (resource: Resource, offset = 0) => get<Page<RecordRow>>(me + collection(resource) + '/', { params: { offset, limit: 25 } });
export const dossierRevision = (resource: Resource, id: string, revision: number) => get<RecordRow>(`${me}${collection(resource)}/${idPath(id)}/`, { params: { revision } });
export const saveDossier = (resource: Resource, id: string, body: Json) => put<Json>(`${me}${collection(resource)}/${idPath(id)}/`, body);
export const consentPage = (offset = 0) => get<Page<ConsentRow>>(me + 'consents/', { params: { offset, limit: 25 } });
export const saveConsent = (id: string, body: Json) => put<Json>(`${me}consents/${idPath(id)}/`, body);
export const revokeConsent = (id: string) => del<ConsentRow>(`${me}consents/${idPath(id)}/`);
export const sharedProjection = (id: string, purpose: 'discovery' | 'consultation') => get<Json>(`${base}shared/${purpose}/${idPath(id)}/`);
export const readExpertise = (body: Json) => post<Reading>(me + 'expertise-reading/', body);
export const discoverExpertise = (body: Json) => post<Discovery>(me + 'expertise-discovery/', body, { timeout: 60000 });
export const searchCatalogue = (q: string, kind: Kind, locale: string, offset = 0) => get<Page<CatalogueRow>>(base + 'catalogue/', { params: { q, kind, locale, version: '1.2.1', limit: 25, offset } });
