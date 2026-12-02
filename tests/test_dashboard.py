import json,pytest
from streamlit.testing.v1 import AppTest
from holdtheline.config import ROOT, DEFAULT_SEASON


def rotation_dashboard():
    app = AppTest.from_file(str(ROOT / 'dashboard' / 'app.py'), default_timeout=60).run()
    for control in app.get('segmented_control'):
        if control.key == 'analysis_view':
            control.set_value('Compare reserve groups').run()
            break
    return app

def test_app_controls_and_unsupported_state():
    app=rotation_dashboard()
    assert not app.exception
    assert app.metric[1].value=='67'
    assert 'Three starters + two reserves' in app.radio[1].options
    app.radio[0].set_value('Raw historical').run()
    assert not app.exception and any('Raw rates' in x.value for x in app.info)
    app.selectbox[2].set_value('Overtime').run()
    assert not app.exception and float(app.metric[0].value.replace(',',''))<1158
    assert any('Insufficient' in x.value for x in app.warning)
    app.selectbox[2].set_value('All periods').run()
    app.radio[0].set_value('Common context').run()
    assert not app.exception
    app.selectbox[0].set_value('BOS').run()
    assert not app.exception and app.selectbox[1].value!="De'Aaron Fox"

def test_plotted_values_and_paired_headline_match_saved_evidence():
    app=rotation_dashboard()
    saved=json.loads((ROOT/'data/processed/2025-2026/demo.json').read_text())['summary']
    fig=json.loads(app.get('plotly_chart')[0].proto.spec)
    markers=[t for t in fig['data'] if t.get('mode')=='markers']
    intervals=[t for t in fig['data'] if t.get('mode')=='lines+markers']
    rows=[r for r in saved['families'] if r['estimate'] is not None]
    assert len(markers)==len(intervals)==2
    for marker,interval,row in zip(markers,intervals,rows):
        assert marker['x'][0]==pytest.approx(row['estimate'])
        assert interval['x']==pytest.approx([row['lo'],row['hi']])
    assert '+1.69' in app.info[0].value and '+0.44 to +3.06' in app.info[0].value
    before=[x.value for x in app.metric[:3]]
    app.selectbox[3].set_value('Within 5').run()
    assert not app.exception and before!=[x.value for x in app.metric[:3]]
    app.selectbox[4].set_value('BOS').run()
    assert not app.exception and app.warning
    assert all('statistically indistinguishable' not in x.value for x in app.info)

def test_missing_runtime_has_helpful_error(monkeypatch):
    monkeypatch.setenv('HTL_SEASON','missing-season-fixture')
    app=AppTest.from_file(str(ROOT/'dashboard'/'app.py'),default_timeout=60).run()
    assert not app.exception and 'has not been built' in app.error[0].value

def test_demo_buttons_show_recommendation_uncertainty_and_no_evidence():
    app = rotation_dashboard()
    assert 'Three starters + two reserves' in app.success[0].value
    assert any('Most-used observed five' in element.value for element in app.markdown)

    app.button[1].click().run()
    assert app.selectbox(key='margin').value == 'Within 5'
    assert 'Keep both options open' in app.warning[0].value
    app.button[2].click().run()
    assert app.selectbox(key='period').value == 'Overtime'
    assert 'No observed rotation minutes' in app.warning[0].value
    assert not app.get('plotly_chart')

    app.button[0].click().run()
    assert not app.exception
    assert app.selectbox(key='margin').value == 'All margins'
    assert app.selectbox(key='period').value == 'All periods'
    assert '+1.69' in app.info[0].value


