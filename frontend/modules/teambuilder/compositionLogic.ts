import type { Discovery, Kind, Json } from '../ekoh/personal/contracts';

export type Need = { kind: Kind; uri: string; label: string };
export type Role = { label: string; needs: Need[] };
export type Candidate = { key: string; name: string };
export type RoleResult = { role: Role; candidates: Candidate[]; anonymous: number; selected: Candidate | null };
export type Scope = { owner_id: number; world_id: number; release_id: number };

export function command(role: Role, locale: string): Json {
    if (!role.label.trim() || !role.needs.length || role.needs.length > 16) throw new Error('invalid_role');
    const refs = { occupation_refs: [] as string[], skill_refs: [] as string[], knowledge_refs: [] as string[] };
    for (const need of role.needs) {
        const field = { occupation: 'occupation_refs', 'know-how': 'skill_refs', knowledge: 'knowledge_refs' }[need.kind] as keyof typeof refs;
        if (!field || !need.uri || refs[field].includes(need.uri)) throw new Error('invalid_reference');
        refs[field].push(need.uri);
    }
    return { format: 'ekoh.expertise-discovery/1', esco_release: '1.2.1', ...refs, locale, limit: 50, offset: 0 };
}

export function authorizedCandidates(role: Role, result: Discovery): Omit<RoleResult, 'role' | 'selected'> {
    // Never interpret an incomplete page as a complete pool.
    if (result.next_offset !== null || result.total !== result.results.length || result.results.length > 50 || result.lens !== null)
        throw new Error('incomplete_discovery');
    const candidates: Candidate[] = [];
    const keys = new Set<string>();
    let anonymous = 0;
    for (const person of result.results) {
        if (!person.person_key || keys.has(person.person_key) || person.domains.length ||
            !role.needs.every(n => person.matches.some(m => m.kind === n.kind && m.uri === n.uri)))
            throw new Error('invalid_discovery_result');
        keys.add(person.person_key);
        if (person.identity.level === 'pseudonym') { anonymous++; continue; }
        if (person.identity.level !== 'public' || !person.identity.display_name) throw new Error('invalid_identity');
        candidates.push({key: person.person_key, name: person.identity.display_name});
    }
    candidates.sort((a,b) => a.key < b.key ? -1 : a.key > b.key ? 1 : 0);
    return {candidates,anonymous};
}

// Maximum cardinality bipartite matching; no score, no ranking of merit.
// One person per role, one role per person. Reassign earlier matches when needed.
export function compose(roles: Role[], results: Discovery[]): RoleResult[] {
    if (!roles.length || roles.length > 6 || roles.length !== results.length) throw new Error('invalid_roles');
    const rows: RoleResult[] = roles.map((role,i) => ({role,...authorizedCandidates(role,results[i]!),selected:null}));
    const owner = new Map<string,number>();
    function place(index: number, visited: Set<string>): boolean {
        for (const p of rows[index]!.candidates) {
            if (visited.has(p.key)) continue;
            visited.add(p.key);
            const prior = owner.get(p.key);
            if (prior === undefined || place(prior,visited)) {
                owner.set(p.key,index); rows[index]!.selected=p; return true;
            }
        }
        return false;
    }
    rows.forEach((_,i) => place(i,new Set()));
    return rows;
}

export function sameScope(a: Scope,b: Scope): boolean {
    return a.owner_id===b.owner_id && a.world_id===b.world_id && a.release_id===b.release_id;
}
