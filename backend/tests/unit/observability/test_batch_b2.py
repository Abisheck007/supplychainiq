"""Batch B2 focused regressions; no live database, purchases or provider calls."""
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock
from importlib import import_module

import pytest
from bson import ObjectId
from fastapi import HTTPException
from pydantic import ValidationError
from opentelemetry.sdk.metrics import MeterProvider
from opentelemetry.sdk.metrics.export import InMemoryMetricReader

from app.observability import execution
from app.observability.config import ObservabilitySettings
from app.observability.queries import Queries, NAMES
from app.orchestration.planner import planner, PlanningError
from app.schemas.evaluations import FeedbackRequest, EvaluationRequest

orch = import_module('app.orchestration.orchestrator')
ev = import_module('app.evaluation.evaluation_engine')
api = import_module('app.api.v1.evaluations')
feedback = import_module('app.evaluation.feedback.feedback_processor')
dataset = import_module('app.evaluation.datasets.dataset_manager')
USER = {'user_id': 'u1', 'tenant_id': 'tenant-a', 'role': 'admin'}
OID = '6ac9e65755df429742d2d217'


@pytest.mark.parametrize('supplier', ['SUP1001', 'SUP-1001', 'sup-1001'])
def test_planner_supplier_id(supplier):
    assert planner.plan('Show supplier '+supplier)['arguments']['supplier_id'] == supplier.upper()


def test_planner_inventory_unchanged():
    assert planner.plan('Check inventory P1001')['arguments'] == {'product_id': 'P1001'}


def test_planner_invalid_supplier():
    with pytest.raises(PlanningError):
        planner.plan('Show supplier SUP-1001-other')


@pytest.mark.asyncio
@pytest.mark.parametrize('success', [True, False])
async def test_orchestration_outcome_and_single_agent_count(monkeypatch, success):
    agent = SimpleNamespace(name='inventory_agent', run=AsyncMock(return_value=SimpleNamespace(success=success, to_dict=lambda: {'success': success})))
    monkeypatch.setattr(orch.agent_router, 'route', lambda _: agent)
    count, passed, failed = Mock(), Mock(), Mock()
    monkeypatch.setattr(execution, 'record_agent_execution', count)
    monkeypatch.setattr(orch, 'record_workflow_success', passed)
    monkeypatch.setattr(orch, 'record_workflow_failure', failed)
    metadata = {'marker': 'unchanged'}
    result = await orch.orchestrator.execute('inventory P1001', USER, metadata)
    assert result['success'] is success
    assert result['metadata']['state'] == ('completed' if success else 'failed')
    assert metadata == {'marker': 'unchanged'}
    count.assert_called_once_with(agent_name='inventory_agent')
    assert passed.call_count == int(success)
    assert failed.call_count == int(not success)
    assert agent.run.await_count == 1
    assert agent.run.call_args.kwargs['context'].user == USER


@pytest.mark.asyncio
async def test_orchestration_raised_failure(monkeypatch):
    agent = SimpleNamespace(name='inventory_agent', run=AsyncMock(side_effect=RuntimeError('private task')))
    monkeypatch.setattr(orch.agent_router, 'route', lambda _: agent)
    count, passed, failed = Mock(), Mock(), Mock()
    monkeypatch.setattr(execution, 'record_agent_execution', count)
    monkeypatch.setattr(orch, 'record_workflow_success', passed)
    monkeypatch.setattr(orch, 'record_workflow_failure', failed)
    with pytest.raises(orch.OrchestrationError, match='^Orchestration failed$'):
        await orch.orchestrator.execute('inventory P1001', USER)
    count.assert_called_once()
    passed.assert_not_called()
    failed.assert_called_once()


@pytest.mark.asyncio
async def test_orchestration_metric_failure_nonfatal(monkeypatch):
    agent = SimpleNamespace(name='inventory_agent', run=AsyncMock(return_value=SimpleNamespace(success=True)))
    monkeypatch.setattr(orch.agent_router, 'route', lambda _: agent)
    monkeypatch.setattr(orch, 'record_workflow_success', Mock(side_effect=RuntimeError))
    assert (await orch.orchestrator.execute('inventory P1001', USER))['success']


