// Read a retained log or a finite ring of installation records. The memory return port cannot stall.
#include "trace_port.hpp"
#include <cstdint>
#include <iostream>
#include <sstream>
#include <stdexcept>
#include <string>
#include <vector>

namespace {
using Word = std::uint32_t;
struct Row { int edge; Word data; };

int number(std::istringstream& input, int lo, int hi) {
    int x;
    if (!(input>>x) || x<lo || x>hi) throw std::invalid_argument("invalid number");
    return x;
}

void simulate(const std::string& line, bool ring) {
    std::istringstream input(line);
    const int capacity=ring ? number(input,1,256) : 0;
    std::string policy;
    if (ring) input>>policy;
    const int depth=number(input,1,32);
    std::string mode,ready;
    input>>mode>>ready;
    if (ring && (mode!="reserve" || (policy!="pin" && policy!="commit" && policy!="early")))
        throw std::invalid_argument("invalid ring policy");
    if ((mode!="reserve" && mode!="serial" && mode!="blind") ||
        ready.size()>64 || ready.find('1')==std::string::npos ||
        ready.find_first_not_of("01")!=std::string::npos)
        throw std::invalid_argument("invalid policy or ready pattern");
    std::vector<int> resets(number(input,0,64));
    int previous=-1;
    for (int& x:resets) {
        x=number(input,previous+1,65535);
        previous=x;
    }
    const int n=number(input,1,256);
    std::vector<Row> log(n);
    std::vector<int> delay(n), retry(n);
    previous=-1;
    for (int i=0;i<n;++i) {
        const int edge=number(input,previous+1,65535);
        previous=edge;
        const Word m=number(input,1,16), k=number(input,1,4096);
        const Word cols=number(input,1,16), d=number(input,1,128);
        if (d>k) throw std::invalid_argument("pass exceeds K");
        delay[i]=number(input,1,256);
        retry[i]=number(input,1,256);
        log[i]={edge,trace_port::pack(m,k,cols,d,i==n-1)};
    }
    std::string extra;
    if (input>>extra) throw std::invalid_argument("trailing data");

    // A retained log has one cell per source record and cannot wrap.
    trace_port::Reader port(ring ? capacity : n,depth,policy,mode);
    std::size_t cursor=0;
    std::cout << '[';
    for (int t=0;port.appended()<n || !port.drained();++t) {
        const bool reset=cursor<resets.size() && resets[cursor]==t;
        if (reset) ++cursor;
        const int w=port.appended(),i=port.candidate();
        const Word input=w<n && log[w].edge<=t ? log[w].data : 0;
        const auto row=port.step(t,reset,ready[t%ready.size()]=='1',input,
                                 i<n ? delay[i] : 0,i<n ? retry[i] : 0);
        if (t) std::cout << ',';
        std::cout << '[';
        for (int j=0;j<(ring ? 18 : 12);++j) std::cout << (j?",":"") << row[j];
        std::cout << ']';
        if (row[11]) break;
    }
    std::cout << "]\n";
}
}

int main(int argc,char** argv) try {
    const bool ring=argc==2 && std::string(argv[1])=="--ring";
    if (argc!=1 && !ring) throw std::invalid_argument("usage: trace-reader [--ring]");
    std::string line;
    while (std::getline(std::cin,line)) simulate(line,ring);
    return 0;
} catch (const std::exception& e) {
    std::cerr << e.what() << '\n';
    return 2;
}
