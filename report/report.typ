#import "template.typ": bigeq, template
#import "@preview/simple-plot:0.3.0": plot, scatter
#import "@preview/cetz:0.3.4": draw
#import "@preview/circuiteria:0.2.1": circuit, element, gates, wire

#show: template.with(
  title: [Efficient Arithmetic in Garbled Circuits: \ An Implementation],
  author: "Krishnan Shankar, Joseph Jiang",
  date: datetime(month: 12, day: 9, year: 2026),
  abstract: [
    Multiplying two private integers in a garbled boolean circuit requires communication for the AND gates that form and combine partial products.
    David Heath’s 2024 construction takes a different approach to short integers. It represents arithmetic as a system of constraints and
    measures the cost of multiplication by the total width of its join gates. We implemented the short-integer construction in Python, including a
    constraint solver, garbler, and evaluator. For every operand width $k$ from 2 through 8 bits, our multiplier matched Heath’s prediction of
    $4k - 1$ joined bits. We also measured how the choice of representation affects a computation built from several multiplications. For a dot
    product of eight pairs of 8-bit operands, accumulating the products as arithmetic words and converting only the final sum to a short reduced
    the serialized garbled material by 34.35%. Total protocol communication fell by only 0.64% because delivering the evaluator’s private inputs
    through oblivious transfer accounted for most of the bytes exchanged.
  ],
)

= Introduction

The cost of multiplying two private integers depends on how the multiplication is represented. In a boolean circuit, schoolbook multiplication forms partial products with AND gates and sums them. Free-XOR allows the evaluator to compute XOR gates locally @ICALP:KolSch08, and half-gates reduce the communication for each AND gate to two ciphertexts @EC:ZahRosEva15. Even with these improvements, a schoolbook multiplier for two $k$-bit integers requires a quadratic number of bitwise partial products. Karatsuba's algorithm improves this to roughly $O(k^(1.585))$ gates.

Heath represents integers using arithmetic labels and constructs multiplication as a system of constraints on those labels @EC:Heath24. We implement his construction for short integers in Python, including a constraint solver, garbler, and evaluator. We also benchmark our implementation to check the paper's predicted join width and compare the time spent in each stage.

== Motivation

Suppose a bank wishes to compute a risk factor $s$ for every customer. The
bank holds model weights $w_i$ and an offset $b$, and the customer holds financial metrics
$m_i$.

$ s = sum_(i=1)^n w_i m_i + b $

The bank wishes to learn the score while keeping its weights private, and
the customer wishes to disclose only what the score itself reveals about
their financial metrics. Secure two-party computation is therefore an
effective solution.

Each term $w_i m_i$ multiplies a private bank weight by a private
customer metric. Computing one score requires $n$ such multiplications,
so reducing the garbled material needed for each multiplication saves bits
across all $n$ terms.

In this report, we measure *efficiency* by the amount
of garbled material necessary to represent an arithmetic operation. For a conventional
boolean multiplier, AND gates can contribute significantly to the cost, as
shown earlier.

In this paper, Heath proposes a much more efficient construction to represent
arithmetic operations. Given a fixed security parameter $lambda$, he shows that the
garbled material for multiplying two $k$-bit short integers grows linearly with $k$ @EC:Heath24.

== History

This field includes a foundational set of papers, such as Yao's original proposal of garbled circuits @FOCS:Yao86. The initial paper created a structure for two parties to evaluate a function with private inputs.

Then, Kolesnikov and Schneider showed that choosing related wire labels lets the evaluator compute a bitwise XOR gate locally @ICALP:KolSch08. Zahur, Rosulek, and Evans later showed how to garble an AND gate with two ciphertexts while retaining Free-XOR @EC:ZahRosEva15.

Building upon Free-XOR, Ball, Malkin, and Rosulek showed that choosing labels with a specific arithmetic structure can support integer addition and certain other arithmetic operations, such as multiplication by a public constant, without additional garbled material @CCS:BalMalRos16.

In 2021, Heath and Kolesnikov demonstrated that changing the representation of a value can reduce the communication cost when garbling. Their construction used a one-hot garbling, where a value $v$ can be converted into a one-hot vector. Their paper showed that using this technique, an evaluator could learn a value masked by the garbler and use the masked intermediate value to build a garbled one-hot outer product @CCS:HeaKol21.

In 2024, Heath used switch systems to connect this technique with arithmetic wire labels, allowing the circuit to convert between an integer and its one-hot representation @EC:Heath24.

== Applications

=== Private Inner Products

The bank’s risk score is the inner product of its private weights and the customer’s private metrics, plus an offset. Heath shows that the circuit can sum the products before converting the result back to the representation used for multiplication. This requires only one conversion for the entire sum, saving the cost of converting each intermediate product @EC:Heath24.

=== Private Neural Network Inference

Other practical uses include private neural network inference, such as when sensitive data is used to make a prediction through a cloud service provider. Sander et al. implement distributed private convolutional neural network inference utilizing arithmetic garbled circuits, as much of the computation consists of arithmetic operations @TCHES:SBBE25. A convolution in a CNN computes many weighted sums, so efficient arithmetic garbling is of particular interest.

=== Private Biometric Matching

ABY2.0 uses secure two-party computation for biometric matching and returns the minimum squared Euclidean distance between an input vector and a database of samples. The distance calculation is just a sum of squared differences between corresponding entries of the feature vectors, which lends itself handily to efficient arithmetic garbling @USENIX:PSSY21.

= Preliminaries

