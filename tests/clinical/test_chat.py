import json
from types import SimpleNamespace as NS
import pytest
from clinical.chat import ChatRequest, chat

def service(answer='Posibilidad exploratoria con evidencia limitada.', source='S1'):
    hit = {'source_id':'S1','title':'Caso sintético','reviewed':False,'text':'A synthetic dog had vomiting and fever.','url':'https://example.org/case'}
    payload = {'in_scope':True, 'answer':answer,'evidence':[{'source_id':source,'passage_id':'P1'}], 'context_quotes': []}
    calls=[]
    def create(**kwargs):
        calls.append(kwargs)
        if len(calls) == 1:
            tool = NS(id='call-search', function=NS(name='buscar_casos_similares', arguments=json.dumps({'consulta':'vomiting fever'})))
            return NS(choices=[NS(finish_reason='tool_calls', message=NS(content=None, tool_calls=[tool]))])
        return NS(choices=[NS(finish_reason='stop',message=NS(content=json.dumps(payload)))])
    return NS(retriever=NS(search=lambda draft: [hit], nearest=lambda draft: [hit]),client=NS(chat=NS(completions=NS(create=create))),deployment='fake',reasoning_effort=None,calls=calls)

def test_current_draft_and_conversation_sent_as_untrusted_data():
    s=service()
    result=chat(s,ChatRequest(species='dog',context='Documento sin guardar: fiebre',question='¿Qué puede tener?',messages=[{'role':'user','content':'Antes no había fiebre'}]))
    assert 'Documento sin guardar: fiebre' in s.calls[0]['messages'][1]['content']
    assert result['sources'][0]['quote']=='A synthetic dog had vomiting and fever.'

def test_invalid_citation_rejected():
    with pytest.raises(ValueError):
        chat(service(source='S8'),ChatRequest(species='dog',context='',question='Ayuda'))

def test_dose_not_published_from_unreviewed_corpus():
    result=chat(service(answer='Dar 2 mg/kg'),ChatRequest(species='dog',context='',question='Dosis'))
    assert '2 mg' not in result['answer']
    assert not result['sources']

def test_oversized_draft_rejected():
    with pytest.raises(ValueError):
        ChatRequest(species='dog',context='a'*40001,question='Ayuda')

def test_draft_question_without_corpus_hits():
    s=service()
    s.retriever.search=lambda draft: []
    s.client.chat.completions.create=lambda **kw: NS(choices=[NS(finish_reason='stop',message=NS(content=json.dumps({'in_scope':True, 'answer':'Según el borrador presenta vómito y estornudos.', 'evidence':[], 'context_quotes':['P1']})))])
    result=chat(s,ChatRequest(species='dog',context='El paciente tiene vómito y estornudos',question='¿Qué síntomas presenta?'))
    assert 'vómito y estornudos' in result['answer']
    assert result['context_quotes']==['El paciente tiene vómito y estornudos']
    assert result['sources']==[]

def test_latest_question_separate_from_reference_history():
    s = service()
    chat(s, ChatRequest(species='dog', context='Perro con vómitos.', question='¿Cuánto es 2+2?', messages=[{'role':'user','content':'¿Qué tiene?'}]))
    messages = s.calls[0]['messages']
    assert messages[-1] == {'role':'user','content':'¿Cuánto es 2+2?'}
    assert '¿Qué tiene?' in messages[-2]['content']

def test_out_of_scope_answer_is_replaced_and_evidence_cleared():
    s = service()
    s.client.chat.completions.create = lambda **kw: NS(choices=[NS(finish_reason='stop', message=NS(content=json.dumps({'in_scope':False, 'answer':'2 + 2 = 4.', 'evidence':[], 'context_quotes':[]})))])
    result = chat(s, ChatRequest(species='dog', context='', question='¿Cuánto es 2+2?'))
    assert result['answer'] == 'Solo puedo ayudarte con consultas veterinarias y con la historia clínica del paciente.'
    assert result['sources'] == result['nearest_cases'] == result['context_quotes'] == []

def test_repeated_document_citations_grouped():
    s = service()
    original = s.client.chat.completions.create
    def create(**kwargs):
        response = original(**kwargs)
        if response.choices[0].finish_reason == 'stop':
            payload = json.loads(response.choices[0].message.content)
            payload['evidence'] *= 2
            response.choices[0].message.content = json.dumps(payload)
        return response
    s.client.chat.completions.create = create
    result = chat(s, ChatRequest(species='dog', context='', question='Ayuda'))
    assert len(result['sources']) == 1

def test_short_patient_fields_and_end_of_draft_have_citations():
    s = service()
    context = 'Nala\n' + ('Dato clínico de prueba.\n' * 150) + 'Peso: 7 kg'
    chat(s, ChatRequest(species='dog', context=context, question='¿Cómo se llama la mascota?'))
    schema = s.calls[0]['response_format']['json_schema']['schema']
    import re
    reference = s.calls[0]['messages'][1]['content']
    data = json.loads(re.search(r'<documento>\n(.*)\n</documento>', reference, re.S).group(1))
    assert ''.join(data['draft_passages'].values()) == context
    assert schema['properties']['context_quotes']['items']['enum'] == list(data['draft_passages'])
