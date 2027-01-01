#pragma once
#include "model.hpp"
#include <ostream>

namespace arrayscope {
// The producer holds K until acceptance or reset. The gate belongs
// to the receiver and observes only commit offers, never C beats.
struct CommitGate {
    bool armed = false;

    bool fire(bool slot, bool observed) const {
        return slot && (!observed || armed);
    }
    void sample(bool accepted, bool observed) {
        armed = observed && !accepted;
    }
    void cancel() { armed = false; }
};

// One bit per shared bus. While owed, the unaccepted input must
// remain valid, so arbitration needs no new input-valid path to C.
struct FairBus {
    bool owed = false;

    bool grant_write(bool read_slot, bool write_request) const {
        return write_request && !(owed && read_slot);
    }
    void advance(bool read_request, bool write_granted) {
        if (read_request) owed = write_granted;
    }
};
// Sample the same registers that execute signed products. Record once per
// committed clock, including idle memory phases and cancelled transfers.
class StreamPins {
    struct Frame {
        int generation;
        bool advance;
        std::vector<PE> cells;
    };
    std::vector<Frame> frames;
    bool advanced = false;
    std::vector<int> last_token;
    struct Route { int clock, offset, generation, tile, cell, completed, lane; };
    std::vector<Route> routes;
public:
    Mesh mesh;
    explicit StreamPins(const Config& cfg)
        : last_token(cfg.size*cfg.size,-1), mesh(cfg.size, Isolation::Hold, cfg.tap) {}

    struct Word {
        std::uint32_t value = 0;
        int generation = -1, tile = -1, cell = -1, completed = -1;
    };

    // Retirement snapshots the live PE registers in parallel. Each bank
    // supplies one 32-bit word per clock during subsequent collection.
    class OutputBanks {
        struct Read { int clock, index, bank, address, cell; };
    public:
        struct Response { Read request; Word data; };
    private:
        struct Delivery { int clock; Response response; };
        std::vector<Delivery> deliveries;
        std::vector<Read> reads;
        std::vector<Word> slots[2];
        int side = 0, width = 0;
        bool row_xor = false;

        int physical(int index) const { return index/width*side + index%width; }
        int bank(int cell) const {
            const int row = cell/side, col = cell%side;
            return (col ^ (row_xor ? row : 0)) & 1;
        }
    public:
        void begin(int d, int w, const std::string& layout) {
            side = d;
            width = w;
            // Stripe alternates banks in live word order. Linear uses
            // physical order. Only the parity of the stride matters.
            row_xor = layout=="xor" || (layout=="stripe" ? w%2 : d%2);
            // Adjacent physical cells share an address. A pair that
            // crosses a row is either full-width with opposing banks
            // or contains at least one inactive cell.
            for (int b=0; b<2; ++b) slots[b].assign((d*d+1-b)/2,Word{});
        }
        void put(int row, int col, const Word& word) {
            const int cell = row*side+col;
            auto& slot = slots[bank(cell)].at(cell/2);
            if (slot.cell!=-1) throw std::logic_error("bank address collision");
            slot = word;
        }
        bool conflict(int a, int b) const {
            return bank(physical(a))==bank(physical(b));
        }
        const Word& read(int index, int clock) {
            const int cell = physical(index), b = bank(cell), address = cell/2;
            const auto& word = slots[b].at(address);
            if (word.cell<0) throw std::logic_error("empty bank slot");
            reads.push_back({clock,index,b,address,word.cell});
            return word;
        }
        Response issue(int index, int clock) {
            const Word data = read(index,clock);
            return {reads.back(),data};
        }
        void deliver(const Response& response, int clock) {
            if (response.request.clock+1!=clock)
                throw std::logic_error("unexpected bank response time");
            deliveries.push_back({clock,response});
        }
        void report(std::ostream& out, bool registered) const {
            out << R"(,"bank_reads":[)";
            for (const auto& r : reads) {
                if (&r!=&reads.front()) out << ',';
                out << '[' << r.clock << ',' << r.index << ',' << r.bank << ','
                    << r.address << ',' << r.cell << ']';
            }
            out << ']';
            if (registered) report_returns(out);
        }
        void report_returns(std::ostream& out) const {
            out << R"(,"bank_returns":[)";
            for (const auto& d : deliveries) {
                if (&d!=&deliveries.front()) out << ',';
                const auto& q = d.response.request;
                const auto& w = d.response.data;
                out << '[' << d.clock << ',' << q.clock << ',' << w.generation << ','
                    << w.tile << ',' << q.index << ',' << q.bank << ',' << q.address
                    << ',' << w.cell << ',' << w.value << ']';
            }
            out << ']';
        }
    } banks;

    struct Collection {
        int clock, generation, tile, offset, buffered, first = -1, second = -1;
    };
    std::vector<Collection> collections;

    struct Occupancy {
        int clock, generation, tile, held_bytes, offset, buffered, outstanding;
        bool complete;
    };
    std::vector<Occupancy> occupancy;

