#pragma once
#include "trace_port.hpp"
#include <iostream>

namespace trace_port {
// A full trace path gates the entire split-K domain at installation.
// Reader clocks, including cancelled returns, continue during the hold.
class Coupled {
    Reader reader;
    const bool elastic,report_waits;
    const int delay,retry;
    const std::string ready;
    const std::vector<int> resets;
    std::size_t cursor=0;
    int installed=0;
    Word pending=0,offer=0;
    struct Edge { Sample port; int local; bool advance; Word offered,held; };
    std::vector<Edge> edges;

    bool clock(int local,bool running) {
        if (edges.size()>=100000) throw std::invalid_argument("trace exceeds 100000 clocks");
        const int t=int(edges.size());
        const bool reset=cursor<resets.size() && resets[cursor]==t;
        if (reset) ++cursor;
        auto row=reader.step(t,reset,ready[t%ready.size()]=='1',
                             pending ? pending : offer,delay,retry);
        const bool wrote=row[12]>=0;
        const bool bypass=!pending && wrote;
        if (wrote) pending=0;
        const bool advance=running && (!offer || bypass || (elastic && !pending));
        if (advance && offer) {
            if (!bypass) pending=offer;
            ++installed;
        }
        edges.push_back({row,local,advance,offer,pending});
        if (advance) offer=0;
        return advance;
    }
public:
    Coupled(int words,bool stage,int first,int again,const std::string& mask,
            const std::vector<int>& reset_edges,int ids=2,const std::string& guard="eager",int until=-1,int allow=-1)
        : reader(words,2,"commit","reserve",ids,guard,until,allow),elastic(stage),
          report_waits(guard!="eager"),delay(first),
          retry(again),ready(mask),resets(reset_edges) {}

    void present(int owner,const std::array<int,4>& fields,bool last) {
        if (owner!=installed) throw std::invalid_argument("reset skipped an installation");
        offer=pack(fields[0],fields[1],fields[2],fields[3],last);
    }

    int tick(int local) {
        int holds=0;
        while (!clock(local,true)) ++holds;
        return holds;
    }

    void finish(int local,int jobs) {
        if (installed!=jobs) throw std::invalid_argument("expected every job to install");
        const auto publication=edges.size();
        while (pending || !reader.drained()) clock(local,false);
        if (report_waits) std::cout << ",\"recovery_waits\":" << reader.recovery_waits();
        std::cout << ",\"publication_clocks\":" << publication << ",\"coupled\":[";
        bool comma=false;
        for (const auto& e:edges) {
            if (comma) std::cout << ',';
            comma=true;
            std::cout << '[';
            for (auto value:e.port) std::cout << value << ',';
            std::cout << e.local << ',' << e.advance << ',' << e.offered << ',' << e.held << ']';
        }
        std::cout << ']';
    }
};
} // namespace trace_port
