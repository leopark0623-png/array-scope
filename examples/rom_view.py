"""Build a self-contained explorer from the two verified CSV tables."""
import argparse
import csv
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent


def render(preview,rom):
    gaps = [list(map(int,r[10:])) for r in list(csv.reader(preview.splitlines()))[1:]]
    rows = [list(map(int,r)) for r in list(csv.reader(rom.splitlines()))[1:]]
    if len(rows)!=1080 or len(gaps)!=120:
        raise ValueError('incomplete study')
    for i,row in enumerate(rows):
        if row[:2]!=[i//9,i%9 if i%9<8 else 63] or len(row)!=18:
            raise ValueError('bad ROM record')
        row.append(gaps[i//9][i%9])
    data = json.dumps(rows,separators=(',',':'))
    return (HERE/'rom.template').read_text().replace('ROM_DATA',data)


if __name__=='__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--check',action='store_true')
    target = HERE.parent/'rom.html'
    page = render((HERE/'preview.csv').read_text(),(HERE/'policy_rom.csv').read_text())
    if parser.parse_args().check:
        if target.read_bytes()!=page.encode():
            raise SystemExit('rom.html differs')
        print('Verified rom.html')
    else:
        target.write_bytes(page.encode())
