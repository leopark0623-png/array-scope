#pragma once
#include "two_clients.hpp"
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
    friend struct JitterSearch;
    struct Request {
        int seq=-1, due=0;
        int issued=0, latency=0;
        bool killed=false;
        unsigned remaining=0; // Seven post-cancellation edges, once per request.
    };
    struct Slot { int seq=-1; Word data=0; };
    const int capacity,depth;
    const std::string policy,mode,recovery;
    const int guard_until,allow_edge;
    const bool keep_slots;
    int waits=0;
    // Cancelled reads still own a physical ID until their reply arrives.
    // Extra IDs do not increase the live response reservation limit.
    std::vector<Request> tags;
    TwoClients ports;
    const std::string requests,returns;
    std::array<int,5> sample{};
    // Queued requests occupy their original tags. An issue may bypass an
    // empty queue. A reset cannot retract a stalled physical transaction.
    void serve(int t,int waiting) {
        int front=-1,queued=0;
        for (int j=0;j<int(tags.size());++j) {
            const auto& r=tags[j];
            if (r.seq<0 || r.due>=0) continue;
            ++queued;
            if (front<0 || r.issued<tags[front].issued) front=j;
        }
        bool fire=ports.launch(t,requests[t%requests.size()]=='1',front>=0);
        sample={front,front<0 ? -1 : tags[front].seq,int(fire),queued,waiting};
        if (fire) tags[front].due=t+tags[front].latency;
    }
    bool idle_tags() const {
        return std::all_of(tags.begin(),tags.end(),[](const Request& r) { return r.seq<0; });
    }
    std::vector<Slot> slots,cells;
    int written=0,sent=0,next=0,buffered=0,frontier=0;
public:
    Reader(int words,int responses,const std::string& release,const std::string& admission,
           int ids=2,const std::string& guard="eager",int until=-1,int allow=-1,bool retain=false,
           const std::string& req="1",const std::string& ret="1",const PeerConfig& peer={})
        : capacity(words),depth(responses),policy(release),mode(admission),recovery(guard),
          guard_until(until),allow_edge(allow),keep_slots(retain),tags(ids),ports(peer),requests(req),returns(ret),
          slots(depth),cells(capacity) {
        for (const auto* m:{&requests,&returns})
            if (m->size()>32 || m->find('1')==m->npos || m->find_first_not_of("01")!=m->npos)
                throw std::invalid_argument("invalid service mask");
        if (retain && (depth!=2 || policy!="commit" || mode!="reserve"))
            throw std::invalid_argument("retention requires two reserved slots and commit release");
        if (guard!="eager" && guard!="head" && guard!="spare" && guard!="cooldown")
            throw std::invalid_argument("expected eager, head, spare or cooldown recovery");
    }

    const std::array<int,5>& service() const { return sample; }
    auto peer_storage() const { return ports.storage_sample(); }
    const auto& peer_sink() const { return ports.sink_sample(); }
#ifdef ARRAYSCOPE_SINK_PROBE
    bool peer_ready_sample() const { return ports.ready_sample(); }
#endif
    const std::array<int,4>& peer_sample() const { return ports.sample(); }
    int recovery_waits() const { return waits; }

    // Sample after step(), including grants and returns on the reset edge.
    // A spare tag alone is insufficient if an old request still needs a grant.
    int retry_hint() const {
        bool spare=false;
        for (const auto& tag:tags) {
            if (tag.seq<0) spare=true;
            else if (tag.due<0) return int(ports.replies_complete());
        }
        return 2*int(spare)+int(ports.replies_complete());
    }

    int appended() const { return written; }
    int candidate() const {
        // next-sent counts credits. With two slots the only possible gap
        // is a retained second word whose older request was cancelled.
        if (keep_slots && next==sent+1 && buffered==1)
            for (const auto& s:slots) if (s.seq==sent+1) return sent;
        return next;
    }
    bool drained() const {
        return written==sent && idle_tags() && ports.done();
    }

    // A nonzero word offers one record. The caller retains it until append.
    // Latencies refer to candidate() before this edge. Reset suppresses issue.
    Sample step(int t,bool reset,bool ready,Word input,int delay,int retry,bool keep_head=false,
                bool peer_ready=true) {
        int grant=-1,reply=-1,free_ids=0,waiting=0;
        for (int j=0;j<int(tags.size());++j) {
            if (tags[j].seq<0) {
                ++free_ids;
                if (grant<0) grant=j;
            } else if (tags[j].due>=0 && tags[j].due<=t) {
                ++waiting;
                if (reply<0 || tags[j].due<tags[reply].due) reply=j;
            }
        }
        if (!ports.retire(t,returns[t%returns.size()]=='1',reply>=0,peer_ready)) reply=-1;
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
            // handshake. Optional retention also protects the second slot.
            // A reply arriving on this edge still belongs to the old epoch.
            buffered=0;
            for (auto& s:slots) {
                if ((keep_head && s.seq==sent) || (keep_slots && s.seq>=0)) ++buffered;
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
        const int target=candidate();
        const int claimed=mode=="blind" ? buffered : next-sent;
        if (!reset && !overflow && grant>=0 && claimed<depth &&
            (mode!="serial" || idle) && target<written) {
            // A cancelled reply stops exerting pressure when it returns.
            // Its physical ID cannot be reassigned until the next edge.
            const bool guarded=t!=allow_edge && (guard_until<0 || t<guard_until);
            const bool pressure=recovery=="cooldown" ? recent :
                std::any_of(tags.begin(),tags.end(),[](const Request& r) { return r.killed; });
            const bool defer=guarded && target!=sent && recovery!="eager" &&
                (recovery=="head" || free_ids==1) && pressure;
            if (defer) ++waits;
            else {
                issue=target;
                ++next;
                const int latency=issue<frontier ? retry : delay;
                if (issue==frontier) ++frontier;
                tags[grant]={issue,-1,t,latency};
            }
        }
        serve(t,waiting);
        if (overflow && mode!="blind") throw std::logic_error("reservation failed");
        return {reset,issue,issue<0?-1:grant,returned,reply,stale,offer,word,sent,
                buffered,next-sent,overflow,append,written,observed.seq,observed.data,
                alias,blocked};
    }
};
} // namespace trace_port