@pytest.mark.asyncio
@pytest.mark.parametrize('kind,data,expected', [
    ('answer', {'expected_answer':'250', 'actual_answer':'250'}, True),
    ('answer', {'expected_answer':'250', 'actual_answer':'200'}, False),
    ('rag', {'query':'stock', 'answer':'stock', 'contexts':['stock 250']}, True),
    ('rag', {'query':'stock', 'answer':'', 'contexts':[]}, False),
    ('agent', {'expected_agent':'inventory_agent','actual_agent':'','expected_tools':['get_inventory'],'actual_tools':[],'success':False}, False),
    ('agent', {'expected_agent':'inventory_agent','actual_agent':'inventory_agent','expected_tools':['get_inventory'],'actual_tools':['get_inventory'],'success':True}, True),
    ('workflow', {'expected_steps':['inventory'],'completed_steps':[]}, False),
    ('business', {'expected_conditions':{'quantity':250},'result':{'quantity':250}}, True),
])
async def test_evaluation_counts_and_preserves_scoring(monkeypatch, kind, data, expected):
    count, outcome = Mock(), Mock()
    monkeypatch.setattr(ev, 'record_evaluation', count)
    monkeypatch.setattr(ev, 'record_evaluation_outcome', outcome)
    result = await ev.evaluation_engine.evaluate(evaluation_type=kind, data=data)
    assert result['passed'] is expected
    count.assert_called_once_with(evaluation_type=kind)
    assert outcome.call_args.args[:2] == (kind, 'passed' if expected else 'failed')
    assert outcome.call_args.args[2] >= 0


@pytest.mark.asyncio
@pytest.mark.parametrize('kind', ['unknown','agent','workflow','business','answer','rag'])
async def test_invalid_evaluation_not_counted(monkeypatch, kind):
    count = Mock()
    monkeypatch.setattr(ev, 'record_evaluation', count)
    with pytest.raises(ev.EvaluationError):
        await ev.evaluation_engine.evaluate(evaluation_type=kind, data={})
    count.assert_not_called()


@pytest.mark.asyncio
async def test_evaluation_execution_error_counted(monkeypatch):
    monkeypatch.setattr(ev.answer_evaluator, 'evaluate', Mock(side_effect=RuntimeError('private answer')))
    count, outcome = Mock(), Mock()
    monkeypatch.setattr(ev, 'record_evaluation', count)
    monkeypatch.setattr(ev, 'record_evaluation_outcome', outcome)
    with pytest.raises(ev.EvaluationError, match='^Evaluation failed$'):
        await ev.evaluation_engine.evaluate(evaluation_type='answer', data={'expected_answer':'x','actual_answer':'x'})
    count.assert_called_once()
    assert outcome.call_args.args[:2] == ('answer','error')


@pytest.mark.asyncio
async def test_evaluation_metric_failure_nonfatal(monkeypatch):
    monkeypatch.setattr(ev, 'record_evaluation', Mock(side_effect=RuntimeError))
    monkeypatch.setattr(ev, 'record_evaluation_outcome', Mock(side_effect=RuntimeError))
    assert (await ev.evaluation_engine.evaluate(evaluation_type='answer',data={'expected_answer':'x','actual_answer':'x'}))['passed']


@pytest.mark.asyncio
@pytest.mark.parametrize('owned',[True,False])
async def test_evaluation_read_tenant_scoped(monkeypatch, owned):
    coll = SimpleNamespace(find_one=AsyncMock(return_value={'_id':ObjectId(OID),'tenant_id':'tenant-a'} if owned else None))
    monkeypatch.setattr(api.MongoDB,'get_database',lambda: {'evaluations':coll})
    if owned:
        assert (await api.get_evaluation(OID,USER))['success']
    else:
        with pytest.raises(HTTPException) as exc:
            await api.get_evaluation(OID,USER)
        assert exc.value.status_code == 404
    coll.find_one.assert_awaited_once_with({'_id':ObjectId(OID),'tenant_id':'tenant-a'})


