#pragma once
#include "compact.hpp"
#include <deque>
#include <ostream>

namespace arrayscope {
// Sample only the edges on which Stream observes the mesh. The reference
// advances on MACs and never consumes the mesh's cache, links or sums.
class Flight {
    struct Record {
        int clock, generation, tile;
        bool advance;
        std::uint64_t word;
    };
    struct Frame {
        int clock;
        std::vector<PE> cells;
    };
    std::vector<Record> samples;
    std::deque<Frame> window;
    int trigger = -1, remaining = 0, step = 0;
    std::array<int,4> expected{};

    void accumulate(const Problem& p, const Tile& t, int size) {
        for (int r=0; r<t.h; ++r) {
            for (int c=0; c<t.w; ++c) {
                const int q = step-r-c;
                if (q<0 || q>=p.k) continue;
                int term = p.a[t.i+r][q]*p.b[q][t.j+c];
                for (auto& field : expected) {
                    field = ((field+term)%257+257)%257;
                    term = term*(r*size+c)%257;
                }
            }
        }
        ++step;
    }

public:
    void sample(const Mesh& mesh, const Problem& p, const Tile& t, int size,
                int clock, int generation, int tile, bool advance) {
        if (samples.empty() || samples.back().generation!=generation || samples.back().tile!=tile) {
            step = 0;
            expected.fill(0);
        }
        const auto word = compact_sample(mesh);
        samples.push_back({clock,generation,tile,advance,word});
        if (trigger>=0) {
            if (remaining>0) {
                window.push_back({clock,mesh.cells()});
                --remaining;
            }
            return;
        }
        if (advance) accumulate(p,t,size);
        window.push_back({clock,mesh.cells()});
        for (unsigned j=0; j<expected.size(); ++j) {
            if (int((word>>(9*j))&511)!=expected[j]) {
                trigger = clock;
                remaining = 2;
                return;
            }
        }
        if (window.size()>2) window.pop_front();
    }

    void report(std::ostream& out) const {
        out << R"(,"flight":{"trigger":)" << trigger << R"(,"samples":[)";
        for (const auto& s : samples) {
            if (&s!=&samples.front()) out << ',';
            out << '[' << s.clock << ',' << s.generation << ',' << s.tile
                << ',' << int(s.advance) << ',' << s.word << ']';
        }
        out << R"(],"window":[)";
        if (trigger>=0) for (const auto& f : window) {
            if (&f!=&window.front()) out << ',';
            out << R"({"cycle":)" << f.clock << R"(,"cells":[)";
            for (const auto& pe : f.cells) {
                if (&pe!=&f.cells.front()) out << ',';
                out << '[' << int(pe.east.q>=0) << ',' << pe.east.value << ','
                    << int(pe.south.q>=0) << ',' << pe.south.value << ',' << pe.sum << ']';
            }
            out << "]}";
        }
        out << "]}";
    }
};
} // namespace arrayscope
