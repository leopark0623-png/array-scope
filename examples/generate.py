"""Rebuild the offline inspector and an independent workload sweep from C++ output."""
import argparse
import csv
import io
import json
from pathlib import Path
import subprocess
import sys

from figure import render
from bus import replay
import service
import mutations
import pin_study
import tap_study
import scale_study
import holes
import recycle_study
import lane_study
import word_study
import response_study
import bank_reset_study
import late_study
import return_study
import reorder_study
import credit_study
import series_study
import wire_study
import guard_study
import echo_study
import burst_study
import reserve_study
import pace_study
import issue_study
import rotation_study
import launch_study
import predict_study
import offer_study
import range_study
import regret_study
import refresh_study
import preview_study
import rom_view
import directory_study
import port_study
import window_study
import deploy_study
import pause_study
import history_study
import filter_study
import epoch_study
import live_study
import watch_study
import allocation_study
import pool_guard_study
import pair_study
import guarantee_study
import share_study
import reuse_study
import collection_study
import queue_study
import oldest_study
import registered_study
import shape_study
import operand_replay
import directory_view
import recovery

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from planner import plan
import phase_study
import uncertainty
import wait_study
import order_study
import storage_study
import cache_study
import reduce_study
import packed_study
import restart_study
import bank_study
import retain_study
import partition_study
import blind_study
import align_study
import feedback_study
import disturbance
import windows
import pressure

BINARY = HERE.parent / "build" / "arrayscope"
ORDERS = ("snake", "row", "col")
SHAPES = [(8, 8, 12), (5, 7, 10), (32, 16, 4), (4, 16, 32),
          (17, 24, 9), (16, 32, 16), (7, 17, 29), (31, 32, 6)]


def stimulus(m, k, n):
    """Small signed operands for readable per-cycle arithmetic."""
    a = [[((9*r + 7*q + 3*r*q + 4) % 17) - 8 for q in range(k)] for r in range(m)]
    b = [[((5*q + 11*c + q*c + 3) % 19) - 9 for c in range(n)] for q in range(k)]
    return '\n'.join(' '.join(map(str, row)) for row in [[m, k, n], *a, *b]) + '\n'


