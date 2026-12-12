from datetime import date
import pytest
from pydantic import ValidationError
from health.portal.reviews import Proposal,authorization_delta

def proposal(**kw):
 data=dict(title='Bozza sintetica QA',structure='S',principle_id=1,indication='I',starts=date(2026,2,1),operation='add',source_act_id=1,rationale='Riscontro alla fonte durante test sintetico')
 data.update(kw);return Proposal(**data)


def test_add_changes_only_uncovered_plan_dates():
 p=proposal(ends=date(2026,2,28))
 auth=[dict(id=1,data_inizio=date(2026,1,1),data_fine=date(2026,1,31))]
 plans=[dict(data_emissione=date(2026,1,31),total=2),dict(data_emissione=date(2026,2,1),total=3),dict(data_emissione=date(2026,3,1),total=5)]
 delta=authorization_delta(p,auth,plans)
 assert delta['impact']==dict(total_plans=10,authorized_before=2,authorized_after=5,newly_authorized=3,newly_unauthorized=0,plans_changed=3)
 assert not delta['conflicts']


def test_close_is_inclusive_on_day_before_effect_and_preserves_other_coverage():
 p=proposal(operation='close',target_authorization_id=1)
 auth=[dict(id=1,data_inizio=date(2026,1,1),data_fine=None),dict(id=2,data_inizio=date(2026,3,1),data_fine=None)]
 plans=[dict(data_emissione=date(2026,1,31),total=2),dict(data_emissione=date(2026,2,1),total=3),dict(data_emissione=date(2026,3,1),total=5)]
 delta=authorization_delta(p,auth,plans)
 assert delta['impact']['newly_unauthorized']==3
 assert delta['impact']['authorized_after']==7
 assert delta['after'][0]['ends']==date(2026,1,31)
 assert auth[0]['data_fine'] is None


def test_unknown_target_or_early_close_has_conflict_and_no_fabricated_delta():
 p=proposal(operation='close',target_authorization_id=99)
 auth=[dict(id=1,data_inizio=date(2026,2,1),data_fine=None)]
 assert authorization_delta(p,auth,[])['conflicts']
 p=proposal(operation='close',target_authorization_id=1)
 assert authorization_delta(p,auth,[])['conflicts']


def test_ambiguous_close_is_rejected():
 with pytest.raises(ValidationError):proposal(operation='close')
 with pytest.raises(ValidationError):proposal(operation='close',target_authorization_id=1,ends=date(2026,3,1))
