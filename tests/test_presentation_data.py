import json,zipfile,xml.etree.ElementTree as ET
import pytest
from holdtheline.config import ROOT
from holdtheline.evidence import get_atoms, prepare
from holdtheline.reserves import add_context, compare_reserve

def deck():
    p=ROOT/'presentation/HOLD_THE_LINE.pptx'
    if not p.exists():pytest.skip('Presentation file is not available.')
    return zipfile.ZipFile(p)

def texts(z,part):
    return ' '.join(t.text or '' for t in ET.fromstring(z.read(part)).iter() if t.tag.endswith('}t'))

def test_deck_headline_lineups_and_notes_match_williams_view():
    data = ROOT / 'data/processed/2025-2026'
    context = data / 'reserve_context.parquet'
    if not context.exists():
        pytest.skip('Private reserve context not built')
    validation = json.loads((data / 'reserve_validation.json').read_text())
    wp = validation['win_probability']
    observed = add_context(get_atoms('CHI', 'Isaac Okoro'), context)
    selections = (observed, 'Patrick Williams', 'All periods', 'All margins',
                  'All opponents', wp['higher_leverage_threshold'])
    result = compare_reserve(*selections)
    close = compare_reserve(observed, 'Patrick Williams', 'All periods', 'Within 5',
                            'All opponents', wp['higher_leverage_threshold'])
    high = compare_reserve(*selections, higher_only=True)
    with deck() as z:
        assert 'When Isaac Okoro sits' in texts(z, 'ppt/slides/slide1.xml')
        opening_notes = texts(z, 'ppt/notesSlides/notesSlide1.xml')
        assert 'Williams on the floor' in opening_notes
        assert 'both players on the bench' in opening_notes
        headline = texts(z, 'ppt/slides/slide2.xml')
        assert result['difference'] < 0
        assert f"{abs(result['difference']):.1f} fewer net points" in headline
        headline_notes = texts(z, 'ppt/notesSlides/notesSlide2.xml')
        for key in ('lo', 'hi'):
            assert f"{result[key]:+.1f}".replace('-', '−') in headline_notes
        assert f"{result['games']} matched games" in headline
        assert 'per 100 estimated possessions' in headline.lower()
        lineups = texts(z, 'ppt/slides/slide4.xml')
        for side in ('on_fives', 'off_fives'):
            assert all(player in lineups for player in next(iter(result[side])).split('|'))
        leverage = texts(z, 'ppt/slides/slide5.xml')
        assert 'Keep both options open' in leverage
        leverage_notes = texts(z, 'ppt/notesSlides/notesSlide5.xml')
        for comparison in (result, close, high):
            assert f"{comparison['games']} matched games" in leverage
            assert f"{comparison['difference']:+.1f}".replace('-', '−') in leverage_notes
        for key in ('lo', 'hi'):
            assert f"{high[key]:+.1f}".replace('-', '−') in leverage_notes
        assert len([n for n in z.namelist() if n.startswith(
            'ppt/notesSlides/notesSlide') and n.endswith('.xml')]) == 6
        assert '3:40–4:00' in texts(z, 'ppt/notesSlides/notesSlide6.xml')


def test_card_roles_are_observed_not_player_positions(fox):
    saved=json.loads((ROOT/'data/processed/2025-2026/demo.json').read_text())
    a=prepare(fox);units=saved['lineups']['2'][:2];a=a[a.family.eq(2)&a.seconds.gt(0)]
    for i,u in enumerate(units):
        z=a[a.lineup.eq(u['lineup'])]
        mins={p:sum(r.minutes for r in z.itertuples() if p not in r.starters.split('|')) for p in u['lineup'].split('|')}
        if i==0:
            assert {p for p,m in mins.items() if m>0}=={'Dylan Harper','Keldon Johnson'}
            assert all(m==pytest.approx(u['minutes']) for m in mins.values() if m>0)
        else:
            assert mins['Dylan Harper']==pytest.approx(u['minutes'])
            assert mins['Luke Kornet']*60==pytest.approx(1441)
            assert mins['Julian Champagnie']*60==pytest.approx(46)
