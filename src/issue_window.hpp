#pragma once
#include "stream.hpp"
#include <cstdint>
#include <ostream>

namespace arrayscope {

// One synchronous ROM read. Enable is a configuration pin, available
// before the first request. All five rows share one response register.
class IssueWindow final : public IssuePolicy {
    std::uint32_t rom, word=0;
    unsigned tick=0;
    bool enabled;
    struct Edge { int row, slot, ready, eligible; char event; };
    std::vector<Edge> log;
public:
    IssueWindow(std::uint32_t image,bool enable) : rom(image),enabled(enable) {
        if (image>>30 || (!enabled && image))
            throw std::invalid_argument("invalid window image");
    }
    bool wait(int slot,const std::string& ready,bool eligible) override {
        if (slot< -1 || slot>1 || (ready!="0" && ready!="1"))
            throw std::invalid_argument("invalid window pins");
        const int r=ready[0]-'0';
        int row=-2;
        char event='G';
        if (enabled && tick==0) {
            row=-1;
            event='L';
        } else if (enabled && tick<=5) {
            if (tick==1) word=rom;
            row=int(tick)-1;
            const unsigned bit=6*row+2*(slot+1)+r;
            event=!eligible ? 'B' : ((word>>bit)&1) ? 'W' : 'I';
        }
        ++tick;
        log.push_back({row,slot,r,int(eligible),event});
        return eligible && (event=='L' || event=='W');
    }
    void report(std::ostream& out) const {
        out<<R"(,"window":[)";
        bool comma=false;
        for (auto e:log) {
            if (comma) out<<',';
            out<<'['<<e.row<<','<<e.slot<<','<<e.ready<<','<<e.eligible
               <<",\""<<e.event<<"\"]";
            comma=true;
        }
        out<<']';
    }
};
}
