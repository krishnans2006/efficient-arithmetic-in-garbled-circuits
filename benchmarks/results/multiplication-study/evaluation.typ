== Communication for one multiplication

We measured the product of two $k$-bit words modulo $2^k$. The evaluator supplied
one operand through oblivious transfer (OT), and the garbler supplied the other.
The evaluator decoded one output word. We parsed the serialized garbled material,
checked that its five components accounted for every byte, and counted the OT
request and reply payloads separately. The parties shared the public circuit
description in advance. Each decoded result was checked against modular multiplication.

#figure(
  image("multiplication-material.svg", width: 100%),
  caption: [Serialized multiplication by word width. The left panel accounts for
    the garbled material and the right shows the measured input OT payload on its own
    scale. A KiB is 1,024 bytes.],
) <study-material>

Heath's prediction for multiplying two existing shorts is $4k - 1$ joined bits. The word-input circuit also constructs two shorts, each
requiring $2k - 1$ joined bits. Converting the result from a short to a word
requires zero joins. At eight bits, the standalone multiplication joins 31 bits,
while the complete circuit joins 61. Each joined bit contributes 16 bytes of
label difference at our 128-bit security parameter. The resulting 976 bytes
account for 7.3% of the 13,353-byte garbled material.

#figure(
  image("short-multiplication-join-width.svg", width: 90%),
  // caption: [Join width for multiplying two existing shorts. Points count the joined
  //   bits in each generated circuit. The dashed line shows Heath’s prediction
  //   $4k - 1$,
) <study-join-width>

Two implementation choices account for 8,335 bytes at width eight: one marker
per wire (4,239 bytes) and one output digest per possible word value (4,096
bytes). A further 2,042 bytes encode switch controls. Packing these controls
into consecutive bits would require 256 bytes, a projected saving of 1,786
bytes with the rest of the format held fixed. The measured complete payload
also includes 618,528 bytes of input OT.

== Reusing switch offsets during evaluation

Successive passes of the evaluator can encounter the same closed switch
multiple times. Once its control label is known, the offset derived from that
label, gate identifier, and width is deterministic. We evaluated the same
garbling twice with the same inputs, computing offsets on every request in one
run and retaining each distinct offset in a fresh per-evaluation cache in the
other. Both runs performed output decoding and received the exact active input
label that OT would deliver. The timer covered the evaluator call, with circuit
reconstruction and decoding. Garbling preceded the timing interval, and input-label delivery used a local lookup.

#figure(
  image("offset-reuse.svg", width: 100%),
  caption: [Paired evaluations with fresh garbling per pair. Points show medians and
    bars span the middle 50% of six timings per condition. Peak Python allocation
    for the cache was measured in a separate replay at each width.],
) <study-offset>

#let offsets = csv("offset-summary.csv", row-type: dictionary)
#let last = offsets.last()
#let seconds(ms) = str(calc.round(float(ms) / 1000, digits: 2))
#let speed = calc.round(float(last.median_paired_speedup), digits: 2)
#let memory = calc.round(float(last.cache_peak_bytes) / 1048576, digits: 2)
At eight bits, median evaluator time fell from #seconds(last.ordinary_ms) s to
#seconds(last.cached_ms) s. The median within-pair speedup was #speed times.
The cache held #last.entries distinct offsets in the allocation replay, with a
peak traced allocation of #memory MiB. The memory panel includes the cache
and the Python allocations needed to compute and insert its entries. The
evaluator's already-live arguments and the rest of the process are excluded.
This tradeoff affects local evaluation time without changing the garbled bytes.

== Conversion placement in a private dot product

To evaluate the weighted sum in our motivating application, we computed a dot
product modulo $2^k$ using two conversion schedules. In one, every multiplication
and addition returned a short. In the other, each multiplication produced a word,
the words were summed in a single affine constraint, and the final sum was
converted to a short once. Both schedules started with the same private word
inputs and decoded the result using the same short-to-word operation. We
verified every decoded result using real input OT. This tests Heath's delayed
conversion construction.

#figure(
  image("dot-material.svg", width: 100%),
  caption: [Garbled material for equivalent dot products at two word widths.
    Each point is an exact serialized length. Both schedules coincide for a
    single term. The two panels have independent vertical scales.],
) <study-dot>

#let dot = csv("dot-material.csv", row-type: dictionary)
#let at8 = dot.filter(r => r.width == "8")
#figure(
  table(
    columns: 4,
    align: (left, right, right, right),
    table.header([Terms], [OT bytes (both)], [Total bytes (each)], [Total bytes (once)]),
    ..at8
      .filter(r => r.conversion == "each")
      .map(r => {
        let other = at8.find(s => s.terms == r.terms and s.conversion == "final")
        (r.terms, r.ot_bytes, r.payload_bytes, other.payload_bytes)
      })
      .flatten(),
  ),
  caption: [Eight-bit protocol payload, including OT. Transport framing and the
    pre-shared public circuit description are excluded.],
)
For eight terms at eight bits, delaying the conversion saved 32,416 bytes of
garbled material (34.35%). Both circuits used the same 4,948,224-byte input OT
payload, so total communication fell by 0.64%. Moving the conversion reduces the
internal circuit cost, while input delivery limits the improvement visible to an
application using this word-input interface.
