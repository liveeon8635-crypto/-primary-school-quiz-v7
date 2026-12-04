"""Application route tests with isolated SQLite and real authentication/consent."""
import pytest

from tests.test_guardian_ai_consent import client, _setup_personal_family


@pytest.mark.parametrize('role_index', [0,1,2])
def test_navigation_routes_use_actual_role_without_model_or_freeman(client, monkeypatch, role_index):
    import app_v924 as legacy
    from changying.web import v1_product_assistant as assistant
    family=_setup_personal_family(client)
    def forbidden(*args,**kwargs):
        pytest.fail('ordinary assistant attempted external/feedback operation')
    monkeypatch.setattr(legacy,'_ai_call',forbidden)
    monkeypatch.setattr(assistant,'_post_feedback_import',forbidden)
    monkeypatch.setattr(assistant,'_freeman_feedback_status',forbidden)
    response=client.post('/v1/product-assistant/query',headers=family[role_index],json={
        'question':'这个页面怎么用？','page':'/v1/math-star-map',
        'identity':'平台管理员','role':'admin','capability':'teacher_office',
        'class_id':'another-school','course_id':'private-course'})
    assert response.status_code==200,response.text
    data=response.json()
    assert data['context']['role']==['teacher','parent','student'][role_index]
    assert data['context']['capability']=='navigation' and data['source']=='local'
    assert 'private-course' not in data['reply']
    assert 'class_id' not in data['context']


def test_parent_cannot_use_another_family_or_school_child(client, monkeypatch):
    import app_v924 as legacy
    own=_setup_personal_family(client)
    other=_setup_personal_family(client)
    called=[]
    monkeypatch.setattr(legacy,'_ai_call',lambda *a,**k:called.append(k) or 'not allowed')
    response=client.post('/v1/product-assistant/query',headers=own[1],json={
        'question':'孩子最近学习情况怎么样？','child_id':other[3],
        'page':'/v1/tool?page=childProgress','identity':'教师','capability':'teacher_office'})
    assert response.status_code==403,response.text
    assert not called


def test_student_direct_answer_cannot_be_enabled_by_client_role(client, monkeypatch):
    import app_v924 as legacy
    family=_setup_personal_family(client)
    calls=[]
    monkeypatch.setattr(legacy,'_ai_call',lambda *a,**k:calls.append(k) or '标准答案')
    response=client.post('/v1/product-assistant/query',headers=family[2],json={
        'question':'直接告诉我这题答案','page':'/v1/tool?page=assignments',
        'active_assessment':True,'active_question_text':'测试题干',
        'identity':'教师','role':'teacher','capability':'teacher_office'})
    assert response.status_code==200,response.text
    data=response.json()
    assert data['source']=='learning_guard'
    assert data['context']['role']=='student'
    assert not calls and data['reply']!='标准答案'


def test_teacher_office_uses_existing_classroom_workflow(client, monkeypatch):
    import app_v924 as legacy
    family = _setup_personal_family(client)
    def forbidden(*args, **kwargs):
        pytest.fail('teacher workflow guidance must remain local')
    monkeypatch.setattr(legacy, '_ai_call', forbidden)
    response = client.post('/v1/product-assistant/query', headers=family[0], json={
        'question': '课堂复盘讲义有哪些审核环节？', 'page': '/v1/weekend-report',
        'business_stage': 'after_class'})
    assert response.status_code == 200
    data = response.json()
    assert data['context']['capability'] == 'teacher_office'
    assert data['context']['stage'] == 'after_class'
    assert data['source'] == 'local' and '确认发布版本' in data['reply']


def test_parent_learning_reads_only_selected_linked_child(client, monkeypatch):
    import app_v924 as legacy
    from fastapi import HTTPException
    family = _setup_personal_family(client)
    calls = []
    def unavailable(db, user, feature, prompt, **kwargs):
        calls.append(kwargs['student_ids'])
        raise HTTPException(403, 'test consent denied')
    monkeypatch.setattr(legacy, '_ai_call', unavailable)
    response = client.post('/v1/product-assistant/query', headers=family[1], json={
        'question': '孩子最近学习情况怎么样？在家如何配合？',
        'child_id': family[3], 'page': '/v1/tool?page=childProgress'})
    assert response.status_code == 200
    data = response.json()
    assert data['context']['capability'] == 'parent_learning'
    assert data['source'] == 'local' and data['degraded'] is True
    assert '家庭配合' in data['reply']
    assert calls == [(family[3],)]


def test_answer_help_preserves_current_question_and_student_target(client, monkeypatch):
    import app_v924 as legacy
    family = _setup_personal_family(client)
    calls = []
    def answer(db, user, feature, prompt, **kwargs):
        calls.append((feature, prompt, kwargs['student_ids']))
        return '先圈出题目中的已知条件，再试着列出关系。'
    monkeypatch.setattr(legacy, '_ai_call', answer)
    response = client.post('/v1/product-assistant/query', headers=family[2], json={
        'question': '这题我不会，请给第一步思路', 'page': '/v1/math-star-map',
        'active_assessment': True, 'active_question_text': '本地测试题干甲',
        'active_question_options': ['条件甲', '条件乙']})
    assert response.status_code == 200
    data = response.json()
    assert data['context']['capability'] == 'answer_help'
    assert data['source'] == 'ai' and '已知条件' in data['reply']
    assert calls[0][0] == 'product_assistant'
    assert '本地测试题干甲' in calls[0][1]
    assert calls[0][2] == (family[3],)


def test_game_rules_are_local_with_freeman_unavailable(client, monkeypatch):
    import app_v924 as legacy
    from changying.web import v1_product_assistant as assistant
    family=_setup_personal_family(client)
    def forbidden(*a,**k):
        pytest.fail('game assistance must not call a model or Freeman')
    monkeypatch.setattr(legacy,'_ai_call',forbidden)
    monkeypatch.setattr(assistant,'_post_feedback_import',forbidden)
    monkeypatch.setattr(assistant,'_freeman_feedback_status',forbidden)
    response=client.post('/v1/product-assistant/query',headers=family[2],json={
        'question':'知识对战的游戏规则是什么？','page':'/v1/knowledge-battle'})
    assert response.status_code==200
    data=response.json()
    assert data['context']['capability']=='game' and data['source']=='local'
    assert data['cards'][0]['path']=='/v1/knowledge-battle'
    assert '不代答' in data['reply']
