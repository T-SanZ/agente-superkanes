from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.tools import StructuredTool
from clinical.langchain_runtime import ClinicalChatModel, clinical_tools
from clinical.tools import ClinicalTools
from clinical.chat import ChatRequest, chat
from tests.clinical.test_chat import service


def test_langchain_model_and_structured_tools_execute_existing_contract():
    s = service()
    model = ClinicalChatModel(client=s.client, deployment=s.deployment)
    assert isinstance(model, BaseChatModel)
    tools = clinical_tools(ClinicalTools(s.retriever, 'dog'))
    assert len(tools) == 3
    assert all(isinstance(tool, StructuredTool) for tool in tools.values())
    result = chat(s, ChatRequest(species='dog', context='', question='Busca casos de vómitos'))
    assert result['tool_calls'][0]['name'] == 'buscar_casos_similares'
    assert result['sources']


def test_external_tracing_disabled_even_when_enabled_in_environment(monkeypatch):
    from langsmith import Client
    exported = []
    monkeypatch.setenv('LANGSMITH_TRACING', 'true')
    monkeypatch.setenv('LANGCHAIN_TRACING_V2', 'true')
    monkeypatch.setattr(Client, 'create_run', lambda *args, **kwargs: exported.append(kwargs))
    chat(service(), ChatRequest(species='dog', context='Paciente sintético', question='Busca casos'))
    assert exported == []


def test_bibliographic_citations_unavailable_until_tool_returns_sources():
    s = service()
    original = s.client.chat.completions.create
    limits = []
    def create(**kwargs):
        limits.append(kwargs['response_format']['json_schema']['schema']['properties']['evidence']['maxItems'])
        return original(**kwargs)
    s.client.chat.completions.create = create
    chat(s, ChatRequest(species='dog', context='Nala DEMO', question='Busca casos'))
    assert limits == [0, 8]
