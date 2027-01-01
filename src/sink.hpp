#pragma once
#include "model.hpp"
#include "address_watch.hpp"

namespace arrayscope {

#ifdef ARRAYSCOPE_STREAM_PINS
// The output arbiter has no data-path state. Query it after the input
// arbiter, then sample only the final store grant on the clock edge.
struct OutputGrant {
    bool reader_owed = false;

    bool grant_store(bool reader_eligible) const {
        return !(reader_owed && reader_eligible);
    }
    bool read(bool eligible, bool stored, const Config& cfg) {
        const bool ready = eligible && (!stored || cfg.output_port==Config::OutputPort::Dedicated);
        // A loss protects exactly the next eligible reader slot, even
        // across idle clocks, tile boundaries and a change of generation.
        if (eligible && cfg.output_port==Config::OutputPort::Fair) reader_owed = stored;
        return ready;
    }
};
#endif

// One producer, ordered beats, one pending matrix. A snapshot can only
// observe the last complete bank. Generation numbers never wrap or repeat.
class OutputSink {
    struct Bank {
        int generation = -1, rows = 0, cols = 0;
        std::vector<std::uint8_t> data;
    };
    Bank published, pending;
#ifdef ARRAYSCOPE_STREAM_PINS
    // Only one displaced bank can be pinned by the single reader.
    // With three banks it can coexist with both published and pending.
    Bank retired;
    int owner = -1, read_offset = 0, read_rows = 0, read_cols = 0;
    bool finished = false;
    OutputGrant output;
    struct Conflict { int clock; bool write_won; };
    std::vector<Conflict> conflicts;
    struct ReadBeat {
        int clock, source, visible, offset;
        bool ready;
        int held_bytes;
        std::vector<int> words;
    };
    std::vector<ReadBeat> reads;
#endif
    std::vector<Tile> route;
    int last = -1, tile = 0, offset = 0, count = 0;

