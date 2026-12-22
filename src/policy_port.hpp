#pragma once
#include "policy_rom.hpp"
#include <map>
#include <ostream>

namespace arrayscope {

// One synchronous 32-bit payload port. Only the current state's words
// survive between clocks. Header decoding and image validation are setup.
class PolicyPort final : public IssuePolicy {
    std::vector<unsigned char> data;
    unsigned lead, count, width=0, state=0;
    bool early, bypass=false;
    int pending=-1;
    std::map<unsigned,std::uint32_t> buffer;
    struct Edge { unsigned source; int address; char event; int slot; bool eligible; };
    std::vector<Edge> log;

    void receive() {
        if (pending<0) return;
        std::uint32_t word=0;
        for (unsigned b=4+4*pending,i=0;i<4;++i,++b)
            word=(word<<8)|(b<data.size() ? data[b] : 0);
        buffer.emplace(pending,word);
        pending=-1;
    }
    int missing(unsigned pos,unsigned length) const {
        if (length)
            for (unsigned w=pos/32;w<=(pos+length-1)/32;++w)
                if (!buffer.count(w)) return int(w);
        return -1;
    }
    std::uint64_t read(unsigned pos,unsigned length) const {
        std::uint64_t value=0;
        for (unsigned i=0;i<length;++i,++pos)
            value=(value<<1)|((buffer.at(pos/32)>>(31-pos%32))&1);
        return value;
    }
    unsigned entries() const { return count ? count-1 : 0; }
    unsigned end(unsigned s) const {
        return s<entries() ? read(s*width,width) : count;
    }
    unsigned start() const { return state ? end(state-1) : 0; }
    unsigned offset(unsigned row) const { return entries()*width+row*(lead+5); }
    int request() const {
        unsigned lo=std::min(entries(),state ? state-1 : 0);
        unsigned hi=std::min(entries(),state+1);
        int q=missing(lo*width,(hi-lo)*width);
        if (q>=0) return q;
        // Fetch every sibling before sampling pins, including rows that
        // cross word boundaries. Directory and row bits may share a word.
        return missing(offset(start()),offset(end(state))-offset(start()));
    }
    char decide(int slot,const std::string& ready,bool eligible) {
        if (bypass) return 'G';
        pending=request();
        if (pending>=0) return 'L';
        std::uint64_t key=0;
        for (char c:ready) key=(key<<1)|(c-'0');
        for (unsigned i=start();i<end(state);++i) {
            unsigned p=offset(i);
            if (read(p,2)!=unsigned(slot+1) || read(p+2,lead+1)!=key) continue;
            unsigned action=read(p+3+lead,2);
            if (eligible!=(action!=0)) break;
            state=i+1;
            buffer.clear();
            if (early) pending=request();
            return "BIW"[action];
        }
        bypass=true;
        return 'M';
    }
public:
    PolicyPort(std::vector<unsigned char> bytes,int expected,bool prefetch)
        : data(std::move(bytes)),lead(expected),early(prefetch) {
        PolicyROM validate(data,expected);
        if (((data[0]>>2)&3)!=3) throw std::invalid_argument("indexed policy required");
        count=((data[2]&3)<<8)|data[3];
        for (unsigned n=count;n;n>>=1) ++width;
    }
    bool wait(int slot,const std::string& ready,bool eligible) override {
        if (slot< -1 || slot>1 || ready.size()!=lead+1 ||
            ready.find_first_not_of("01")!=std::string::npos)
            throw std::invalid_argument("invalid policy pins");
        receive();
        unsigned source=state;
        char event=decide(slot,ready,eligible);
        log.push_back({source,pending,event,slot,eligible});
        return eligible && (event=='L' || event=='W');
    }
    void report(std::ostream& out) const {
        out<<R"(,"port":[)";
        bool comma=false;
        for (auto e:log) {
            if (comma) out<<',';
            out<<'['<<e.source<<','<<e.address<<",\""<<e.event<<"\","<<e.slot
               <<','<<int(e.eligible)<<']';
            comma=true;
        }
        out<<']';
    }
};
}
