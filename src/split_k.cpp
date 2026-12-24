// A single output tile. Keep the existing mesh's depth contract on every pass.
#include "model.hpp"
#include <array>
#include <iostream>
#include <limits>
#include <type_traits>

using namespace arrayscope;
static_assert(std::is_same_v<decltype(PE{}.sum), Residue22>);
static_assert(std::numeric_limits<int>::max() >= 4096*16384);

namespace {
int number(int lo, int hi) {
    int x;
    if (!(std::cin >> x) || x < lo || x > hi) throw std::invalid_argument("integer out of range");
    return x;
}

std::string mask() {
    std::string s;
    if (!(std::cin >> s) || s.size()>32 || s.find('1')==s.npos ||
        s.find_first_not_of("01")!=s.npos) throw std::invalid_argument("invalid readiness mask");
    return s;
}

struct Restart {};
struct Clock {
    std::string read, write, enable;
    int reset;
    bool trace;
    int cycle=0, waits=0, restarts=0;
    std::array<int,256> bytes{};

    void log(char op, int offset, int pos, int amount, bool fire, int x, int y) {
        if (trace) std::cout << (cycle ? ",[" : "[") << '"' << op << "\"," << offset
            << ',' << pos << ',' << amount << ',' << fire << ',' << x << ',' << y << ']';
        ++cycle;
    }

    // A transfer occupies the same slot with stable payload until accepted.
    void issue(char op, int offset, int pos, int amount, int x=0, int y=0) {
        const auto& ready = op=='T' ? enable : (op=='W'||op=='C') ? write : read;
        for (;;) {
            if (cycle==reset) {
                log('X',0,0,0,true,0,0);
                ++restarts;
                throw Restart{};
            }
            bool fire = op=='M' || ready[cycle%ready.size()]=='1';
            log(op,offset,pos,amount,fire,x,y);
            if (fire) break;
            ++waits;
        }
        if (op!='M' && op!='T') bytes.at(static_cast<unsigned char>(op)) += amount;
    }
};

std::vector<int> execute_tile(const Problem& p, int depth, int kept, Clock& clk) {
    const int count=p.m*p.n, size=std::max(p.m,p.n);
    Mesh mesh(size);
    Tile tile{};
    tile.h=p.m;
    tile.w=p.n;
    tile.early_a=tile.early_b=true;
    std::vector<int> local(kept), external(count-kept), output(count);
    for (int base=0; base<p.k; base+=depth) {
        int d=std::min(depth,p.k-base);
        bool last=base+d==p.k;
        // Packed source panels in backing memory. Only accepted bytes enter SRAM.
        Problem part{p.m,d,p.n,{},Matrix(p.b.begin()+base,p.b.begin()+base+d)};
        for (const auto& row:p.a) part.a.emplace_back(row.begin()+base,row.begin()+base+d);
        Panels panels;
        for (char op : {'A','B'}) {
            int bytes=(op=='A'?p.m:p.n)*d;
            for (int pos=0; pos<bytes; pos+=8) {
                clk.issue(op,base,pos,std::min(8,bytes-pos));
                panels.beat(part,tile,8);
            }
        }
        panels.ready(part,tile);
        mesh.clear();
        for (int t=0; t<d+p.m+p.n-2; ++t) {
            clk.issue('T',base,t,0);
            mesh.tick_cached(d,tile,t,panels);
        }
        // One pair of signed 32-bit staging registers. First pass ignores stale SRAM.
        for (int j=0; j<count; j+=2) {
            int lanes=std::min(2,count-j);
            bool spill=j>=kept;
            int pair[2]{};
            if (base && spill) {
                for (int i=0;i<lanes;++i) pair[i]=external[j+i-kept];
                clk.issue('R',base,j,4*lanes,pair[0],pair[1]);
            }
            for (int i=0;i<lanes;++i) {
                const int cell=j+i;
                const auto& pe=mesh.cells()[(cell/p.n)*size+cell%p.n];
                if (pe.count!=d) throw std::logic_error("incomplete pass");
                if (base && !spill) pair[i]=local[cell];
                pair[i]+=static_cast<int>(pe.sum);
            }
            clk.issue('M',base,j,lanes,pair[0],pair[1]);
            if (last || spill) clk.issue(last?'C':'W',base,j,4*lanes,pair[0],pair[1]);
            for (int i=0;i<lanes;++i) {
                if (last) output[j+i]=pair[i];
                else if (spill) external[j+i-kept]=pair[i];
                else local[j+i]=pair[i];
            }
        }
    }
    return output;
}
} // namespace

int main() try {
    int m=number(1,16), k=number(1,4096), n=number(1,16);
    int d=number(1,std::min(k,128)), budget=number(d*(m+n),65536);
    Clock clk{mask(),mask(),mask(),number(-1,100000000),bool(number(0,1))};
    Problem p{m,k,n,Matrix(m,std::vector<int>(k)),Matrix(k,std::vector<int>(n))};
    for (auto* matrix : {&p.a,&p.b})
        for (auto& row : *matrix)
            for (int& x : row) x=number(-128,127);
    std::string extra;
    if (std::cin>>extra) throw std::invalid_argument("unexpected input");
    int room=(budget-d*(m+n))/4;
    int kept=d==k ? 0 : room>=m*n ? m*n : 2*(room/2);
    std::cout << "{\"events\":[";
    std::vector<int> result;
    for (;;) {
        try { result=execute_tile(p,d,kept,clk); break; }
        catch (Restart&) {} // Drop tentative output and replay from immutable operands.
    }
    std::cout << "],\"cycles\":" << clk.cycle << ",\"waits\":" << clk.waits
        << ",\"resets\":" << clk.restarts << ",\"kept\":" << kept
        << ",\"scratch\":" << d*(m+n)+4*kept << ",\"bytes\":{";
    for (char op : std::string("ABRWC"))
        std::cout << (op=='A'?"":",") << '"' << op << "\":" << clk.bytes[op];
    std::cout << "},\"c\":[";
    for (int j=0;j<m*n;++j) std::cout << (j?",":"") << result[j];
    std::cout << "]}\n";
} catch (const std::exception& e) {
    std::cerr << e.what() << '\n';
    return 2;
}
