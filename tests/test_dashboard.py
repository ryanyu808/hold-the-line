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
    assert not app.sidebar.selectbox
    assert not app.sidebar.get('segmented_control')
    view_switch = next(item for item in app.get('segmented_control') if item.key == 'analysis_view')
    assert view_switch.value == 'Compare reserve groups'
    assert [box.label for box in app.selectbox] == [
        'Team', 'Starter off court', 'Period', 'Score gap', 'Opponent team',
    ]
    assert 'Three starters + two reserves' in app.radio[1].options
    app.radio[0].set_value('Raw historical').run()
    assert not app.exception and any('Unadjusted results' in x.value for x in app.info)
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
    assert app.selectbox[4].disabled
    app.selectbox[2].set_value('Overtime').run()
    assert not app.exception and app.warning
    assert all('statistically indistinguishable' not in x.value for x in app.info)

def test_missing_runtime_has_helpful_error(monkeypatch):
    monkeypatch.setenv('HTL_SEASON','missing-season-fixture')
    app=AppTest.from_file(str(ROOT/'dashboard'/'app.py'),default_timeout=60).run()
    assert not app.exception and 'data is not ready' in app.error[0].value

def test_demo_buttons_show_recommendation_uncertainty_and_no_evidence():
    app = rotation_dashboard()
    assert app.button(key='group_all').proto.type == 'primary'
    assert 'Three starters + two reserves' in app.success[0].value
    assert any('Most-played lineup example' in element.value for element in app.markdown)

    app.button(key='group_close').click().run()
    assert app.button(key='group_close').proto.type == 'primary'
    assert app.button(key='group_all').proto.type == 'secondary'
    assert app.selectbox(key='margin').value == 'Within 5'
    assert 'Keep both options open' in app.warning[0].value
    app.button(key='group_overtime').click().run()
    assert app.button(key='group_overtime').proto.type == 'primary'
    assert app.selectbox(key='period').value == 'Overtime'
    assert 'No playing time matches' in app.warning[0].value
    assert not app.get('plotly_chart')

    app.button(key='group_all').click().run()
    assert app.button(key='group_all').proto.type == 'primary'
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
    assert 'See the lineups' not in [panel.label for panel in app.expander]
    assert 'Lineup examples' in [panel.label for panel in app.expander]
    table = next(row.value for row in app.markdown if '| With reserve | Without reserve |' in row.value)
    assert '| Ayo Dosunmu | Ayo Dosunmu |' in table
    assert '| **Patrick Williams** | **Zach Collins** |' in table
    assert any('both Isaac Okoro and Patrick Williams were on the bench' in row.value for row in app.markdown)
    assert any('Start with turnovers' in row.value for row in app.get('tab')[0].markdown)
    assert any('result includes all matched lineups' in row.value for row in app.caption)
    situation = next(item for item in app.get('segmented_control') if item.key == 'reserve_situation')
    for label, headline, estimate, interval, games, call in [
        ('All minutes', '28.6 lower', '-28.6', '-50.4 to -9.4', 48, 'Review lineups without Patrick Williams first'),
        ('Close game', '28.9 lower', '-28.9', '-65.8 to -0.9', 35, 'Review lineups without Patrick Williams first'),
        ('High stakes', '8.7 lower', '-8.7', '-85.1 to +39.8', 30, 'Keep both options open'),
    ]:
        situation.set_value(label).run()
        assert not app.exception and not app.warning
        assert app.title[0].value == call
        score = next(row.proto.body for row in app.get('html') if 'class="scout-score"' in row.proto.body)
        assert f'>{headline}<' in score and 'team scoring margin gap' in score.lower()
        assert any(f'{games} matched games' in row.value for row in app.caption)
        summary = app.get('tab')[0]
        assert any(f'95% interval: {interval}' in row.value for row in summary.caption)
        if label == 'High stakes':
            assert 'Points per 100 estimated possessions' in score
            assert any('leans toward the minutes when both Isaac Okoro and Patrick Williams were on the bench' in row.value for row in summary.markdown)
            assert any('Either option could have the better scoring margin' in row.value for row in summary.markdown)
        details = app.get('tab')[1]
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
    assert app.selectbox(key='reserve_opponent').disabled
    assert app.selectbox(key='reserve_opponent').options == ['All opponents']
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


