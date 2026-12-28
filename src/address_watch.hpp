#pragma once
#include "model.hpp"
#include <ostream>

namespace arrayscope {

// Independent cursor over the requested output. It never reads the sink's
// Tile, offset, address arithmetic or payload to decide what comes next.
class AddressWatch {
    struct Fault {
        int clock = -1, generation, tile, offset, position, expected, actual;
        void emit(std::ostream& out) const {
            if (clock < 0) { out << "null"; return; }
            out << R"({"clock":)" << clock << R"(,"generation":)" << generation
                << R"(,"tile":)" << tile << R"(,"offset":)" << offset
                << R"(,"position":)" << position << R"(,"expected":)" << expected
                << R"(,"actual":)" << actual << '}';
        }
    };
    Fault first{}, current{};
    const Config& cfg;
    int generation = 0, rows = 0, cols = 0, tile = 0, offset = 0, position = 0;
    int left = 0, right = 0, bottom = 0, row = 0, col = 0;
    int writes = 0, compared = 0, wrong = 0;

    void start_tile() {
        const int d = cfg.size;
        const int across = (cols+d-1)/d, down = (rows+d-1)/d;
        int rank = cfg.order == "custom" ? cfg.path.at(tile) : tile;
        int y = rank/across, x = rank%across;
        if (cfg.order == "col") { x = rank/down; y = rank%down; }
        if (cfg.order == "snake" && y%2) x = across-1-x;
        row = y*d;
        col = left = x*d;
        right = std::min(cols,left+d);
        bottom = std::min(rows,row+d);
        offset = 0;
    }

public:
    explicit AddressWatch(const Config& config) : cfg(config) {}

    void begin(int gen, int m, int n) {
        current = Fault{};
        generation = gen;
        rows = m;
        cols = n;
        tile = position = 0;
        start_tile();
    }

    void observe(int clock, bool beat_start, int actual) {
        const int lane = position%4;
        if (cfg.watch_address == 1 || (cfg.watch_address == 2 && beat_start) ||
            (cfg.watch_address == 3 && lane == 0)) {
            ++compared;
            const int expected = 4*(row*cols+col)+lane;
            if (expected != actual) {
                ++wrong;
                if (current.clock < 0)
                    current = {clock,generation,tile,offset,position,expected,actual};
                if (first.clock < 0) first = current;
            }
        }
        ++writes;
        ++position;
        ++offset;
        if (lane != 3 || position == 4*rows*cols) return;
        if (++col == right) {
            col = left;
            if (++row == bottom) {
                ++tile;
                start_tile();
            }
        }
    }

    void report(std::ostream& out) const {
        out << R"({"mode":)" << cfg.watch_address << R"(,"writes":)" << writes
            << R"(,"compared":)" << compared << R"(,"mismatches":)" << wrong
            << R"(,"first":)";
        first.emit(out);
        out << R"(,"final_job_first":)";
        current.emit(out);
        out << '}';
    }
};
} // namespace arrayscope
