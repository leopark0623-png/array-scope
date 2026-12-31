// One synthetic tile per process. The trace includes reset and blocked clocks.
#define ARRAYSCOPE_ISOLATION
#include "../src/model.hpp"
#include <array>
#include <iostream>

using namespace arrayscope;

namespace {
int read_int(int lo, int hi) {
    int v;
    if (!(std::cin >> v) || v < lo || v > hi)
        throw std::invalid_argument("missing or out-of-range integer");
    return v;
}

int distance(int x, int y) {
    unsigned bits = (x ^ y) & 255u;
    int n = 0;
    for (; bits; bits &= bits - 1) ++n;
    return n;
}

struct Activity {
    int data = 0, enables = 0;
    std::vector<MultiplierInputs> previous;
    explicit Activity(int d) : previous(d*d) {}

    void observe(int z, const PE& pe, bool advance) {
        auto& last = previous[z];
        auto now = pe.pins;
        now.add = advance && now.add;
        const int flips = distance(last.left, now.left) + distance(last.right, now.right);
        data += flips;
        enables += last.add != now.add;
        last = now;
        std::cout << ' ' << int(now.left) << ' ' << int(now.right)
                  << ' ' << now.add << ' ' << flips;
    }
};

void run() {
    const int d = read_int(1,8);
    Tile t{};
    t.h = read_int(1,d);
    t.w = read_int(1,d);
    const int depth = read_int(1,128);
    const int length = depth + t.h + t.w - 2;
    std::string ops;
    if (!(std::cin >> ops) || ops.size() > 512) throw std::invalid_argument("invalid schedule");
    int step = 0;
    for (char op : ops) {
        if (op == 'R') step = 0;
        else if (op == 'A') {
            if (++step > length) throw std::invalid_argument("too many advances");
        } else if (op != 'H') throw std::invalid_argument("unknown clock");
    }
    if (step != length) throw std::invalid_argument("incomplete tile");

    Panels p;
    for (int i = 0; i < t.h*depth; ++i) p.a.push_back(read_int(-128,127));
    for (int i = 0; i < t.w*depth; ++i) p.b.push_back(read_int(-128,127));
    std::string extra;
    if (std::cin >> extra) throw std::invalid_argument("trailing data");

    std::array<Mesh,3> meshes{Mesh(d,Isolation::Direct), Mesh(d,Isolation::Clamp),
                              Mesh(d,Isolation::Hold)};
    std::array<Activity,3> stats{Activity(d),Activity(d),Activity(d)};
    Matrix out(t.h, std::vector<int>(t.w));
    step = 0;
    int clock = 0, products = 0;
    for (char op : ops + 'C') {
        if (op == 'R') step = 0;
        int active = 0;
        for (int i = 0; i < 3; ++i) {
            auto& mesh = meshes[i];
            if (op == 'C') {
                Matrix result(t.h, std::vector<int>(t.w));
                mesh.retire(t,result,depth);
                if (!i) out = result;
                if (result != out) throw std::logic_error("retirement mismatch");
            }
            if (op == 'C' || op == 'R') mesh.clear();
            if (op == 'A') {
                int n = mesh.tick_cached(depth,t,step,p);
                if (!i) active = n;
                if (active != n) throw std::logic_error("progress mismatch");
            }
        }
        products += active;
        for (int z = 0; z < d*d; ++z) {
            auto& ref = meshes[0].cells()[z];
            std::cout << clock << ' ' << z << ' ' << ref.east.q << ' ' << ref.east.value
                      << ' ' << ref.south.q << ' ' << ref.south.value << ' ' << ref.count
                      << ' ' << int(ref.sum);
            for (int i = 0; i < 3; ++i) {
                auto& pe = meshes[i].cells()[z];
                if (pe.east.q != ref.east.q || pe.east.value != ref.east.value ||
                    pe.south.q != ref.south.q || pe.south.value != ref.south.value ||
                    pe.count != ref.count || int(pe.sum) != int(ref.sum))
                    throw std::logic_error("link or accumulator mismatch");
                stats[i].observe(z,pe,op == 'A');
            }
            std::cout << '\n';
        }
        if (op == 'A') ++step;
        ++clock;
    }
    std::cout << products;
    for (const auto& s : stats) std::cout << ' ' << s.data << ' ' << s.enables;
    for (const auto& row : out) for (int v : row) std::cout << ' ' << v;
    std::cout << '\n';
}
} // namespace

int main() {
    try { run(); }
    catch (const std::exception& e) {
        std::cerr << e.what() << '\n';
        return 1;
    }
}