    void report_occupancy(std::ostream& out) const {
        out << R"(,"pack_state":[)";
        for (const auto& s : occupancy) {
            if (&s!=&occupancy.front()) out << ',';
            out << '[' << s.clock << ',' << s.generation << ',' << s.tile << ','
                << s.held_bytes << ',' << s.offset << ',' << s.buffered << ','
                << s.outstanding << ',' << int(s.complete) << ']';
        }
        out << ']';
    }

    // A latched offer owns its bytes. With lookahead, this same window
    // can collect the following transfer until it is complete or reset.
    class WordWindow {
        std::vector<Word> words;
        // Copied payloads cross the edge. Unwinding write() on reset
        // drops these two response slots before either can be consumed.
        OutputBanks::Response pending[2]{};
        int count = 0;
    public:
        template<class Read>
        bool collect(int begin, int end, Collection& sample, Read read,
                     OutputBanks* banks, Config::BankTiming timing) {
            const bool returning = count!=0;
            for (int k=0; k<count; ++k) {
                banks->deliver(pending[k],sample.clock);
                words.push_back(pending[k].data);
            }
            count = 0;
            sample.buffered = int(words.size());
            int next = begin/4 + sample.buffered;
            const int stop = (end+3)/4;
            if (returning && timing==Config::BankTiming::Serial) return next==stop;
            for (int port=0; port<2 && next<stop; ++port,++next) {
                // Keep strict word order. A blocked second request
                // becomes the first request on the following clock.
                if (port && banks && banks->conflict(sample.first,next)) break;
                (port==0 ? sample.first : sample.second) = next;
                if (timing==Config::BankTiming::Direct) words.push_back(read(4*next));
                else pending[count++] = banks->issue(next,sample.clock);
            }
            return next==stop && count==0;
        }
        const Word& at(int start, int byte) const {
            return words.at(byte/4-start/4);
        }
        int buffered() const { return int(words.size()); }
        int outstanding() const { return count; }

        void release(int sent, bool reuse) {
            if (reuse && sent%4) {
                Word last = words.back();
                words.assign(1,last);
            } else {
                words.clear();
            }
        }
    };

    void report_collections(std::ostream& out) const {
        out << R"(,"collections":[)";
        for (const auto& s : collections) {
            if (&s!=&collections.front()) out << ',';
            out << '[' << s.clock << ',' << s.generation << ',' << s.tile << ','
                << s.offset << ',' << s.buffered << ',' << s.first << ',' << s.second << ']';
        }
        out << ']';
    }

    Word retire(const PE& pe, int generation, int tile) const {
        // Identify the actual register passed by Mesh, even if its value
        // happens to equal the sum at the intended destination.
        int cell = int(&pe - mesh.cells().data());
        return {std::uint32_t(pe.sum),generation,tile,cell,last_token.at(cell)};
    }

    int pack(const Word& word, int lane, int clock, int offset, bool trace) {
        if (trace)
            routes.push_back({clock,offset,word.generation,word.tile,word.cell,word.completed,lane});
        return (word.value >> (8*lane)) & 255u;
    }

    void report_routes(std::ostream& out) const {
        out << R"(,"routes":[)";
        for (const auto& r : routes) {
            if (&r!=&routes.front()) out << ',';
            out << '[' << r.clock << ',' << r.offset << ',' << r.generation << ','
                << r.tile << ',' << r.cell << ',' << r.completed << ',' << r.lane << ']';
        }
        out << ']';
    }

    void observe(bool advance) { advanced = advance; }

    void sample(int clock, int generation) {
        if (clock != int(frames.size())) throw std::logic_error("missing pin sample");
        if ((frames.size()+1)*mesh.cells().size() > 200000)
            throw std::invalid_argument("pin trace exceeds 200000 cell samples");
        // An isolated zero still consumes a token. Stalls can retain a
        // valid register for several clocks without consuming it again.
        if (advanced)
            for (int z=0; z<int(last_token.size()); ++z)
                if (mesh.cells()[z].east.q>=0) last_token[z]=clock;
        frames.push_back({generation,advanced,mesh.cells()});
        advanced = false;
    }

    void report(std::ostream& out) const {
        out << R"(,"pins":[)";
        for (const auto& frame : frames) {
            if (&frame != &frames.front()) out << ',';
            out << '[' << frame.generation << ',' << int(frame.advance);
            for (const auto& pe : frame.cells) {
                out << ",[" << int(pe.pins.left) << ',' << int(pe.pins.right)
                    << ',' << int(frame.advance && pe.pins.add) << ',' << int(pe.sum)
                    << ',' << pe.count << ',' << pe.east.q << ',' << pe.east.value
                    << ',' << pe.south.q << ',' << pe.south.value << ']';
            }
            out << ']';
        }
        out << ']';
    }
};
} // namespace arrayscope
