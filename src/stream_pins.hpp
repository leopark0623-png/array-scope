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
public:
    Mesh mesh;
    explicit StreamPins(const Config& cfg) : mesh(cfg.size, Isolation::Hold, cfg.tap) {}

    void observe(bool advance) { advanced = advance; }

    void sample(int clock, int generation) {
        if (clock != int(frames.size())) throw std::logic_error("missing pin sample");
        if ((frames.size()+1)*mesh.cells().size() > 200000)
            throw std::invalid_argument("pin trace exceeds 200000 cell samples");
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