== boolean Circuits

boolean circuits are a model of computation that represents arbitrary functions of inputs using boolean logic gates. More specifically, the circuit forms a directed acyclic graph (DAG) in which each node is a gate and each edge is a wire---this ensures that the circuit has no cycles. The circuit is evaluated by assigning boolean values to the input wires and propagating those values through the gates to compute the output(s).

In the context of garbled circuits (described later in @gc), the focus is typically on boolean circuits that only use AND, XOR, and NOT gates. These gates are sufficient to represent any boolean function (they are functionally complete). Additionally, circuit complexity is often measured by the number of AND gates, since XOR and NOT gates are considered "free" in the context of garbled circuits (see @free_xor).

=== Arithmetic Operations in boolean Circuits

Often, the inputs and outputs of a circuit are not just single bits, but rather multibit integers. Additionally, the goal may be to perform arithmetic operations on these integers, such as addition or multiplication, instead of boolean operations on individual bits. Such operations are the focus of this report.

To start, we note that a $k$-bit integer can be represented as a vector of $k$ boolean values, where each value corresponds to a bit in the binary representation of the integer. For example, the integer 5 can be represented as $101$, with $k = 3$. Because boolean circuits are complete, any deterministic function can be represented as a boolean circuit, including arithmetic operations. Therefore, the main question is not whether it is possible to compute arithmetic operations in a boolean circuit, but rather how efficiently these operations can be represented and computed.

For example, a primitive construction for addition is a ripple-carry adder, which uses a series of XOR and AND gates to compute the sum of two $k$-bit integers. An example construction for $k = 2$ is shown in @rca.

#figure(
  circuit(length: 12pt, {
    import gates: iec-gate

    // Bit 0
    iec-gate(id: "s0", x: 4.4, y: 0, w: 1.2, h: 1.2, symbol: $⊕$)
    iec-gate(id: "c1", x: 4.4, y: -2.5, w: 1.2, h: 1.2, symbol: $∧$)

    wire.stub("s0-port-in0", "west", name: $a_0$, length: 4.4)
    wire.stub("s0-port-in1", "west", name: $b_0$, length: 4.4)
    wire.wire("a0-carry", ((2.5, 0.9), "c1-port-in0"), style: "zigzag", zigzag-ratio: 0%)
    wire.wire("b0-carry", ((1.5, 0.3), "c1-port-in1"), style: "zigzag", zigzag-ratio: 0%)
    wire.intersection((2.5, 0.9))
    wire.intersection((1.5, 0.3))
    wire.stub("s0-port-out", "east", name: $s_0$, length: 0.8)

    // Bit 1
    iec-gate(id: "p1", x: 4.4, y: -6.2, w: 1.2, h: 1.2, symbol: $⊕$)
    iec-gate(id: "g1", x: 4.4, y: -9.9, w: 1.2, h: 1.2, symbol: $∧$)
    iec-gate(id: "s1", x: 9.4, y: -5.9, w: 1.2, h: 1.2, symbol: $⊕$)
    iec-gate(id: "t1", x: 9.4, y: -8.4, w: 1.2, h: 1.2, symbol: $∧$)
    iec-gate(id: "c2", x: 13.4, y: -9.6, w: 1.2, h: 1.2, symbol: $∨$)

    wire.stub("p1-port-in0", "west", name: $a_1$, length: 4.4)
    wire.stub("p1-port-in1", "west", name: $b_1$, length: 4.4)
    wire.wire("a1-generate", ((2.5, -5.3), "g1-port-in0"), style: "zigzag", zigzag-ratio: 0%)
    wire.wire("b1-generate", ((1.5, -5.9), "g1-port-in1"), style: "zigzag", zigzag-ratio: 0%)
    wire.intersection((2.5, -5.3))
    wire.intersection((1.5, -5.9))

    wire.wire("carry-1", ("c1-port-out", "s1-port-in0"), style: "zigzag", zigzag-ratio: 52.63%)
    wire.wire("carry-propagate", ("carry-1.zag", "t1-port-in0"), style: "zigzag", zigzag-ratio: 0%)
    wire.intersection("carry-1.zag")
    draw.content(("carry-1.zig", 50%, "carry-1.zag"), anchor: "west", padding: 3pt, $c_1$)
    wire.wire("propagate-sum", ("p1-port-out", "s1-port-in1"))
    wire.wire("propagate-carry", ((6.4, -5.6), "t1-port-in1"), style: "zigzag", zigzag-ratio: 0%)
    wire.intersection((6.4, -5.6))
    wire.wire("carry-term", ("t1-port-out", "c2-port-in0"), style: "zigzag", zigzag-ratio: 42.86%)
    wire.wire("generate-term", ("g1-port-out", "c2-port-in1"))
    wire.stub("s1-port-out", "east", name: $s_1$, length: 0.8)
    wire.stub("c2-port-out", "east", name: $c_2$, length: 0.8)
  }),
  caption: [
    Two-bit ripple-carry adder.
  ],
) <rca>

Similarly, a primitive construction for multiplication represents the schoolbook algorithm in a ripple-carry array multiplier. An example construction for $k = 3$ is shown in @rcm.

