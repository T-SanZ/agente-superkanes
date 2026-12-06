import json
from types import SimpleNamespace as NS
import httpx
import pytest
from clinical import tools
from clinical.chat import ChatRequest, chat
from clinical.tools import ClinicalTools

HIT = {'article_id':'local1','title':'Caso sintético','url':'https://example.org/case','text':'A dog had vomiting and chronic diarrhea.','reviewed':False}

def toolbox():
    return ClinicalTools(NS(search=lambda case:[dict(HIT)], manifest={'chunks':{'one':HIT,'two':dict(HIT,text='Further examination showed weight loss.')}}), 'dog')

def test_document_only_from_retrieved_dataset_and_citations_stable():
    t=toolbox()
    assert 'error' in t.execute('consultar_documento', '{"source_id":"S1"}')
    result=t.execute('buscar_casos_similares','{"consulta":"vomiting"}')
    assert result['documents'][0]['source_id']=='S1'
    result=t.execute('consultar_documento','{"source_id":"S1"}')
    assert 'Further examination' in str(result)
    assert result['documents'][0]['source_id']=='S2'
    assert t.hits[0]['text']==HIT['text']

@pytest.mark.parametrize('name,args',[
    ('consultar_documento', {'source_id':'../../.env'}),
    ('consultar_documento', {'source_id':'https://internal/secret'}),
    ('buscar_bibliografia_pubmed', {'terminos':['Nala private@example.com']}),
    ('buscar_bibliografia_pubmed', {'terminos':['vomiting'], 'url':'http://nest/patients'}),
    ('borrar_paciente', {'id':'1'}),
])
def test_untrusted_arguments_never_reach_network(monkeypatch,name,args):
    monkeypatch.setattr(tools.httpx,'Client',lambda **kwargs: pytest.fail('Network access forbidden'))
    t=toolbox()
    assert 'error' in t.execute(name,json.dumps(args))
    assert t.events[-1]['status']=='invalid'

def mock_ncbi(monkeypatch, xml=None, status=200):
    requests=[]
    def handler(request):
        requests.append(request)
        if status!=200: return httpx.Response(status)
        if request.url.path.endswith('esearch.fcgi'):
            return httpx.Response(200,json={'esearchresult':{'idlist':['123']}})
        return httpx.Response(200,content=xml or b'<PubmedArticleSet><PubmedArticle><MedlineCitation><PMID>123</PMID><Article><ArticleTitle>Canine study</ArticleTitle><Abstract><AbstractText>Dogs in this study had chronic vomiting and diarrhea.</AbstractText></Abstract></Article></MedlineCitation></PubmedArticle></PubmedArticleSet>')
    client=httpx.Client(transport=httpx.MockTransport(handler))
    monkeypatch.setattr(tools.httpx,'Client',lambda **kwargs:client)
    monkeypatch.setattr(tools.time,'sleep',lambda seconds:None)
    return requests

def test_pubmed_only_sends_species_and_controlled_terms(monkeypatch):
    requests=mock_ncbi(monkeypatch)
    t=toolbox();result=t.execute('buscar_bibliografia_pubmed','{"terminos":["vomiting"]}')
    assert len(requests)==2
    assert all(r.method=='GET' and r.url.host=='eutils.ncbi.nlm.nih.gov' for r in requests)
    assert 'dogs' in requests[0].url.params['term']
    assert result['documents'][0]['url']=='https://pubmed.ncbi.nlm.nih.gov/123/'
    assert result['documents'][0]['origin']=='PubMed'
    assert not t.local_cases

def test_pubmed_error_visible_without_inventing_sources(monkeypatch):
    mock_ncbi(monkeypatch,status=503)
    t=toolbox();assert 'error' in t.execute('buscar_bibliografia_pubmed','{"terminos":["vomiting"]}')
    assert t.events[0]['status']=='unavailable'
    assert not t.hits

def test_pubmed_without_abstract_is_not_evidence(monkeypatch):
    mock_ncbi(monkeypatch,xml=b'<PubmedArticleSet><PubmedArticle><MedlineCitation><PMID>123</PMID><Article><ArticleTitle>Only title</ArticleTitle></Article></MedlineCitation></PubmedArticle></PubmedArticleSet>')
    assert tools.search_pubmed('dog',['vomiting'])==[]

