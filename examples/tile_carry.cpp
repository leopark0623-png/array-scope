// Enable the optional multiplier input path in the existing tile scheduler.
#define ARRAYSCOPE_ISOLATION
#include "../src/model.hpp"
#include <iostream>
#include <bitset>

using namespace arrayscope;

namespace {
int number(int low, int high) {
    int n;
    if (!(std::cin >> n) || n < low || n > high)
        throw std::invalid_argument("missing or out-of-range value");
    return n;
}

Matrix read_matrix(int h, int w) {
    Matrix a(h, std::vector<int>(w));
    for (auto& row : a) for (auto& x : row) x = number(-128,127);
    return a;
}

struct Monitor {
    std::vector<unsigned> previous;
    int data = 0, control = 0, peak = 0, clocks = 0;
    explicit Monitor(int d) : previous(d*d) {}

    void sample(int clock, const std::string& phase, int id, int step, const Mesh* mesh) {
        if (clock != clocks || !mesh) throw std::logic_error("missing mesh clock");
        const bool marker = phase == "begin" || phase == "end";
        if (!marker) ++clocks;
        std::cout << phase << ' ' << clock << ' ' << id << ' ' << step;
        int flips = 0, edges = 0;
        for (unsigned z = 0; z < previous.size(); ++z) {
            const auto& pe = mesh->cells()[z];
            const auto& pins = pe.pins;
            if (marker && (pins.add || pe.count || int(pe.sum) ||
                           pe.east.q != -1 || pe.south.q != -1))
                throw std::logic_error("leaked arithmetic state");
            bool en = phase == "mac" && pins.add;
            unsigned word = (unsigned(en) << 16) | ((pins.left & 255) << 8) |
                            (pins.right & 255);
            unsigned change = previous[z] ^ word;
            flips += int(std::bitset<16>(change).count());
            edges += change >> 16;
            previous[z] = word;
            std::cout << ' ' << pe.east.q << ' ' << pe.east.value << ' ' << pe.south.q
                      << ' ' << pe.south.value << ' ' << pe.count << ' ' << int(pe.sum)
                      << ' ' << int(pins.left) << ' ' << int(pins.right) << ' ' << en;
        }
        data += flips;
        control += edges;
        peak = std::max(peak, flips);
        std::cout << ' ' << flips << ' ' << edges << '\n';
    }
};

void run() {
    Config cfg;
    cfg.size = number(1,4);
    cfg.bandwidth = number(1,64);
    cfg.stage = number(0,1024);
    cfg.cache = number(2,16);
    cfg.stalls = number(0,1);
    cfg.reset_pins_before = number(-1,63);
    if (!(std::cin >> cfg.order) ||
        (cfg.order != "row" && cfg.order != "col" && cfg.order != "snake"))
        throw std::invalid_argument("invalid tile order");
    Problem p{};
    p.m = number(1,8);
    p.k = number(1,128);
    p.n = number(1,8);
    p.a = read_matrix(p.m,p.k);
    p.b = read_matrix(p.k,p.n);
    std::string extra;
    if (std::cin >> extra) throw std::invalid_argument("trailing data");
    cfg.trace = true;
    auto plan = schedule(p,cfg);
    if (cfg.reset_pins_before >= int(plan.tiles.size()))
        throw std::invalid_argument("reset outside tile list");

    // Reference uses the direct multiplier on the same memory plan.
    const auto expected = execute(p,cfg,plan,[](int,const char*,int,int,const Mesh*) {});
    for (const auto& x : plan.transfers)
        std::cout << "bus " << x.panel << ' ' << x.begin << ' ' << x.end << ' '
                  << x.tile << ' ' << x.bytes << ' ' << x.early << '\n';
    for (auto mode : {TilePins::Clear, TilePins::Carry}) {
        cfg.tile_pins = mode;
        Monitor m(cfg.size);
        auto out = execute(p,cfg,plan,[&](int clock,const char* phase,int id,int step,const Mesh* mesh) {
            m.sample(clock,phase,id,step,mesh);
        });
        const auto& s = plan.stats;
        if (out != expected || m.clocks != s.cycles) throw std::logic_error("result or time mismatch");
        std::cout << (mode == TilePins::Clear ? "clear" : "carry") << ' ' << s.cycles
                  << ' ' << s.read_bytes << ' ' << s.write_bytes << ' ' << s.hidden
                  << ' ' << s.peak << ' ' << s.macs << ' ' << m.data << ' ' << m.peak
                  << ' ' << m.control;
        for (const auto& row : out) for (int v : row) std::cout << ' ' << v;
        std::cout << '\n';
    }
}
} // namespace

int main() {
    try { run(); }
    catch (const std::exception& e) {
        std::cerr << e.what() << '\n';
        return 1;
    }
}
