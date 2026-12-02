import json
import duckdb,pytest
from holdtheline.runtime import prepare_runtime
from holdtheline.evidence import get_atoms,summarize,load_catalog

def test_minimal_private_runtime_preserves_demo(tmp_path,fox):
    root=tmp_path/'runtime-root';destination=root/'data/processed'
    m=prepare_runtime(destination)
    assert not m['public_sharing_approved']
    bundled = {p.name for p in (destination / '2025-2026').iterdir()}
    assert bundled == {'atoms.parquet', 'runtime-manifest.json', *m['optional']}
    assert ('reserve_context.parquet' in bundled) == ('reserve_validation.json' in bundled)
    c=duckdb.connect();labels=c.execute('SELECT distinct data_set FROM read_parquet(?)',[str(destination/'2025-2026/atoms.parquet')]).fetchall()
    assert len(labels)==1 and 'Regular Season' in labels[0][0]
    assert len(load_catalog(root=root).team.unique())==30
    slim=get_atoms('SAS',"De'Aaron Fox",root=root)
    assert summarize(slim,reps=100)==summarize(fox,reps=100)
    with pytest.raises(FileExistsError):prepare_runtime(destination)