def test_pubmed_rejects_entity_declarations(monkeypatch):
    mock_ncbi(monkeypatch,xml=b'<!DOCTYPE x [<!ENTITY secret SYSTEM "file:///etc/passwd">]><x/>')
    with pytest.raises(ValueError): tools.search_pubmed('dog',['vomiting'])

def test_model_calls_bounded_and_duplicate_search_reused():
    calls=[];searches=[]
    def create(**kwargs):
        calls.append(kwargs)
        if kwargs['tool_choice']=='auto':
            call=NS(id=f'call{len(calls)}',function=NS(name='buscar_casos_similares',arguments='{"consulta":"vomiting"}'))
            return NS(choices=[NS(finish_reason='tool_calls',message=NS(content=None,tool_calls=[call]))])
        return NS(choices=[NS(finish_reason='stop',message=NS(content=json.dumps({'in_scope':True,'answer':'Caso con vómitos.','evidence':[{'source_id':'S1','passage_id':'P1'}],'context_quotes':[]})))])
    def search(case): searches.append(case.query());return [HIT]
    service=NS(retriever=NS(search=search, nearest=lambda case:[HIT]),client=NS(chat=NS(completions=NS(create=create))),deployment='fake',reasoning_effort=None)
    result=chat(service,ChatRequest(species='dog',context='',question='¿Qué puede tener?'))
    assert len(calls)==4 and len(searches)==1
    assert calls[-1]['tool_choice']=='none'
    assert len(result['tool_calls'])==3
    assert result['tool_calls'][1]['status']=='cached'
    assert any(m['role']=='tool' for m in calls[-1]['messages'])

def test_descriptive_answer_needs_no_tool():
    service=NS(retriever=NS(search=lambda case:pytest.fail('No model-selected retrieval'), nearest=lambda case:[HIT]),deployment='fake',reasoning_effort=None,
        client=NS(chat=NS(completions=NS(create=lambda **kw:NS(choices=[NS(finish_reason='stop',message=NS(content=json.dumps({'in_scope':True,'answer':'Nala.','evidence':[],'context_quotes':['P1']})))])))))
    result=chat(service,ChatRequest(species='dog',context='Nombre de mascota: Nala',question='¿Cómo se llama?'))
    assert result['tool_calls']==[] and result['nearest_cases'][0]['url']==HIT['url']


def test_pubmed_answer_keeps_independent_local_neighbors(monkeypatch):
    monkeypatch.setattr(tools, 'search_pubmed', lambda *args: [dict(HIT, url='https://pubmed.ncbi.nlm.nih.gov/123/', article_id='pubmed:123', origin='PubMed')])
    calls=[]; queries=[]
    def create(**kwargs):
        calls.append(kwargs)
        if len(calls)==1:
            call=NS(id='external',function=NS(name='buscar_bibliografia_pubmed',arguments='{"terminos":["vomiting"]}'))
            return NS(choices=[NS(finish_reason='tool_calls',message=NS(content=None,tool_calls=[call]))])
        return NS(choices=[NS(finish_reason='stop',message=NS(content=json.dumps({'in_scope':True,'answer':'Posibilidad exploratoria.','evidence':[{'source_id':'S1','passage_id':'P1'}],'context_quotes':[]})))])
    def nearest(case): queries.append((case.species,case.query()));return [HIT,HIT]
    service=NS(retriever=NS(nearest=nearest),deployment='fake',reasoning_effort=None,client=NS(chat=NS(completions=NS(create=create))))
    result=chat(service,ChatRequest(species='dog',context='vómito sin guardar',question='Busca PubMed'))
    assert result['sources'][0]['origin']=='PubMed'
    assert len(result['nearest_cases'])==1 and result['nearest_cases'][0]['url']==HIT['url']
    assert queries[0][0]=='dog' and 'vómito sin guardar' in queries[0][1] and 'Posibilidad exploratoria.' in queries[0][1]
    assert result['tool_calls'][0]['name']=='buscar_bibliografia_pubmed'


def test_neighbor_failure_preserves_validated_answer():
    from tests.clinical.test_chat import service as make_service
    service=make_service()
    def unavailable(case): raise OSError('index unavailable')
    service.retriever.nearest=unavailable
    result=chat(service,ChatRequest(species='dog',context='',question='Ayuda'))
    assert result['answer'] and result['sources']
    assert result['nearest_cases_status']=='unavailable'
    assert result['nearest_cases']
