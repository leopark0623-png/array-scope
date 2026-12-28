#pragma once
#include "trace_port.hpp"
#include <iostream>

namespace trace_port {
// A full trace path gates the entire split-K domain at installation.
// Reader clocks, including cancelled returns, continue during the hold.
class Coupled {
    Reader reader;
    const bool record_service,record_peer,record_sink,record_storage;
    std::vector<std::array<std::int64_t,3>> storage;
    std::vector<std::array<std::int64_t,5>> sinks;
    std::vector<std::array<int,4>> peers;
#ifdef ARRAYSCOPE_SINK_PROBE
    int gray=0;
    std::vector<std::array<std::int64_t,4>> probe;
#endif
    std::vector<std::array<int,5>> service;
    const bool elastic,report_waits,keep_head,keep_slots;
    const int delay,retry,bits;
#ifdef ARRAYSCOPE_RETRY_HINTS
    std::vector<int> hints;
#endif
    int offset=0;
    // Observation only. The response slot retains the entire offered word.
    struct Beat { int index; Word data; bool last,fire; };
    std::vector<Beat> beats;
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
        if (reset && !keep_head) offset=0;
        const bool accept=ready[t%ready.size()]=='1';
        const bool final_part=!bits || offset+bits==32;
        auto row=reader.step(t,reset,accept && final_part,
                             pending ? pending : offer,delay,retry,keep_head);
#ifdef ARRAYSCOPE_RETRY_HINTS
        if (reset) hints.push_back(reader.retry_hint());
#endif
        if (record_storage) storage.push_back(reader.peer_storage());
        if (record_sink) sinks.push_back(reader.peer_sink());
#ifdef ARRAYSCOPE_SINK_PROBE
        // Clock the source marker even on idle, held and reader-reset edges.
        if (record_sink) {
            const auto& h=reader.peer_sink();
            probe.push_back({h[0]>=0,reader.peer_ready_sample(),h[1],gray});
            gray=((gray & 1)<<1) | (1-(gray>>1));
        }
#endif
        if (record_peer) peers.push_back(reader.peer_sample());
        if (record_service) service.push_back(reader.service());
        if (bits) {
            const bool valid=row[6]>=0;
            const Word part=(Word(row[7])>>offset) & (UINT32_MAX>>(32-bits));
            beats.push_back({valid ? offset/bits : -1,part,valid && final_part,valid && accept});
            if (valid && accept) offset=final_part ? 0 : offset+bits;
        }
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
            const std::vector<int>& reset_edges,int ids=2,const std::string& guard="eager",int until=-1,int allow=-1,int width=0,bool keep=false,bool retain=false,
            const std::string& req="",const std::string& ret="",const PeerConfig& peer={})
        : reader(words,2,"commit","reserve",ids,guard,until,allow,retain,
                 req.empty() ? "1" : req,ret.empty() ? "1" : ret,peer),
          record_service(!req.empty()),record_peer(peer.count>0),
          record_sink(!peer.ready.empty()),record_storage(peer.output_buffer),elastic(stage),
          report_waits(guard!="eager"),keep_head(keep),keep_slots(retain),delay(first),
          retry(again),bits(width),ready(mask),resets(reset_edges) {
        if (req.empty()!=ret.empty()) throw std::invalid_argument("need two service masks");
        if (record_peer && !record_service) throw std::invalid_argument("peer requires service");
        if (retain && !keep) throw std::invalid_argument("--keep-slots requires --keep-head");
        if (keep && !bits) throw std::invalid_argument("--keep-head requires --sink-bits");
        if (bits && bits!=8 && bits!=16 && bits!=32)
            throw std::invalid_argument("expected 8, 16 or 32 sink bits");
    }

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
#ifdef ARRAYSCOPE_RETRY_HINTS
        std::cout << ",\"retry_hints\":[";
        for (std::size_t i=0;i<hints.size();++i)
            std::cout << (i ? "," : "") << hints[i];
        std::cout << ']';
#endif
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
        if (record_service) {
            std::cout << ",\"service\":[";
            bool sep=false;
            for (const auto& row:service) {
                if (sep) std::cout << ',';
                sep=true;
                std::cout << '[' << row[0];
                for (int i=1;i<5;++i) std::cout << ',' << row[i];
                std::cout << ']';
            }
            std::cout << ']';
        }
        if (record_storage) {
            std::cout << ",\"peer_storage\":[";
            bool sep=false;
            for (const auto& r:storage) {
                if (sep) std::cout << ',';
                sep=true;
                std::cout << '[' << r[0] << ',' << r[1] << ',' << r[2] << ']';
            }
            std::cout << ']';
        }
        if (record_sink) {
            std::cout << ",\"peer_sink\":[";
            bool sep=false;
            for (const auto& r:sinks) {
                if (sep) std::cout << ',';
                sep=true;
                std::cout << '[' << r[0] << ',' << r[1] << ',' << r[2] << ','
                          << r[3] << ',' << r[4] << ']';
            }
            std::cout << ']';
        }
#ifdef ARRAYSCOPE_SINK_PROBE
        if (record_sink) {
            std::cout << ",\"sink_probe\":[";
            bool sep=false;
            for (const auto& r:probe) {
                if (sep) std::cout << ',';
                sep=true;
                std::cout << '[' << r[0] << ',' << r[1] << ',' << r[2] << ',' << r[3] << ']';
            }
            std::cout << ']';
        }
#endif
        if (record_peer) {
            std::cout << ",\"peer\":[";
            bool sep=false;
            for (const auto& r:peers) {
                if (sep) std::cout << ',';
                sep=true;
                std::cout << '[' << r[0] << ',' << r[1] << ',' << r[2] << ',' << r[3] << ']';
            }
            std::cout << ']';
        }
        if (keep_slots) std::cout << ",\"keep_slots\":true";
        if (keep_head) std::cout << ",\"keep_head\":true";
        if (bits) {
            std::cout << ",\"sink_bits\":" << bits << ",\"beats\":[";
            bool separator=false;
            for (const auto& b:beats) {
                if (separator) std::cout << ',';
                separator=true;
                std::cout << '[' << b.index << ',' << b.data << ',' << b.last << ',' << b.fire << ']';
            }
            std::cout << ']';
        }
    }
};
} // namespace trace_port
