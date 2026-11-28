import json,zipfile,xml.etree.ElementTree as ET
import pytest
from holdtheline.config import ROOT
from holdtheline.evidence import prepare

def deck():
    p=ROOT/'presentation/HOLD_THE_LINE.pptx'
    if not p.exists():pytest.skip('Private presentation is omitted from the source-only checkout.')
    return zipfile.ZipFile(p)

def texts(z,part):
    return ' '.join(t.text or '' for t in ET.fromstring(z.read(part)).iter() if t.tag.endswith('}t'))

def test_deck_headline_chart_and_notes_match_saved_outputs():
    with deck() as z:
        s=json.loads((ROOT/'data/processed/2025-2026/demo.json').read_text())['summary'];p=s['comparisons'][0]
        t=texts(z,'ppt/slides/slide4.xml')
        for v in [-p['difference'],-p['hi'],-p['lo']]:assert f'+{v:.2f}' in t
        ns={'c':'http://schemas.openxmlformats.org/drawingml/2006/chart'}
        chart=ET.fromstring(z.read('ppt/slides/charts/chart1.xml'))
        vals=[float(x.text) for x in chart.findall('.//c:ser/c:val/c:numRef/c:numCache/c:pt/c:v',ns)]
        assert vals==pytest.approx([.07,1.76])
        assert 'ppt/embeddings/chart-data-snapshot-001.xlsx' in z.namelist()
        assert len([n for n in z.namelist() if n.startswith('ppt/notesSlides/notesSlide') and n.endswith('.xml')])==6
        assert all(x in texts(z,'ppt/notesSlides/notesSlide4.xml') for x in ['1.69','0.44','3.06'])
        assert 'role varies by game' in texts(z,'ppt/slides/slide5.xml')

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