def test_named_reserve_is_default_and_filters_recompute(caplog):
    if not (ROOT / 'data' / 'processed' / DEFAULT_SEASON / 'reserve_context.parquet').exists():
        pytest.skip('Private reserve context not built')
    app = AppTest.from_file(str(ROOT / 'dashboard' / 'app.py'), default_timeout=60).run()
    assert not app.exception
    assert [box.value for box in app.selectbox[:3]] == ['CHI', 'Isaac Okoro', 'Patrick Williams']
    assert [box.label for box in app.selectbox[:3]] == ['Team', 'Starter off court', 'Reserve']
    assert app.title[0].value == 'Review lineups without Patrick Williams first'
    assert app.expander[0].label == 'See the lineups'
    table = app.expander[0].markdown[0].value
    assert '| Ayo Dosunmu | Ayo Dosunmu |' in table
    assert '| **Patrick Williams** | **Zach Collins** |' in table
    assert any('comparable past minutes' in row.value for row in app.markdown)
    assert any('result includes all matched lineups' in row.value for row in app.expander[0].caption)
    situation = next(item for item in app.get('segmented_control') if item.key == 'reserve_situation')
    for label, headline, estimate, interval, games, call in [
        ('All minutes', '28.6 lower', '-28.6', '-50.4 to -9.4', 48, 'Review lineups without Patrick Williams first'),
        ('Close game', '28.9 lower', '-28.9', '-65.8 to -0.9', 35, 'Review lineups without Patrick Williams first'),
        ('High stakes', 'Unclear', '-8.7', '-85.1 to +39.8', 30, 'Keep both options open'),
    ]:
        situation.set_value(label).run()
        assert not app.exception and not app.warning
        assert app.title[0].value == call
        score = next(row.proto.body for row in app.get('html') if 'class="scout-score"' in row.proto.body)
        assert f'>{headline}<' in score and 'Team scoring margin' in score
        assert any(f'{games} matched games' in row.value for row in app.caption)
        details = next(panel for panel in app.expander if panel.label == 'Comparison details')
        assert any(f'With minus without was {estimate}' in row.value and interval in row.value for row in details.caption)
        assert any('reserves are on the floor' in row.value for row in details.caption)
        assert any('Share of eligible minutes matched' in row.value for row in details.markdown)
    situation.set_value('All minutes').run()
    app.checkbox(key='reserve_exact_opponents').check().run()
    assert not app.exception and app.warning and not app.metric
    assert 'No game situations met the matching rules for both options' in app.warning[0].value
    assert 'Try clearing a filter' in app.warning[0].value
    assert any('same five opposing players' in row.value for row in app.caption)
    app.checkbox(key='reserve_exact_opponents').uncheck().run()
    situation.set_value('High stakes').run()
    app.selectbox(key='reserve_period').set_value('Overtime').run()
    assert not app.exception and app.warning
    assert 'High stakes covers regulation' in app.warning[0].value
    assert not app.metric
    app.selectbox[2].set_value(next(x for x in app.selectbox[2].options if x != 'Patrick Williams')).run()
    app.selectbox[1].set_value(next(x for x in app.selectbox[1].options if x != 'Isaac Okoro')).run()
    app.selectbox[0].set_value('GSW').run()
    app.selectbox(key='reserve_opponent').set_value(app.selectbox(key='reserve_opponent').options[1]).run()
    app.checkbox(key='reserve_exact_opponents').check().run()
    caplog.clear()
    next(button for button in app.button if button.label == 'Reset demo').click().run()
    assert not app.exception and not app.warning
    assert 'also had its value set via the Session State API' not in caplog.text
    assert [box.value for box in app.selectbox[:3]] == ['CHI', 'Isaac Okoro', 'Patrick Williams']
    reset_situation = next(item for item in app.get('segmented_control') if item.label == 'Game situation')
    assert reset_situation.key != situation.key and reset_situation.value == 'All minutes'
    assert next(box for box in app.selectbox if box.label == 'Period').value == 'All periods'
    assert next(box for box in app.selectbox if box.label == 'Opponent team').value == 'All opponents'
    assert not app.checkbox[0].value
    assert app.title[0].value == 'Review lineups without Patrick Williams first'
    reset_situation.set_value('Close game').run()
    assert not app.exception and not app.warning and not app.checkbox[0].value
    assert any('35 matched games' in row.value for row in app.caption)