@pytest.mark.asyncio
async def test_evaluation_write_tenant_scoped(monkeypatch):
    coll = SimpleNamespace(insert_one=AsyncMock(return_value=SimpleNamespace(inserted_id=ObjectId(OID))))
    monkeypatch.setattr(api.MongoDB,'get_database',lambda: {'evaluations':coll})
    payload = EvaluationRequest(evaluation_type='answer',data={'expected_answer':'250','actual_answer':'250'})
    result = await api.run_evaluation(payload,USER)
    assert result['evaluation_id'] == OID
    assert coll.insert_one.call_args.args[0]['tenant_id'] == 'tenant-a'


@pytest.mark.asyncio
@pytest.mark.parametrize('owned',[True,False])
async def test_feedback_owner_check(monkeypatch,owned):
    evaluations = SimpleNamespace(find_one=AsyncMock(return_value={'_id':ObjectId(OID)} if owned else None))
    records = SimpleNamespace(insert_one=AsyncMock(return_value=SimpleNamespace(inserted_id=ObjectId(OID))))
    monkeypatch.setattr(feedback.MongoDB,'get_database',lambda:{'evaluations':evaluations,'evaluation_feedback':records})
    payload = FeedbackRequest(evaluation_id=OID,rating=4)
    if owned:
        assert (await api.submit_feedback(payload,USER))['success']
        assert records.insert_one.call_args.args[0]['tenant_id'] == 'tenant-a'
    else:
        with pytest.raises(HTTPException) as exc:
            await api.submit_feedback(payload,USER)
        assert exc.value.status_code == 404
        records.insert_one.assert_not_awaited()
    evaluations.find_one.assert_awaited_once_with({'_id':ObjectId(OID),'tenant_id':'tenant-a'},{'_id':1})


@pytest.mark.parametrize('rating',[True,'4',4.5,0,6])
def test_feedback_strict_rating(rating):
    with pytest.raises(ValidationError):
        FeedbackRequest(evaluation_id=OID,rating=rating)


@pytest.mark.asyncio
async def test_dataset_tenant_scoped(monkeypatch):
    coll = SimpleNamespace(find_one=AsyncMock(return_value=None),insert_one=AsyncMock(return_value=SimpleNamespace(inserted_id=ObjectId(OID))))
    monkeypatch.setattr(dataset.MongoDB,'get_database',lambda:{'evaluation_datasets':coll})
    await dataset.dataset_manager.create_dataset(name='test',description='',samples=[],user_id='u1',tenant_id='tenant-a')
    assert coll.insert_one.call_args.args[0]['tenant_id']=='tenant-a'
    assert await dataset.dataset_manager.get_dataset(dataset_id=OID,tenant_id='tenant-b') is None
    coll.find_one.assert_awaited_once_with({'_id':ObjectId(OID),'tenant_id':'tenant-b'})


def test_versioned_histogram_queries():
    queries=Queries(ObservabilitySettings(prometheus_service_label='exported_job'))
    assert NAMES['workflow_duration']=='supplychainiq_workflow_duration_v2_milliseconds'
    q=queries.duration('workflow_duration',3600,True)
    assert 'le!="+Inf"' in q and 'le="+Inf"' in q and '0.95 *' in q
    assert 'exported_job="supplychainiq-backend"' in q
    assert 'workflow_duration_v2_milliseconds_sum' in queries.duration('workflow_duration',3600)
    assert 'and on()' not in queries.duration('tool_duration',3600,True)


def test_workflow_view_records_approval_wait():
    from app.observability.telemetry import workflow_duration_view
    reader=InMemoryMetricReader()
    provider=MeterProvider(metric_readers=[reader],views=[workflow_duration_view()])
    try:
        hist=provider.get_meter('supplychainiq').create_histogram('supplychainiq.workflow.duration.v2',unit='ms')
        hist.record(32462.9)
        data=reader.get_metrics_data().resource_metrics[0].scope_metrics[0].metrics[0].data.data_points[0]
        assert data.count==1 and data.sum==pytest.approx(32462.9)
        assert data.explicit_bounds[-1]==604800000
        assert data.bucket_counts[-1]==0
        assert data.bucket_counts[data.explicit_bounds.index(60000)]==1
    finally:
        provider.shutdown()
