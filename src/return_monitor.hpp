#pragma once

namespace arrayscope {

// Two data bits. Clock and reset are framing signals. The slot is
// meaningful only at transfer, since a held offer cannot change owner.
// Odd parity means transfer. A single data-bit flip changes the count.
enum class ReturnBeat : unsigned char { idle=0, take0=1, take1=2, held=3 };

struct ReturnMonitor {
    virtual ~ReturnMonitor() = default;
    virtual void edge(int clock, bool reset, ReturnBeat beat) = 0;
};

}