def simulate(shape, order, *, trace=0, stalls=0, cache=2, bandwidth=8, stage=0):
    if order == 'optimal':
        solution = plan(*shape, cache=cache, bandwidth=bandwidth, stage=stage, stalls=stalls)['optimal']
        columns = (shape[2] + 3) // 4
        ids = [(i//4)*columns + j//4 for i, j in solution['order']]
        args = ['--path', ','.join(map(str, ids))]
    else:
        args = ['--order', order]
    result = subprocess.run([str(BINARY), *args, '--stage', str(stage), '--trace', str(trace),
                             '--stalls', str(stalls), '--cache', str(cache),
                             '--bandwidth', str(bandwidth)], input=stimulus(*shape),
                            check=True, text=True, capture_output=True)
    run = json.loads(result.stdout)
    if order == 'optimal':
        observed = [[t['i'], t['j']] for t in run['tiles']]
        for key, value in solution.items():
            if key == 'order':
                actual = observed
            elif key == 'hidden':
                actual = run.get('hidden', 0)
            else:
                actual = run['stats'][key]
            if actual != value:
                raise ValueError(f'planner mismatch for {shape}, {key}')
        run['order'] = 'optimal'
    columns = list(zip(*run['b']))
    reference = [[sum(x*y for x, y in zip(row, col)) for col in columns]
                 for row in run['a']]
    if run['c'] != reference:
        raise ValueError(f'matrix mismatch for {shape}, {order}')
    return run


def outputs():
    for shape in SHAPES[:2]:
        yield 'x'.join(map(str, shape)) + '.txt', stimulus(*shape)
    for capacity in (2, 4):
        for stall in (0, 1):
            runs = [simulate(s, order, trace=1, stalls=stall, cache=capacity)
                    for s in SHAPES[:2] for order in (*ORDERS, 'optimal')]
            if capacity == 2 and not stall:
                yield 'traffic.svg', render(runs)
            yield f'runs-{capacity}-{stall}.js', (
                'window.ARRAYSCOPE_RUNS = (window.ARRAYSCOPE_RUNS || []).concat([\n'
                + ',\n'.join(json.dumps(r, separators=(',', ':')) for r in runs) + '\n]);\n')
    data = io.StringIO()
    writer = csv.writer(data, lineterminator='\n')
    writer.writerow(['m', 'k', 'n', 'panels', 'bytes_per_cycle', 'order', 'cycles',
                     'read_bytes', 'write_bytes', 'compute', 'macs', 'hits', 'misses'])
    for shape in SHAPES:
        for capacity in (2, 4, 8):
            for bw in (2, 8, 32):
                for order in ORDERS:
                    s = simulate(shape, order, cache=capacity, bandwidth=bw)['stats']
                    writer.writerow([*shape, capacity, bw, order, s['cycles'], s['read_bytes'],
                                     s['write_bytes'], s['compute'], s['macs'], s['hits'], s['misses']])
    yield 'sweep.csv', data.getvalue()
    yield 'bus.js', replay(simulate)
    report = io.StringIO()
    out = csv.writer(report, lineterminator='\n')
    out.writerow(['m','k','n','panels','bytes_per_cycle','stage_bytes','order','cycles',
                  'read_bytes','exposed_load','hidden_load','peak_bytes','macs'])
    for shape in SHAPES[:2]:
        for slots in (2,5):
            for width in (2,8):
                for stage in (0,14,28,31,32,64):
                    for order in (*ORDERS, 'optimal'):
                        run = simulate(shape, order, cache=slots, bandwidth=width, stage=stage)
                        stats = run['stats']
                        out.writerow([*shape,slots,width,stage,order,stats['cycles'],stats['read_bytes'],
                                      stats['load'],run.get('hidden',0),run.get('peak_bytes',0),stats['macs']])
    yield 'overlap.csv', report.getvalue()
    yield from service.outputs(BINARY, simulate, stimulus)
    yield from mutations.outputs()
    yield from pin_study.outputs(BINARY)
    yield from tap_study.outputs(BINARY)
    yield from scale_study.outputs(BINARY)
    yield from holes.outputs(BINARY)
    yield from recycle_study.outputs(BINARY)
    yield from lane_study.outputs(BINARY)
    yield from word_study.outputs(BINARY)
    yield from response_study.outputs(BINARY)
    yield from bank_reset_study.outputs(BINARY)
    yield from late_study.outputs(HERE.parent/'build/late')
    yield from return_study.outputs(BINARY)
    yield from reorder_study.outputs(HERE.parent/'build/late')
    yield from credit_study.outputs(BINARY)
    yield from series_study.outputs(BINARY)
    yield from wire_study.outputs(BINARY)
    yield from guard_study.outputs(BINARY)
    yield from echo_study.outputs(BINARY)
    yield from burst_study.outputs(BINARY)
    yield from reserve_study.outputs(BINARY)
    yield from pace_study.outputs(BINARY)
    yield from issue_study.outputs(BINARY)
    yield from rotation_study.outputs(BINARY)
    yield from launch_study.outputs(BINARY)
    yield from predict_study.outputs(BINARY)
    yield from offer_study.outputs(BINARY)
    yield from range_study.outputs(BINARY)
    yield from regret_study.outputs(BINARY)
    yield from refresh_study.outputs(BINARY)
    preview = dict(preview_study.outputs(BINARY))
    yield from preview.items()
    yield from window_study.outputs(BINARY,preview['../preview.html'])
    yield from deploy_study.outputs(BINARY)
    yield from pause_study.outputs(BINARY)
    yield from history_study.outputs(BINARY)
    yield from filter_study.outputs(BINARY)
    yield from epoch_study.outputs(BINARY)
    yield from live_study.outputs(BINARY)
    yield from watch_study.outputs(BINARY)
    yield from allocation_study.outputs(BINARY)
    yield from pool_guard_study.outputs(BINARY)
    yield from pair_study.outputs(BINARY)
    yield from guarantee_study.outputs(BINARY)
    yield from share_study.outputs(BINARY)
    yield from reuse_study.outputs(BINARY)
    yield from collection_study.outputs(BINARY)
    yield from queue_study.outputs(BINARY)
    yield from oldest_study.outputs(BINARY)
    yield from registered_study.outputs(BINARY)
    yield from shape_study.outputs(BINARY)
    yield from operand_replay.outputs(BINARY)
    yield from port_study.outputs(BINARY,preview['../preview.html'])
    for name,table in directory_study.outputs(BINARY,preview['../preview.html']):
        yield name,table
        yield '../directory.html',directory_view.render(BINARY,preview['../preview.html'],table)
    yield '../rom.html',rom_view.render(preview['preview.csv'],preview['policy_rom.csv'])
    yield from recovery.outputs(BINARY)
    yield from phase_study.outputs(BINARY,stimulus)
    yield from uncertainty.outputs(stimulus)
    yield from wait_study.outputs(BINARY,stimulus)
    yield from order_study.outputs(BINARY,stimulus)
    yield from storage_study.outputs(BINARY,stimulus)
    yield from cache_study.outputs(BINARY)
    yield from reduce_study.outputs(BINARY)
    yield from packed_study.outputs(BINARY)
    yield from restart_study.outputs(BINARY)
    yield from bank_study.outputs(BINARY)
    yield from retain_study.outputs(BINARY)
    yield from partition_study.outputs(BINARY)
    yield from blind_study.outputs(BINARY)
    yield from align_study.outputs(BINARY)
    yield from feedback_study.outputs(BINARY)
    yield from disturbance.outputs(BINARY)
    yield from windows.outputs(BINARY)
    yield from pressure.outputs(BINARY)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    for name, text in outputs():
        path = HERE / name
        if args.check:
            if path.read_bytes() != text.encode():
                raise SystemExit(f'{name} differs; rerun make demo and review changes')
            print('Verified', name)
        else:
            path.write_bytes(text.encode())