#figure(
  circuit(length: 22pt, {
    element.block(id: "r1w1", x: 7.63, y: -0.37, w: 0.74, h: 0.74, radius: 0, name: $+$)
    element.block(id: "r1w2", x: 5.63, y: -0.37, w: 0.74, h: 0.74, radius: 0, name: $+$)
    element.block(id: "r2w2", x: 5.63, y: -2.37, w: 0.74, h: 0.74, radius: 0, name: $+$)
    element.block(id: "r2w3", x: 3.63, y: -2.37, w: 0.74, h: 0.74, radius: 0, name: $+$)
    element.block(id: "r3w3", x: 3.63, y: -4.37, w: 0.74, h: 0.74, radius: 0, name: $+$)
    element.block(id: "r3w4", x: 1.63, y: -4.37, w: 0.74, h: 0.74, radius: 0, name: $+$)

    // Partial products.
    wire.wire("partial-a1b0", ((8, 1.1), "r1w1.north"), directed: true)
    draw.content("partial-a1b0.start", anchor: "south", padding: 2pt, $a_1 b_0$)
    wire.wire("partial-a2b0", ((6, 1.1), "r1w2.north"), directed: true)
    draw.content("partial-a2b0.start", anchor: "south", padding: 2pt, $a_2 b_0$)
    wire.wire("partial-a2b1", ((4, -0.9), "r2w3.north"), directed: true)
    draw.content("partial-a2b1.start", anchor: "south", padding: 2pt, $a_2 b_1$)
    wire.wire("partial-a2b2", ((2, -2.9), "r3w4.north"), directed: true)
    draw.content("partial-a2b2.start", anchor: "south", padding: 2pt, $a_2 b_2$)
    wire.wire("partial-a0b1", ((8.56, 0.56), "r1w1.north-east"), directed: true)
    draw.content("partial-a0b1.start", anchor: "south", padding: 2pt, $a_0 b_1$)
    wire.wire("partial-a1b1", ((6.56, 0.56), "r1w2.north-east"), directed: true)
    draw.content("partial-a1b1.start", anchor: "south", padding: 2pt, $a_1 b_1$)
    wire.wire("partial-a0b2", ((6.56, -1.44), "r2w2.north-east"), directed: true)
    draw.content("partial-a0b2.start", anchor: "south", padding: 2pt, $a_0 b_2$)
    wire.wire("partial-a1b2", ((4.56, -1.44), "r2w3.north-east"), directed: true)
    draw.content("partial-a1b2.start", anchor: "south", padding: 2pt, $a_1 b_2$)

    // Sums go down and carries go left.
    wire.wire("r1w2-sum", ("r1w2.south", "r2w2.north"), directed: true)
    wire.wire("r2w3-sum", ("r2w3.south", "r3w3.north"), directed: true)
    wire.wire("r1w1-carry", ("r1w1.west", "r1w2.east"), directed: true)
    wire.wire("r2w2-carry", ("r2w2.west", "r2w3.east"), directed: true)
    wire.wire("r1w2-carry", ("r1w2.west", (4.37, -3.82)), style: "zigzag", zigzag-ratio: 40.5%, directed: true)
    wire.wire("r2w3-carry", ("r2w3.west", (2.37, -3.82)), style: "zigzag", directed: true)
    wire.wire("r3w3-carry", ("r3w3.west", (2.37, -4.18)), style: "zigzag", zigzag-ratio: 14.3%, directed: true)
    wire.wire("zero-r1", ((8.95, 0), "r1w1.east"), directed: true)
    draw.content("zero-r1.start", anchor: "west", padding: 2pt, $0$)
    wire.wire("zero-r2", ((6.95, -2), "r2w2.east"), directed: true)
    draw.content("zero-r2.start", anchor: "west", padding: 2pt, $0$)
    wire.wire("zero-r3", ((4.95, -4.18), (4.37, -4.18)), directed: true)
    draw.content("zero-r3.start", anchor: "west", padding: 2pt, $0$)

    wire.wire("product-0", ((10, 1.1), (10, -5.25)), directed: true)
    draw.content("product-0.start", anchor: "south", padding: 2pt, $a_0 b_0$)
    draw.content("product-0.end", anchor: "north", padding: 2pt, $P_0$)
    wire.wire("product-1", ("r1w1.south", (8, -5.25)), directed: true)
    draw.content("product-1.end", anchor: "north", padding: 2pt, $P_1$)
    wire.wire("product-2", ("r2w2.south", (6, -5.25)), directed: true)
    draw.content("product-2.end", anchor: "north", padding: 2pt, $P_2$)
    wire.wire("product-3", ("r3w3.south", (4, -5.25)), directed: true)
    draw.content("product-3.end", anchor: "north", padding: 2pt, $P_3$)
    wire.wire("product-4", ("r3w4.south", (2, -5.25)), directed: true)
    draw.content("product-4.end", anchor: "north", padding: 2pt, $P_4$)
    wire.wire(
      "product-5",
      ("r3w4.west", (0, -5.25)),
      directed: true,
      style: "zigzag",
      zigzag-dir: "horizontal",
      zigzag-ratio: 0%,
    )
    draw.content("product-5.end", anchor: "north", padding: 2pt, $P_5$)
  }),
  caption: [
    Three-bit ripple-carry array multiplier with partial products supplied as inputs, and ripple-carry adders used as black boxes.
  ],
) <rcm>

Notably, the number of AND gates in a ripple-carry array multiplier grows quadratically with the number of bits $k$---this is because each bit of one integer must be multiplied by each bit of the other integer to form the partial products. This is the key inefficiency that @EC:Heath24 addresses with his construction.

=== Karatsuba's Algorithm

