"""Embed selected C++ lookup profiles after checking the full CSV summary."""
import argparse
import csv
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from examples.directory_study import records,family,require,ROOT


def render(binary,page,table):
    rows = list(csv.reader(table.splitlines()))[1:]
    data = records(page)
    cases = {}
    for index in (15,26,62,101):
        cases[index] = []
        for i,(row,traces) in enumerate(family(binary,data,index)):
            require(list(map(str,row))==rows[index*9+i],'different summary')
            cases[index].append([row,traces])
    return (HERE/'directory.template').read_text().replace(
        'DIRECTORY_DATA',json.dumps(cases,separators=(',',':')))


if __name__=='__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--check',action='store_true')
    target = ROOT/'directory.html'
    page = render(ROOT/'build/arrayscope',(ROOT/'preview.html').read_text(),
                  (HERE/'directory.csv').read_text())
    if parser.parse_args().check:
        require(target.read_bytes()==page.encode(),'directory.html differs')
        print('Verified directory.html')
    else:
        target.write_bytes(page.encode())
