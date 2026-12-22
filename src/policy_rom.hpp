#pragma once
#include "stream.hpp"
#include <cstdint>
#include <set>
#include <tuple>

namespace arrayscope {

// Verification model. Read both the directory and transitions in place.
class PolicyROM final : public IssuePolicy {
    std::vector<unsigned char> data;
    unsigned mode, lead, count, states, width=0, state;
    int calls=0, fallback=-1;
    struct Access { unsigned rows=0, offsets=0, words=0; };
    std::vector<Access> log;
    bool profile=false;
    unsigned last_word=0;
    bool dag() const { return mode==1 || mode==2; }
    unsigned entries() const { return count ? count-1 : 0; }
    unsigned end(unsigned s) {
        if (s>=entries()) return count;
        if (profile) ++log.back().offsets;
        unsigned pos=32+width*s;
        return read(pos,width);
    }

    static void check(bool ok) {
        if (!ok) throw std::invalid_argument("invalid policy ROM");
    }
    std::uint64_t read(unsigned& pos,unsigned n) {
        check(n<=64 && pos+n<=data.size()*8);
        // Within one decision, both layouts read in increasing bit order.
        // Charge aligned 32-bit words once, even across adjacent fields.
        if (profile && n) {
            check(pos/32>=last_word);
            unsigned until=(pos+n-1)/32;
            log.back().words+=until-pos/32+(pos/32!=last_word);
            last_word=until;
        }
        std::uint64_t value=0;
        for (unsigned i=0;i<n;++i,++pos)
            value=(value<<1)|((data[pos/8]>>(7-pos%8))&1);
        return value;
    }
    struct Row {
        unsigned from,slot,action,to;
        std::uint64_t ready;
    };
    Row next(unsigned& pos,unsigned index,unsigned source) {
        Row r;
        r.from=mode==3 ? source : read(pos,width);
        r.slot=read(pos,2);
        r.ready=read(pos,lead+1);
        r.action=read(pos,2);
        r.to=dag() ? read(pos,width) : index+1;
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
        check(int(lead)==expected && count<=512 && states>=1 && states<=count+1);
        check(dag() ? count>0 || mode==2 : states==count+1 && (count>0 || mode==3));
        for (unsigned v=states-1;v;v>>=1) ++width;
        state=dag() ? states-1 : 0;
        if (mode==3) {
            unsigned prev=0;
            for (unsigned s=0;s<entries();++s) {
                unsigned limit=read(pos,width);
                check(limit>=prev && limit>s && limit<=count);
                prev=limit;
            }
        }
        std::set<std::tuple<unsigned,unsigned,std::uint64_t>> keys;
        std::vector<bool> incoming(states),outgoing(states);
        incoming[state]=true;
        unsigned source=0;
        for (unsigned i=0;i<count;++i) {
            if (mode==3) while (i>=end(source)) ++source;
            Row r=next(pos,i,source);
            check(r.from<states && r.to<states && r.slot<3 && r.action<3 &&
                  (dag() ? r.from>r.to : r.from<r.to) &&
                  keys.emplace(r.from,r.slot,r.ready).second);
            incoming[r.to]=outgoing[r.from]=true;
        }
        for (unsigned i=0;i<states;++i)
            check(incoming[i] && (!dag() || !i || outgoing[i]));
        check((pos+7)/8==data.size() && read(pos,(8-pos%8)%8)==0);
    }
    void trace_accesses() { profile=true; }
    const auto& accesses() const { return log; }
    int fallback_offset() const { return fallback; }
    bool wait(int slot,const std::string& ready,bool eligible) override {
        if (profile) {
            log.emplace_back();
            last_word=0;
        }
        if (fallback>=0) return false;
        check(slot>=-1 && slot<=1 && ready.size()==lead+1);
        std::uint64_t bits=0;
        for (char ch:ready) {
            check(ch=='0' || ch=='1');
            bits=(bits<<1)|(ch-'0');
        }
        unsigned pos=32,first=0,limit=count;
        if (mode==3) {
            first=state ? end(state-1) : 0;
            limit=end(state);
            pos+=entries()*width+first*(lead+5);
        }
        for (unsigned i=first;i<limit;++i) {
            if (profile) ++log.back().rows;
            Row r=next(pos,i,state);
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