For completeness, we also note that Karatsuba's algorithm @MISC:KarOfm62 can be used to reduce the complexity of multiplying two integers. The algorithm uses a divide-and-conquer approach to reduce the number of multiplications needed. Specifically, it uses three multiplications per recursive call, halving the number of bits at each level. This results in a complexity of $O(k^(log_2(3)))$, which is a significant improvement over the $O(k^2)$ complexity of schoolbook multiplication. Similarly, other modern multiplication algorithms further reduce this theoretical complexity; however, they are not enough to reach the linear complexity achieved in @EC:Heath24.

== Garbled Circuits <gc>

A garbled circuit allows two parties, named the garbler and evaluator, to compute a public function on their private inputs @FOCS:Yao86. The garbler represents the function as a boolean circuit, then constructs an encrypted truth table for each gate. Each wire is then given two secret labels, one for value $0$ and one representing value $1$. When evaluating, the evaluator receives the labels corresponding to the garbler's private inputs and receives the correct labels for their own inputs via OT @JC:LinPin09.

For example, consider an AND gate $z <- x dot y$ and its encrypted truth table. Note that $z$ has output labels $z_0$ and $z_1$.

$
  & "Enc"(K_x^0, "Enc"(K_y^0, z_0)) \
  & "Enc"(K_x^0, "Enc"(K_y^1, z_0)) \
  & "Enc"(K_x^1, "Enc"(K_y^0, z_0)) \
  & "Enc"(K_x^1, "Enc"(K_y^1, z_1))
$

The evaluator can only evaluate the row for which it holds the correct incoming labels. In order to obfuscate the values corresponding to labels the evaluator is decrypting with, the garbler can use the point-and-permute optimization with color bits @STOC:BeaMicRog90.


== Free XOR <free_xor>

As initially described in @ICALP:KolSch08, the XOR operation can be computed for "free" in certain garbled circuit constructions. Specifically, Free XOR requires that the labels for the two possible values of a wire are related by a fixed global offset $Delta$. In other words, the zero label for a wire $x$ is $X$ (a base label), and the one label is $X ⊕ Delta$.

Given such a construction of wire labels, it can be seen that when evaluating an XOR gate with input wires $x$ and $y$, if the wires hold identical values, the offsets cancel out. This is shown in @free_xor_table.

#figure(
  table(
    columns: (auto, auto, auto, auto, auto),
    align: center + horizon,
    table.header(
      table.cell(colspan: 2)[$x$],
      table.cell(colspan: 2)[$y$],
      [$z = x ⊕ y$],
      [*Actual*], [*Label*], [*Actual*], [*Label*], [*Label*],
    ),
    [$0$], [$X$], [$0$], [$Y$], [$X ⊕ Y$],
    [$0$], [$X$], [$1$], [$Y ⊕ Delta$], [$X ⊕ Y ⊕ Delta$],
    [$1$], [$X ⊕ Delta$], [$0$], [$Y$], [$X ⊕ Y ⊕ Delta$],
    [$1$], [$X ⊕ Delta$], [$1$], [$Y ⊕ Delta$], [$X ⊕ Y$],
  ),
  caption: [
    Truth table for XOR gate with global offset $Delta$.
  ],
) <free_xor_table>

In other words, if the output wire of the XOR gate is assigned the zero label $Z = X ⊕ Y$, then the global offset invariant is maintained, and the evaluator can compute the output label locally without any additional garbled material.

== "Two Halves Make a Whole"

As initially described in @EC:ZahRosEva15, a half AND gate can compute the product of two input wires when the evaluator knows the plaintext value of one of the input wires. Specifically, when the evaluator knows $a$, $[a]$, and $[b]$, they can use a half gate to compute $[a dot b]$.

Using this half gate construction, we can take advantage of Beaver's multiplication trick @C:Beaver91b, which consumes a Beaver triple $(alpha, beta, gamma = alpha dot beta)$ to re-express a product in terms of two half gates. This is shown in @beaver_trick.

$ [x dot y] = [(x xor alpha) dot y] xor [(y xor beta) dot alpha] xor [alpha dot beta] $ <beaver_trick>

Specifically, $x xor alpha$ and $y xor beta$ are uniformly random, so the garbler can safely reveal them as plaintext to the evaluator. This allows the evaluator to compute two half gates:
- $[(x xor alpha) dot y]$
- $[(y xor beta) dot alpha]$

Using these intermediate secret shares and the known value $[alpha dot beta]$, the evaluator can compute $[x dot y]$ with only XOR gates, which are "free" in the Free XOR construction. Thus, the full AND gate can be computed using two half gates, each requiring one ciphertext to be sent to the evaluator.

= Theoretical Background

== Switch Systems <switch_systems>

Heath represents arithmetic computations not with boolean circuits, but rather with the novel switch system design. In a switch system, each wire holds a value modulo $2^k$, and each gate represents a relationship among its wires and is distinguished by a nonce or gate ID $nu$. Notably, certain gates in a switch system allow for backward computation. If a gate contains $3$ wires $x,y,z$ such that $[x + y]_(2^k) = z$, knowing the values of any $2$ wires allows the evaluator to deduce the final wire's value @EC:Heath24.

=== Switch Gates

The switch gate is a type of gate in a switch system that connects two wires $x$ and $y$ with a single control bit $"ctrl"$. If the control bit is $0$, the switch enforces that $x = y$, so knowing the value on either wire forces the other to be equal. If $"ctrl" = 1$, the switch places no such constraint on the two wires @EC:Heath24.

=== Join Gates

Similar to a switch gate, a join gate ingests two wires $x$ and $y$ and enforces $x = y$ @EC:Heath24.

