#pragma once
#include "stream.hpp"
#include <cstdint>
#include <set>
#include <tuple>

namespace arrayscope {

// Verification model. Keep the table packed, scanning it on each decision.
class PolicyROM final : public IssuePolicy {
    std::vector<unsigned char> data;
    unsigned mode, lead, count, states, width=0, state;
    int calls=0, fallback=-1;

    static void check(bool ok) {
        if (!ok) throw std::invalid_argument("invalid policy ROM");
    }
    std::uint64_t read(unsigned& pos,unsigned n) const {
        check(n<=64 && pos+n<=data.size()*8);
        std::uint64_t value=0;
        for (unsigned i=0;i<n;++i,++pos)
            value=(value<<1)|((data[pos/8]>>(7-pos%8))&1);
        return value;
    }
    struct Row {
        unsigned from,slot,action,to;
        std::uint64_t ready;
    };
    Row next(unsigned& pos,unsigned index) const {
        Row r;
        r.from=read(pos,width);
        r.slot=read(pos,2);
        r.ready=read(pos,lead+1);
        r.action=read(pos,2);
        r.to=mode ? read(pos,width) : index+1;
        return r;
    }
public:
    PolicyROM(std::vector<unsigned char> bytes,int expected) : data(std::move(bytes)) {
        unsigned pos=0;
        check(read(pos,4)==10);
        mode=read(pos,2);
        lead=read(pos,6);
        states=read(pos,10);
        count=read(pos,10);
        check(mode<=2 && int(lead)==expected && count<=512 && states>=1 &&
              states<=count+1 && (mode ? (count>0 || mode==2) : states==count+1 && count>0));
        for (unsigned v=states-1;v;v>>=1) ++width;
        state=mode ? states-1 : 0;
        std::set<std::tuple<unsigned,unsigned,std::uint64_t>> keys;
        std::vector<bool> incoming(states),outgoing(states);
        incoming[state]=true;
        for (unsigned i=0;i<count;++i) {
            Row r=next(pos,i);
            check(r.from<states && r.to<states && r.slot<3 && r.action<3 &&
                  (mode ? r.from>r.to : r.from<r.to) &&
                  keys.emplace(r.from,r.slot,r.ready).second);
            incoming[r.to]=outgoing[r.from]=true;
        }
        for (unsigned i=0;i<states;++i)
            check(incoming[i] && (!mode || !i || outgoing[i]));
        check((pos+7)/8==data.size() && read(pos,(8-pos%8)%8)==0);
    }
    int fallback_offset() const { return fallback; }
    bool wait(int slot,const std::string& ready,bool eligible) override {
        if (fallback>=0) return false;
        check(slot>=-1 && slot<=1 && ready.size()==lead+1);
        std::uint64_t bits=0;
        for (char ch:ready) {
            check(ch=='0' || ch=='1');
            bits=(bits<<1)|(ch-'0');
        }
        unsigned pos=32;
        for (unsigned i=0;i<count;++i) {
            Row r=next(pos,i);
            if (r.from!=state || r.slot!=unsigned(slot+1) || r.ready!=bits) continue;
            if (eligible!=(r.action!=0)) break;
            state=r.to;
            ++calls;
            return r.action==2;
        }
        fallback=calls;
        return false;
    }
};
}
