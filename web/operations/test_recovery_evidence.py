from uuid import uuid4
from django.test import TestCase,override_settings
from django.core.exceptions import ValidationError
from .test_native_authorization import NativeAuthorizationFixtures
from .models import CloseAllGrant
from .close_all import request,claim
from .recovery_evidence import validate_closes


@override_settings(NATIVE_GRANTS_ENABLED=True)
class RecoveryEvidenceTests(NativeAuthorizationFixtures,TestCase):
    def setUp(self):
        super().setUp()
        request(self.root,uuid4(),'Fixture',confirmed=True)
        job=claim(self.a.pk,self.worker,3)
        self.grant=CloseAllGrant.objects.create(command_id=job['command_id'],effect_id=uuid4(),
            request_digest='c'*64,worker=self.worker,epoch=3)
        self.proof=dict(close_unresolved=0,close_evidence=[dict(command_id=job['command_id'],
            effects=[dict(id=str(self.grant.effect_id),request_digest='c'*64,state='PROVEN')])])

    def test_exact_closed_or_definitive_unsent_effect_is_accepted(self):
        for state in ('PROVEN','UNSENT','REJECTED'):
            self.proof['close_evidence'][0]['effects'][0]['state']=state
            validate_closes(self.a.pk,self.proof)

    def test_missing_journal_unknown_effect_changed_digest_or_cross_account_rejected(self):
        with self.assertRaises(ValidationError):validate_closes(self.a.pk,dict(close_unresolved=0,close_evidence=[]))
        with self.assertRaises(ValidationError):validate_closes(self.b.pk,self.proof)
        effect=self.proof['close_evidence'][0]['effects'][0]
        for state in ('SENT','INTENT','anything'):
            effect['state']=state
            with self.assertRaises(ValidationError):validate_closes(self.a.pk,self.proof)
        effect['state']='PROVEN';effect['request_digest']='d'*64
        with self.assertRaises(ValidationError):validate_closes(self.a.pk,self.proof)

    def test_duplicate_or_malformed_proof_fails_closed(self):
        self.proof['close_evidence']*=2
        with self.assertRaises(ValidationError):validate_closes(self.a.pk,self.proof)
        for value in ({},dict(close_unresolved=False,close_evidence=[]),dict(close_unresolved=0,close_evidence=None)):
            with self.assertRaises(ValidationError):validate_closes(self.a.pk,value)