=== Affine Gates

An affine gate takes any number of input wires $x_0, x_1, x_2, dots, x_n$ and an output wire $y$. The gate also encodes an equation with the format of a weighted sum with an offset. For example, an affine gate may take in $x_0, x_1, x_2$ and $y$ such that $y = 3x_0 + x_1 - x_2 + 6$. As with switch and join gates, the evaluator can deduce a missing input from the output and all other inputs if the missing input’s coefficient is odd. Knowing all the inputs determines the output.

=== Modulo Gates

A modulo gate takes an input wire and reduces its value modulo $2^k$, where $k$ is the output wire’s width.

=== Division Gates

A division gate takes an input wire and keeps the top $k$ bits of the input, where $k$ matches the output wire's width. The construction guarantees the division has no remainder.

== Evaluating a Switch Gate

Each wire $w$ has a _zero label_ $K_w^0$, the label encoding the value $0$. The label encoding $x$ is then $K_w^0 + x dot Delta$, where $Delta$ is a global offset chosen by the garbler and not revealed to the evaluator. As in conventional garbled circuits, the evaluator holds a single, apparently uniform label per wire. As with Free-XOR, $Delta$ is chosen so that its least significant bit is $1$.

To reveal the control bit, a switch $y <- x tack.r "ctrl"$ has a single-bit control wire. The evaluator must learn $"ctrl"$ in the clear. Let $K_"ctrl"$ be the label the evaluator holds, and let $b = "lsb"(K_"ctrl"^0)$ be the single bit the garbler sends for this switch. The evaluator can compute $"ctrl"$ as follows.

The label the evaluator holds is $K_"ctrl" = K_"ctrl"^0 xor "ctrl" dot Delta$.
Taking the lsb of both sides yields the following:
$ "lsb"(K_"ctrl") = "lsb"(K_"ctrl"^0) xor "ctrl" dot "lsb"(Delta). $
Since $Delta$ is sampled with $"lsb"(Delta) = 1$, this simplifies to
$ "lsb"(K_"ctrl") = b xor "ctrl". $
The evaluator can read $"lsb"(K_"ctrl")$ directly off its label, and it knows $b$
because the garbler sent it. XORing the two cancels $b$:
$ "lsb"(K_"ctrl") xor b = "ctrl". $

The garbler defines
$K_y^0 = K_x^0 + H(K_"ctrl"^0, nu)$, so the zero labels of $x$ and $y$ differ by
$H(K_"ctrl"^0, nu)$.
- If $"ctrl" = 0$, the evaluator's control label is exactly $K_"ctrl"^0$, so it
  can compute $H(K_"ctrl", nu)$ itself. This equals the difference between the
  $x$ and $y$ labels, and since $x = y$ in this case, the evaluator adds it to
  obtain $K_y$ from $K_x$, or subtracts it to go from $K_y$ to $K_x$.
- If $"ctrl" = 1$, the evaluator holds $K_"ctrl"^0 xor Delta$. Unless the evaluator knows $Delta$, they cannot recover the zero label $K_"ctrl"^0$ to leak the label of $y$.

The evaluator therefore learns every control in the clear. @obliv addresses this.

== Oblivious Switch Systems <obliv>

Evaluating a switch reveals its control bit to the evaluator in the clear. If a control bit is tied to a private input, the evaluator may extract information about that input. For example, consider an AND gate: $z <- x tack.r not y; space z bowtie (0 tack.r y)$. Its
controls are $y$ and $not y$, so the evaluator sees which switch closes and learns $y$. Heath calls this a _half gate_ @EC:Heath24[Thm. 2].

To prevent leakage, the garbler samples random masks from a distribution $D$ and supplies them to the system as extra inputs. The evaluator never sees them. A switch system is _oblivious_ if the distribution of its controls is the same for
every input, so that a simulator can reproduce them without knowing the input @EC:Heath24[Def. 9]. For AND, the garbler includes a Beaver triple $(alpha, beta, alpha beta)$ with $alpha, beta$ uniform bits, and computes $ x dot (y xor beta) xor beta dot (x xor alpha) xor alpha beta = x y $ using two half gates. The revealed controls are $y xor beta$ and $x xor alpha$, which are uniform, so the evaluator doesn't learn anything. This does add $2lambda$ bits of garbled material, where $lambda$ is the security parameter.

== Arithmetic Operations in Switch Systems <switch_arithmetic>

For $k$-bit words, addition, subtraction, and multiplication by some public constant can all be represented in a single affine gate. However, multiplication between two *private* inputs cannot be supported with a single affine gate.

Without a multiplication gate, a switch system needs to utilize some of the previous constructions to build a half-multiplier. The half-multiplier takes in a one-hot-encoded $x$ and word-encoded $y in bb(Z)_(2^k)$, scales $x$ by some scalar $s$ and then joins $s$ with $y$. Since $x$ is one-hot, the join enforces that index $x$ will contain $y$. Then, the construction creates an affine gate that multiplies each element of scaled $x$ by its index and sums that to produce $x y$ on the output wire.

== Short Integers <switch_shorts>

The nature of the construction lends itself to integers modulo $2^k$ where $k$ is relatively small, $k = O(log n)$ to be precise. This allows for the one-hot encodings, which have length $2^k$, to be created in polynomial time.

It should be noted that a half multiplier alone does not immediately allow for oblivious multiplication between two shorts. Its input is a one-hot vector $bold(h) = cal(H)(x)$, whose entries serve as switch controls, and the evaluator learns every control in the clear. The evaluator would therefore see which position holds the $1$, which is exactly the value $x$. To avoid this, Heath masks each value $x$ and stores it.

