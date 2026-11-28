import pytest
from holdtheline.build import build

def test_unvalidated_older_schema_rejected(tmp_path):
    p=tmp_path/'data'/'raw';p.mkdir(parents=True)
    (p/'2002-2003_combined_stats.csv').write_text('game_id,period\n1,1\n')
    with pytest.raises(ValueError,match='unvalidated older schema'):build('2002-2003',tmp_path)
