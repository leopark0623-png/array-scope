#pragma once
#include "model.hpp"
#include "address_watch.hpp"

namespace arrayscope {

// One producer, ordered beats, one pending matrix. A snapshot can only
// observe the last complete bank. Generation numbers never wrap or repeat.
class OutputSink {
    struct Bank {
        int generation = -1, rows = 0, cols = 0;
        std::vector<std::uint8_t> data;
    };
    Bank published, pending;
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

    void begin(int generation, int rows, int cols, const std::vector<Tile>& tiles) {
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
        published = std::exchange(pending,Bank{});
        count = 0;
    }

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
