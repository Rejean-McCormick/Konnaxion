"""Run only in the existing isolated PostgreSQL fixture environment."""
from unittest.mock import patch
from copy import deepcopy
from django.test import override_settings
from django.db import connection
from konnaxion.ekoh.models.native_dossier import NativeDossierRevision
from konnaxion.ekoh.models.experience import ExperienceRevision
from konnaxion.ekoh.models.competence import CompetenceRevision
from konnaxion.ekoh.models.consent import ExperienceConsent
from konnaxion.ekoh.models.scores import UserExpertiseScore
from konnaxion.ekoh.services.native_preview import capsule
from konnaxion.worlds.db import world_db_scope
from konnaxion.worlds.resolver import runtime_from_release
from konnaxion.worlds.services.schema import non_clonable_tables
from .test_native_projection import draft
from .test_ekoh_http import EkoHHTTPTests
from .test_discovery_query import query
from konnaxion.ekoh.services.native_admission import latest,holder_ref
from konnaxion.worlds.models import World
from konnaxion.worlds.services.builder import clone_release_state
from konnaxion.worlds.services.naming import release_schema_names

# Reuse only setup/cleanup/helpers, not inherited tests in this focused suite.
class NativeAdmissionHTTPTests(EkoHHTTPTests):
    endpoint="me/native-dossier/admission/"
    def _source(self):
        c=self.api(self.owner_client,"get","me/native-dossier/context/")
        d=draft();old=d["subject_ref"];d["subject_ref"]=c["subject_ref"]
        for e in d["experiences"].values():
            e["asserted_by"]=c["subject_ref"]
            for v in e["valuations"]:
                if v["assessed_by"]==old:v["assessed_by"]=c["subject_ref"]
        return d,{"world_id":c["world_id"],"release_id":c["release_id"]}
    def _cmd(self,d,scope,expected):
        pair=capsule(d)
        return {"scope":scope,"capsule":pair,"accept":True,"expected_previous_revision":expected,
                "preview_sha256":pair["artifact"]["payload"]["source_candidate_sha256"]}
    def test_native_admission_replay_and_revision(self):
        d,scope=self._source();cmd=self._cmd(d,scope,0)
        self.api(self.owner_client,"post",self.endpoint,payload=cmd,csrf=False,status=403)
        self.api(self.owner_client,"post",self.endpoint,payload={**cmd,"accept":False},status=400)
        self.api(self.reader_client,"post",self.endpoint,payload=cmd,status=400)
        self.api(self.owner_client,"post",self.endpoint,payload=cmd,world="b",status=400)
        self.api(self.owner_client,"post",self.endpoint,payload={**cmd,"preview_sha256":"0"*64},status=400)
        synthetic={**d,"synthetic":True};self.api(self.owner_client,"post",self.endpoint,payload=self._cmd(synthetic,scope,0),status=400)
        result=self.api(self.owner_client,"post",self.endpoint,payload=cmd,status=201)
        self.assertEqual(result["operation"],"new")
        self.assertTrue(result["admission"]["native_admission"])
        self.assertFalse(result["admission"]["share_authorized"])
        self.assertFalse(result["admission"]["score_eligible"])
        projection=result["admission"]["projection"]
        self.assertTrue(projection)
        self.assertEqual(self.api(self.owner_client,"post",self.endpoint,payload=cmd)["operation"],"replay")
        readback=self.api(self.owner_client,"get",self.endpoint)
        self.assertEqual(readback["capsule"],cmd["capsule"])
        self.assertIsNone(self.api(self.reader_client,"get",self.endpoint)["admission"])
        self.assertIsNone(self.api(self.owner_client,"get",self.endpoint,world="b")["admission"])
        self.assertEqual(len(self.api(self.owner_client,"get","me/experiences/")["results"]),5)
        self.assertEqual(len(self.api(self.owner_client,"get","me/competences/")["results"]),sum(p["type"]=="competence" for p in projection))
        self.assertIn("ekoh_native_dossier_revision",non_clonable_tables())
        # Secret rotation does not change an admitted release-local binding.
        with world_db_scope(runtime_from_release(self.releases["a"])):
            row=latest({"owner_id":self.owner.pk,**scope})
            with override_settings(SECRET_KEY="rotated-fixture-key"):
                self.assertEqual(holder_ref(self.owner,row),d["subject_ref"])
            self.assertEqual(ExperienceConsent.objects.count(),0)
        # Discovery works only after a specific explicit grant.
        comp=next(p for p in projection if p["type"]=="competence")
        self.id=comp["id"]
        compdata=self.api(self.owner_client,"get",f"me/competences/{self.id}/")["declaration"]
        def discover():
            field="skill_refs" if compdata["kind"]=="know-how" else "knowledge_refs"
            return self.api(self.reader_client,"post","me/expertise-discovery/",payload=query(**{field:[compdata["uri"]]}))["total"]
        self.assertEqual(discover(),0)
        grant=self.grant("discovery",self.reader,["kind","uri"])
        self.assertEqual(discover(),1)
        conflict=deepcopy(d);next(iter(conflict["experiences"].values()))["task"]="Changed without revision"
        self.api(self.owner_client,"post",self.endpoint,payload=self._cmd(conflict,scope,0),status=409)
        d2=deepcopy(d);d2["revision"]=2
        exp=next(iter(d2["experiences"].values()));exp.update(revision=2,supersedes_revision=1,task="Revised self declaration")
        # Fail after writing an experience; all rows and source must roll back.
        with patch("konnaxion.ekoh.services.native_admission.write_competence",side_effect=RuntimeError("fixture rollback")):
            with self.assertRaises(RuntimeError):
                self.owner_client.post("/api/u/fixture/w/a/v1/ekoh/"+self.endpoint,self._cmd(d2,scope,1),content_type="application/json",
                    HTTP_X_CSRFTOKEN=self.owner_client.cookies["csrftoken"].value)
        with world_db_scope(runtime_from_release(self.releases["a"])):
            self.assertEqual(NativeDossierRevision.objects.count(),1)
            self.assertEqual(ExperienceRevision.objects.count(),5)
            self.assertEqual(CompetenceRevision.objects.count(),sum(p["type"]=="competence" for p in projection))
        result2=self.api(self.owner_client,"post",self.endpoint,payload=self._cmd(d2,scope,1))
        self.assertEqual(result2["operation"],"advance")
        self.assertTrue(all(p["revision"]==2 for p in result2["admission"]["projection"]))
        with world_db_scope(runtime_from_release(self.releases["a"])):
            self.assertEqual(NativeDossierRevision.objects.count(),2)
            self.assertEqual(ExperienceConsent.objects.count(),1)
            self.assertEqual(UserExpertiseScore.objects.count(),0)
        self.api(self.owner_client,"post",self.endpoint,payload=cmd,status=409)
        self.assertEqual(discover(),0)
        self.api(self.reader_client,"get",f"shared/discovery/{grant}/",status=404)
        source=self.releases["a"]
        target=World.objects.create(universe=source.world.universe,key="native-fork",title="Native fork fixture",visibility="public",created_by=self.owner)
        self.schemas+=release_schema_names(target.key,1)
        fork=clone_release_state(source=source,target_world=target,actor=self.owner,reason="fork")
        with world_db_scope(runtime_from_release(fork)):
            self.assertEqual(NativeDossierRevision.objects.count(),0)
            self.assertEqual(ExperienceRevision.objects.count(),0)
            self.assertEqual(CompetenceRevision.objects.count(),0)
            self.assertEqual(ExperienceConsent.objects.count(),0)

    def test_native_upgrade_existing_release(self):
        from django.db import transaction
        from django.db.migrations.executor import MigrationExecutor
        from konnaxion.worlds.services.provisioning import _migration_scope,migration_fingerprint,AUXILIARY_MIGRATION_APPS
        from konnaxion.worlds.services.schema import validate_release_schemas
        from konnaxion.ekoh.services.native_upgrade import upgrade_release,update_canary,control_path
        release=self.releases["a"]
        self.create_experience()
        # Recreate the pre-0007 release in the disposable database only.
        old=release.ekoh_migration_fingerprint
        with transaction.atomic():
            with _migration_scope(release.ekoh_schema,rewrite_legacy_auxiliary=True):
                executor=MigrationExecutor(connection)
                executor.migrate([("ekoh","0006_experience_consent")])
            control_path()
            prior=migration_fingerprint(schema=release.ekoh_schema,app_labels=AUXILIARY_MIGRATION_APPS)
            update_canary(release,old,prior)
        self.assertEqual(upgrade_release(release.pk),"planned")
        with self.assertRaises(RuntimeError):
            with transaction.atomic():
                self.assertEqual(upgrade_release(release.pk,apply=True),"applied")
                raise RuntimeError("rollback fixture")
        self.assertEqual(upgrade_release(release.pk),"planned")
        self.assertEqual(upgrade_release(release.pk,apply=True),"applied")
        self.assertEqual(upgrade_release(release.pk),"already_ready")
        release.refresh_from_db()
        self.assertTrue(validate_release_schemas(release)["ok"])
        self.assertEqual(release.pk,self.releases["a"].pk)
        with world_db_scope(runtime_from_release(release)):
            self.assertEqual(ExperienceRevision.objects.count(),1)
            self.assertEqual(NativeDossierRevision.objects.count(),0)