def test_header_help_opens_and_closes_without_losing_comparison():
    app = AppTest.from_file(str(ROOT / 'dashboard' / 'app.py'), default_timeout=60).run()
    assert not app.exception
    assert 'How the comparison works' not in [panel.label for panel in app.expander]
    assert [tab.label for tab in app.get('tab')] == ['Comparison summary', 'Comparison details']
    assert not app.get('popover')
    assert 'Lineup examples' in [panel.label for panel in app.get('tab')[0].expander]
    assert not app.get('tab')[1].title

    situation = next(item for item in app.get('segmented_control') if item.key == 'reserve_situation')
    situation.set_value('Close game').run()
    before = [box.value for box in app.selectbox]
    call = app.title[0].value
    app.button(key='comparison_help').click().run()
    assert not app.exception
    assert app.button(key='close_comparison_help')
    text = '\n'.join(row.value for row in app.markdown)
    assert 'How the comparison works' in text
    assert '40 matched minutes' in text
    assert '11.3 percentage points' in text
    assert 'same five opposing players' in text

    app.button(key='close_comparison_help').click().run()
    assert not app.exception
    assert [box.value for box in app.selectbox] == before
    assert app.title[0].value == call
    assert next(item for item in app.get('segmented_control') if item.key == 'reserve_situation').value == 'Close game'
    assert not any(button.key == 'close_comparison_help' for button in app.button)

    app.checkbox(key='reserve_exact_opponents').check().run()
    assert app.warning
    app.button(key='comparison_help').click().run()
    assert not app.exception
    assert 'How the comparison works' in '\n'.join(row.value for row in app.markdown)


def test_reserve_labels_and_broaden_preserve_personnel():
    app = AppTest.from_file(str(ROOT / 'dashboard' / 'app.py'), default_timeout=60).run()
    assert not app.exception
    reserves = app.selectbox[2]
    assert 'Patrick Williams' in reserves.options and 'Tre Jones' in reserves.options
    assert all(' — ' not in label for label in reserves.options)
    rendered = '\n'.join(row.proto.body for row in app.get('html'))
    assert 'Black: enough data to compare' in rendered and 'Gray: too little data' in rendered
    assert '[role="option"][data-key="0"] { color: #111111' in rendered
    tre_index = reserves.options.index('Tre Jones')
    assert f'[role="option"][data-key="{tre_index}"] {{ color: #737373' in rendered
    # A non-default selection must persist when filter availability changes.
    player = 'Tre Jones'  # Gray options remain selectable.
    reserves.set_value(player).run()
    before = [box.value for box in app.selectbox[:3]]
    app.checkbox(key='reserve_exact_opponents').check().run()
    app.selectbox(key='reserve_period').set_value('Overtime').run()
    assert [box.value for box in app.selectbox[:3]] == before
    assert app.warning and 'Insufficient comparable data to estimate' in app.warning[0].value
    assert not any('class="scout-score"' in row.proto.body for row in app.get('html'))
    assert 'Evidence availability' not in [panel.label for panel in app.expander]
    assert not next(panel for panel in app.expander if panel.label == 'More filters').proto.expanded
    assert any('Narrower filters may leave too little comparable data' in row.value for row in app.caption)
    app.button(key='broaden_reserve').click().run()
    assert not app.exception
    assert [box.value for box in app.selectbox[:3]] == before
    assert app.selectbox(key='reserve_period').value == 'All periods'
    assert not app.checkbox(key='reserve_exact_opponents').value
    assert next(x for x in app.get('segmented_control') if x.key == 'reserve_situation').value == 'All minutes'


def test_group_help_preserves_filters_and_explains_different_units():
    app = rotation_dashboard()
    app.button(key='group_close').click().run()
    before = [box.value for box in app.selectbox]
    assert app.selectbox(key='opponent').disabled
    assert 'Metric, scope and interpretation' not in [panel.label for panel in app.expander]
    app.button(key='comparison_help').click().run()
    assert not app.exception
    text = '\n'.join(row.value for row in app.markdown)
    assert '100 minutes in 15 games' in text
    assert 'numbers from the two views should not be compared directly' in text
    assert 'causal contribution' in text
    app.button(key='close_group_help').click().run()
    assert not app.exception and [box.value for box in app.selectbox] == before
