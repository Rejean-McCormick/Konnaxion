# Katalyse project context — local implementation candidate

New authenticated read-only project detail action on the existing keenKonnect
router, under the World data plane. The unscoped global alias refuses requests
without a matching active WorldRuntime. Actual human, no view-as, project
membership and physical Project/ProjectTeam domain-schema checks are required.

GET /api/u/{universe}/w/{world}/keenkonnect/projects/{id}/katalyse-context/

Returns bounded identity/title/status/update time plus exact release and
canonical digest. No write, delegation, owner receipt or trusted Katalyse
principal. The operator-side Katalyse client validates this response without
transferring the session. The C0 recursive return contract still requires
bilateral authorization and reviewed IK profiles before returning effects.
Tests cover the fail-closed boundary; real HTTP scope qualification remains
an independent operator gate. No migration or multilingual change.
