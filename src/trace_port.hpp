#pragma once
#include <algorithm>
#include <array>
#include <cstdint>
#include <stdexcept>
#include <string>
#include <vector>

namespace trace_port {
using Word = std::uint32_t;
using Sample = std::array<std::int64_t,18>;

inline Word pack(Word m, Word k, Word n, Word d, bool last) {
    return m | (k<<5) | (n<<18) | (d<<23) | (Word(last)<<31);
}

class Reader {
    struct Request {
        int seq=-1, due=0;
        bool killed=false;
        unsigned remaining=0; // Seven post-cancellation edges, once per request.
    };
    struct Slot { int seq=-1; Word data=0; };
    const int capacity,depth;
    const std::string policy,mode,recovery;
    const int guard_until,allow_edge;
    int waits=0;
    // Cancelled reads still own a physical ID until their reply arrives.
    // Extra IDs do not increase the live response reservation limit.
    std::vector<Request> tags;
    bool idle_tags() const {
        return std::all_of(tags.begin(),tags.end(),[](const Request& r) { return r.seq<0; });
    }
    std::vector<Slot> slots,cells;
    int written=0,sent=0,next=0,buffered=0,frontier=0;
public:
    Reader(int words,int responses,const std::string& release,const std::string& admission,
           int ids=2,const std::string& guard="eager",int until=-1,int allow=-1)
        : capacity(words),depth(responses),policy(release),mode(admission),recovery(guard),
          guard_until(until),allow_edge(allow),tags(ids),slots(depth),cells(capacity) {
        if (guard!="eager" && guard!="head" && guard!="spare" && guard!="cooldown")
            throw std::invalid_argument("expected eager, head, spare or cooldown recovery");
    }

    int recovery_waits() const { return waits; }

    int appended() const { return written; }
    int candidate() const { return next; }
    bool drained() const {
        return written==sent && idle_tags();
    }

    // A nonzero word offers one record. The caller retains it until append.
    // Latencies refer to candidate() before this edge. Reset suppresses issue.
    Sample step(int t,bool reset,bool ready,Word input,int delay,int retry,bool keep_head=false) {
        int grant=-1,reply=-1,free_ids=0;
        for (int j=0;j<int(tags.size());++j) {
            if (tags[j].seq<0) {
                ++free_ids;
                if (grant<0) grant=j;
            } else if (tags[j].due<=t && (reply<0 || tags[j].due<tags[reply].due))
                reply=j;
        }
        const bool idle=idle_tags();
        // Sample the old counters before decrementing. A reset on an
        // already cancelled request consumes time and never renews it.
        bool recent=false;
        for (int j=0;j<int(tags.size());++j) if (tags[j].remaining) {
            if (j!=reply) recent=true;
            --tags[j].remaining;
        }
        if (reset) {
            for (auto& tag:tags) if (tag.seq>=0 && !tag.killed) {
                tag.killed=true;
                if (recovery=="cooldown") tag.remaining=7;
            }
            // A live sink owns the registered head even before its first
            // handshake. Younger words and same-edge replies cannot survive.
            buffered=0;
            for (auto& s:slots) {
                if (keep_head && s.seq==sent) ++buffered;
                else s=Slot{};
            }
            next=sent+buffered;
        }
        // Sample the registered head before consuming this edge's reply.
        int offer=-1;
        Word word=0;
        for (auto& slot:slots) if (slot.seq==sent) {
            offer=sent;
            word=slot.data;
            if (ready) {
                slot=Slot{};
                ++sent;
                --buffered;
            }
            break;
        }
        int returned=-1,stale=0,overflow=0;
        Slot observed;
        bool alias=false;
        if (reply>=0) {
            auto& req=tags[reply];
            returned=req.seq;
            stale=req.killed;
            // Read before write. A killed request still occupies the response port.
            observed=cells[returned%capacity];
            alias=!stale && observed.seq!=returned;
            if (alias && policy!="early") throw std::logic_error("live ring alias");
            if (!stale) {
                if (buffered==depth) overflow=1;
                else {
                    for (auto& slot:slots) if (slot.seq<0) {
                        slot={returned,observed.data};
                        ++buffered;
                        break;
                    }
                }
            }
            req=Request{};
        }
        int append=-1,blocked=0;
        if (input!=0) {
            // A reader reset cannot undo a delivery. Issue alone is reversible.
            const int released=policy=="early" ? next : sent;
            const int address=written%capacity;
            if (written-released>=capacity) blocked=1;
            else if (policy=="pin") {
                for (const auto& tag:tags)
                    if (tag.seq>=0 && tag.seq%capacity==address) blocked=2;
            }
            if (!blocked) {
                append=written;
                cells[address]={written,input};
                ++written;
            }
        }
        // Only the negative control forgets requests that have not returned yet.
        int issue=-1;
        const int claimed=mode=="blind" ? buffered : next-sent;
        if (!reset && !overflow && grant>=0 && claimed<depth &&
            (mode!="serial" || idle) && next<written) {
            // A cancelled reply stops exerting pressure when it returns.
            // Its physical ID cannot be reassigned until the next edge.
            const bool guarded=t!=allow_edge && (guard_until<0 || t<guard_until);
            const bool pressure=recovery=="cooldown" ? recent :
                std::any_of(tags.begin(),tags.end(),[](const Request& r) { return r.killed; });
            const bool defer=guarded && next!=sent && recovery!="eager" &&
                (recovery=="head" || free_ids==1) && pressure;
            if (defer) ++waits;
            else {
                issue=next++;
                const int latency=issue<frontier ? retry : delay;
                if (issue==frontier) ++frontier;
                tags[grant]={issue,t+latency,false};
            }
        }
        if (overflow && mode!="blind") throw std::logic_error("reservation failed");
        return {reset,issue,issue<0?-1:grant,returned,reply,stale,offer,word,sent,
                buffered,next-sent,overflow,append,written,observed.seq,observed.data,
                alias,blocked};
    }
};
} // namespace trace_port
