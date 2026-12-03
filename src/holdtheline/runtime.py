"""Prepare a private, regular-season-only serving bundle. Never uploads data."""
import argparse,hashlib,json,shutil
from pathlib import Path
import duckdb
from .config import ROOT,DEFAULT_SEASON

def prepare_runtime(destination,season=DEFAULT_SEASON,root=ROOT):
    target=Path(destination)/season
    if target.exists():raise FileExistsError('Choose a new private output directory; existing bundles are not overwritten.')
    source=root/'data'/'processed'/season
    target.mkdir(parents=True)
    c=duckdb.connect()
    c.execute("COPY (SELECT * FROM read_parquet(?) WHERE contains(lower(data_set),'regular')) TO ? (FORMAT PARQUET,COMPRESSION ZSTD)",[str(source/'atoms.parquet'),str(target/'atoms.parquet')])
    optional = ['model_validation.json']
    reserve_files = ['reserve_context.parquet', 'reserve_validation.json']
    if all((source / name).is_file() for name in reserve_files):
        optional.extend([*reserve_files, 'reserve_turnovers.parquet'])
    for name in optional:
        if (source / name).is_file():
            shutil.copy2(source / name, target / name)
    files={p.name:dict(bytes=p.stat().st_size,sha256=hashlib.sha256(p.read_bytes()).hexdigest()) for p in target.iterdir() if p.is_file()}
    manifest=dict(season=season,scope='Regular Season label only',public_sharing_approved=False,required=['atoms.parquet'],optional=optional,files=files,warning='Restricted derived event/lineup observations. Private storage only pending explicit sharing approval. This manifest does not grant publication permission.')
    (target/'runtime-manifest.json').write_text(json.dumps(manifest,indent=2),encoding='utf-8')
    return manifest

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('destination');p.add_argument('--season',default=DEFAULT_SEASON);a=p.parse_args();print(json.dumps(prepare_runtime(a.destination,a.season),indent=2))
