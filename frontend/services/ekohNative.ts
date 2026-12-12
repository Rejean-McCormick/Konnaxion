import { get, post } from './_request';
import { admissionBody, previewBody, type Scope, type NativeContext, type Preview, type Receipt } from '@/modules/ekoh/personal/nativeContracts';
const base = 'v1/ekoh/me/native-dossier/';
const raw = { headers: { 'Content-Type': 'application/json' }, transformRequest: [(v: string) => v] };
export const nativeContext = () => get<NativeContext>(base + 'context/');
export const readNative = () => get<string>(base + 'admission/', { transformResponse: [(v: string) => v] });
export const previewNative = (scope: Scope, capsule: string, operation: 'bind_blank' | 'preview') =>
    post<Preview & { scope: Scope; capsule?: unknown; preview?: Preview }, string>(base + 'preview/', previewBody(scope, capsule, operation), raw);
export const acceptNative = (scope: Scope, capsule: string, preview: Preview, previous: number) =>
    post<{ operation: string; admission: Receipt }, string>(base + 'admission/', admissionBody(scope, capsule, preview, previous), raw);

export const draftNative = (scope: Scope, command: Record<string, unknown>) => post<string>(base + "draft/", { scope, ...command }, { transformResponse: [(v: string) => v] });