A *short* encoding $"short"(x) = (bold(h)_x, alpha)$ consists of a uniform mask $alpha$ known only to the garbler along with the one-hot vector $bold(h)_x = cal(H)(x + alpha)$. The evaluator then sees the one-hot vector with a $1$ at position $x + alpha$, which appears uniformly random @EC:Heath24[§5.1].

For multiplication, the paper uses two half multipliers in conjunction.

#figure(
  block[
    + $( (bold(h)_x, alpha) = "short"(x) ) dot
      ( (bold(h)_y, beta) = "short"(y) ) ≜$
    + $y arrow.l "short-to-word"("short"(y))$
    + $(x + alpha) dot y arrow.l "half-mul"(bold(h)_x, y)$
    + $(y + beta) dot alpha arrow.l "half-mul"(bold(h)_y, alpha)$
    + $x y arrow.l (x + alpha)y - (y + beta)alpha + alpha beta$
    + *return* $"word-to-short"(x y)$
  ],
  kind: "algorithm",
  supplement: [Algorithm],
  caption: [Multiplication of two shorts, adapted from Heath
    @EC:Heath24[§5.1, “Operations on shorts”].],
) <alg-short-mul>

Note that the conversions between shorts and words are necessary to align the outputs. As we will explore in the next section, converting the product back to a short joins $2k - 1$ bits.


== Switch System Complexity

Switch system complexity is primarily measured via communication cost. A wire over
$bb(Z)_(2^k)$ has _width_ $k$, and its label is a vector of $lambda$ elements of $bb(Z)_(2^k)$, so each label is $k lambda$ bits long, where $lambda$ is the security parameter. With a join gate with width $k$, if the evaluator holds one of the ends, they still need the corresponding label on the other end. To solve this, the garbler sends over the difference between the labels on each side, which results in $k lambda$ bits of communication per join gate.

Summing the widths of all joins gives the system's _join width_, and total material is approximately $"join-width"(S) dot lambda$ bits @EC:Heath24. We therefore compare constructions by join width.

Certain gates, however, are free.

- Affine, modulus, and division gates define their output labels as a fixed function of their input labels, which can be computed locally by the evaluator and requires no communication between the garbler and evaluator.
- Switches only require $1$ bit revealing $"ctrl"$, which is negligible compared to the cost of joins.

Because join width is significantly more expensive than control bits, it is sufficient to benchmark the garbled material sent from switch systems solely by joins.

All costs below are for the oblivious
versions of the constructions (see @obliv).

#figure(
  table(
    columns: (auto, auto),
    align: (left, center),
    stroke: 0.5pt,
    [*Operation*], [*Bits joined*],
    [Oblivious AND], [$2$],
    [Half multiplier], [$k$],
    [`word-to-short`], [$2k - 1$],
    [Short add, subtract, scale by constant], [$2k - 1$],
    [Short multiplication], [$4k - 1$],
  ),
  caption: [Join width of operations on shorts],
) <tab-costs>

Addition, subtraction, and scaling by a constant are free on words, so for shorts the only expense is calling $"word-to-short"$. A short multiplication uses two half multipliers and one conversion, joining $k + k + (2k - 1) = 4k - 1$ bits, or $(4k - 1) lambda$ bits of material, compared with about $1.5 k^2 lambda$ for schoolbook boolean multiplication @EC:Heath24.

We note that $"word-to-short"$ accounts for about $2k-1$ of $4k-1$ bits, which is why long computations with many operations can delay these conversions until necessary.

= Implementation

== Garbling

The garbling procedure is the most complex part of the implementation. It can be broken down into five main steps.

=== Assign Zero Labels

As noted in @free_xor, each wire has a zero label $X$ and a one label $X + Delta$. Since the offset $Delta$ is global, it suffices for the garbler to sample a single random $Delta$ at the start, and just assign zero labels to each wire.

The procedure for assigning zero labels is as follows:
+ Initialize input gates with uniformly random zero labels
+ Sort the gates in topological order
+ For each gate, use the gate's function to compute the output wire's zero label from the input wires' zero labels

The topological sort ensures that the zero labels of the input wires are always assigned before the gate is processed; this allows the output wire's zero label to be computed straightforwardly.

=== Assign Active Labels

As noted in @switch_systems, the gates in a switch system act as constraints on the values of their input and output wires. Therefore, for the system to be well-defined, enough information must be provided to the evaluator to allow it to solve the whole system (as detailed in @evaluation).

In other words, in a garbled circuit, inputs may be known by either the garbler or the evaluator. For inputs known by the garbler, and for constant values, the garbler must provide the evaluator with the active labels of the corresponding wires. If this information is not provided, the evaluator will not be able to solve the system and compute the output.

This step is fairly straightforward. The garbler simply picks the right active label for each input wire and sends it to the evaluator.

=== Transfer Evaluator Input Labels

In addition to the garbler's inputs (and constants), the evaluator also has its own inputs. These inputs must be translated into labels on the corresponding wires. The procedure for this step closely mirrors the procedure for standard boolean circuits: the garbler and evaluator engage in an oblivious transfer (OT) protocol.

For a $k$-bit evaluator input, the garbler prepares $2^k$ labels. The evaluator obtains the label for its input through OT.

=== Send Garbled Material

