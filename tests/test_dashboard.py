import json,pytest
from streamlit.testing.v1 import AppTest
from holdtheline.config import ROOT

def test_app_controls_and_unsupported_state():
    app=AppTest.from_file(str(ROOT/'dashboard'/'app.py'),default_timeout=60).run()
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
    app=AppTest.from_file(str(ROOT/'dashboard'/'app.py'),default_timeout=60).run()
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
