// Standalone packed input driver. No matrix or controller state is available.
#include "mesh_taps.hpp"
#include "mac_events.hpp"
#include "sum_moments.hpp"
#include "compact.hpp"
#include <iomanip>
#include <iostream>
#include <sstream>
#include <string_view>
using namespace arrayscope;

namespace {
void check(bool ok, const char* message) {
    if (!ok) throw std::invalid_argument(message);
}

std::string line() {
    std::string s;
    char ch;
    while (std::cin.get(ch)) {
        if (ch=='\n') return s;
        check(s.size()<96, "line too long");
        s += ch;
    }
    throw std::invalid_argument("missing line or final LF");
}

int number(std::string_view s, int lo, int hi, int base=10) {
    check(!s.empty() && (s.size()==1 || s.front()!='0'), "noncanonical field");
    int n = 0;
    for (char c : s) {
        int digit = c>='0' && c<='9' ? c-'0' : c>='a' && c<='f' ? c-'a'+10 : 16;
        check(digit<base, "invalid digit");
        n = base*n+digit;
        check(n<=hi, "field too large");
    }
    check(n>=lo, "field too small");
    return n;
}

// Read from the low end so the widest bus needs no 128-bit integer extension.
void unpack(std::string_view bus, int mask, int width, int step, int depth,
            bool go, std::vector<Token>& lanes, int offset, int p) {
    check(!bus.empty() && (bus.size()==1 || bus.front()!='0'), "noncanonical bus");
    for (int i=0; i<p; ++i) {
        int byte = 0;
        for (int scale : {1,16}) {
            if (bus.empty()) break;
            byte += scale*number(bus.substr(bus.size()-1),0,15,16);
            bus.remove_suffix(1);
        }
        bool valid = (mask>>i)&1;
        int q = step-i;
        check(valid==(go && i<width && q>=0 && q<depth), "invalid wavefront");
        check(valid || !byte, "nonzero inactive byte");
        lanes[offset+i] = valid ? Token{q,byte>=128 ? byte-256 : byte} : Token{};
    }
    check(bus.empty(), "bus too wide");
}

enum class Output { cells, phase, activity, fixed, planned, commits, moments, squared, compact };

void run(int p, Output mode) {
    MacEvents events;
    MeshActivity activity;
    TapActivity taps(p,mode==Output::fixed);
    const int clocks = number(line(),1,200000/(p*p));
    Mesh mesh(p);
    Tile tile{};
    int epochs=0, step=0, depth=128;
    std::vector<Token> lanes(2*p);
    std::ostringstream csv;
    if (mode==Output::cells) csv << "clock,row,col,e_valid,east,s_valid,south,sum\n";
    for (int t=0; t<clocks; ++t) try {
        std::string record = line();
        std::string_view rest(record);
        auto take = [&]() {
            auto n = rest.find(' ');
            check(n!=std::string_view::npos, "missing field");
            auto field = rest.substr(0,n);
            rest.remove_prefix(n+1);
            return field;
        };
        bool reset = number(take(),0,1);
        bool go = number(take(),0,1);
        int h = number(take(),1,p);
        int w = number(take(),1,p);
        int west = number(take(),0,(1<<p)-1,16);
        int north = number(take(),0,(1<<p)-1,16);
        auto data = take();
        if (reset) {
            check(!go && ++epochs<=256, "invalid reset or too many epochs");
            tile.h=h;
            tile.w=w;
            mesh.clear();
            events.clear();
            activity.clear();
            taps.clear();
            step=0;
            depth=128;
        }
        check(epochs && h==tile.h && w==tile.w, "missing reset or changed dimensions");
        // Both lane zeros must be active for exactly the first K advances.
        if (go && !(west&1) && step<depth) depth=step;
        check(depth && (!go || step<depth+h+w-2), "invalid depth or extra advance");
        unpack(data,west,h,step,depth,go,lanes,0,p);
        unpack(rest,north,w,step,depth,go,lanes,p,p);
        if (go) mesh.tick_pins(tile,step++,lanes);
        if (mode==Output::compact) {
            csv << std::hex << std::setw(9) << std::setfill('0') << compact_sample(mesh) << '\n';
            continue;
        }
        if (mode==Output::moments || mode==Output::squared) {
            const auto m = sum_moments(mesh, mode==Output::squared);
            csv << m.total << ' ' << m.weighted;
            if (mode==Output::squared) csv << ' ' << m.squared;
            csv << '\n';
            continue;
        }
        if (mode==Output::commits) {
            csv << std::hex << std::setw(3) << std::setfill('0') << events.sample(mesh) << '\n';
            continue;
        }
        if (mode==Output::fixed || mode==Output::planned) {
            csv << taps.sample(mesh,tile,lanes);
            continue;
        }
        if (mode==Output::activity) {
            csv << activity.sample(mesh,tile,p,lanes);
            continue;
        }
        if (mode==Output::phase) {
            csv << mesh_phase(mesh,tile,p);
            continue;
        }
        int pos=0;
        for (const auto& pe : mesh.cells()) {
            csv << t << ',' << pos/p << ',' << pos%p << ',' << (pe.east.q>=0)
                << ',' << pe.east.value << ',' << (pe.south.q>=0)
                << ',' << pe.south.value << ',' << pe.sum << '\n';
            ++pos;
        }
    } catch (const std::exception& e) {
        throw std::invalid_argument("clock "+std::to_string(t)+": "+e.what());
    }
    check(std::cin.peek()==std::char_traits<char>::eof() && !std::cin.bad(), "extra input");
    if (mode!=Output::cells && mode!=Output::commits && mode!=Output::moments &&
        mode!=Output::squared && mode!=Output::compact)
        csv << '\n';
    std::cout << csv.str();
}
}

int main(int argc,char** argv) try {
    std::ios::sync_with_stdio(false);
    std::cin.tie(nullptr);
    std::string_view flag = argc==3 ? argv[2] : "";
    Output mode = Output::cells;
    if (flag=="--phase") mode = Output::phase;
    else if (flag=="--activity") mode = Output::activity;
    else if (flag=="--fixed") mode = Output::fixed;
    else if (flag=="--planned") mode = Output::planned;
    else if (flag=="--commits") mode = Output::commits;
    else if (flag=="--moments") mode = Output::moments;
    else if (flag=="--squared") mode = Output::squared;
    else if (flag=="--compact") mode = Output::compact;
    else check(argc==2,"usage: replay P [--phase|--activity|--fixed|--planned|--commits|--moments|--squared|--compact] < pins.txt");
    run(number(argv[1],1,16),mode);
    return 0;
} catch (const std::exception& e) {
    std::cerr << e.what() << '\n';
    return 2;
}