    void check(int generation) const {
        if (generation < 0 || generation != pending.generation)
            throw std::logic_error("inactive output generation");
    }
public:
    // Passive simulation observation, never a consumer-visible snapshot.
#ifdef ARRAYSCOPE_STREAM_PINS
    // Shadow the data selection at the sink. The clock denotes acceptance,
    // even if the offered beat was held for several cycles.
    struct Source { int generation, clock, tile, offset; };
    struct TaggedByte { Source source; int value; };
    struct Store { int clock, address, value; Source source; };
#else
    struct Store { int clock, address, value; };
#endif
    int visible() const { return published.generation; }
    int visible_bytes() const { return int(published.data.size()); }
    int reserved_bytes() const { return int(pending.data.size()); }
    int buffered() const { return count; }

#ifdef ARRAYSCOPE_STREAM_PINS
    int held_bytes() const { return int(retired.data.size()); }
    void begin(int generation, int rows, int cols, const std::vector<Tile>& tiles,
               bool spare = false) {
        if (!spare && retired.generation>=0)
            throw std::logic_error("old output bank still in use");
#else
    void begin(int generation, int rows, int cols, const std::vector<Tile>& tiles) {
#endif
        if (pending.generation >= 0 || generation <= last ||
            rows < 1 || rows > 128 || cols < 1 || cols > 128)
            throw std::logic_error("invalid output transaction");
        // Fail before accepting writes if a route aliases or skips words.
        std::vector<bool> seen(rows*cols);
        for (const auto& t : tiles) {
            if (t.i < 0 || t.j < 0 || t.h < 1 || t.w < 1 ||
                t.h > rows || t.w > cols || t.i > rows-t.h || t.j > cols-t.w)
                throw std::logic_error("invalid output tile");
            for (int r=0; r<t.h; ++r)
                for (int c=0; c<t.w; ++c) {
                    int z = (t.i+r)*cols+t.j+c;
                    if (seen[z]) throw std::logic_error("overlapping output tiles");
                    seen[z] = true;
                }
        }
        if (std::find(seen.begin(),seen.end(),false) != seen.end())
            throw std::logic_error("incomplete output route");
        route = tiles;
        pending = {generation,rows,cols,std::vector<std::uint8_t>(4*rows*cols)};
        last = generation;
        tile = offset = count = 0;
    }

    void accept(int generation, int id, int start, const std::vector<int>& bytes,
                std::vector<Store>* audit = nullptr, int clock = 0,
                AddressWatch* watch = nullptr) {
        check(generation);
        if (tile >= int(route.size()) || id != tile || start != offset || bytes.empty())
            throw std::logic_error("unexpected output beat");
        const auto& t = route[tile];
        const int length = 4*t.h*t.w;
        if (bytes.size() > std::size_t(length-offset) ||
            std::any_of(bytes.begin(),bytes.end(),[](int b){return b<0 || b>255;}))
            throw std::logic_error("invalid output bytes");
        for (int x : bytes) {
            const int word = offset/4;
            const int addr = (t.i+word/t.w)*pending.cols + t.j+word%t.w;
            const int index = 4*addr+offset%4;
            auto& destination = pending.data.at(index);
#ifdef ARRAYSCOPE_STREAM_PINS
            const TaggedByte selected{{generation,clock,id,offset},x};
            destination = std::uint8_t(selected.value);
#else
            destination = std::uint8_t(x);
#endif
            if (watch || audit) {
                const int actual = int(&destination - pending.data.data());
                if (watch) watch->observe(clock,offset==start,actual,int(bytes.size()));
#ifdef ARRAYSCOPE_STREAM_PINS
                if (audit) audit->push_back({clock,actual,destination,selected.source});
#else
                if (audit) audit->push_back({clock,actual,destination});
#endif
            }
            ++offset;
            ++count;
        }
        if (offset == length) { ++tile; offset = 0; }
    }

    int abort(int generation) {
        check(generation);
        pending = Bank{};
        return std::exchange(count,0);
    }

    void commit(int generation) {
        check(generation);
        if (tile != int(route.size()) || count != int(pending.data.size()))
            throw std::logic_error("premature output commit");
#ifdef ARRAYSCOPE_STREAM_PINS
        if (owner>=0 && !finished) {
            if (owner==visible() && retired.generation<0)
                retired = std::move(published);
            else if (owner!=retired.generation)
                throw std::logic_error("invalid output bank handoff");
        }
#endif
        published = std::exchange(pending,Bank{});
        count = 0;
    }

#ifdef ARRAYSCOPE_STREAM_PINS
    // Called only for a store that already won the producer bus.
    // A held C offer without a grant cannot occupy the output port.
    bool grant_store(int clock, const Config& cfg) {
        const bool eligible = !finished && clock>=cfg.reader_start && visible()>=0 &&
                              cfg.reader_ready[clock%cfg.reader_ready.size()]=='1';
        const bool win = output.grant_store(eligible);
        if (eligible && cfg.output_port!=Config::OutputPort::Dedicated)
            conflicts.push_back({clock,win});
        return win;
    }

    // One response per clock, after any commit. Bind at first VALID,
    // even when the consumer is stalled. Producer reset affects only writes.
    void read_edge(int clock, const Config& cfg, bool stored = false) {
        if (finished || clock<cfg.reader_start || visible()<0) return;
        if (reads.size()>=100000)
            throw std::invalid_argument("reader trace exceeds 100000 offers");
        if (owner<0) {
            owner = visible();
            read_rows = published.rows;
            read_cols = published.cols;
        }
        const auto& source = owner==visible() ? published : retired;
        const bool eligible = cfg.reader_ready[clock%cfg.reader_ready.size()]=='1';
        const bool ready = output.read(eligible,stored,cfg);
        ReadBeat beat{clock,source.generation,visible(),read_offset,ready,0,{}};
        int end = std::min(read_offset+cfg.reader_width,read_rows*read_cols);
        for (int i=read_offset;i<end;++i) {
            const int row=i/read_cols, col=i%read_cols;
            if (row>=source.rows || col>=source.cols)
                throw std::logic_error("reader coordinate outside selected bank");
            const int base = 4*(row*source.cols+col);
            std::int64_t word = 0;
            for (int lane=0;lane<4;++lane)
                word += std::int64_t(source.data.at(base+lane)) << (8*lane);
            if (word >= (1LL<<31)) word -= (1LL<<32);
            beat.words.push_back(int(word));
        }
        if (ready) {
            read_offset = end;
            if (end==read_rows*read_cols) {
                finished = true;
                retired = Bank{};
            }
        }
        beat.held_bytes = int(retired.data.size());
        reads.push_back(std::move(beat));
    }

    const auto& reader_samples() const { return reads; }

    void drain_reader(int clock, const Config& cfg) {
        if (owner<0) throw std::invalid_argument("reader starts after producer completion");
        while (!finished) read_edge(clock++,cfg);
    }

    template<class Out>
    void report_reader(Out& out, const Config& cfg) const {
        out << R"(,"reader":{"owner":)" << owner << R"(,"rows":)" << read_rows
            << R"(,"cols":)" << read_cols << R"(,"beats":[)";
        for (const auto& b : reads) {
            if (&b!=&reads.front()) out << ',';
            out << '[' << b.clock << ',' << b.source << ',' << b.visible << ','
                << b.offset << ',' << b.ready << ',' << b.held_bytes << ",[";
            for (std::size_t i=0;i<b.words.size();++i)
                out << (i ? "," : "") << b.words[i];
            out << "]]";
        }
        out << ']';
        if (cfg.output_port!=Config::OutputPort::Dedicated) {
            const char* policy = cfg.output_port==Config::OutputPort::Fair ? "fair" : "write";
            out << R"(,"port":")" << policy << R"(","mask":")" << cfg.reader_ready
                << R"(","conflicts":[)";
            for (const auto& c : conflicts) {
                if (&c!=&conflicts.front()) out << ',';
                out << '[' << c.clock << ',' << c.write_won << ']';
            }
            out << ']';
        }
        out << '}';
    }
#endif

    Matrix snapshot() const {
        const auto& b = published;
        Matrix out(b.rows,std::vector<int>(b.cols));
        for (int r=0; r<b.rows; ++r)
            for (int c=0; c<b.cols; ++c) {
                std::int64_t v = 0;
                for (int j=3; j>=0; --j) v = 256*v+b.data[4*(r*b.cols+c)+j];
                if (v >= (1LL<<31)) v -= (1LL<<32);
                out[r][c] = int(v);
            }
        return out;
    }
};
} // namespace arrayscope