Once the garbler has assigned zero and active labels and transferred the evaluator's input labels, it can send the remaining garbled material to the evaluator. This information differs for each type of gate, and is detailed in @switch_systems. The implementation saves this information into a binary file, which is then sent to the evaluator.

=== Send Output Wire Hashes

Finally, the garbler sends the hashes of the output wire labels to the evaluator. Specifically, for each output wire $z$ with zero label $Z$ and width $k$, the garbler sends a hash for each of the $2^k$ possible outputs. Once the evaluator has computed the active label of the output wire, it can compute the hash of that label and compare it to the list of hashes sent by the garbler. Only one of the hashes will match, and the others will appear uniformly random. This allows the evaluator to determine the plaintext value of the output wire.

== Evaluation <evaluation>

The evaluator's procedure is straightforward. First, the evaluator engages in OT to obtain the labels for its inputs. Then, it uses the circuit definition to reconstruct the circuit, filling in all known active labels (from the garbler's inputs, constants, and its own inputs). Once all inputs and constants are filled in, the evaluator runs a constraint solver to compute the active labels of all remaining wires. Finally, the evaluator computes the hashes of the output wire labels and compares them to the hashes sent by the garbler to determine the plaintext values of the outputs. Trivially, the evaluator can finish the protocol by sending the output values back to the garbler.

=== Constraint Solver

The constraint solver uses a queue-based form of the Generic Chaotic Iteration algorithm @TCS:Apt99. The algorithm can be summarized as follows:
+ Define a watch list for each wire, containing every gate that connects to it
+ Initialize a queue with all gates
+ While the queue is not empty:
  + Pop a gate from the queue
  + If a wire can be solved, compute its active label and add all gates in its watch list to the queue

This implements constraint propagation in constant time with respect to the number of wires and gates. Every time a gate is evaluated, any gate that connects to a newly solved wire is added to the queue; so, if a gate has $n$ input/output wires, it will only be evaluated at most $n + 1$ times, including its initial evaluation. Therefore, the total number of evaluations is linear in the number of wires and gates.

== Hash Function

To use the properties of Free XOR without compromising security, a circular correlation robust (CCR) hash function must be used for the output wire hashes @ICALP:KolSch08 @EC:Heath24. To understand why, recall that the zero and one labels of a wire are related by a global offset $Delta$. An important property of the hash function is that correlated inputs must not produce correlated outputs.

For example, let $H$ be the chosen hash function, and let $X$ be the zero label of a wire. A typical operation in such a garbled circuit is to send the evaluator hashes of both the zero and one labels of a wire, $H(X)$ and $H(X + Delta)$. In fact, this exact technique is used for the output wires in this construction, allowing the adversary to derive the plaintext value of the wire by matching the hash of the label they hold with one of the two hashes sent by the garbler.

In such scenarios, it is crucial that the hash function does not leak any information about the input labels. For example, if an adversary knows that the two hashes they hold are $H(X)$ and $H(X + Delta)$, they must not be able to deduce any information about $X$ or $Delta$. Similarly, given two hashes $H(X)$ and $H(Y)$, the adversary must not be able to determine (with non-negligible probability) whether $X$ and $Y$ are related by the global offset $Delta$.

More formally, consider the following two oracles:
- Oracle 1: Sample $X <- {0, 1}^lambda$ uniformly and return $H(X)$ and $H(X + Delta)$.
- Oracle 2: Sample $X, Y <- {0, 1}^lambda$ uniformly (and independently) and return $H(X)$ and $H(Y)$.

Given oracle access to one of these two oracles, an adversary (an arbitrary probabilistic polynomial-time algorithm) must not be able to distinguish which oracle they are interacting with, except with negligible probability. In other words, the adversary should not be able to determine whether the two hashes they receive are correlated (from Oracle 1) or independent (from Oracle 2).

A CCR hash function guarantees this security property, among other stricter security properties which are also necessary for use with global offsets. Therefore, it is important to use a CCR hash function in the implementation to preserve the security of the garbled circuit construction.

To meet this requirement, the implementation uses AES-128 TMMO (a block cipher). This construction was proposed and proven to meet the requirements of a CCR hash function in @SP:GKWY20.

== Representing Arithmetic

The final part of the implementation aims to close the gap between the theoretical construction of switch systems and the practical implementation of arithmetic operations. Specifically, as described in @switch_arithmetic and @switch_shorts, addition can be represented as a single affine gate, and multiplication can be implemented using two half multipliers (each containing a $k$-bit join) and an affine gate.

These constructions are implemented in the codebase as a set of helper functions, generating circuit gadgets for each operation. As an example, @halfmul shows the implementation of a half multiplier gadget in Python code.

#figure(
  ```python
  s, scaled = scale(solver, h, k=y.k, prefix=prefix)
  solver.add_constraint(Constraint.JOIN, a=s, b=y)
  product_wire = Wire(name=f"{prefix}.product", k=y.k)
  solver.add_constraint(
      Constraint.AFFINE,
      coefficients={wire: i for i, wire in enumerate(scaled)},
      constant=0,
      output=product_wire,
  )
  ```,
  kind: "algorithm",
  supplement: [Algorithm],
  caption: [Building the half multiplier gadget.],
) <halfmul>

Similarly, gadgets for one-hot scaling, encoding conversions, addition, subtraction, multiplication by a constant, and multiplication of two values are also implemented. These operations are implemented for shorts only, as long-integer arithmetic is more of a theoretical construction in the original paper @EC:Heath24.

= Benchmarks

== Join-Width Paper Alignment

