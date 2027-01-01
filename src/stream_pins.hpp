#pragma once
#include "model.hpp"
#include <ostream>

namespace arrayscope {
// Sample the same registers that execute signed products. Record once per
// committed clock, including idle memory phases and cancelled transfers.
class StreamPins {
    struct Frame {
        int generation;
        bool advance;
        std::vector<PE> cells;
    };
    std::vector<Frame> frames;
    bool advanced = false;
    std::vector<int> last_token;
    struct Route { int clock, offset, generation, tile, cell, completed, lane; };
    std::vector<Route> routes;
public:
    Mesh mesh;
    explicit StreamPins(const Config& cfg)
        : last_token(cfg.size*cfg.size,-1), mesh(cfg.size, Isolation::Hold, cfg.tap) {}

    struct Word {
        std::uint32_t value = 0;
        int generation = -1, tile = -1, cell = -1, completed = -1;
    };

    Word retire(const PE& pe, int generation, int tile) const {
        // Identify the actual register passed by Mesh, even if its value
        // happens to equal the sum at the intended destination.
        int cell = int(&pe - mesh.cells().data());
        return {std::uint32_t(pe.sum),generation,tile,cell,last_token.at(cell)};
    }

    int pack(const Word& word, int lane, int clock, int offset, bool trace) {
        if (trace)
            routes.push_back({clock,offset,word.generation,word.tile,word.cell,word.completed,lane});
        return (word.value >> (8*lane)) & 255u;
    }

    void report_routes(std::ostream& out) const {
        out << R"(,"routes":[)";
        for (const auto& r : routes) {
            if (&r!=&routes.front()) out << ',';
            out << '[' << r.clock << ',' << r.offset << ',' << r.generation << ','
                << r.tile << ',' << r.cell << ',' << r.completed << ',' << r.lane << ']';
        }
        out << ']';
    }

    void observe(bool advance) { advanced = advance; }

    void sample(int clock, int generation) {
        if (clock != int(frames.size())) throw std::logic_error("missing pin sample");
        if ((frames.size()+1)*mesh.cells().size() > 200000)
            throw std::invalid_argument("pin trace exceeds 200000 cell samples");
        // An isolated zero still consumes a token. Stalls can retain a
        // valid register for several clocks without consuming it again.
        if (advanced)
            for (int z=0; z<int(last_token.size()); ++z)
                if (mesh.cells()[z].east.q>=0) last_token[z]=clock;
        frames.push_back({generation,advanced,mesh.cells()});
        advanced = false;
    }

    void report(std::ostream& out) const {
        out << R"(,"pins":[)";
        for (const auto& frame : frames) {
            if (&frame != &frames.front()) out << ',';
            out << '[' << frame.generation << ',' << int(frame.advance);
            for (const auto& pe : frame.cells) {
                out << ",[" << int(pe.pins.left) << ',' << int(pe.pins.right)
                    << ',' << int(frame.advance && pe.pins.add) << ',' << int(pe.sum)
                    << ',' << pe.count << ',' << pe.east.q << ',' << pe.east.value
                    << ',' << pe.south.q << ',' << pe.south.value << ']';
            }
            out << ']';
        }
        out << ']';
    }
};
} // namespace arrayscope
