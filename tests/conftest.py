import pytest,duckdb
from holdtheline.config import ROOT,DEFAULT_SEASON
from holdtheline.evidence import get_atoms

@pytest.fixture(scope='session')
def db():
    c=duckdb.connect();p=ROOT/'data'/'processed'/DEFAULT_SEASON
    if not (p/'events.parquet').exists():pytest.skip('Rebuild the permitted local data before integration tests.')
    for name in ['events','games','atoms']:
        path=(p/f'{name}.parquet').as_posix().replace("'","''")
        c.execute(f"CREATE VIEW {name} AS SELECT * FROM read_parquet('{path}')")
    return c

@pytest.fixture(scope='session')
def fox():return get_atoms('SAS',"De'Aaron Fox")