#figure(
  image("/assets/image-3.png"),
  caption: [Measured and predicted join width for multiplying two shorts.],
) <fig-join-width>

To ensure our implementation was faithful to the paper's cited $4k - 1$ join width, we instrumented short multiplication to count the bits joined for operand widths $k = 2$ through $8$. As @fig-join-width shows, the measured join width matches the prediction exactly at every width, from $7$ bits at $k = 2$ to $31$
bits at $k = 8$, increasing by $4$ bits per added bit of operand width.

== Garbled Material With Conversion

#figure(
  image("/assets/image.png"),
  caption: [Serialized garbled material for two conversion schedules in a private dot product.],
) <fig-conversion>

One benchmark measured the reduction in garbled material when delaying the conversion from a word to a short. As shown in @fig-conversion, the amount of garbled material was significantly higher when converting after every operation at both 4 and 8 bits. As expected, the gap widens as the number of terms in the dot product increases. Delaying conversion reduced the serialized garbled material from 94,364 to 61,948 bytes, a reduction of 34.35%.

== Garbled Material Usage

#figure(
  image("/assets/image-2.png"),
  caption: [Serialized garbled material and input OT payload for private word multiplication.],
)

We measured a circuit in which the garbler and evaluator each supplied one private word and the evaluator decoded their product modulo $2^k$. We accounted for every byte of serialized garbled material and measured the input oblivious transfer (OT) separately. The parties shared the circuit description in advance.

At $k = 8$, multiplying two shorts joins $31$ bits. This benchmark starts with two word inputs, and converting each word to a short joins another $15$ bits, bringing the total to $15 + 15 + 31 = 61$ joined bits. With a 128-bit security parameter, each joined bit contributes $16$ bytes of label difference. The join differences therefore occupy $61 times 16 = 976$ bytes, or 7.3% of the 13,353 bytes of serialized garbled material.

Two features of our implementation explain most of the remaining material. First, the serializer writes a one-byte marker for every wire, including wires that carry no initial label. These markers occupied 4,239 bytes. Second, the decoder stores a 16-byte digest for each possible output word. An eight-bit output has 256 possible values, giving a 4,096-byte decoding table. Together, wire markers and output decoding accounted for 62.4% of the garbled material. The serializer also used 2,042 bytes for switch controls. Packing the same controls into consecutive bits would require 256 bytes, a projected saving of 1,786 bytes for this circuit.

Input delivery was the largest communication cost. The evaluator's eight-bit input selected one of 256 possible labels through OT. Requests and replies for that transfer totaled 618,528 bytes, bringing the measured application payload to 631,881 bytes. This breakdown explains why reducing join width can have a small effect on total communication when inputs are delivered through our word-level OT.

== Switch Offset Reuse

#figure(
  image("/assets/image-1.png"),
  caption: [Evaluation time and peak cache allocation for the switch-offset benchmark.],
)

One inefficiency we discovered was the repeated computation of a switch's offset. Our garbled evaluator can visit a switch several times as it discovers new wire labels, and for a given switch, the control label, gate identifier, and wire width determine its offset. The offset is a function of those variables, and therefore doesn't need to be computed more than once when the necessary values are computed. We benchmarked how much evaluator time was spent repeating this computation.

For each width from 2 through 8 bits, we ran six measured pairs after one warm-up pair. Each pair used a fresh garbling. We evaluated that same garbling once with ordinary offset computation and once with a
fresh cache, alternating which condition ran first. Both runs received the same active input label and decoded the output. Timing covered evaluator reconstruction, label propagation, and decoding. We supplied the input label locally to isolate evaluation time from OT.

At four bits, the median evaluation time fell from 246 ms to 84 ms. At $8$ bits, it fell from 14.12 s to 2.70 s, with a median paired speedup of 5.22 times. The increase at larger bit widths is likely due to more frequent requests. At $8$ bits, the evaluator needed 2,016 distinct offsets but requested previously computed offsets another 73,498 times per evaluation.

Because the evaluator retains the offsets until the evaluation finishes, reuse does consume memory over time. We measured this cost in a separate replay so allocation tracing would not affect the timings. At $8$ bits, constructing the cache reached a peak of 2.23 MiB in traced Python allocations. In our implementation, that additional memory reduced local evaluation time while leaving the circuit and its
transmitted bytes unchanged.

= Conclusion

We implemented Heath’s construction for short-integer arithmetic and measured the cost of multiplying private values modulo $2^k$. For every operand width from 2 through 8 bits, multiplying two existing shorts
joined exactly $4k - 1$ bits, as predicted. We conducted the dot-product experiment to benchmark how much the choice of representation cascades across gates. Once each multiplication produced a word, the circuit could accumulate the products by addition and convert the sum to a short only once. For eight pairs of 8-bit operands, this reduced the serialized garbled
material from 94,364 to 61,948 bytes.

We also profiled whether delaying conversion would reduce garbled material meaningfully. For a dot product of eight pairs of 8-bit values, accumulating the products as words and converting only the final sum to a short reduced join width from 593 to 383 bits (35.4%) compared to repeated conversion. The serialized garbled material fell by a similar proportion, from 94,364 to 61,948 bytes (34.35%).

In a separate experiment, we measured the cost of recomputing switch offsets during evaluation. Whenever the evaluator revisited a switch, it could reuse the offset it had computed on its first visit. For an eight-bit multiplication, caching these offsets reduced median evaluation time from 14.12 seconds to 2.70 seconds without changing the amount of data transmitted.
