"""Generate a test-only Mesh variant in the build directory."""
from pathlib import Path
from mutations import replace_once

ROOT = Path(__file__).resolve().parents[1]


def variant(source):
    source = replace_once(source, '    std::vector<PE> grid;', '''    std::vector<PE> grid;
    unsigned deferred = 0;
    int pending[16] = {};
public:
    // Commit the previous edge's pending products even on an input hold.
    void begin_clock(unsigned mask) {
        if (size != 4) throw std::logic_error("expected 4x4");
        for (int i=0; i<16; ++i) {
            grid[i].sum += pending[i];
            pending[i] = 0;
        }
        deferred = mask;
    }
private:''')
    source = replace_once(source, '    void clear() { std::fill(grid.begin(), grid.end(), PE{}); }',
                          '''    void clear() {
        std::fill(grid.begin(), grid.end(), PE{});
        for (int& x : pending) x = 0;
        deferred = 0;
    }''')
    return replace_once(source, 'pe.sum += pe.east.value * pe.south.value;',
                        '''if ((deferred >> z) & 1u)
                    pending[z] = pe.east.value * pe.south.value;
                else pe.sum += pe.east.value * pe.south.value;''')


if __name__=='__main__':
    target = ROOT/'build'/'deferred_mesh.hpp'
    target.write_text(variant((ROOT/'src'/'model.hpp').read_text()))
